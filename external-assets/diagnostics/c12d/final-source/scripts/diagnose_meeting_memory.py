"""Matched C1.2D native memory probes on the unchanged C1.2C real transcript.

This tooling never trims working sets, closes unrelated apps, changes OS settings, or
enables production. Repeated requests deliberately stress an owned isolated server.
"""

import argparse
import json
import os
import subprocess
from contextlib import contextmanager
from pathlib import Path
from threading import Event, Thread
from time import perf_counter, sleep
from unittest.mock import patch

from persianasr.meeting import AnalysisInput, analyze
from persianasr.meeting_local import LlamaMeetingProvider, LocalLLMConfig, OwnedLlamaServer
from scripts.meeting_memory_windows import (
    mapped_model_memory,
    process_inventory,
    process_memory,
    system_memory,
)

ROOT = Path(__file__).resolve().parents[1]
AREA = ROOT / "external-assets/diagnostics/c12d"


def interval(samples, start, end):
    selected = [s for s in samples if start <= s["time"] <= end]
    children = [s["child"] for s in selected if s["child"]]
    return {
        "samples": len(selected),
        "available_min": min((s["system"]["available"] for s in selected), default=None),
        "available_max": max((s["system"]["available"] for s in selected), default=None),
        "working_set_peak": max((s["working_set"] for s in children), default=None),
        "private_peak": max((s["private"] for s in children), default=None),
        "parent_working_set_peak": max(
            (s["parent"]["working_set"] for s in selected if s["parent"]), default=None
        ),
        "physical_load_peak_percent": max(
            (s["system"]["physical_load_percent"] for s in selected), default=None
        ),
    }


class Timeline:
    def __init__(self):
        self.pid, self.samples, self.events = None, [], []
        self.stop = Event()
        self.thread = Thread(target=self.run, daemon=True)
        self.thread.start()

    def run(self):
        while not self.stop.is_set():
            self.samples.append(
                {
                    "time": perf_counter(),
                    "system": system_memory(),
                    "parent": process_memory(os.getpid()),
                    "child": process_memory(self.pid) if self.pid else None,
                }
            )
            self.stop.wait(0.1)

    def mark(self, stage):
        event = {
            "stage": stage,
            "time": perf_counter(),
            "system": system_memory(),
            "child": process_memory(self.pid) if self.pid else None,
        }
        self.events.append(event)
        return event


class ObservedServer(OwnedLlamaServer):
    def __init__(self, config, cancel, timeline, repeats):
        super().__init__(config, cancel)
        self.timeline, self.repeats, self.requests, self.maps = timeline, repeats, [], []

    def __enter__(self):
        original = subprocess.Popen

        def spawn(command, **kwargs):
            native = str(command[0]).lower() == str(self.config.executable).lower()
            if native:
                self.timeline.mark("native_launch")
            process = original(command, **kwargs)
            if native:
                self.timeline.pid = process.pid
                self.native_pid = process.pid
            return process

        self.timeline.mark("integrity_and_startup")
        with patch("persianasr.meeting_local.subprocess.Popen", spawn):
            super().__enter__()
        self.timeline.mark("model_ready")
        tick = perf_counter()
        self.maps.append({"stage": "ready", "memory": mapped_model_memory(self.native_pid)})
        self.inspection_seconds = perf_counter() - tick
        self.ready_inventory = process_inventory()
        sleep(0.5)
        return self

    def complete(self, prompt):
        first, first_completion = None, None
        for i in range(self.repeats):
            start = self.timeline.mark(f"request_{i + 1}_start")["time"]
            raw = super().complete(prompt)
            finish = self.timeline.mark(f"request_{i + 1}_end")["time"]
            timing = self.last_completion["timings"]
            generation_start = finish - timing["predicted_ms"] / 1000
            prompt_start = generation_start - timing["prompt_ms"] / 1000
            self.requests.append(
                {
                    "index": i + 1,
                    "start": start,
                    "end": finish,
                    "seconds": finish - start,
                    "completion": self.last_completion,
                    "estimated_prompt_window": [max(start, prompt_start), generation_start],
                    "estimated_generation_window": [generation_start, finish],
                    "raw": json.loads(raw),
                }
            )
            if first is None:
                first, first_completion = raw, self.last_completion
            sleep(0.5)
            self.timeline.mark(f"request_{i + 1}_idle")
        self.maps.append(
            {"stage": "after_requests", "memory": mapped_model_memory(self.native_pid)}
        )
        self.last_completion = first_completion
        return first

    def __exit__(self, *args):
        super().__exit__(*args)
        self.timeline.mark("native_cleaned_up")
        self.timeline.pid = None


class ObservedProvider(LlamaMeetingProvider):
    def __init__(self, config, timeline, repeats):
        super().__init__(config)
        self.timeline, self.repeats, self.servers = timeline, repeats, []

    @contextmanager
    def runtime(self):
        server = ObservedServer(self.config, self.cancel, self.timeline, self.repeats)
        self.servers.append(server)
        with server:
            yield server


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", choices=["baseline", "nocache", "nohost"], required=True)
    parser.add_argument("--run", required=True)
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    folder = AREA / args.run
    if folder.exists():
        raise RuntimeError("Preserve existing run; choose a new run identifier")
    folder.mkdir(parents=True)
    source = AnalysisInput.model_validate_json((AREA / "baseline/source-real.json").read_bytes())
    config = LocalLLMConfig.model_validate_json((AREA / "baseline/provider.json").read_bytes())
    updates = {"diagnostic_directory": folder / "native"}
    if args.profile == "nocache":
        updates["cache_ram_mib"] = 0
    elif args.profile == "nohost":
        updates["host_buffer"] = False
    config = config.model_copy(update=updates)
    (folder / "provider.json").write_text(config.model_dump_json(indent=2), encoding="utf-8")
    before_inventory = process_inventory()
    timeline = Timeline()
    begin = timeline.mark("baseline_start")["time"]
    sleep(1)
    model_start = timeline.mark("before_model_loading")["time"]
    provider = ObservedProvider(config, timeline, args.repeats)
    start = perf_counter()
    try:
        content = analyze(provider, source)
        result = {"status": "completed", "content": content.model_dump(mode="json")}
    except Exception as exc:
        import traceback

        result = {"status": "failed", "error": str(exc), "traceback": traceback.format_exc()}
    elapsed = perf_counter() - start
    cleanup_start = timeline.mark("after_analysis")["time"]
    sleep(2)
    end = timeline.mark("cleanup_observed")["time"]
    timeline.stop.set()
    timeline.thread.join(timeout=3)
    stages = {
        "before_loading": interval(timeline.samples, begin, model_start),
        "during_analysis": interval(timeline.samples, model_start, cleanup_start),
        "after_cleanup": interval(timeline.samples, cleanup_start, end),
    }
    for n, server in enumerate(provider.servers):
        for req in server.requests:
            req["prompt_memory"] = interval(timeline.samples, *req["estimated_prompt_window"])
            req["generation_memory"] = interval(
                timeline.samples, *req["estimated_generation_window"]
            )
        launches = [e for e in timeline.events if e["stage"] == "native_launch"]
        ready = [e for e in timeline.events if e["stage"] == "model_ready"]
        if n < len(launches) and n < len(ready):
            stages[f"initialization_{n}"] = interval(
                timeline.samples, launches[n]["time"], ready[n]["time"]
            )
    requests = [r for server in provider.servers for r in server.requests]
    result.update(
        profile=args.profile,
        elapsed_seconds=elapsed,
        source_fingerprint=source.fingerprint,
        source=source.model_dump(mode="json"),
        config=config.model_dump(mode="json"),
        metrics=provider.metrics,
        phases=stages,
        requests=requests,
        events=timeline.events,
        samples=timeline.samples,
        mappings=[m for server in provider.servers for m in server.maps],
        inventories={
            "before": before_inventory,
            "loaded": [
                s.ready_inventory for s in provider.servers if hasattr(s, "ready_inventory")
            ],
            "after": process_inventory(),
        },
        note=(
            "100 ms target, sampled. Phase windows estimated from native durations at HTTP "
            "completion; transport uncertainty applies. Read-only mapping/inventory snapshots "
            "and 0.5 s idle waits are included."
        ),
    )
    (folder / "result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "run": args.run,
                "profile": args.profile,
                "status": result["status"],
                "seconds": elapsed,
                "available_min": stages["during_analysis"]["available_min"],
                "error": result.get("error"),
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
