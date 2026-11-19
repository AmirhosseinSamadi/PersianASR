import json

import pytest

pytest.importorskip("websockets")

from persianasr.backends.mock import MockBackend
from persianasr.config import AppConfig, StreamingConfig
from persianasr.evaluation.streaming import percentile, run_stream_benchmark
from persianasr.registry import ModelRegistry


def test_paced_benchmark_marks_simulated_evidence_and_scopes_latency(
    wav_factory, tmp_path, monkeypatch
):
    monkeypatch.setattr("persianasr.evaluation.streaming.inspect_accelerator", lambda: {})
    monkeypatch.setattr(
        "persianasr.accelerator_diagnostics.gpu_snapshot", lambda: {"available": False}
    )

    class VAD:
        def probability(self, pcm):
            return 1.0

    registry = ModelRegistry()
    registry.register("mock", MockBackend)
    output = tmp_path / "replay"
    result = run_stream_benchmark(
        wav_factory(frames=4000),
        output,
        AppConfig(
            streaming=StreamingConfig(
                enabled=True,
                backend="mock",
                max_session_seconds=2,
                measure_timings=True,
            )
        ),
        registry=registry,
        vad_factory=VAD,
        reference="سلام",
    )
    assert result["source_kind"] == "synthetic" and result["status"] == "complete"
    assert result["browser_visible_latency_ms"] is None
    assert result["processed_audio_seconds"] == 0.25
    assert result["latency_ms"]["observations"] >= 1
    assert result["duplicate_segment_ids"] == 0
    assert result["persistence"]["verified"]
    assert result["timestamps_ordered"]
    assert result["time_to_first_final_ms"] >= 250
    assert result["latency_stages_ms"]["queue_wait"]["p50"] >= 0
    assert result["latency_stages_ms"]["websocket_delivery"]["observations"] >= 1
    assert result["diagnostics"]["max_context_samples"] <= 16000
    assert result["scores"]["wer"]["rate"] > 0
    assert json.loads((output / "metrics.json").read_text(encoding="utf-8")) == result
    assert (output / "REPORT.md").is_file()


def test_percentile_empty_and_interpolation():
    assert percentile([], 0.95) is None
    assert percentile([1, 3], 0.5) == 2


def test_hybrid_replay_persists_authoritative_sample_coverage(wav_factory, tmp_path, monkeypatch):
    monkeypatch.setattr("persianasr.evaluation.streaming.inspect_accelerator", lambda: {})
    monkeypatch.setattr(
        "persianasr.accelerator_diagnostics.gpu_snapshot", lambda: {"available": False}
    )

    class VAD:
        def probability(self, pcm):
            return 1.0

    registry = ModelRegistry()
    registry.register("mock", MockBackend)
    output = tmp_path / "hybrid"
    report = run_stream_benchmark(
        wav_factory(frames=4003),
        output,
        AppConfig(
            streaming=StreamingConfig(
                enabled=True,
                backend="mock",
                policy="hybrid_utterance_finalization",
                measure_timings=True,
            )
        ),
        registry=registry,
        vad_factory=VAD,
    )
    assert report["status"] == "complete" and not report["headline_eligible"]
    assert report["coverage"]["received_samples"] == 4003
    assert report["coverage"]["accounted_samples"] == 4003
    assert report["coverage"]["unaccounted_samples"] == 0
    assert report["persistence"]["coverage_verified"]
    journal = next((output / "studio-data").glob("*/live.json"))
    records = json.loads(journal.read_text(encoding="utf-8"))["segments"]
    assert len(records) == 1
    assert records[0]["start_sample"] == 0 and records[0]["end_sample"] == 4003
    assert records[0]["utterance_id"] == records[0]["segment_id"]
