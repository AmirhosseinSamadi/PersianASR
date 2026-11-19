"""Frozen-input C1.2C local validation; no downloads and no C1.2B outputs overwritten."""

import argparse
import json
import sys
from pathlib import Path
from time import monotonic

from persianasr.meeting import AnalysisInput, analyze
from persianasr.meeting_local import LlamaMeetingProvider, LocalLLMConfig, file_digest

ROOT = Path(__file__).resolve().parents[1]
AREA = ROOT / "external-assets/diagnostics/c12c"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--case")
    parser.add_argument("--regions", type=int, default=48)
    parser.add_argument("--reuse", type=int, default=1)
    parser.add_argument("--output", type=int, default=512)
    parser.add_argument("--run", default=None)
    args = parser.parse_args()
    frozen = AREA / "baseline"
    freeze = json.loads((frozen / "freeze.json").read_text())
    for row in freeze["files"]:
        if file_digest(frozen / row["file"]) != row["sha256"]:
            raise RuntimeError("Frozen baseline changed")
    cases = json.loads((frozen / "meeting-evaluation.fa.json").read_text(encoding="utf-8"))["cases"]
    destination = AREA / (args.run or f"candidate-r{args.regions}-reuse{args.reuse}")
    destination.mkdir(parents=True, exist_ok=True)
    cfg = LocalLLMConfig.model_validate_json((frozen / "validated-provider.json").read_bytes())
    cfg = cfg.model_copy(
        update={
            "pipeline": "evidence_first",
            "output_tokens": args.output,
            "max_regions_per_batch": args.regions,
            "batches_per_process": args.reuse,
            "diagnostic_directory": destination / "native",
            "timeout_seconds": 1800.0,
        }
    )
    (destination / "provider.json").write_text(cfg.model_dump_json(indent=2), encoding="utf-8")
    for case in cases:
        if args.case and args.case != case["id"]:
            continue
        baseline = json.loads(
            (frozen / (case["id"] + "-37layers-4096ctx.json")).read_text(encoding="utf-8")
        )
        source = AnalysisInput.model_validate_json(json.dumps(baseline["source"]))
        assert [r.model_dump(mode="json") for r in source.regions] == case["regions"]
        output = destination / (case["id"] + ".json")
        if output.exists():
            raise RuntimeError(
                "Candidate output already exists; preserve run and use another profile"
            )
        provider = LlamaMeetingProvider(cfg)
        provider.progress = lambda case_id=case["id"], **v: print(
            json.dumps({"case": case_id, **v}), flush=True
        )
        tick = monotonic()
        try:
            content = analyze(provider, source)
            result = {"status": "completed", "content": content.model_dump(mode="json")}
        except Exception as exc:
            import traceback

            result = {"status": "failed", "error": str(exc), "traceback": traceback.format_exc()}
        result.update(
            case=case["id"],
            source=source.model_dump(mode="json"),
            config=cfg.model_dump(mode="json"),
            metrics=provider.metrics,
            elapsed_seconds=monotonic() - tick,
            independent_human_review="pending",
        )
        output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(
            json.dumps(
                {
                    "case": case["id"],
                    "status": result["status"],
                    "seconds": result["elapsed_seconds"],
                    "error": result.get("error"),
                }
            ),
            flush=True,
        )


if __name__ == "__main__":
    main()
