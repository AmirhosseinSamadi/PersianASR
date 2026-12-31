"""Controlled scoring and transcript-free diagnostics on authorized synthetic stores."""

import io
import json
import wave
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

from w61_fixture import OUT, ROOT, sha

from persianasr.speaker_attribution import History, attribute, metrics, unpadded_bounds

P = Path("docs/product/w611")


def read(p):
    return json.loads(p.read_bytes())


def evaluate(name):
    rows = read(P / (name + ".json"))
    errors = Counter()
    for row in rows:
        n = row["width"]
        offset = row["offset"]
        pcm = bytearray(n)
        for a, b in row["active"]:
            pcm[a:b] = bytes([1]) * (b - a)
        buf = io.BytesIO()
        with wave.open(buf, "wb") as f:
            f.setparams((1, 2, 1000, 0, "NONE", ""))
            f.writeframes(bytes(offset * 2) + b"".join(bytes([x, 0]) for x in pcm))
        buf.seek(0)
        region = SimpleNamespace(start=offset / 1000, end=(offset + n) / 1000, id="test")
        turns = [
            SimpleNamespace(
                speaker_id=k, start_frame=a + offset, end_frame=b + offset, origin="model"
            )
            for k, a, b in row["hyp"]
        ]
        for kind in ["before", "after"]:
            with wave.open(buf, "rb") as wav:
                result = attribute(
                    turns, region, 1000, n + offset, {}, pcm=wav if kind == "after" else None
                )
            buf.seek(0)
            row[kind] = result
        cuts = sorted({i for _, a, b in row["ref"] + row["hyp"] for i in [a, b]})
        for lo, hi in zip(cuts, cuts[1:], strict=False):
            truth, obs = ({k for k, a, b in row[key] if a <= lo < b} for key in ["ref", "hyp"])
            t = hi - lo
            errors["reference_ms"] += len(truth) * t
            errors["miss_ms"] += max(0, len(truth) - len(obs)) * t
            errors["false_ms"] += max(0, len(obs) - len(truth)) * t
            errors["confused_ms"] += (min(len(truth), len(obs)) - len(truth & obs)) * t

    def results(key):
        eligible = [r for r in rows if r["state"] == "single"]
        definite = [r for r in rows if r[key]["state"] == "single"]
        assigned = [r for r in eligible if r in definite]
        hits = [r for r in assigned if r[key]["speakers"] == [r["ref"][0][0]]]
        return dict(
            eligible=len(eligible),
            correct=len(hits),
            definite=len(definite),
            precision=len(hits) / len(definite),
            eligible_precision=len(hits) / len(assigned),
            coverage=len(assigned) / len(eligible),
            recall=len(hits) / len(eligible),
            incorrect=[r["id"] for r in definite if r not in hits],
            mismatches=[r["id"] for r in rows if r[key]["state"] != r["state"]],
            strata=Counter(r["group"] + " / " + r[key]["state"] for r in rows),
        )

    return dict(
        before=results("before"),
        after=results("after"),
        turn_errors=errors,
        synthetic_der=sum(errors[k] for k in ["miss_ms", "false_ms", "confused_ms"])
        / errors["reference_ms"],
        rows=rows,
    )


def audit(tag):
    base = tag.startswith("cpu")
    receipt = read((OUT if base else P) / (tag + ".json"))
    root = ROOT / tag / receipt["job"]
    wav = root / "input.wav"
    history = root / "speaker-history.v1.json"
    source = root / "transcript.v1.json"
    if base:
        a = read(OUT / "audit.json")[tag]
        assert sha(history) == a["speaker_history_sha256"] and sha(source) == a["transcript_sha256"]
    run = History.model_validate_json(history.read_bytes()).runs[0]
    ts = read(source)
    rate = ts["sample_rate"]
    assert run.audio.sample_rate == rate and run.audio.frame_count == ts["frames"]
    assert sha(wav) == run.audio.audio_sha256 == receipt.get("source_sha256", receipt.get("sha256"))
    turns = run.turns
    rows = []
    chunks = read(next((root / "exports").glob("*.chunks.json")))["chunks"]
    assert all(
        c["start_frame"] == (chunks[i - 1]["end_frame"] if i else 0) for i, c in enumerate(chunks)
    )
    assert chunks[-1]["end_frame"] == ts["frames"]
    words = sum(len(s.get("words") or []) for c in chunks for s in c["local_result"]["segments"])
    with wave.open(str(wav), "rb") as f:
        for i, r in enumerate(ts["regions"]):
            region = SimpleNamespace(**r)
            a, b = round(region.start * rate), round(region.end * rate)
            support, voiced, both = metrics(turns, a, b)
            first = attribute(turns, region, rate, ts["frames"], {})
            new = attribute(turns, region, rate, ts["frames"], {}, pcm=f)
            lo, hi = unpadded_bounds(f, a, b, rate)
            relevant = [t for t in turns if t.start_frame < b and t.end_frame > a]
            rows.append(
                dict(
                    index=i,
                    start=a,
                    end=b,
                    width=b - a,
                    voiced=voiced,
                    uncovered=b - a - voiced,
                    overlap=both,
                    support={str(k): v for k, v in support.items()},
                    tracks=len(support),
                    raw=first,
                    derived=new,
                    reason="below_75_" + str(len(support)) + "_tracks"
                    if first["state"] == "unknown"
                    else first["state"],
                    first_offset=min((t.start_frame - a for t in relevant), default=None),
                    last_offset=min((b - t.end_frame for t in relevant), default=None),
                    zero_edges=[lo - a, b - hi],
                    inner_voiced=metrics(turns, lo, hi)[1],
                )
            )

    def stats(x):
        return dict(min=min(x), max=max(x), mean=sum(x) / len(x))

    return dict(
        sample_rate=rate,
        words=words,
        turn_frames=stats([t.end_frame - t.start_frame for t in turns]),
        region_frames=stats([r["width"] for r in rows]),
        uncovered_frames=sum(r["uncovered"] for r in rows),
        overlap_frames=sum(r["overlap"] for r in rows),
        coverage=stats([r["raw"]["coverage"] for r in rows]),
        reasons=Counter(r["reason"] for r in rows),
        after=Counter(r["derived"]["state"] for r in rows),
        rows=rows,
    )


if __name__ == "__main__":
    for key, value in read(P / "freeze.json").items():
        assert sha(P / key) == value
    for name in ["development", "evaluation", "cpu-60"] + [
        p.stem for p in P.glob("live*.json") if read(p)["passed"]
    ]:
        result = evaluate(name) if name in ["development", "evaluation"] else audit(name)
        (P / ("audit-" + name + ".json")).write_text(json.dumps(result, indent=2))
        print(name, {k: v for k, v in result.items() if k != "rows"})
