"""Reproduce the P3 file job or qualify an installed strict ASR profile."""

import argparse
import hashlib
import io
import json
import os
import subprocess
import wave
from pathlib import Path
from time import perf_counter

from persianasr.config import AppConfig
from persianasr.meeting_resources import MIN_AVAILABLE_RAM, ResourceSampler, available_ram
from persianasr.profiles import profile, profile_config
from persianasr.studio import StudioState
from persianasr.studio_meeting_service import release_asr

FIXTURE = Path("outputs/p3-speakers-approved/controlled-two-voices.wav")
FIXTURE_SHA256 = "5d897c5975852b63d3b3d2f685a5140e69bd3a158eef358b327117fb32b7d57c"
GARDEN_SHA256 = "9988cc927041ad84627de7592e60aeef111e5fd442962978d6498898e37abd28"


def fixture(boundary):
    if not boundary:
        body = FIXTURE.read_bytes()
        if hashlib.sha256(body).hexdigest() != FIXTURE_SHA256:
            raise SystemExit("Authorized fixture digest mismatch")
        return body, "P3 38.52-second local SAPI two-voice fixture"
    original = Path("examples/canvas-garden-meeting.wav").read_bytes()
    if hashlib.sha256(original).hexdigest() != GARDEN_SHA256:
        raise SystemExit("Authorized garden fixture digest mismatch")
    output = io.BytesIO()
    with wave.open(io.BytesIO(original), "rb") as source, wave.open(output, "wb") as target:
        samples = source.readframes(source.getnframes())
        target.setparams(source.getparams())
        target.writeframes(samples * 3)
    return output.getvalue(), "Three repetitions of the authorized synthetic garden fixture"


def gpu_mib():
    result = subprocess.run(
        ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
        capture_output=True,
        check=True,
        text=True,
        timeout=4,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    return max(int(line) for line in result.stdout.splitlines())


def wait_for_job(state, sampler, device, job_id):
    barrier = state.pool.submit(lambda: None)
    deadline = perf_counter() + 180
    violation = False
    while not barrier.done():
        if sampler.ram_pressure or (device == "cuda" and gpu_mib() > 3584):
            violation = True
            state.cancellations[job_id].set()
        if perf_counter() > deadline:
            state.cancellations[job_id].set()
            raise TimeoutError("Native probe exceeded its bounded test window")
        try:
            barrier.result(timeout=0.25)
        except TimeoutError:
            continue
    if violation:
        raise RuntimeError("Resource gate crossed; cancellation requested at a safe boundary")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=["small-cpu", "small-gpu-strict", "turbo-gpu-strict"])
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--cancel-and-retry", action="store_true")
    parser.add_argument("--boundary-fixture", action="store_true")
    args = parser.parse_args()
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    os.environ["USE_TORCH"] = "0"
    os.environ["USE_TF"] = "0"
    body, description = fixture(args.boundary_fixture)
    if (available_ram() or 0) < MIN_AVAILABLE_RAM + 1024**2:
        raise SystemExit("Insufficient bounded ASR headroom")
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    scratch = Path("outputs/p3-1-native-evidence") / args.receipt.stem
    scratch.mkdir(parents=True, exist_ok=False)
    config = profile_config(AppConfig(), args.profile)
    assert not config.meeting_generation_enabled and not config.streaming.enabled
    state = StudioState(scratch, config)
    sampler = ResourceSampler(os.getpid())
    receipt = {
        "fixture_sha256": hashlib.sha256(body).hexdigest(),
        "fixture": description,
        "profile": args.profile,
        "model_lifecycle": [],
    }
    selected = profile(args.profile)
    load = state.registry.load
    unload = state.registry.unload

    def time_lifecycle(action, call, backend):
        started = perf_counter()
        try:
            return call(backend)
        finally:
            if backend == selected.model_id:
                receipt["model_lifecycle"].append(
                    {"action": action, "wall_seconds": perf_counter() - started}
                )

    state.registry.load = lambda backend: time_lifecycle("load", load, backend)
    state.registry.unload = lambda backend: time_lifecycle("unload", unload, backend)
    try:
        ready = next(item for item in state.info()["file_profiles"] if item["id"] == args.profile)
        receipt["readiness"] = {
            key: value for key, value in ready.items() if key != "model_directory"
        }
        if ready["available"]:
            if args.cancel_and_retry:
                update = state.update

                def cancel_after_checkpoint(identifier, **fields):
                    update(identifier, **fields)
                    if fields.get("completed_chunks") == 1:
                        state.update = update
                        state.cancel(identifier)

                state.update = cancel_after_checkpoint
            receipt["gpu_before_mib"] = gpu_mib()
            start = perf_counter()
            job_id = state.submit(
                io.BytesIO(body), len(body), selected.model_id, profile_id=args.profile
            )
            wait_for_job(state, sampler, selected.device, job_id)
            receipt["elapsed_seconds"] = perf_counter() - start
            job = state.public_job(job_id)
            receipt["job"] = {
                key: job.get(key)
                for key in (
                    "id",
                    "status",
                    "error",
                    "routing",
                    "execution",
                    "completed_chunks",
                    "total_chunks",
                    "checkpoints",
                )
            }
            if job.get("result"):
                receipt["processing"] = job["result"]["processing"]
                receipt["source_chunks"] = job["transcript"]["sources"]
            receipt["loaded_after_job"] = [
                item["id"] for item in state.registry.list() if item["loaded"]
            ]
            if args.cancel_and_retry:
                assert job["status"] == "cancelled" and job["completed_chunks"] == 1
                assert not receipt["loaded_after_job"] and not job["files"]
                started = perf_counter()
                child = state.retry(job_id)
                wait_for_job(state, sampler, selected.device, child)
                retried = state.public_job(child)
                receipt["retry"] = {
                    "elapsed_seconds": perf_counter() - started,
                    **{
                        key: retried.get(key)
                        for key in (
                            "status",
                            "error",
                            "retry_of",
                            "execution",
                            "checkpoints",
                            "processing",
                        )
                    },
                }
                assert retried["status"] == "done" and retried["checkpoints"]["reused_chunks"] == 1
            state.pool.submit(release_asr, state).result(timeout=30)
            receipt["loaded_after_cleanup"] = [
                item["id"] for item in state.registry.list() if item["loaded"]
            ]
            receipt["gpu_after_cleanup_mib"] = gpu_mib()
    finally:
        state.close()
        receipt["resources"] = sampler.close()
        receipt["resource_gate_passed"] = (
            (receipt["resources"]["minimum_system_available_bytes"] or 0) >= MIN_AVAILABLE_RAM
            and receipt["resources"]["peak_gpu_mib"] is not None
            and receipt["resources"]["peak_gpu_mib"] <= 3584
        )
        args.receipt.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: receipt[key] for key in receipt if key not in ("job", "source_chunks")}))


if __name__ == "__main__":
    main()
