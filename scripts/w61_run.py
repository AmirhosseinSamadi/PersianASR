"""Sequential fresh native engineering run. Use a unique run label."""

import json
import os
import sys
import time
from collections import Counter
from itertools import permutations

from w61_fixture import OUT, ROOT, sha

from persianasr.config import AppConfig
from persianasr.meeting_resources import MIN_AVAILABLE_RAM, ResourceSampler, available_ram
from persianasr.profiles import profile_config
from persianasr.studio import StudioState
from persianasr.studio_meeting_service import release_asr


def score(view, ref, n):
    rate = view["sample_rate"]
    turns = [
        (t["speaker_id"], t["start_frame"] / rate, t["end_frame"] / rate) for t in view["turns"]
    ]
    clusters = sorted(set(x[0] for x in turns))
    assert len(clusters) == 2
    probes = [(v, i * 60 + (a + b) / 2) for i in range(n) for v, a, b in ref["clip_spans"]]

    def pick(mid):
        support = Counter()
        for v, a, b in turns:
            if a < mid + 1 and b > mid - 1:
                support[v] += min(mid + 1, b) - max(mid - 1, a)
        if len(support) == 1:
            return next(iter(support))
        return None

    labels = [(v, pick(mid), mid) for v, mid in probes]
    hits, mapping = max(
        (
            (sum(m[v] == s for v, s, t in labels), m)
            for m in [
                dict(zip(ref["hashes"], order, strict=True)) for order in permutations(clusters)
            ]
        ),
        key=lambda row: row[0],
    )
    return dict(
        centers=len(labels),
        correct=hits,
        unknown=sum(s is None for v, s, t in labels),
        wrong=sum(s is not None and m != s for m, s in [(mapping[v], s) for v, s, t in labels]),
        point_hits=sum(any(s == mapping[v] and a <= t < b for s, a, b in turns) for v, t in probes),
        first_last=[labels[0][1] == labels[-6][1], labels[1][1] == labels[-5][1]],
        mixed_midpoints=sum(
            len({s for s, a, b in turns if a <= i * 60 + 49.14 < b}) > 1 for i in range(n)
        ),
        duplicate_turns=len(turns) - len(set(turns)),
        invalid=sum(not 0 <= a < b <= 60 * n for s, a, b in turns),
        interval_count=len(turns),
        overlap_seconds=view["overlap_seconds"],
        voiced_seconds=view["voiced_seconds"],
        attributions=dict(Counter(v["state"] for v in view["attribution"].values())),
    )


def run(n, tag, profile):
    ref = json.loads((OUT / "reference.json").read_bytes())
    wav = ROOT / f"{n}.wav"
    assert sha(wav) == ref["files"][str(n)]["sha256"]
    root = ROOT / tag
    root.mkdir()
    out = OUT / (tag + ".json")
    r = dict(
        minutes=n,
        profile=profile,
        source_sha256=sha(wav),
        strategy="single global Sherpa CPU, count requested 2",
        reference=sha(OUT / "reference.json"),
        stages=[],
        passed=False,
    )
    start = time.monotonic()
    sampler = ResourceSampler(os.getpid())

    def mark(event):
        r["stages"].append(
            dict(
                event=event,
                seconds=round(time.monotonic() - start, 3),
                free=available_ram(),
                ws=sampler.samples[-1]["working_set"] if sampler.samples else None,
            )
        )

    mark("admission")
    state = StudioState(root, profile_config(AppConfig(), profile))
    load = state.registry.load

    def loading(key):
        mark("load_or_reuse")
        obj = load(key)
        mark("loaded")
        return obj

    state.registry.load = loading
    update = state.update

    def progress(key, **values):
        update(key, **values)
        mark(str(values.get("status", values.get("completed_chunks", "update"))))

    state.update = progress
    try:
        with wav.open("rb") as f:
            job = state.submit(f, wav.stat().st_size, "faster-whisper/small", profile_id=profile)
        r["job"] = job
        barrier = state.pool.submit(lambda: None)
        while not barrier.done():
            if sampler.ram_pressure:
                state.cancellations[job].set()
            time.sleep(0.2)
        mark("asr_end")
        data = state.public_job(job)
        r.update(
            status=data["status"],
            error=data.get("error"),
            chunks=data.get("completed_chunks"),
            execution=data.get("execution"),
            asr_seconds=time.monotonic() - start,
        )
        assert data["status"] == "done", r["error"]
        chunks = json.loads(state.export(job, "chunks"))["chunks"]
        end = 0
        for i, c in enumerate(chunks):
            assert c["index"] == i and c["start_frame"] == end
            end = c["end_frame"]
        assert end == data["result"]["audio"]["frames"]
        r["coverage"] = dict(
            contiguous_frames=end,
            missing_frames=0,
            duplicate_frames=0,
            regions=len(data["transcript"]["regions"]),
            alignment_complete=data["transcript"]["alignment_complete"],
        )
        state.pool.submit(release_asr, state).result()
        assert not any(m["loaded"] for m in state.registry.list())
        mark("released")
        state.speakers.start(job, 2)
        barrier = state.pool.submit(lambda: None)
        while not barrier.done():
            if sampler.ram_pressure:
                state.speakers.cancellation.set()
            time.sleep(0.2)
        mark("speaker_end")
        r["speaker"] = state.speakers.status(job)
        assert r["speaker"]["status"] == "completed", r["speaker"]
        v = state.speakers.read(job)
        r["speaker_count"] = len(v["tracks"])
        s = r["scores"] = score(v, ref, n)
        assert s["correct"] >= 0.9 * s["centers"] and not s["invalid"] and not s["duplicate_turns"]
        r["passed"] = True
    finally:
        state.close()
        mark("closed")
        r["resources"] = sampler.close()
        r["seconds"] = time.monotonic() - start
        r["rtf"] = r["seconds"] / (60 * n)
        r["passed"] &= (
            (r["resources"]["minimum_system_available_bytes"] or 0) >= MIN_AVAILABLE_RAM
            and r["resources"]["peak_gpu_mib"] is not None
            and r["resources"]["peak_gpu_mib"] <= 3584
        )
        out.write_text(json.dumps(r, indent=2))
        print(tag, r["passed"], r.get("error"), r["resources"], flush=True)
    assert r["passed"]


if __name__ == "__main__":
    run(int(sys.argv[1]), sys.argv[2], sys.argv[3])
