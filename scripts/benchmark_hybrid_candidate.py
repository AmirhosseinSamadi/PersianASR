"""Strict CUDA, real-time-paced hybrid replay with authoritative PCM coverage audit."""

import argparse
import hashlib
import json
import wave
from pathlib import Path
from time import perf_counter

from persianasr.backends.accelerated import FasterWhisperBackend
from persianasr.config import AppConfig
from persianasr.evaluation.benchmark import _code_identity
from persianasr.evaluation.streaming import run_stream_benchmark
from persianasr.registry import ModelRegistry


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", type=Path, required=True)
    p.add_argument("--manifest", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--indices", type=int, nargs="+")
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    config = AppConfig.from_file(args.config)
    assert config.streaming.policy == "hybrid_utterance_finalization"
    assert config.faster_whisper.device == "cuda" and not config.faster_whisper.allow_cpu_fallback
    rows = [json.loads(s) for s in args.manifest.read_text(encoding="utf-8").splitlines()]
    source = _code_identity()
    for index in args.indices if args.indices is not None else range(len(rows)):
        row = rows[index]
        audio = args.manifest.parent / row["audio"]["source"]
        assert hashlib.sha256(audio.read_bytes()).hexdigest() == row["audio"]["sha256"]
        output = args.output / str(index)
        audit = {"sample_id": row["sample_id"], "load_count": 0, "calls": []}

        class Backend(FasterWhisperBackend):
            def __init__(self, settings, record):
                super().__init__(settings)
                self.audit = record

            def verify(self):
                native = self._model.model
                assert id(self._model) == self.audit["model_object_id"]
                assert native.device == "cuda"
                assert native.compute_type == config.faster_whisper.compute_type
                assert native.model_is_loaded and not self.warnings

            def load(self):
                began = perf_counter()
                super().load()
                self.audit["load_count"] += 1
                self.audit["load_seconds"] = perf_counter() - began
                self.audit["model_object_id"] = id(self._model)
                self.audit["model"] = self.model_info().model_dump()
                self.verify()

            def transcribe(self, audio, settings):
                self.verify()
                result = super().transcribe(audio, settings)
                self.verify()
                self.audit["calls"].append(
                    {
                        "device": result.device,
                        "precision": result.precision,
                        "audio_seconds": audio.metadata.duration_seconds,
                        "inference_seconds": result.inference_seconds,
                    }
                )
                return result

        registry = ModelRegistry()
        registry.register(
            config.streaming.backend,
            lambda cls=Backend, record=audit: cls(config.faster_whisper, record),
        )
        try:
            report = run_stream_benchmark(
                audio, output, config, registry=registry, reference=row["reference"]
            )
            if report["status"] == "complete":
                coverage = report["coverage"]
                finals = [
                    json.loads(s)
                    for s in (output / "events.jsonl").read_text(encoding="utf-8").splitlines()
                    if json.loads(s)["type"] == "transcript.final"
                ]
                by_id = {f["utterance_id"]: f for f in finals}
                assert len(by_id) == len(finals)
                wav = next((output / "studio-data").glob("*/input.wav"))
                with wave.open(str(wav)) as f:
                    pcm = f.readframes(f.getnframes())
                assert hashlib.sha256(pcm).hexdigest() == report["replay_pcm_sha256"]
                assert coverage["complete"] and coverage["unaccounted_samples"] == 0
                assert coverage["accounted_samples"] == len(pcm) // 2
                cursor = 0
                for region in coverage["regions"]:
                    a, b = region["start_sample"], region["end_sample"]
                    assert a == cursor and b > a
                    cursor = b
                    if region["kind"] == "finalized_utterance":
                        event = by_id[region["utterance_id"]]
                        assert event["start_sample"] == a and event["end_sample"] == b
                        assert event["revision"] == 1 and event["finalization_state"] == "finalized"
                        assert event["source_inference"]["device"] == "cuda"
                        assert (
                            hashlib.sha256(pcm[2 * a : 2 * b]).hexdigest()
                            == event["source_inference"]["pcm_sha256"]
                        )
                assert cursor == len(pcm) // 2
                assert (
                    report["persistence"]["verified"] and report["persistence"]["coverage_verified"]
                )
                assert not report["duplicate_segment_ids"] and not report["rejected_frames"]
                audit["all_coverage_checks_passed"] = True
            audit["status"] = report["status"]
            audit["source_unchanged"] = source["source_files"] == _code_identity()["source_files"]
            assert audit["source_unchanged"] and audit["load_count"] == 1
            print(
                index,
                report["status"],
                report["scores"],
                report["streaming_rtf"],
                report["peak_queue_depth"],
                flush=True,
            )
        finally:
            output.mkdir(exist_ok=True)
            (output / "native-audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
