"""Use two distinct public recording IDs, without shipping or exposing their text."""

import csv
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROOF = ROOT / "docs/product/release-checks"
DATA = ROOT / ".test-temp/release-speech"


def prepare():
    from release_speech_eval import convert

    with (DATA / "spontaneous/metadata.csv").open(encoding="utf-8-sig", newline="") as stream:
        cases = list(csv.DictReader(stream))
    second = next(r for r in cases if r["speaker_id"] != cases[0]["speaker_id"])
    base = Path((ROOT / ".test-temp/kit-location.txt").read_text("utf8"))
    (version,) = (base / "user/versions").glob("*/ready.json")
    env = version.parent / json.loads(version.read_bytes())["environment"]
    test = Path(tempfile.mkdtemp(dir=base, prefix="voices-"))
    sha = {
        Path(r["name"]).name: r["sha256"] for r in json.loads((DATA / "receipt.json").read_bytes())
    }
    spans = []
    with wave.open(str(test / "pair.wav"), "wb") as output:
        output.setparams((1, 2, 16000, 0, "NONE", ""))
        for case in [cases[0], second]:
            source = DATA / "spontaneous/audio" / Path(case["file_name"]).name
            assert hashlib.sha256(source.read_bytes()).hexdigest() == sha[source.name]
            with wave.open(io.BytesIO(convert(source))) as clip:
                begin = output.tell()
                output.writeframes(clip.readframes(clip.getnframes()))
                spans.append([begin, output.tell()])
                output.writeframes(bytes(32000))
    (test / "spans.json").write_text(json.dumps(spans))
    subprocess.run(
        [str(env / "Scripts/python.exe"), "-B", "-I", str(Path(__file__).resolve()), str(test)],
        check=True,
        cwd=base / "app",
        env={
            **os.environ,
            "PYTHONPATH": "",
            "PERSIANASR_SPEAKER_BUNDLE": str(env / "speakers"),
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "USE_TORCH": "0",
            "USE_TF": "0",
        },
    )


def execute(test):
    import persianasr
    from persianasr.config import AppConfig
    from persianasr.meeting_resources import MIN_AVAILABLE_RAM, ResourceSampler
    from persianasr.profiles import profile_config
    from persianasr.studio import StudioState

    assert Path(persianasr.__file__).is_relative_to(Path(sys.prefix))
    source = test / "pair.wav"
    result = dict(
        scope="First two distinct speakers joined with digital silence. No dialogue or DER claim.",
        requested_count=None,
    )
    sampler = ResourceSampler(os.getpid())
    start = time.monotonic()
    config = AppConfig.from_file(Path("configs/whisper-long-cpu.json"))
    state = StudioState(test / "jobs", profile_config(config, "small-cpu"))
    try:
        with source.open("rb") as f:
            job = state.submit(
                f, source.stat().st_size, "faster-whisper/small", profile_id="small-cpu"
            )
        state.pool.submit(lambda: None).result(timeout=180)
        data = state.public_job(job)
        assert data["status"] == "done", data.get("error")
        assert not any(m["loaded"] for m in state.registry.list())
        assert not sampler.ram_pressure
        result.update(
            chunks=data["completed_chunks"],
            model=data["execution"]["actual_model_id"],
            compute_type=data["execution"]["actual_compute_type"],
        )
        state.speakers.start(job, None)
        state.pool.submit(lambda: None).result(timeout=240)
        result["speaker"] = state.speakers.status(job)
        assert result["speaker"]["status"] == "completed", result["speaker"]
        view = state.speakers.read(job)
        ids = [s["id"] for s in view["tracks"]]
        windows = json.loads((test / "spans.json").read_bytes())
        measures = []
        for a, b in windows:
            measures.append(
                [
                    sum(
                        max(0, min(b, t["end_frame"]) - max(a, t["start_frame"]))
                        for t in view["turns"]
                        if t["speaker_id"] == k
                    )
                    for k in ids
                ]
            )
        labels = [m.index(max(m)) for m in measures if m and max(m) > 0]
        result.update(
            regions=len(view["attribution"]),
            detected=len(ids),
            rate=view["sample_rate"],
            spans=windows,
            intersection_frames=measures,
            distinct_dominant=len(set(labels)) == 2,
            states={
                s: sum(r["state"] == s for r in view["attribution"].values())
                for s in ["single", "unknown", "ambiguous", "overlap"]
            },
        )
    finally:
        state.close()
        result.update(seconds=time.monotonic() - start, resources=sampler.close())
        (PROOF / "installed-speakers.json").write_text(json.dumps(result, indent=2))
    assert result["resources"]["minimum_system_available_bytes"] >= MIN_AVAILABLE_RAM
    assert result["resources"]["peak_gpu_mib"] <= 3584
    print(result["detected"], result["distinct_dominant"], result["states"])


if __name__ == "__main__":
    if len(sys.argv) == 1:
        prepare()
    else:
        execute(Path(sys.argv[1]))
