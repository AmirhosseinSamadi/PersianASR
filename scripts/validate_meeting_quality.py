"""C1.2F immutable nine-case native quality evaluation; never overwrite earlier runs."""

import argparse
import json
import sys
from pathlib import Path
from time import monotonic, sleep
from uuid import NAMESPACE_URL, uuid5

from persianasr.meeting import AnalysisContent, AnalysisInput, analyze, verify
from persianasr.meeting_local import LlamaMeetingProvider, LocalLLMConfig, file_digest
from scripts.diagnose_meeting_memory import Timeline, interval

ROOT = Path(__file__).resolve().parents[1]
AREA = ROOT / "external-assets/diagnostics/c12f"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", required=True)
    parser.add_argument("--case")
    parser.add_argument("--replay-extraction", action="store_true")
    parser.add_argument("--regressions", action="store_true")
    parser.add_argument("--cache-ram", type=int)
    args = parser.parse_args()
    dest = AREA / args.run
    dest.mkdir(parents=True, exist_ok=True)
    for row in json.loads((AREA / "baseline/manifest.json").read_text()):
        assert file_digest(AREA / "baseline" / row["file"]) == row["sha256"]
    cfg = LocalLLMConfig.model_validate_json(
        (ROOT / "external-assets/diagnostics/c12d/selected/provider.json").read_bytes()
    )
    cfg = cfg.model_copy(
        update={
            "synthesis": True,
            "synthesis_output_tokens": 1024,
            "diagnostic_directory": dest / "native",
            "timeout_seconds": 1800.0,
        }
    )
    if args.cache_ram is not None:
        cfg = cfg.model_copy(update={"cache_ram_mib": args.cache_ram})
    (dest / "provider.json").write_text(cfg.model_dump_json(indent=2), encoding="utf-8")
    names = (
        "short",
        "no_decisions",
        "ambiguous",
        "revised",
        "asr_errors",
        "unaligned",
        "long",
        "multi_topic",
        "real_asr",
    )
    rows = {}
    if args.regressions:
        fixture = json.loads(
            (ROOT / "tests/fixtures/meeting-quality-regressions.fa.json").read_text(
                encoding="utf-8"
            )
        )
        names = tuple(r["id"] for r in fixture)
        for row in fixture:
            rows[row["id"]] = {
                "analysis_input": {
                    "job_id": str(uuid5(NAMESPACE_URL, "c12f-job-" + row["id"])),
                    "transcript_id": str(uuid5(NAMESPACE_URL, "c12f-transcript-" + row["id"])),
                    "draft_revision": 0,
                    "original_fingerprint": "0" * 64,
                    "regions": [{"id": f"p{i}", "text": t} for i, t in enumerate(row["source"])],
                }
            }
        if args.replay_extraction:
            raise ValueError("Held-out regressions require fresh extraction")
    failures = 0
    for name in names:
        if args.case and name != args.case:
            continue
        path = dest / (name + ".json")
        if path.exists():
            raise RuntimeError("Preserve prior output; choose another run identifier")
        baseline = (
            rows[name]
            if args.regressions
            else json.loads((AREA / "baseline" / (name + ".json")).read_text(encoding="utf-8"))
        )
        source = AnalysisInput.model_validate_json(json.dumps(baseline["analysis_input"]))
        provider = LlamaMeetingProvider(cfg)
        provider.progress = lambda name=name, **v: print(
            json.dumps({"case": name, **v}), flush=True
        )
        timeline = Timeline()
        before = monotonic()
        before_sample = timeline.mark("before_inference")
        sleep(0.2)
        try:
            if args.replay_extraction:
                from persianasr.meeting_synthesis import synthesize

                content = AnalysisContent.model_validate_json(
                    json.dumps(
                        {
                            k: v
                            for k, v in baseline["report"].items()
                            if k in AnalysisContent.model_fields
                        }
                    )
                )
                provider.total_deadline = monotonic() + cfg.timeout_seconds
                with provider.runtime() as server:
                    content, synthesis = synthesize(server, source, content, cfg, provider.progress)
                provider.metrics = {
                    "synthesis": synthesis,
                    **server.resource_metrics,
                    "placement": server.placement,
                }
            else:
                content = analyze(provider, source)
            verify(content, source)
            result = {"status": "completed", "content": content.model_dump(mode="json")}
        except Exception as exc:
            import traceback

            result = {"status": "failed", "error": str(exc), "traceback": traceback.format_exc()}
        end_sample = timeline.mark("after_inference")
        sleep(0.2)
        timeline.stop.set()
        timeline.thread.join(timeout=3)
        result.update(
            case=name,
            source=source.model_dump(mode="json"),
            metrics=provider.metrics,
            elapsed_seconds=monotonic() - before,
            replayed_classifications=args.replay_extraction,
            memory_before=before_sample["system"],
            memory_after=end_sample["system"],
            system_memory=interval(timeline.samples, before_sample["time"], end_sample["time"]),
            independent_human_review="pending",
        )
        path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        failures += result["status"] != "completed"
        print(
            json.dumps(
                {
                    "case": name,
                    "status": result["status"],
                    "error": result.get("error"),
                    "synthesis": result.get("content", {}).get("synthesis_status"),
                    "seconds": result["elapsed_seconds"],
                }
            ),
            flush=True,
        )
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
