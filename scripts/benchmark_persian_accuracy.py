"""Explicit local CUDA accuracy experiment. No downloads, CPU fallback or default changes.

Run from the repository root. Selection uses development data; freeze the selected
configuration before running a held-out manifest. Raw predictions stay in output.
"""

import argparse
import hashlib
import json
import platform
from pathlib import Path
from time import perf_counter

from persianasr.accelerator_diagnostics import GpuSampler, gpu_snapshot
from persianasr.audio import decode
from persianasr.backends.accelerated import FasterWhisperBackend
from persianasr.config import AppConfig, InferenceConfig
from persianasr.evaluation import aggregate, cer, wer
from persianasr.evaluation.alignment import align_errors
from persianasr.evaluation.benchmark import _code_identity
from persianasr.text import EVALUATION, normalize


def scores(references, predictions):
    return {
        "raw_wer": aggregate(
            [wer(a, b) for a, b in zip(references, predictions, strict=True)]
        ).as_dict(),
        "raw_cer": aggregate(
            [cer(a, b) for a, b in zip(references, predictions, strict=True)]
        ).as_dict(),
        "normalized_wer": aggregate(
            [
                wer(normalize(a, EVALUATION), normalize(b, EVALUATION))
                for a, b in zip(references, predictions, strict=True)
            ]
        ).as_dict(),
        "normalized_cer": aggregate(
            [
                cer(normalize(a, EVALUATION), normalize(b, EVALUATION))
                for a, b in zip(references, predictions, strict=True)
            ]
        ).as_dict(),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", type=Path, required=True)
    p.add_argument("--manifest", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--beams", type=int, nargs="+", default=[1])
    p.add_argument("--timestamps", choices=["segment", "word"], default="word")
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    cfg = AppConfig.from_file(args.config)
    assert cfg.faster_whisper.device == "cuda" and not cfg.faster_whisper.allow_cpu_fallback
    rows = [json.loads(s) for s in args.manifest.read_text(encoding="utf-8").splitlines()]
    assert len({r["sample_id"] for r in rows}) == len(rows)
    for r in rows:
        path = args.manifest.parent / r["audio"]["source"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == r["audio"]["sha256"]
    backend = FasterWhisperBackend(cfg.faster_whisper)
    evidence = {
        "manifest_sha256": hashlib.sha256(args.manifest.read_bytes()).hexdigest(),
        "config": cfg.model_dump(mode="json"),
        "source": _code_identity(),
        "python": platform.python_version(),
        "normalization": EVALUATION.model_dump(),
        "timestamps": args.timestamps,
        "beams_predeclared": args.beams,
        "device_before": gpu_snapshot(),
        "runs": [],
        "errors": [],
    }

    def save():
        (args.output / "results.json").write_text(
            json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def verify():
        native = backend._model.model
        assert native.device == "cuda" and native.compute_type == cfg.faster_whisper.compute_type
        assert native.model_is_loaded and id(backend._model) == instance and not backend.warnings

    memory = GpuSampler()
    memory.start()
    try:
        began = perf_counter()
        backend.load()
        evidence["load_seconds_including_hashes"] = perf_counter() - began
        instance = id(backend._model)
        verify()
        evidence["model"] = backend.model_info().model_dump()
        evidence["model_load_count"] = 1
        # Separate one cold genuine inference; excluded from timed accuracy passes.
        first = decode(args.manifest.parent / rows[0]["audio"]["source"])
        began = perf_counter()
        warm = backend.transcribe(first, InferenceConfig(beam_size=1, timestamps=args.timestamps))
        verify()
        evidence["warmup"] = {
            "seconds": perf_counter() - began,
            "inference_seconds": warm.inference_seconds,
        }
        for beam in args.beams:
            records = []
            run = {"beam_size": beam, "samples": records}
            evidence["runs"].append(run)
            for row in rows:
                record = {
                    "sample_id": row["sample_id"],
                    "audio_seconds": row["audio"]["duration_seconds"],
                }
                start = perf_counter()
                try:
                    audio = decode(args.manifest.parent / row["audio"]["source"])
                    verify()
                    result = backend.transcribe(
                        audio, InferenceConfig(beam_size=beam, timestamps=args.timestamps)
                    )
                    verify()
                    record.update(
                        status="complete",
                        raw_text=result.raw_text,
                        inference_seconds=result.inference_seconds,
                        device=result.device,
                        precision=result.precision,
                        warnings=list(result.warnings),
                    )
                except Exception as exc:
                    record.update(
                        status="failed", raw_text="", inference_seconds=None, error=repr(exc)
                    )
                    evidence["errors"].append({"sample_id": row["sample_id"], "error": repr(exc)})
                record["latency_seconds"] = perf_counter() - start
                record["scores"] = scores([row["reference"]], [record["raw_text"]])
                record["word_edits"] = [
                    e.as_dict()
                    for e in align_errors(row["reference"].split(), record["raw_text"].split())
                ]
                records.append(record)
                print(
                    beam,
                    len(records),
                    row["sample_id"],
                    record["status"],
                    record["inference_seconds"],
                    flush=True,
                )
                save()
            run["scores"] = scores([r["reference"] for r in rows], [r["raw_text"] for r in records])
            run["audio_seconds"] = sum(r["audio_seconds"] for r in records)
            run["inference_seconds"] = sum(r["inference_seconds"] or 0 for r in records)
            run["rtf"] = run["inference_seconds"] / run["audio_seconds"]
            run["complete"] = sum(r["status"] == "complete" for r in records)
            print("AGGREGATE", beam, run["scores"]["raw_wer"], "RTF", run["rtf"], flush=True)
        evidence["source_unchanged"] = (
            evidence["source"]["source_files"] == _code_identity()["source_files"]
        )
        assert evidence["source_unchanged"]
        evidence["status"] = "complete" if not evidence["errors"] else "failed"
    except BaseException as exc:
        evidence.update(status="failed", fatal_error=repr(exc))
        raise
    finally:
        evidence["gpu_memory"] = memory.finish()
        backend.unload()
        evidence["device_after_unload"] = gpu_snapshot()
        save()


if __name__ == "__main__":
    main()
