"""Run the real W3.5 worker with frozen synthetic text in a new local storage root."""

import argparse
import ctypes
import hashlib
import json
import os
import subprocess
import wave
from collections import Counter
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path
from threading import Event, Thread
from time import monotonic, sleep
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

from persianasr.backends import BackendOutput
from persianasr.backends.mock import MockBackend
from persianasr.config import AppConfig
from persianasr.meeting_local import LlamaMeetingProvider, LocalLLMConfig, OwnedLlamaServer
from persianasr.meeting_resources import MIN_AVAILABLE_RAM, available_ram
from persianasr.registry import ModelRegistry
from persianasr.studio import StudioServer, StudioState
from persianasr.studio_intelligence import FILENAME, _current
from persianasr.studio_transcript import save_region_draft
from persianasr.transcript import Candidate, RegionDraftWrite

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "configs/meeting-demo-profile.json"
FIXTURE = ROOT / "tests/fixtures/meeting-w3-5-qualification.fa.json"
ENGINE = (
    "meeting_local.py",
    "meeting_resources.py",
    "meeting_inference.py",
    "meeting_facts.py",
    "meeting_adapter.py",
    "meeting_intelligence.py",
    "meeting_intelligence_history.py",
    "studio_analysis_worker.py",
    "studio_intelligence.py",
    "studio_storage.py",
    "studio.py",
)


def write(path, data):
    with path.open("x", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2, allow_nan=False)
        file.write("\n")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def freeze(output):
    relative = (
        FIXTURE.relative_to(ROOT),
        PROFILE.relative_to(ROOT),
        Path(__file__).resolve().relative_to(ROOT),
        *(Path("src/persianasr") / name for name in ENGINE),
    )
    hashes = {path.as_posix(): digest(ROOT / path) for path in relative}
    path = output / "freeze.json"
    if path.exists():
        if json.loads(path.read_text(encoding="utf-8")) != hashes:
            raise RuntimeError("Frozen source, references, profile or harness changed")
    else:
        write(path, hashes)
    return hashes


def runtime_settings():
    profile = json.loads(PROFILE.read_text(encoding="utf-8"))
    for key in ("executable", "model_file", "dependency_directory", "runtime_manifest"):
        profile[key] = str((ROOT / profile[key]).resolve(strict=True))
    config = LocalLLMConfig.model_validate_json(json.dumps(profile))
    checks = [
        (config.executable, config.runtime_sha256),
        (config.model_file, config.model_sha256),
        (config.runtime_manifest, config.runtime_manifest_sha256),
    ]
    bundle = json.loads(config.runtime_manifest.read_text(encoding="utf-8"))
    bundle_root = config.runtime_manifest.parent.parent
    for artifact in bundle["installed_files"]:
        path = (bundle_root / artifact["path"]).resolve()
        if not path.is_relative_to(bundle_root):
            raise RuntimeError("Runtime manifest entry escapes its bundle")
        checks.append((path, artifact["sha256"]))
    artifacts = []
    for path, target in checks:
        actual = digest(path)
        if actual != target:
            raise RuntimeError(f"Integrity mismatch: {path.name}")
        artifacts.append({"path": str(path), "sha256": actual, "bytes": path.stat().st_size})
    return config, artifacts


class PerformanceInfo(ctypes.Structure):
    _fields_ = [
        ("cb", ctypes.c_ulong),
        *(
            (name, ctypes.c_size_t)
            for name in (
                "commit_total",
                "commit_limit",
                "commit_peak",
                "physical_total",
                "physical_available",
                "system_cache",
                "kernel_total",
                "kernel_paged",
                "kernel_nonpaged",
                "page_size",
            )
        ),
        ("handle_count", ctypes.c_ulong),
        ("process_count", ctypes.c_ulong),
        ("thread_count", ctypes.c_ulong),
    ]


def host_memory():
    info = PerformanceInfo()
    info.cb = ctypes.sizeof(info)
    ok = ctypes.windll.psapi.GetPerformanceInfo(ctypes.byref(info), info.cb)
    return {
        "physical_available_bytes": available_ram(),
        "system_commit_bytes": info.commit_total * info.page_size if ok else None,
        "system_commit_limit_bytes": info.commit_limit * info.page_size if ok else None,
    }


def gpu():
    return subprocess.check_output(
        [
            "nvidia-smi",
            "--query-gpu=index,name,memory.total,memory.used,driver_version",
            "--format=csv,noheader,nounits",
        ],
        text=True,
        timeout=10,
        creationflags=subprocess.CREATE_NO_WINDOW,
    ).strip()


def owned_processes():
    return [
        line
        for line in subprocess.check_output(
            ["tasklist", "/FO", "CSV", "/NH", "/FI", "IMAGENAME eq llama-server.exe"],
            text=True,
            timeout=10,
            creationflags=subprocess.CREATE_NO_WINDOW,
        ).splitlines()
        if line.casefold().startswith('"llama-server.exe",')
    ]


@contextmanager
def observing_native(state, trace):
    """Observe the actual boundaries without altering requests, results or resource gates."""
    enter, leave = OwnedLlamaServer.__enter__, OwnedLlamaServer.__exit__
    request, infer = OwnedLlamaServer.request, LlamaMeetingProvider.infer_canonical
    current = {}

    def observe_enter(server):
        nonlocal current
        current = {
            "start": monotonic(),
            "before": host_memory(),
            "registry_loaded": [m["id"] for m in state.registry.list() if m["loaded"]],
            "active_asr_job": state.active,
        }
        trace["runtime_cycles"].append(current)
        if current["active_asr_job"] or current["registry_loaded"]:
            raise RuntimeError("ASR was not released before native analysis")
        try:
            result = enter(server)
        except Exception as exc:
            current["admission_or_load_error"] = f"{type(exc).__name__}: {exc}"
            raise
        else:
            current["ready"] = True
            current["placement"] = server.placement
            return result
        finally:
            current["pid"] = server.process.pid if server.process else None
            current["entry_seconds"] = monotonic() - current["start"]
            if "first_owned_health" in current:
                current["launch_to_ready_seconds"] = monotonic() - current["first_owned_health"]

    def observe_exit(server, *exc):
        start = monotonic()
        try:
            return leave(server, *exc)
        finally:
            current["cleanup_seconds"] = monotonic() - start
            current["resource_metrics"] = getattr(server, "resource_metrics", None)
            current["after"] = host_memory()
            current["process_exited"] = bool(server.process and server.process.poll() is not None)
            current["ram_pressure_latched"] = getattr(
                getattr(server, "sampler", None), "ram_pressure", None
            )

    def observe_request(server, path, body=None):
        start = monotonic()
        trace["http_route_counts"][path] += 1
        if path == "/health" and server.process:
            current.setdefault("first_owned_health", start)
        if path == "/completion":
            trace["completions"].append({"cycle": len(trace["runtime_cycles"])})
        try:
            result = request(server, path, body)
        except Exception as exc:
            if path != "/health":
                trace["request_errors"].append({"path": path, "error": str(exc)})
            raise
        else:
            if path == "/tokenize":
                trace["tokenizer_counts"].append(len(result["tokens"]))
            if path == "/completion":
                trace["completions"][-1].update(
                    {
                        key: result.get(key)
                        for key in (
                            "content",
                            "timings",
                            "tokens_evaluated",
                            "tokens_predicted",
                            "stop_type",
                            "truncated",
                            "stopped_limit",
                        )
                    }
                )
            return result
        finally:
            if path == "/completion":
                trace["completions"][-1]["wall_seconds"] = monotonic() - start

    def observe_infer(provider, *args, **kwargs):
        start = monotonic()
        try:
            return infer(provider, *args, **kwargs)
        except Exception as exc:
            trace["inference_error"] = f"{type(exc).__name__}: {exc}"
            raise
        finally:
            trace["provider_metrics"] = provider.metrics
            trace["inference_with_loading_seconds"] = monotonic() - start

    with (
        patch.object(OwnedLlamaServer, "__enter__", observe_enter),
        patch.object(OwnedLlamaServer, "__exit__", observe_exit),
        patch.object(OwnedLlamaServer, "request", observe_request),
        patch.object(LlamaMeetingProvider, "infer_canonical", observe_infer),
    ):
        yield


def seed(state, case):
    regions = tuple(Candidate.capture(text + "\n", None, None) for text in case["regions"])

    class AuthoredBackend(MockBackend):
        def transcribe(self, audio, config):
            return BackendOutput(
                raw_text="".join(region.text for region in regions),
                alignment_candidates=regions,
            )

    state.registry.register("mock", AuthoredBackend)
    state.models = state.registry.list()
    wav = BytesIO()
    with wave.open(wav, "wb") as stream:
        stream.setparams((1, 2, 16000, 0, "NONE", "not a recording"))
        stream.writeframes(b"\x00\x02\x00\xfe" * 8000)
    identifier = state.submit(BytesIO(wav.getvalue()), len(wav.getvalue()), "mock", "short")
    state.pool.submit(lambda: None).result(timeout=15)
    job = state.get(identifier)
    if job["status"] != "done":
        raise RuntimeError(f"Synthetic source preparation failed: {job['error']}")
    _, snapshot = _current(state, identifier)
    text = "".join(region.text for region in snapshot.regions)
    if [region.text.strip("\n") for region in snapshot.regions] != case["regions"]:
        raise RuntimeError("Synthetic region boundaries changed before qualification")
    save_region_draft(
        state, identifier, RegionDraftWrite(revision=0, title=case["title"], text=text)
    )
    return identifier, _current(state, identifier)[1]


@contextmanager
def studio_server(state):
    server = StudioServer(state, 0)
    thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(5)


def read_http(state, identifier, destination):
    with studio_server(state) as origin:
        opener = build_opener(ProxyHandler({}))
        url = f"{origin}/api/jobs/{identifier}"
        headers = {"X-PersianASR-Token": state.token}
        route = f"{url}/meeting-intelligence"
        with opener.open(Request(route, headers=headers), timeout=15) as stream:
            result = json.load(stream)
        write(destination / "w2-read.json", result)
        if result["report"]:
            with opener.open(Request(route + "?revision=1", headers=headers), timeout=15) as stream:
                write(destination / "w2-revision-1.json", json.load(stream))
        try:
            opener.open(
                Request(url + "/meeting-report", headers=headers, method="POST"), timeout=15
            )
        except HTTPError as exc:
            if exc.code != 503:
                raise
        else:
            raise RuntimeError("Ordinary report generation did not return 503")


def run_case(output, case, config, artifacts, attempt):
    dest = output / attempt
    dest.mkdir()
    write(dest / "source-reference.json", case)
    write(dest / "runtime-profile-resolved.json", config.model_dump(mode="json"))
    write(dest / "integrity.json", artifacts)
    trace = {
        "case": case["id"],
        "cohort": case["cohort"],
        "gpu_before": gpu(),
        "host_before": host_memory(),
        "prior_llama_processes": owned_processes(),
        "runtime_cycles": [],
        "http_route_counts": Counter(),
        "completions": [],
        "tokenizer_counts": [],
        "request_errors": [],
        "host_series": [],
        "status_events": [],
    }
    state = StudioState(dest / "studio", AppConfig(), ModelRegistry())
    identifier = None
    try:
        identifier, snapshot = seed(state, case)
        trace["job_id"] = identifier
        write(dest / "snapshot.json", snapshot.model_dump(mode="json"))
        trace["host_before_worker"] = host_memory()
        if trace["prior_llama_processes"]:
            raise RuntimeError("An existing llama-server process is active")
        first = trace["host_before_worker"]["physical_available_bytes"]
        if first is None or first < MIN_AVAILABLE_RAM:
            raise RuntimeError("Minimum 2 GiB available RAM was not verified before analysis")
        start = monotonic()
        stop = Event()

        def sample():
            while not stop.is_set():
                trace["host_series"].append(
                    {"elapsed_seconds": monotonic() - start, **host_memory()}
                )
                stop.wait(0.2)

        observer = Thread(target=sample, daemon=True)
        with observing_native(state, trace):
            observer.start()
            worker = state.controlled_analysis
            try:
                trace["status_events"].append(
                    {"elapsed_seconds": 0, **worker.start(identifier, config)}
                )
                while True:
                    value = worker.status(identifier)
                    latest = trace["status_events"][-1].copy()
                    latest.pop("elapsed_seconds")
                    if value != latest:
                        trace["status_events"].append(
                            {"elapsed_seconds": monotonic() - start, **value}
                        )
                    if value["status"] in {"completed", "failed", "cancelled"}:
                        trace["terminal"] = value
                        break
                    sleep(0.1)
            except BaseException:
                worker.cancel_active()
                state.pool.submit(lambda: None).result(timeout=60)
                raise
            finally:
                stop.set()
                observer.join(3)
                trace["total_worker_seconds"] = monotonic() - start
        trace["host_after"] = host_memory()
        trace["gpu_after"] = gpu()
        trace["remaining_llama_processes"] = owned_processes()
        trace["kept_report"] = state.store.path(identifier, FILENAME).exists()
    except Exception as exc:
        trace["harness_error"] = f"{type(exc).__name__}: {exc}"
    finally:
        state.close()
        write(dest / "native-trace.json", trace)
    if identifier:
        reopened = StudioState(dest / "studio", AppConfig(), ModelRegistry())
        try:
            read_http(reopened, identifier, dest)
        finally:
            reopened.close()
    print(
        json.dumps(
            {
                key: trace.get(key)
                for key in (
                    "case",
                    "job_id",
                    "terminal",
                    "inference_error",
                    "harness_error",
                    "kept_report",
                    "total_worker_seconds",
                )
            },
            ensure_ascii=True,
        ),
        flush=True,
    )
    return trace


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--case", default="smoke")
    parser.add_argument("--attempt")
    parser.add_argument("--serve", help="Serve a completed attempt in the normal Studio")
    args = parser.parse_args()
    output = args.out.resolve()
    parent = (ROOT / "outputs").resolve()
    if not output.is_relative_to(parent) or output == parent:
        parser.error("Use a new run directory under the repository outputs/ directory")
    for value in (args.case, args.attempt, args.serve):
        if value and not all(c in "abcdefghijklmnopqrstuvwxyz0123456789-" for c in value):
            parser.error("Case and attempt names use lowercase ASCII, digits and hyphens")
    if args.serve:
        location = output / args.serve
        trace = json.loads((location / "native-trace.json").read_text(encoding="utf-8"))
        if not trace.get("kept_report"):
            parser.error("The selected attempt has no committed report")
        state = StudioState(location / "studio", AppConfig(), ModelRegistry())
        try:
            with studio_server(state) as origin:
                print(f"{origin} job={trace['job_id']}", flush=True)
                Event().wait()
        except KeyboardInterrupt:
            pass
        finally:
            state.close()
        return
    if os.name != "nt":
        parser.error("This qualification uses the Windows CUDA runtime and sampler")
    cases = {case["id"]: case for case in json.loads(FIXTURE.read_text(encoding="utf-8"))["cases"]}
    if args.case not in cases:
        parser.error("Unknown frozen case")
    if not output.exists():
        if args.case != "smoke":
            parser.error("A new run starts with the development smoke case")
        output.mkdir(parents=True)
    freeze(output)
    if args.case != "smoke":
        smoke = json.loads((output / "smoke" / "native-trace.json").read_text(encoding="utf-8"))
        cycles = smoke.get("runtime_cycles", [])
        if (
            not cycles
            or smoke.get("harness_error")
            or smoke.get("remaining_llama_processes")
            or not all(
                cycle.get("ready")
                and cycle.get("process_exited")
                and not cycle.get("ram_pressure_latched")
                and (
                    (cycle.get("resource_metrics") or {}).get("minimum_system_available_bytes") or 0
                )
                >= MIN_AVAILABLE_RAM
                and (peak := (cycle.get("resource_metrics") or {}).get("peak_gpu_mib")) is not None
                and 0 <= peak <= 3584
                for cycle in cycles
            )
        ):
            parser.error("The smoke case must verify resource safety before larger inputs")
    config, artifacts = runtime_settings()
    run_case(output, cases[args.case], config, artifacts, args.attempt or args.case)


if __name__ == "__main__":
    main()
