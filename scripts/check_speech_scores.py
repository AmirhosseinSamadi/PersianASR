"""Verify all public-set joins, direct decode and edit distances by a second implementation."""

import csv
import hashlib
import json
import wave
from pathlib import Path
from unittest.mock import patch

import av
import numpy as np
from faster_whisper.audio import decode_audio
from release_speech_eval import OUT, POLICY, normalize
from release_speech_inputs import DATA


def distance(ref, hyp):
    # Bit-vector Levenshtein. The highest occupied bit tracks the final column.
    if not ref:
        return len(hyp)
    masks = {}
    for i, x in enumerate(ref):
        masks[x] = masks.get(x, 0) | (1 << i)
    pos, neg = -1, 0
    high = 1 << (len(ref) - 1)
    cost = len(ref)
    for tok in hyp:
        eq = masks.get(tok, 0)
        vertical = eq | neg
        horizontal = (((pos & eq) + pos) ^ pos) | eq
        plus = neg | ~(horizontal | pos)
        minus = pos & horizontal
        cost += int(bool(plus & high)) - int(bool(minus & high))
        plus = (plus << 1) | 1
        pos = (minus << 1) | ~(vertical | plus)
        neg = plus & vertical
    return cost


def main():
    # PyAV 19 removed metadata_errors. Keep the compatibility shim local to this
    # check. Studio passes arrays and never calls the path-based helper.
    original_open = av.open

    def open_audio(*args, **kwargs):
        kwargs.pop("metadata_errors", None)
        return original_open(*args, **kwargs)

    with (DATA / "spontaneous/metadata.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    summary = json.loads((OUT / "speech.json").read_bytes())
    folders = {
        hashlib.sha256(path.read_bytes()).hexdigest(): path.parent
        for path in (DATA / "isolated").glob("*/input.wav")
    }
    assert len(rows) == len(summary["observations"]) == 40
    stats = []
    for case, receipt in zip(rows, summary["observations"], strict=True):
        job = folders[receipt["sha256"]]
        data = json.loads((job / "status.json").read_bytes())
        raw = data["result"]["raw_text"]
        reference = case["text"]
        a = normalize(reference, POLICY)
        b = normalize(raw, POLICY)
        for metric, x, y in [
            ("raw_wer", reference.split(), raw.split()),
            ("raw_cer", reference, raw),
            ("normalized_wer", a.split(), b.split()),
            ("normalized_cer", a.replace(" ", ""), b.replace(" ", "")),
        ]:
            assert distance(x, y) == receipt["metrics"][metric]["errors"]
        with wave.open(str(job / "input.wav"), "rb") as f:
            pcm = np.frombuffer(f.readframes(f.getnframes()), "<i2").astype(np.float32) / 32768
        with patch.object(av, "open", open_audio):
            native = decode_audio(str(DATA / "spontaneous/audio" / Path(case["file_name"]).name))
        stats.append(
            dict(
                length_delta=len(pcm) - len(native),
                peak_difference=float(np.max(np.abs(pcm - native)))
                if len(pcm) == len(native)
                else None,
                duration_error=abs(len(pcm) / 16000 - float(case["duration_s"])),
            )
        )
    (OUT / "speech-audit.json").write_text(
        json.dumps(
            {
                "cases": len(stats),
                "distances": 4 * len(stats),
                "exact_audio": sum(s["peak_difference"] == 0 for s in stats),
                "comparisons": stats,
            },
            indent=2,
        )
    )
    print("Audited", len(stats))


if __name__ == "__main__":
    main()
