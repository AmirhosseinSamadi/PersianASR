"""Paced single-model CUDA session with sample ownership, memory and WER audit.

No downloads, fallback or application defaults are changed. Reference JSON must
describe the complete input; use full clips and silence padding, not truncated
sentences. Raw transcript artifacts stay in the requested local output folder.
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import wave
from pathlib import Path
from threading import Event, Thread
from time import monotonic, perf_counter

from persianasr.accelerator_diagnostics import gpu_snapshot
from persianasr.backends.accelerated import FasterWhisperBackend
from persianasr.config import AppConfig
from persianasr.evaluation import wer
from persianasr.evaluation.benchmark import _code_identity
from persianasr.evaluation.memory import process_memory
from persianasr.evaluation.streaming import run_stream_benchmark
from persianasr.hybrid_streaming import HybridRecognizer
from persianasr.registry import ModelRegistry


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--audio", type=Path, required=True)
    parser.add_argument("--reference-json", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    assert not args.output.exists()
    reference = read(args.reference_json)
    assert hashlib.sha256(args.audio.read_bytes()).hexdigest() == reference["sha256"]
    config = AppConfig.from_file(args.config)
    assert config.faster_whisper.model_size == "large-v3-turbo"
    assert config.faster_whisper.device == "cuda"
    assert config.faster_whisper.compute_type == "int8_float16"
    assert not config.faster_whisper.allow_cpu_fallback
    source = _code_identity()
    source["harness_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    source["profile_sha256"] = hashlib.sha256(args.config.read_bytes()).hexdigest()

    def suffix(label):
        return args.output.parent / (args.output.name + "-" + label + ".json")

    began = monotonic()
    audit = {"pid": os.getpid(), "load_count": 0, "native_calls": 0}
    progress, samples = {}, []
    stop = Event()
    original_feed = HybridRecognizer.feed
    last_progress = 0.0

    def observed_feed(recognizer, frame):
        nonlocal progress, last_progress
        original_feed(recognizer, frame)
        progress = {
            "received_seconds": recognizer.received / 16000,
            "processed_seconds": recognizer.processed / 16000,
            "accounted_seconds": recognizer.accounted / 16000,
            "inference_seconds": recognizer.inference_seconds,
            "calls": recognizer.calls,
            "context_samples": len(recognizer.audio) // 2,
            "max_context_samples": recognizer.max_context_samples,
            "forced_word_boundaries": getattr(recognizer, "forced_boundaries", 0),
            "alignment_recovery_calls": getattr(recognizer, "alignment_recovery_calls", 0),
        }
        if monotonic() - last_progress >= 10:
            write(suffix("progress"), progress)
            last_progress = monotonic()

    HybridRecognizer.feed = observed_feed

    class AuditedBackend(FasterWhisperBackend):
        def verify(self):
            native = self._model.model
            assert id(self._model) == audit["model_object_id"]
            assert native.device == "cuda" and native.compute_type == "int8_float16"
            assert native.model_is_loaded and not self.warnings

        def load(self):
            started = perf_counter()
            super().load()
            audit["model_object_id"] = id(self._model)
            audit["load_count"] += 1
            audit["load_seconds"] = perf_counter() - started
            audit["model"] = self.model_info().model_dump()
            self.verify()
            # On WDDM the driver commonly returns N/A. Preserve that uncertainty.
            query = subprocess.run(
                ["nvidia-smi", "--query-compute-apps=pid,used_gpu_memory", "--format=csv,noheader"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            audit["process_vram_probe"] = {
                "return_code": query.returncode,
                "observation": query.stdout.strip(),
                "scope": "driver compute-process query; N/A is not a zero-memory measurement",
            }

        def transcribe(self, audio, settings):
            self.verify()
            value = super().transcribe(audio, settings)
            self.verify()
            audit["native_calls"] += 1
            # Stream audit records to disk, rather than accumulating hypotheses in RAM.
            with (args.output / "native-calls.jsonl").open("a", encoding="utf-8") as stream:
                stream.write(
                    json.dumps(
                        {
                            "request": audit["native_calls"],
                            "device": value.device,
                            "precision": value.precision,
                            "context_seconds": audio.metadata.duration_seconds,
                            "inference_seconds": value.inference_seconds,
                        }
                    )
                    + "\n"
                )
            return value

    registry = ModelRegistry()
    registry.register(config.streaming.backend, lambda: AuditedBackend(config.faster_whisper))

    def observe():
        while not stop.is_set():
            gpu = gpu_snapshot()
            sample = {
                "elapsed_seconds": monotonic() - began,
                "device_used_mib": sum(d["used_mib"] for d in gpu.get("devices", [])),
                "process_memory": process_memory(),
                "progress": dict(progress),
            }
            samples.append(sample)
            write(suffix("memory-latest"), sample)
            stop.wait(10)

    observer = Thread(target=observe, daemon=True)
    observer.start()
    write(suffix("source"), source)
    try:
        # Score long input WER separately: avoid quadratic full-recording CER.
        report = run_stream_benchmark(args.audio, args.output, config, registry=registry)
        events = [
            json.loads(line)
            for line in (args.output / "events.jsonl").read_text(encoding="utf-8").splitlines()
        ]
        finals = [e for e in events if e["type"] == "transcript.final"]
        text = " ".join(e["raw_text"] for e in finals)
        retained_scores = wer(reference["reference"], text).as_dict()
        checks = {
            "status": report["status"],
            "wall_seconds": monotonic() - began,
            "word_scores": retained_scores
            if report["status"] == "complete"
            else wer(reference["reference"], "").as_dict(),
            "retained_final_scores_diagnostic": retained_scores,
            "finals": len(finals),
            "source_unchanged": source["source_files"] == _code_identity()["source_files"],
            "last_progress": progress,
        }
        if report["status"] == "complete":
            coverage = report["coverage"]
            assert coverage["complete"] and coverage["unaccounted_samples"] == 0
            assert report["rejected_frames"] == report["unaccounted_frames"] == 0
            assert report["duplicate_segment_ids"] == 0 and report["timestamps_ordered"]
            assert report["persistence"]["verified"] and report["persistence"]["coverage_verified"]
            by_id = {e["utterance_id"]: e for e in finals}
            assert len(by_id) == len(finals)
            path = next((args.output / "studio-data").glob("*/input.wav"))
            with wave.open(str(path)) as stream:
                pcm = stream.readframes(stream.getnframes())
            assert hashlib.sha256(pcm).hexdigest() == report["replay_pcm_sha256"]
            cursor = 0
            for region in coverage["regions"]:
                a, b = region["start_sample"], region["end_sample"]
                assert a == cursor and b > a
                cursor = b
                if region["kind"] != "finalized_utterance":
                    continue
                event = by_id[region["utterance_id"]]
                assert event["revision"] == 1 and event["finalization_state"] == "finalized"
                assert event["start_sample"] == a and event["end_sample"] == b
                src = event["source_inference"]["region"]
                assert src["start_sample"] <= a < b <= src["end_sample"]
                assert (
                    hashlib.sha256(pcm[src["start_sample"] * 2 : src["end_sample"] * 2]).hexdigest()
                    == event["source_inference"]["pcm_sha256"]
                )
                if "audio_ownership" in event:
                    assert (
                        hashlib.sha256(pcm[a * 2 : b * 2]).hexdigest()
                        == event["audio_ownership"]["owned_pcm_sha256"]
                    )
            assert cursor == coverage["accounted_samples"] == len(pcm) // 2
            assert (
                report["input_audio_seconds"]
                == report["sent_audio_seconds"]
                == report["processed_audio_seconds"]
            )
            checks["exact_coverage_and_persistence"] = True
        assert audit["load_count"] == 1 and checks["source_unchanged"]
        checks["wall_seconds"] = monotonic() - began
        write(suffix("checks"), checks)
        print(json.dumps(checks, ensure_ascii=True), flush=True)
        if report["status"] != "complete":
            sys.exit(2)
    finally:
        stop.set()
        observer.join()
        HybridRecognizer.feed = original_feed
        write(suffix("native-audit"), audit)
        write(
            suffix("memory-trend"),
            {"scope": "whole-device VRAM; combined client/server process RAM", "samples": samples},
        )


if __name__ == "__main__":
    main()
