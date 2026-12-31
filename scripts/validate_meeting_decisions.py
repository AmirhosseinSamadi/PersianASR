"""C1.2I matched quality runs with G runtime settings; never overwrites old evidence."""

import argparse
import hashlib
import json
import sys
from pathlib import Path
from time import monotonic, sleep

import persianasr.meeting_facts as facts_module
import persianasr.meeting_synthesis as synthesis_module
from persianasr.meeting import AnalysisContent, AnalysisInput, analyze, verify
from persianasr.meeting_local import LocalLLMConfig
from scripts.diagnose_meeting_memory import Timeline, interval
from scripts.investigate_meeting_feasibility import Provider, write

ROOT = Path(__file__).resolve().parents[1]
AREA = ROOT / "external-assets/diagnostics/c12i"
NAMES = (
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


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", required=True)
    parser.add_argument(
        "--suite", choices=["all", "original", "heldout", "new_decision_heldout"], default="all"
    )
    parser.add_argument("--case")
    parser.add_argument("--replay-extraction", action="store_true")
    args = parser.parse_args()
    folder = AREA / args.run
    if folder.exists():
        raise RuntimeError("Choose a fresh run; preserve previous evidence")
    folder.mkdir(parents=True)
    code_sha = hashlib.sha256(Path(synthesis_module.__file__).read_bytes()).hexdigest()
    facts_sha = hashlib.sha256(Path(facts_module.__file__).read_bytes()).hexdigest()
    config = LocalLLMConfig.model_validate_json(
        (ROOT / "external-assets/diagnostics/c12g/selected/provider.json").read_bytes()
    ).model_copy(update={"diagnostic_directory": folder / "native"})
    assert config.mmap is False and config.cache_ram_mib == 0 and config.synthesis
    write(folder / "provider.json", config.model_dump(mode="json"))
    write(
        folder / "provenance.json",
        {
            "synthesis_sha256_at_import": code_sha,
            "facts_sha256_at_import": facts_sha,
            "suite": args.suite,
            "replayed_extraction": args.replay_extraction,
        },
    )
    cases = [
        (r["case"], {"analysis_input": r["source"]})
        for r in json.loads((AREA / "baseline/cases.json").read_text(encoding="utf-8"))
        if args.suite == "all" or r["suite"] == args.suite
    ]
    failures = 0
    for name, original in cases:
        if args.case and name != args.case:
            continue
        source = AnalysisInput.model_validate_json(json.dumps(original["analysis_input"]))
        timeline = Timeline()
        before = timeline.mark("before_loading")
        provider = Provider(config, timeline)
        provider.progress = lambda name=name, **v: print(
            json.dumps({"case": name, **v}), flush=True
        )
        try:
            if args.replay_extraction:
                content = AnalysisContent.model_validate_json(
                    json.dumps(
                        {
                            k: v
                            for k, v in json.loads(
                                (
                                    ROOT
                                    / "external-assets/diagnostics/c12h/candidate-final"
                                    / (name + ".json")
                                ).read_text(encoding="utf-8")
                            )["content"].items()
                            if k in AnalysisContent.model_fields
                        }
                    )
                )
                provider.total_deadline = monotonic() + config.timeout_seconds
                with provider.runtime() as server:
                    content, syn = synthesis_module.synthesize(
                        server, source, content, config, provider.progress
                    )
                provider.metrics = {
                    **server.resource_metrics,
                    "synthesis": syn,
                    "placement": server.placement,
                }
            else:
                content = analyze(provider, source)
            verify(content, source)
            result = {"status": "completed", "content": content.model_dump(mode="json")}
        except Exception as exc:
            import traceback

            failures += 1
            result = {"status": "failed", "error": str(exc), "traceback": traceback.format_exc()}
        end = timeline.mark("after_inference_and_cleanup")
        sleep(0.3)
        timeline.stop.set()
        timeline.thread.join(timeout=3)
        result.update(
            case=name,
            source=source.model_dump(mode="json"),
            source_fingerprint=source.fingerprint,
            metrics=provider.metrics,
            elapsed_seconds=end["time"] - before["time"],
            synthesis_sha256_at_import=code_sha,
            facts_sha256_at_import=facts_sha,
            replayed_extraction=args.replay_extraction,
            memory_before=before["system"],
            memory_after=end["system"],
            system_memory=interval(timeline.samples, before["time"], end["time"]),
            events=timeline.events,
            samples=timeline.samples,
            native_observations=[
                {"calls": s.calls, "maps": s.maps, "placement": getattr(s, "placement", [])}
                for s in provider.servers
            ],
            independent_human_review="pending",
        )
        write(folder / (name + ".json"), result)
        print(
            json.dumps(
                {
                    "case": name,
                    "status": result["status"],
                    "synthesis": result.get("content", {}).get("synthesis_status"),
                    "seconds": result["elapsed_seconds"],
                    "error": result.get("error"),
                }
            ),
            flush=True,
        )
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
