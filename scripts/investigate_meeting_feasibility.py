"""C1.2G diagnostic-only matched native runs; never changes a production profile.

One owned LLM at a time, full original source, read-only Windows observations.
No working-set trimming, unrelated-process termination, or OS changes.
"""

import argparse
import hashlib
import json
import subprocess
from contextlib import contextmanager
from pathlib import Path
from time import perf_counter, sleep
from unittest.mock import patch

from persianasr.meeting import AnalysisInput, analyze, verify
from persianasr.meeting_local import LlamaMeetingProvider, LocalLLMConfig, OwnedLlamaServer
from scripts.diagnose_meeting_memory import Timeline, interval
from scripts.meeting_memory_windows import (
    mapped_model_memory,
    process_inventory,
    system_memory,
)

ROOT = Path(__file__).resolve().parents[1]
AREA = ROOT / "external-assets/diagnostics/c12g"


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def fingerprint(value):
    return hashlib.sha256(
        json.dumps(value, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()


class ObservedServer(OwnedLlamaServer):
    def __init__(self, config, cancel, observer):
        super().__init__(config, cancel)
        self.observer, self.calls, self.maps, self.inventories = observer, [], [], []

    def snapshot(self, stage, *, mapping=False):
        event = self.observer.mark(stage)
        self.inventories.append({"stage": stage, "time": event["time"], **process_inventory()})
        if mapping:
            self.maps.append(
                {
                    "stage": stage,
                    "time": perf_counter(),
                    "memory": mapped_model_memory(self.process.pid),
                }
            )
        return event

    def __enter__(self):
        original = subprocess.Popen

        def spawn(command, **kwargs):
            native = str(command[0]).lower() == str(self.config.executable).lower()
            if native:
                self.observer.mark("native_launch")
            process = original(command, **kwargs)
            if native:
                self.observer.pid = process.pid
            return process

        self.observer.mark("integrity_and_startup")
        with patch("persianasr.meeting_local.subprocess.Popen", spawn):
            super().__enter__()
        self.observer.mark("model_ready")
        self.snapshot("ready_checkpoint", mapping=True)
        return self

    def complete(self, prompt, *, output_tokens=None):
        from persianasr.meeting_synthesis import AUDIT_PROMPT, SYNTH_PROMPT

        system = getattr(self, "system_prompt", "")
        stage = (
            "synthesis"
            if system.startswith(SYNTH_PROMPT)
            else ("audit" if system == AUDIT_PROMPT else "classification")
        )
        index = len(self.calls) + 1
        before = self.observer.mark(f"{stage}_{index}_start")
        record = {
            "stage": stage,
            "index": index,
            "start": before["time"],
            "system_before": before["system"],
            "child_before": before["child"],
        }
        self.last_completion = {}
        try:
            raw = super().complete(prompt, output_tokens=output_tokens)
            record.update(status="completed", raw=json.loads(raw))
            return raw
        except Exception as exc:
            record.update(status="failed", error=str(exc), raw=getattr(self, "last_content", None))
            raise
        finally:
            end = self.observer.mark(f"{stage}_{index}_end")
            record.update(
                end=end["time"],
                seconds=end["time"] - before["time"],
                completion=self.last_completion,
                system_after=end["system"],
                child_after=end["child"],
            )
            timing = self.last_completion.get("timings") or {}
            decode = timing.get("predicted_ms", 0) / 1000
            prompt_seconds = timing.get("prompt_ms", 0) / 1000
            record["estimated_prompt_window"] = [
                max(before["time"], end["time"] - decode - prompt_seconds),
                max(before["time"], end["time"] - decode),
            ]
            record["estimated_generation_window"] = [
                max(before["time"], end["time"] - decode),
                end["time"],
            ]
            self.calls.append(record)
            self.snapshot(f"{stage}_{index}_response_checkpoint")

    def __exit__(self, *args):
        if self.process and self.process.poll() is None:
            self.snapshot("idle_before_cleanup", mapping=True)
            sleep(0.5)
            self.observer.mark("acceptance_before_cleanup")
        super().__exit__(*args)
        self.observer.mark("native_cleaned_up")
        self.observer.pid = None


class Provider(LlamaMeetingProvider):
    def __init__(self, config, observer):
        super().__init__(config)
        self.observer, self.servers = observer, []

    @contextmanager
    def runtime(self):
        server = ObservedServer(self.config, self.cancel, self.observer)
        self.servers.append(server)
        with server:
            yield server


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", required=True)
    parser.add_argument("--case", default="real_asr", choices=["real_asr", "long", "no_decisions"])
    parser.add_argument(
        "--profile",
        default="baseline",
        choices=[
            "baseline",
            "extract_only",
            "unmapped",
            "nocache",
            "unmapped_nocache",
            "nohost",
            "context3584",
        ],
    )
    args = parser.parse_args()
    folder = AREA / args.run
    if folder.exists():
        raise RuntimeError("Preserve prior evidence; use a fresh run identifier")
    folder.mkdir(parents=True)
    original = json.loads(
        (ROOT / "external-assets/diagnostics/c12f/baseline" / (args.case + ".json")).read_text(
            encoding="utf-8"
        )
    )
    source = AnalysisInput.model_validate_json(json.dumps(original["analysis_input"]))
    config = LocalLLMConfig.model_validate_json(
        (ROOT / "external-assets/diagnostics/c12f/final-v2/provider.json").read_bytes()
    )
    change = {
        "extract_only": {"synthesis": False},
        "unmapped": {"mmap": False},
        "nocache": {"cache_ram_mib": 0},
        "unmapped_nocache": {"mmap": False, "cache_ram_mib": 0},
        "nohost": {"host_buffer": False},
        "context3584": {"context_tokens": 3584},
        "baseline": {},
    }[args.profile]
    config = config.model_copy(update={**change, "diagnostic_directory": folder / "native"})
    write(folder / "provider.json", config.model_dump(mode="json"))
    inventory = process_inventory()
    if any("llama-server" in p["name"].lower() for p in inventory["processes"]):
        raise RuntimeError("Another native LLM exists; do not overlap experiments")
    timeline = Timeline()
    begin = timeline.mark("baseline_start")["time"]
    sleep(1)
    start = timeline.mark("before_model_loading")["time"]
    provider = Provider(config, timeline)
    provider.progress = lambda **values: print(json.dumps({"run": args.run, **values}), flush=True)
    try:
        content = analyze(provider, source)
        verify(content, source)
        result = {"status": "completed", "content": content.model_dump(mode="json")}
    except Exception as exc:
        import traceback

        result = {"status": "failed", "error": str(exc), "traceback": traceback.format_exc()}
    finished = timeline.mark("report_ready_after_cleanup")["time"]
    sleep(2)
    end = timeline.mark("cleanup_observed")["time"]
    timeline.stop.set()
    timeline.thread.join(timeout=3)
    phases = {
        "before_loading": interval(timeline.samples, begin, start),
        "during_analysis": interval(timeline.samples, start, finished),
        "after_cleanup": interval(timeline.samples, finished, end),
    }
    calls = []
    for server in provider.servers:
        for call in server.calls:
            call["prompt_memory"] = interval(timeline.samples, *call["estimated_prompt_window"])
            call["generation_memory"] = interval(
                timeline.samples, *call["estimated_generation_window"]
            )
            calls.append(call)
    launches = [e for e in timeline.events if e["stage"] == "native_launch"]
    ready = [e for e in timeline.events if e["stage"] == "model_ready"]
    for i, (left, right) in enumerate(zip(launches, ready, strict=False)):
        phases[f"initialization_{i}"] = interval(timeline.samples, left["time"], right["time"])
    if result["status"] == "completed":
        result["extraction_identical"] = all(
            result["content"][k] == original["report"][k]
            for k in ("findings", "decisions", "action_items")
        )
        result["content_fingerprint_excluding_warnings"] = fingerprint(
            {k: v for k, v in result["content"].items() if k != "warnings"}
        )
    after_inventory = process_inventory()
    result.update(
        run=args.run,
        profile=args.profile,
        case=args.case,
        changed_runtime_variable=change,
        config=config.model_dump(mode="json"),
        source=source.model_dump(mode="json"),
        source_fingerprint=source.fingerprint,
        metrics=provider.metrics,
        phases=phases,
        calls=calls,
        events=timeline.events,
        samples=timeline.samples,
        servers=[
            {
                "pid": s.process.pid if s.process else None,
                "maps": s.maps,
                "inventories": s.inventories,
                "placement": getattr(s, "placement", []),
                "resource_metrics": getattr(s, "resource_metrics", {}),
            }
            for s in provider.servers
        ],
        inventories={"before": inventory, "after": after_inventory},
        physical_memory=system_memory(),
        elapsed_seconds=finished - start,
        independent_human_review="pending",
        ram_gate_passed=phases["during_analysis"]["available_min"] >= 2 * 1024**3,
        owned_instances_after_cleanup=[
            p for p in after_inventory["processes"] if "llama-server" in p["name"].lower()
        ],
        note=(
            "100 ms system/child samples; 200 ms native/VRAM samples. "
            "Prompt/decode windows approximate. Read-only snapshots add equal diagnostic "
            "overhead. Working set/private are nonadditive."
        ),
    )
    write(folder / "result.json", result)
    print(
        json.dumps(
            {
                "run": args.run,
                "status": result["status"],
                "minimum_available": phases["during_analysis"]["available_min"],
                "ram_gate_passed": result["ram_gate_passed"],
                "seconds": result["elapsed_seconds"],
                "error": result.get("error"),
            }
        ),
        flush=True,
    )
    return 0 if result["status"] == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
