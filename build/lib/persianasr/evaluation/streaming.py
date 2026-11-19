"""Paced file replay over the real Studio socket, with explicitly scoped client timings."""

import hashlib
import json
from pathlib import Path
from threading import Event, Thread
from time import monotonic

from persianasr.accelerator_diagnostics import GpuSampler, inspect_accelerator
from persianasr.audio import decode
from persianasr.audio.waveform import to_mono_float32
from persianasr.evaluation import cer, wer
from persianasr.evaluation.experiment import write_json
from persianasr.evaluation.memory import ProcessSampler
from persianasr.streaming import HEADER
from persianasr.text import EVALUATION, normalize


def percentile(values, fraction):
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    low = int(position)
    return ordered[low] + (ordered[min(low + 1, len(ordered) - 1)] - ordered[low]) * (
        position - low
    )


def run_stream_benchmark(
    audio_path: Path,
    output: Path,
    config,
    *,
    registry=None,
    reference: str | None = None,
    vad_factory=None,
):
    import numpy as np
    from websockets.sync.client import connect

    from persianasr.studio import StudioServer, StudioState
    from persianasr.studio_stream import StreamingService

    if output.exists() or output.is_symlink():
        raise ValueError("Choose a new exclusive benchmark directory")
    audio = decode(audio_path, config.audio)
    waveform = to_mono_float32(audio)
    pcm = np.rint(np.clip(waveform, -1, 1) * 32767).astype("<i2").tobytes()
    if len(pcm) // 2 > config.streaming.max_session_seconds * 16000:
        raise ValueError("Input exceeds streaming duration quota")
    output.mkdir(parents=True, exist_ok=False)
    from persianasr.audio import pcm_sha256
    from persianasr.evaluation.benchmark import _code_identity

    configuration = config.model_dump(mode="json")
    for key in ("whisper", "faster_whisper"):
        configuration[key]["model_directory"] = "<local-assets-identified-by-digests>"
    source_identity = _code_identity()
    # Construct once with streaming startup deferred, so simulated tests can inject VAD.
    state = StudioState(
        output / "studio-data",
        config.model_copy(
            update={"streaming": config.streaming.model_copy(update={"enabled": False})}
        ),
        registry,
    )
    http = StudioServer(state, 0)
    state.config = config
    service_started = monotonic()
    state.streaming_service = StreamingService(state, http.server_port, vad_factory=vad_factory)
    stop, events, errors = Event(), [], []
    sampler = GpuSampler()
    memory = ProcessSampler()
    began = stopped_at = None
    try:
        diagnostics = inspect_accelerator()
        sampler.start()
        memory.start()
        with connect(
            state.streaming_service.info()["url"],
            origin=f"http://127.0.0.1:{http.server_port}",
            proxy=None,
            open_timeout=10,
            close_timeout=2,
            max_size=4 * 1024 * 1024,
        ) as socket:
            socket.send(
                json.dumps(
                    {
                        "version": "1.0",
                        "type": "session.start",
                        "token": state.token,
                        "sample_rate": 16000,
                        "format": "pcm_s16le",
                    }
                )
            )
            ready = json.loads(socket.recv(timeout=180))
            ready_wait_seconds = monotonic() - service_started
            if ready["type"] != "session.ready":
                raise ValueError(
                    "Streaming model initialization failed: " + ready.get("code", "unknown")
                )

            def receive():
                try:
                    while True:
                        event = json.loads(socket.recv(timeout=180))
                        event["client_received_ms"] = monotonic() * 1000
                        events.append(event)
                        if event["type"] == "session.error":
                            stop.set()
                        if event["type"] == "session.completed":
                            stop.set()
                            break
                except Exception as exc:
                    errors.append(type(exc).__name__)
                    stop.set()

            receiver = Thread(target=receive, name="persianasr-benchmark-client", daemon=True)
            receiver.start()
            began = monotonic()
            sent = sent_frames = 0
            for seq, at in enumerate(range(0, len(pcm), 3200)):
                frame = pcm[at : at + 3200]
                end = (at + len(frame)) / 32000
                if stop.wait(max(0, began + end - monotonic())):
                    break
                socket.send(HEADER.pack(seq, at // 2, (began + end) * 1000) + frame)
                sent += len(frame) // 2
                sent_frames += 1
                if sent_frames % 20 == 0:
                    socket.send(
                        json.dumps(
                            {
                                "version": "1.0",
                                "type": "session.ping",
                                "session_id": ready["session_id"],
                            }
                        )
                    )
            stopped_at = monotonic()
            if not stop.is_set():
                socket.send(
                    json.dumps(
                        {
                            "version": "1.0",
                            "type": "session.stop",
                            "session_id": ready["session_id"],
                        }
                    )
                )
            receiver.join(timeout=185)
            if receiver.is_alive():
                raise TimeoutError("Streaming replay did not finish")
        completed = next((e for e in reversed(events) if e["type"] == "session.completed"), None)
        finals = [e for e in events if e["type"] == "transcript.final"]
        partials = [e for e in events if e["type"] == "transcript.partial" and e.get("text")]
        latencies = [
            e["client_received_ms"] - e["capture_end_ms"]
            for e in events
            if e.get("capture_end_ms") is not None and e.get("text")
        ]

        def distribution(values):
            return {
                "p50": percentile(values, 0.5),
                "p95": percentile(values, 0.95),
                "observations": len(values),
            }

        traced = [e for e in events if "timing" in e]
        raw = " ".join(e["raw_text"] for e in finals)
        stages = {}
        for label, a, b in (
            ("replay_transport", "frame_capture_end_ms", "server_received_ms"),
            ("queue_wait", "server_received_ms", "worker_started_ms"),
            ("inference", "inference_started_ms", "inference_finished_ms"),
            ("agreement_cpu", "inference_finished_ms", "stabilized_ms"),
            ("persistence", "stabilized_ms", "persisted_ms"),
            ("websocket_enqueue", "persisted_ms", "server_sent_ms"),
        ):
            stages[label] = distribution(
                [
                    e["timing"][b] - e["timing"][a]
                    for e in traced
                    if e["timing"].get(a) is not None and e["timing"].get(b) is not None
                ]
            )
        stages["websocket_delivery"] = distribution(
            [
                e["client_received_ms"] - e["timing"]["server_sent_ms"]
                for e in traced
                if "server_sent_ms" in e["timing"]
            ]
        )
        stages["committed_audio_age_at_decode"] = distribution(
            [
                (e["timing"]["trigger_audio_end"] - e["audio_end"]) * 1000
                for e in finals
                if "timing" in e
            ]
        )
        persistence = {"verified": False}
        if completed and completed.get("job_id"):
            directory = output / "studio-data" / completed["job_id"]
            journal_path = directory / "live.json"
            journal = json.loads(journal_path.read_text(encoding="utf-8")) if finals else None
            job = state.get(completed["job_id"])
            keys = ("segment_id", "audio_start", "audio_end", "raw_text")
            persistence = {
                "verified": job["result"]["raw_text"] == raw
                and (
                    not finals
                    or [[s[k] for k in keys] for s in journal["segments"]]
                    == [[s[k] for k in keys] for s in finals]
                ),
                "job_status": job["status"],
                "journal_segments": len(finals),
            }
            if completed.get("coverage") is not None:
                saved = json.loads((directory / "coverage.json").read_text(encoding="utf-8"))
                persistence["coverage_verified"] = (
                    saved["complete"]
                    and saved["unaccounted_samples"] == 0
                    and saved["received_samples"] == saved["saved_pcm_samples"]
                    and saved["regions"] == completed["coverage"]["regions"]
                )
        endpoint_events = [e for e in finals if e.get("timing", {}).get("endpoint")]
        endpoint_latencies = [
            e["client_received_ms"]
            - e["capture_end_ms"]
            + (e["audio_end"] - e["timing"]["last_speech_audio_end"]) * 1000
            for e in endpoint_events
        ]
        scores = (
            None
            if reference is None
            else {
                "wer": wer(reference, raw).as_dict(),
                "raw_cer": cer(reference, raw).as_dict(),
                "normalized_cer": cer(
                    normalize(reference, EVALUATION), normalize(raw, EVALUATION)
                ).as_dict(),
            }
        )
        report = {
            "schema_version": "stream-benchmark-1.0",
            "source_kind": "synthetic" if ready["simulated"] else "real-asr",
            "status": "complete"
            if completed and not completed.get("reason") and not errors
            else "partial",
            "headline_eligible": bool(
                completed and not completed.get("reason") and not errors and not ready["simulated"]
            ),
            "configuration": configuration,
            "source": source_identity,
            "audio_pcm_sha256": pcm_sha256(audio),
            "replay_pcm_sha256": hashlib.sha256(pcm).hexdigest(),
            "ready_wait_seconds": ready_wait_seconds,
            "ready_wait_scope": (
                "service startup through diagnostics and VAD/model ready; not pure load"
            ),
            "time_to_first_final_ms": finals[0]["client_received_ms"] - began * 1000
            if finals
            else None,
            "endpoint_finalization_ms": distribution(endpoint_latencies),
            "latency_stages_ms": stages,
            "partial_latency_ms": distribution(
                [e["client_received_ms"] - e["capture_end_ms"] for e in partials]
            ),
            "final_latency_ms": distribution(
                [e["client_received_ms"] - e["capture_end_ms"] for e in finals]
            ),
            "persistence": persistence,
            "timestamps_ordered": all(
                0 <= e["audio_start"] < e["audio_end"] <= len(pcm) / 32000
                and (i == 0 or finals[i - 1]["audio_end"] <= e["audio_start"])
                for i, e in enumerate(finals)
            ),
            "diagnostics": completed.get("diagnostics") if completed else None,
            "coverage": completed.get("coverage") if completed else None,
            "queue_observations": [
                {"client_received_ms": e["client_received_ms"], "queue_depth": e["queue_depth"]}
                for e in events
                if e["type"] == "session.metrics"
            ],
            "timing_scope": (
                "paced file capture to Python socket receive; browser render NOT measured"
            ),
            "browser_visible_latency_ms": None,
            "input_audio_seconds": len(pcm) / 32000,
            "sent_audio_seconds": sent / 16000,
            "processed_audio_seconds": completed.get("processed_audio_seconds")
            if completed
            else None,
            "time_to_first_partial_ms": partials[0]["client_received_ms"] - began * 1000
            if partials
            else None,
            "first_partial_after_detected_speech_ms": (
                partials[0]["client_received_ms"]
                - began * 1000
                - completed["diagnostics"]["first_speech_sample"] / 16
            )
            if partials
            and completed
            and completed.get("diagnostics")
            and completed["diagnostics"]["first_speech_sample"] is not None
            else None,
            "finalization_latency_ms": completed["client_received_ms"] - stopped_at * 1000
            if completed and completed["client_received_ms"] >= stopped_at * 1000
            else None,
            "latency_ms": {
                "p50": percentile(latencies, 0.5),
                "p95": percentile(latencies, 0.95),
                "observations": len(latencies),
                "values": latencies,
            },
            "inference_seconds": completed.get("inference_seconds") if completed else None,
            "streaming_rtf": completed["inference_seconds"] / completed["processed_audio_seconds"]
            if completed and completed["processed_audio_seconds"]
            else None,
            "peak_queue_depth": completed.get("peak_queue_depth") if completed else None,
            "rejected_frames": completed.get("rejected_frames") if completed else None,
            "accepted_frames": completed.get("accepted_frames") if completed else None,
            "sent_frames": sent_frames,
            "unaccounted_frames": (
                sent_frames - completed["accepted_frames"] - completed["rejected_frames"]
            )
            if completed
            else None,
            "dropped_frames": 0
            if completed
            and sent_frames == (completed["accepted_frames"] + completed["rejected_frames"])
            else None,
            "duplicate_segment_ids": len(finals) - len({e["segment_id"] for e in finals}),
            "stability_errors": sum(e.get("code") == "unstable_committed_prefix" for e in events),
            "execution": completed.get("execution") if completed else ready.get("execution"),
            "hardware": diagnostics,
            "gpu_memory": sampler.finish(),
            "process_memory": memory.finish(),
            "scores": scores,
            "errors": errors + [e["code"] for e in events if e["type"] == "session.error"],
        }
        write_json(output / "metrics.json", report)
        with (output / "events.jsonl").open("x", encoding="utf-8") as stream:
            for event in events:
                stream.write(json.dumps(event, ensure_ascii=False, allow_nan=False) + "\n")
        (output / "REPORT.md").write_text(
            "# Streaming replay\n\nEvidence: "
            + report["source_kind"]
            + "; status: "
            + report["status"]
            + "\n\n"
            + report["timing_scope"]
            + ".\n\n```json\n"
            + json.dumps(report, indent=2, ensure_ascii=False)
            + "\n```\n",
            encoding="utf-8",
        )
        return report
    finally:
        stop.set()
        if sampler.thread.ident is not None:
            sampler.finish()
        if memory.thread.ident is not None:
            memory.finish()
        http.server_close()
        state.close()
