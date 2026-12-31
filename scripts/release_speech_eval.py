"""Score public test audio in isolation. Never export speech or transcript content."""

import csv
import hashlib
import io
import json
import os
import time
import wave
from pathlib import Path

from release_speech_inputs import DATA, REV

from persianasr.config import AppConfig
from persianasr.evaluation import cer, wer
from persianasr.meeting_resources import MIN_AVAILABLE_RAM, ResourceSampler, available_ram
from persianasr.profiles import profile_config
from persianasr.studio import StudioState
from persianasr.text import NormalizationPolicy, normalize

OUT = Path("docs/product/release-checks")
POLICY = NormalizationPolicy(digits="persian", zwnj="space", strip_punctuation=True)


def convert(path):
    import av

    blob = io.BytesIO()
    with av.open(str(path)) as container, wave.open(blob, "wb") as dst:
        dst.setparams((1, 2, 16000, 0, "NONE", ""))
        sampler = av.AudioResampler(format="s16", layout="mono", rate=16000)
        for frame in container.decode(audio=0):
            for packet in sampler.resample(frame):
                dst.writeframesraw(packet.to_ndarray().tobytes())
        for packet in sampler.resample(None):
            dst.writeframesraw(packet.to_ndarray().tobytes())
    return blob.getvalue()


def main():
    for row in json.loads((DATA / "receipt.json").read_bytes()):
        assert hashlib.sha256((DATA / row["name"]).read_bytes()).hexdigest() == row["sha256"]
    with (DATA / "spontaneous/metadata.csv").open(encoding="utf-8-sig", newline="") as f:
        cases = list(csv.DictReader(f))
    assert len(cases) == 40
    root = DATA / "isolated"
    root.mkdir(exist_ok=True)
    receipt = OUT / "speech.json"
    result = (
        json.loads(receipt.read_bytes())
        if receipt.exists()
        else dict(revision=REV, expected=40, observations=[], failures=[], resources=[])
    )
    sampler = ResourceSampler(os.getpid())
    state = StudioState(root, profile_config(AppConfig(), "small-cpu"))
    try:
        for i, case in enumerate(cases):
            if i < len(result["observations"]):
                continue
            blob = convert(DATA / "spontaneous/audio" / Path(case["file_name"]).name)
            # Wait out temporary system pressure without changing admission or model settings.
            for _ in range(30):
                if sampler.ram_pressure or (
                    available_ram() or 0
                ) >= MIN_AVAILABLE_RAM + 1152 * 1024**2 + 2 * len(blob):
                    break
                time.sleep(1)
            if sampler.ram_pressure:
                raise RuntimeError("Resource floor")
            started = time.monotonic()
            job = state.submit(
                io.BytesIO(blob), len(blob), "faster-whisper/small", profile_id="small-cpu"
            )
            barrier = state.pool.submit(lambda: None)
            while not barrier.done():
                if sampler.ram_pressure:
                    state.cancellations[job].set()
                time.sleep(0.15)
            data = state.public_job(job)
            if data["status"] != "done":
                result["failures"].append(dict(index=i, error=data.get("error")))
                raise RuntimeError(data.get("error"))
            assert not any(m["loaded"] for m in state.registry.list())
            reference = case["text"]
            predicted = data["result"]["raw_text"]
            a, b = normalize(reference, POLICY), normalize(predicted, POLICY)
            metrics = dict(
                raw_wer=wer(reference, predicted),
                raw_cer=cer(reference, predicted),
                normalized_wer=wer(a, b),
                normalized_cer=cer(a.replace(" ", ""), b.replace(" ", "")),
            )
            result["observations"].append(
                dict(
                    index=i,
                    seconds=time.monotonic() - started,
                    duration=(len(blob) - 44) / 32000,
                    sha256=hashlib.sha256(blob).hexdigest(),
                    device=data["execution"]["actual_device"],
                    precision=data["execution"]["actual_compute_type"],
                    metrics={k: v.as_dict() for k, v in metrics.items()},
                )
            )
            receipt.write_text(json.dumps(result, indent=2))
            print("completed", i + 1, flush=True)
        result["micro"] = {
            key: sum(r["metrics"][key]["errors"] for r in result["observations"])
            / sum(r["metrics"][key]["reference_units"] for r in result["observations"])
            for key in result["observations"][0]["metrics"]
        }
    finally:
        state.close()
        result["resources"].append(sampler.close())
        receipt.write_text(json.dumps(result, indent=2))
    assert result["resources"][-1]["peak_gpu_mib"] <= 3584 and not sampler.ram_pressure


if __name__ == "__main__":
    main()
