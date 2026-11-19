"""Authorized C1.2B native probes/evaluation. Writes only external-assets diagnostics."""

import argparse
import json
import sys
import time
from uuid import NAMESPACE_URL, uuid5

from persianasr.meeting import AnalysisInput, AnalysisRegion, analyze
from persianasr.meeting_local import LlamaMeetingProvider, LocalLLMConfig, file_digest
from scripts.acquire_meeting_assets import ASSETS, ROOT, sha


def settings(kind, layers=0):
    manifest = json.loads((ROOT / "docs/C1_2A_ARTIFACT_MANIFEST.json").read_text())
    return LocalLLMConfig(
        executable=ASSETS / "runtime" / kind / "llama-server.exe",
        model_file=ASSETS / "models" / manifest["model"]["revision"] / manifest["model"]["file"],
        model_id="Qwen/Qwen3-4B-GGUF@" + manifest["model"]["revision"] + ":Q4_K_M",
        model_sha256=manifest["model"]["sha256"],
        runtime_sha256=file_digest(ASSETS / "runtime" / kind / "llama-server.exe"),
        runtime_manifest=ASSETS / "diagnostics/installation.json",
        runtime_manifest_sha256=sha(ASSETS / "diagnostics/installation.json"),
        context_tokens=2048,
        output_tokens=768,
        safety_tokens=128,
        gpu_layers=layers,
        gpu_device="CUDA0" if layers else None,
        dependency_directory=ASSETS / "runtime/cuda_dlls" if layers else None,
        diagnostic_directory=ASSETS / "diagnostics/native-logs",
        timeout_seconds=600.0,
        max_batches=128,
    )


def run(case, cfg):
    job = uuid5(NAMESPACE_URL, "persianasr-c12b-evaluation:" + case["id"])
    source = AnalysisInput(
        job_id=job,
        transcript_id=job,
        draft_revision=0,
        original_fingerprint="0" * 64,
        regions=tuple(AnalysisRegion.model_validate_json(json.dumps(r)) for r in case["regions"]),
    )
    provider = LlamaMeetingProvider(cfg)
    start = time.monotonic()
    try:
        content = analyze(provider, source)
        result = {
            "status": "completed",
            "content": content.model_dump(mode="json"),
            "metrics": provider.metrics,
        }
    except Exception as exc:
        import traceback

        result = {"status": "failed", "error": str(exc), "traceback": traceback.format_exc()}
    result.update(
        case=case["id"],
        config=cfg.model_dump(mode="json"),
        elapsed_seconds=time.monotonic() - start,
        source=source.model_dump(mode="json"),
        quality_acceptance="not human reviewed",
    )
    destination = (
        ASSETS / "diagnostics" / f"{case['id']}-{cfg.gpu_layers}layers-{cfg.context_tokens}ctx.json"
    )
    if destination.exists():
        destination.replace(
            destination.with_name(destination.stem + "-history-" + str(time.time_ns()) + ".json")
        )
    destination.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {k: result[k] for k in ("case", "status", "elapsed_seconds")}, ensure_ascii=False
        ),
        flush=True,
    )
    if result["status"] == "failed":
        print(result["error"], flush=True)
    else:
        print(json.dumps(result["metrics"]), flush=True)
    return result


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["cpu", "gpu", "eval"], required=True)
    parser.add_argument("--layers", type=int, default=8)
    parser.add_argument("--case", default=None)
    parser.add_argument("--context", type=int, default=2048)
    parser.add_argument("--output", type=int, default=768)
    parser.add_argument("--timeout", type=float, default=600.0)
    parser.add_argument("--gpu-kv", action="store_true")
    parser.add_argument("--no-mmap", action="store_true")
    args = parser.parse_args()
    cases = json.loads((ROOT / "examples/meeting-evaluation.fa.json").read_text(encoding="utf-8"))[
        "cases"
    ]
    cfg = settings(
        "cpu" if args.mode == "cpu" else "cuda", 0 if args.mode == "cpu" else args.layers
    )
    cfg = cfg.model_copy(
        update={
            "context_tokens": args.context,
            "output_tokens": args.output,
            "timeout_seconds": args.timeout,
            "kv_offload": args.gpu_kv,
            "mmap": not args.no_mmap,
        }
    )
    if args.mode != "eval":
        run(cases[0], cfg)
    else:
        for case in cases:
            if args.case and case["id"] != args.case:
                continue
            run(case, cfg)


if __name__ == "__main__":
    main()
