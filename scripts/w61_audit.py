"""Audit only the isolated W6.1 stores. Keep spoken words out of the result."""

import json
from itertools import permutations

from w61_fixture import OUT, ROOT, sha


def read(path):
    return json.loads(path.read_bytes())


def inspect(tag):
    receipt = read(OUT / (tag + ".json"))
    root = ROOT / tag / receipt["job"]
    assert sha(root / "input.wav") == receipt["source_sha256"]
    assert not list(root.parent.glob("speaker-*"))
    transcript = read(root / "transcript.v1.json")
    rate = transcript["sample_rate"]
    chunks = read(next((root / "exports").glob("*.chunks.json")))["chunks"]
    times = []
    end = 0
    for i, chunk in enumerate(chunks):
        assert chunk["start_frame"] == end and chunk["index"] == i
        for segment in chunk["local_result"]["segments"]:
            times.append((i, end / rate + segment["start"], end / rate + segment["end"]))
        end = chunk["end_frame"]
    assert end == transcript["frames"]
    timed = [
        (r["source_chunk"], r["start"], r["end"])
        for r in transcript["regions"]
        if r["start"] is not None and r["end"] is not None
    ]
    assert len(set(r["id"] for r in transcript["regions"])) == len(transcript["regions"])
    expected = [(s["index"], s["start_frame"], s["end_frame"]) for s in transcript["sources"]]
    assert expected == [(c["index"], c["start_frame"], c["end_frame"]) for c in chunks]
    errors = [
        abs(a - b)
        for ref, actual in zip(times, timed, strict=True)
        for a, b in zip(ref, actual, strict=True)
    ]
    assert max(errors) < 1e-6
    run = read(root / "speaker-history.v1.json")["runs"][0]
    assert run["audio"]["audio_sha256"] == receipt["source_sha256"]
    ref = read(OUT / "reference.json")
    spans = [
        (label, i * 60 + start, i * 60 + stop)
        for i in range(receipt["minutes"])
        for label, start, stop in ref["clip_spans"]
    ]
    ids = [t["id"] for t in run["tracks"]]
    weights = []
    for _, start, stop in spans:
        weights.append(
            [
                sum(
                    max(0, min(stop, t["end_frame"] / rate) - max(start, t["start_frame"] / rate))
                    for t in run["turns"]
                    if t["speaker_id"] == speaker
                )
                for speaker in ids
            ]
        )
    labels = [r[0] for r in spans]
    mapping = max(
        permutations(list(ref["hashes"])),
        key=lambda p: sum(w[p.index(label)] for w, label in zip(weights, labels, strict=True)),
    )
    dominant = [mapping[w.index(max(w))] if max(w) > 0 and w[0] != w[1] else None for w in weights]
    switches = sum(a != b for a, b in zip(dominant[6:], dominant[:-6], strict=True))
    return dict(
        chunk_frames=end,
        missing_chunk_frames=0,
        repeated_chunk_frames=0,
        max_timestamp_error_seconds=max(errors),
        timed=len(timed),
        untimed=len(transcript["regions"]) - len(timed),
        duplicate_timed=len(timed) - len(set(timed)),
        clip_count=len(labels),
        dominant_correct=sum(a == b for a, b in zip(labels, dominant, strict=True)),
        same_slot_cross_minute_changes=switches,
        speaker_history_sha256=sha(root / "speaker-history.v1.json"),
        transcript_sha256=sha(root / "transcript.v1.json"),
    )


if __name__ == "__main__":
    result = {
        tag: inspect(tag)
        for tag in ["two", "cpu-5", "cpu-15", "cpu-30", "cpu-60"]
        if (OUT / (tag + ".json")).exists() and read(OUT / (tag + ".json"))["passed"]
    }
    (OUT / "audit.json").write_text(json.dumps(result, indent=2))
    print(list(result))
