"""Only isolated, hash-approved W6.1 synthetic files, through the real browser."""

import ctypes as c
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

from w61_fixture import OUT, ROOT, sha
from w61_run import score

from persianasr.config import AppConfig
from persianasr.meeting_resources import (
    MIN_AVAILABLE_RAM,
    ResourceSampler,
    available_ram,
    system_commit,
)
from persianasr.profiles import profile_config
from persianasr.studio import StudioServer, StudioState

DEST = Path("docs/product/w611")


def chrome():
    class Entry(c.Structure):
        _fields_ = [
            ("fields", c.c_uint32 * 3),
            ("heap", c.c_size_t),
            ("more", c.c_uint32 * 5),
            ("exe", c.c_wchar * 260),
        ]

    kernel = c.windll.kernel32
    kernel.CreateToolhelp32Snapshot.restype = c.c_void_p
    kernel.OpenProcess.restype = c.c_void_p
    snap = c.c_void_p(kernel.CreateToolhelp32Snapshot(2, 0))
    e = Entry()
    e.fields[0] = c.sizeof(e)
    ok = kernel.Process32FirstW(snap, c.byref(e))
    total = count = 0
    while ok:
        if e.exe.lower() == "chrome.exe":
            h = c.c_void_p(kernel.OpenProcess(0x410, False, e.fields[2]))
            if h:
                buf = (c.c_size_t * 10)()
                if c.windll.psapi.GetProcessMemoryInfo(h, c.byref(buf), c.sizeof(buf)):
                    total += buf[2]
                    count += 1
                kernel.CloseHandle(h)
        ok = kernel.Process32NextW(snap, c.byref(e))
    kernel.CloseHandle(snap)
    return dict(chrome_count=count, chrome_ws_sum=total)


def run(n, tag):
    ref = json.loads((OUT / "reference.json").read_bytes())
    wav = ROOT / f"{n}.wav"
    assert sha(wav) == ref["files"][str(n)]["sha256"]
    root = ROOT / tag
    root.mkdir()
    out = DEST / (tag + ".json")
    assert not out.exists()
    r = dict(minutes=n, sha256=sha(wav), wav_bytes=wav.stat().st_size, stages=[], passed=False)
    start = time.monotonic()
    sampler = ResourceSampler(os.getpid())

    def mark(event):
        used, free = system_commit()
        r["stages"].append(
            dict(
                event=event,
                t=round(time.monotonic() - start, 3),
                ram=available_ram(),
                commit=used,
                headroom=free,
                ws=sampler.samples[-1]["working_set"] if sampler.samples else None,
                **chrome(),
            )
        )

    mark("before")
    state = StudioState(root, profile_config(AppConfig(), "small-cpu"))
    r["profiles"] = [
        {k: row[k] for k in ("id", "available", "runtime_ready", "compute_type")}
        for row in state.file_profiles
    ]
    server = StudioServer(state, 0)
    thread = threading.Thread(target=server.serve_forever)
    thread.start()
    load = state.registry.load

    def loading(key):
        mark("loading")
        model = load(key)
        mark("loaded")
        return model

    state.registry.load = loading
    try:
        mark("server")
        with subprocess.Popen(
            [
                "node",
                "scripts/w611_live.cjs",
                f"http://127.0.0.1:{server.server_port}/",
                str(wav.resolve()),
                str(DEST / (tag + ".png")),
            ]
        ) as child:
            last = None
            while child.poll() is None:
                if state.jobs:
                    job = next(iter(state.jobs))
                    info = state.get(job)
                    step = (
                        info["status"],
                        info.get("completed_chunks"),
                        state.speakers.status(job).get("phase"),
                    )
                    if step != last:
                        last = step
                        mark(str(step))
                    if sampler.ram_pressure:
                        if job in state.cancellations:
                            state.cancellations[job].set()
                        if state.speakers.status(job)["status"] == "running":
                            state.speakers.cancel(job)
                elif len(r["stages"]) == 2 and time.monotonic() - start > 2:
                    mark("browser")
                time.sleep(0.2)
        r["browser_exit"] = child.returncode
        if state.jobs:
            data = state.public_job(job)
            r.update(
                job=job,
                status=data["status"],
                error=data.get("error"),
                execution=data.get("execution"),
                chunks=data.get("completed_chunks"),
                speaker=state.speakers.status(job),
            )
            r["released"] = not any(m["loaded"] for m in state.registry.list())
            if r["speaker"]["status"] == "completed":
                v = state.speakers.read(job)
                r["scores"] = score(v, ref, n)
                r["passed"] = (
                    child.returncode == 0
                    and r["released"]
                    and r["scores"]["correct"] >= 0.9 * r["scores"]["centers"]
                    and r["chunks"] == 3 * n
                    and sha(root / job / "input.wav") == r["sha256"]
                )
    finally:
        server.shutdown()
        thread.join()
        server.server_close()
        state.close()
        mark("closed")
        r["seconds"] = time.monotonic() - start
        r["resources"] = m = sampler.close()
        r["passed"] &= (
            (m["minimum_system_available_bytes"] or 0) >= MIN_AVAILABLE_RAM
            and m["peak_gpu_mib"] is not None
            and m["peak_gpu_mib"] <= 3584
        )
        out.write_text(json.dumps(r, indent=2))
        print(tag, r["passed"], r.get("error"), r["seconds"], m, flush=True)
    assert r["passed"]


if __name__ == "__main__":
    for tag in sys.argv[1:]:
        assert tag.startswith("live") and tag.isalnum()
        run(int(tag[4:-1]), tag)
