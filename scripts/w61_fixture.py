"""Synthetic engineering score references. No personal recordings."""

import hashlib
import json
import os
import wave
from pathlib import Path

OUT = Path("docs/product/w61")
ROOT = Path(".test-temp/w61")
BUNDLE = Path("outputs/p3-speakers-approved")
os.environ["PERSIANASR_SPEAKER_BUNDLE"] = str(BUNDLE.resolve())
os.environ["HF_HUB_OFFLINE"] = os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["USE_TORCH"] = os.environ["USE_TF"] = "0"
HASHES = {
    "DAVID": "ebfc2902245468acf4b168c1654c2c0a85fa7acfd39c996c9aecf73987f065ab",
    "ZIRA": "e2c2b6f92a1ecab8e5e1f0cbcbf14ca066e99a8271348bf6d12a1c3e8a41bb9c",
}
STARTS = [1, 11, 21, 31, 40, 48.8]


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def generate():
    import numpy as np
    from scipy.signal import resample_poly

    ROOT.mkdir(exist_ok=True, parents=True)
    OUT.mkdir(exist_ok=True, parents=True)
    minute = np.zeros(60 * 16000, dtype=np.int32)
    spans = []
    for i, t in enumerate(STARTS):
        voice = list(HASHES)[i % 2]
        p = BUNDLE / "speech-fixture" / (voice + ".wav")
        assert sha(p) == HASHES[voice]
        with wave.open(str(p)) as f:
            a = np.frombuffer(f.readframes(f.getnframes()), dtype="<i2")
        start = round(t * 16000)
        minute[start : start + len(a)] += a
        spans.append([voice, t, t + len(a) / 16000])
    ref = dict(
        hashes=HASHES,
        repeat_seconds=60,
        clip_spans=spans,
        scoring=(
            "Map two clusters by maximum total clip overlap. Score exclusive clip centers, "
            "annotated mix midpoint and ASR region center coverage. Clip edges include silence, "
            "not DER."
        ),
        gate=(
            "Success, 2 clusters, >=90% exclusive clip centers, all ASR chunks contiguous, "
            "no duplicate identical turns, bounds, cleanup and resource gates. No natural claims."
        ),
        files={},
    )
    for n in (2, 5, 15, 30, 60):
        rate = 12000 if n == 60 else 16000
        samples = minute if rate == 16000 else resample_poly(minute.astype(float), 3, 4)
        buf = samples.clip(-32768, 32767).astype("<i2").tobytes()
        path = ROOT / f"{n}.wav"
        with wave.open(str(path), "wb") as w:
            w.setparams((1, 2, rate, 0, "NONE", ""))
            for _ in range(n):
                w.writeframesraw(buf)
        ref["files"][n] = dict(rate=rate, sha256=sha(path))
    target = OUT / "reference.json"
    data = json.dumps(ref, indent=2)
    if target.exists():
        assert target.read_text() == data
    else:
        target.write_text(data)


if __name__ == "__main__":
    generate()
