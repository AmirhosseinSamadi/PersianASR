"""Optional loopback WebSocket service sharing Studio's inference slot and persistence."""

import asyncio
import json
import logging
import secrets
import wave
from dataclasses import replace
from datetime import datetime, timezone
from http import HTTPStatus
from threading import Event, Thread
from time import monotonic, perf_counter
from uuid import UUID, uuid4

from persianasr.errors import BackendError
from persianasr.hybrid_streaming import HybridRecognizer
from persianasr.schemas import (
    AudioInfo,
    ModelCapabilities,
    ModelInfo,
    ProcessingInfo,
    Segment,
    TranscriptionResult,
)
from persianasr.streaming import RATE, FrameValidator, SileroVAD, StreamError, StreamingRecognizer
from persianasr.streaming import strict_message as message
from persianasr.studio_storage import StoredJob, StudioRequestError, utc_now

PATH = "/api/v1/transcription/stream"


class LiveJob:
    def __init__(self, state):
        self.state = state
        self.id = str(uuid4())
        self.started = perf_counter()
        self.finals = []
        self.final_records = {}
        self.characters = self.samples = 0
        self.wav = None
        config = state.config.streaming
        with state.lock:
            if state.closed or state.active:
                raise StreamError("studio_busy")
            if len(state.jobs) >= state.store.limits.max_jobs:
                raise StreamError("history_limit")
            pcm_budget = config.max_session_seconds * RATE * 2 + 44
            if pcm_budget > state.config.audio.max_bytes:
                raise StreamError("session_audio_quota")
            state.store.ensure_capacity(pcm_budget + 8 * state.store.limits.max_record_bytes)
            state.store.path(self.id).mkdir(exist_ok=False)
            state.jobs[self.id] = StoredJob(
                id=self.id,
                status="running",
                backend=config.backend,
                mode="long",
                created_at=utc_now(),
                updated_at=utc_now(),
            ).model_dump(mode="json")
            state.active = self.id
            state.cancellations[self.id] = Event()
        try:
            state.update(self.id)
            self.wav = wave.open(str(state.store.path(self.id, "input.wav")), "wb")
            self.wav.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        except BaseException:
            try:
                state.update(
                    self.id, status="failed", error="Live audio storage initialization failed"
                )
            finally:
                self.release()
            raise

    def audio(self, frame):
        self.wav.writeframesraw(frame.pcm)
        self.samples += len(frame.pcm) // 2

    def seal_audio(self):
        if self.wav is not None:
            self.wav.close()
            self.wav = None

    def read_pcm(self, start, end):
        if self.wav is not None:
            raise StreamError("deferred_audio_not_sealed")
        with wave.open(str(self.state.store.path(self.id, "input.wav")), "rb") as source:
            if not 0 <= start < end <= source.getnframes():
                raise StreamError("deferred_audio_incomplete")
            source.setpos(start)
            return source.readframes(end - start)

    def deferred(self, value):
        self.state.store.write(self.state.store.path(self.id, "deferred.json"), value)

    def unaligned(self, value):
        if len(value["raw_text"]) + self.characters > self.state.store.limits.max_draft_characters:
            raise StreamError("transcript_quota")
        self.state.store.write(self.state.store.path(self.id, "unaligned.json"), value)

    def final(self, value):
        prior = self.final_records.get(value["segment_id"])
        if prior is not None:
            if prior != value:
                raise StreamError("immutable_final_revision")
            return
        characters = self.characters + len(value["raw_text"])
        if characters > self.state.store.limits.max_draft_characters:
            raise StreamError("transcript_quota")
        record = json.loads(json.dumps(value, ensure_ascii=False, allow_nan=False))
        finals = self.finals + [record]
        self.state.store.write(
            self.state.store.path(self.id, "live.json"),
            {
                "schema_version": "live-history-1.0",
                "session_id": self.id,
                "segments": finals,
            },
        )
        self.finals = finals
        self.final_records[record["segment_id"]] = record
        self.characters = characters

    def save_coverage(self, recognizer):
        if hasattr(recognizer, "coverage_report"):
            report = recognizer.coverage_report()
            report["saved_pcm_samples"] = self.samples
            report["saved_but_not_processed_samples"] = self.samples - recognizer.received
            self.state.store.write(self.state.store.path(self.id, "coverage.json"), report)

    def complete(self, recognizer, *, reason=None, cancelled=False):
        if self.wav is not None:
            self.wav.close()
            self.wav = None
        state = self.state
        self.save_coverage(recognizer)
        if cancelled or not self.samples:
            state.update(self.id, status="cancelled", error="Live session cancelled or empty")
            return None
        execution = recognizer.execution
        if not execution:
            with state.registry.lease(state.config.streaming.backend) as backend:
                execution = {
                    "model": backend.model_info().model_dump(mode="json"),
                    "capabilities": backend.capabilities().model_dump(mode="json"),
                    "device": getattr(backend, "device", "cpu"),
                    "precision": getattr(backend, "precision", "not-applicable"),
                    "warnings": [],
                }
        caps = ModelCapabilities.model_validate_json(json.dumps(execution["capabilities"]))
        segments = tuple(
            Segment(
                start=f["audio_start"],
                end=f["audio_end"],
                raw_text=f["raw_text"],
                display_text=f["text"],
            )
            for f in self.finals
        )
        duration = self.samples / RATE
        result = TranscriptionResult(
            job_id=UUID(self.id),
            model=ModelInfo.model_validate_json(json.dumps(execution["model"])),
            capabilities=caps,
            audio=AudioInfo(
                duration_seconds=duration,
                sample_rate=RATE,
                channels=1,
                sample_width_bytes=2,
                frames=self.samples,
                size_bytes=44 + self.samples * 2,
            ),
            raw_text=" ".join(f["raw_text"] for f in self.finals),
            display_text=" ".join(f["text"] for f in self.finals),
            segments=segments,
            warnings=tuple(execution["warnings"])
            + (
                (
                    "Continuous audio was finalized after Stop in fixed nonoverlapping cores; "
                    "Boundary words may be affected. "
                    "This is not continuous real-time finalization.",
                )
                if getattr(recognizer, "deferred_start", None) is not None
                else ()
            )
            + (("Live session ended early: " + reason,) if reason else ())
            + (
                ("SIMULATED: no speech recognition was performed",)
                if execution["model"]["simulated"]
                else ()
            ),
            processing=ProcessingInfo(
                duration_seconds=perf_counter() - self.started,
                inference_seconds=recognizer.inference_seconds,
                device=execution["device"],
                precision=execution["precision"],
            ),
        )
        from persianasr.exporters import render, write_exports

        formats = ("txt", "json", "srt") if caps.segment_timestamps else ("txt", "json")
        for kind in formats:
            if len(render(result, kind).encode("utf-8")) > state.store.limits.max_export_bytes:
                raise StreamError("export_quota")
        files = write_exports(result, state.store.path(self.id, "exports"), formats)
        state.update(
            self.id,
            status="done",
            result=result.model_dump(mode="json"),
            files={kind: path.name for kind, path in zip(formats, files, strict=True)},
            completed_chunks=recognizer.calls,
            total_chunks=recognizer.calls,
        )
        return self.id

    def release(self):
        if self.wav is not None:
            self.wav.close()
            self.wav = None
        with self.state.lock:
            if self.state.active == self.id:
                self.state.active = None
            self.state.models = self.state.registry.list()


class StreamingService:
    def __init__(self, state, http_port: int, *, vad_factory=None):
        self.state, self.http_port = state, http_port
        self.vad_factory = vad_factory or SileroVAD
        self.port = None
        self.failure = None
        self.execution = None
        self.loaded_instance = None
        self.ready = Event()
        self.stopping = False
        self.thread = Thread(target=self._run, name="persianasr-websocket", daemon=True)
        self.thread.start()
        if not self.ready.wait(10):
            raise BackendError("Streaming listener startup timed out")
        if self.failure:
            raise BackendError("Streaming startup failed; check optional streaming dependencies")

    def info(self):
        entry = next(
            (
                m
                for m in self.state.registry.list()
                if m["id"] == self.state.config.streaming.backend
            ),
            None,
        )
        current = self.state.registry._entries.get(self.state.config.streaming.backend)
        current_live = bool(
            current
            and current.instance is self.loaded_instance
            and self.loaded_instance is not None
        )
        return {
            "enabled": True,
            "url": f"ws://127.0.0.1:{self.port}{PATH}",
            "protocol": "1.0",
            "backend": self.state.config.streaming.backend,
            "requested_device": self.state.config.faster_whisper.device,
            "requested_compute_type": self.state.config.faster_whisper.compute_type,
            "execution": self.execution if current_live else None,
            "failure_reason": entry["failure"] if entry else "backend_not_registered",
            "deferred_finalization": self.state.config.streaming.defer_on_boundary,
            "max_seconds": self.state.config.streaming.max_session_seconds,
            "available": bool(entry and entry["installed"] and not entry["failure"]),
            "backend_state": "unavailable"
            if not entry or not entry["installed"] or entry["failure"]
            else "ready"
            if entry["loaded"] and current_live
            else "preparing",
            "experimental": True,
            "policy": self.state.config.streaming.policy,
            "continuous_speech_requires_safe_boundary": True,
            "boundary_window_seconds": self.state.config.streaming.hybrid_window_seconds
            if self.state.config.streaming.policy == "hybrid_utterance_finalization"
            else None,
        }

    def _load_backend(self):
        """Always called on the shared worker, including after file model switching."""
        if self.state.config.file_profiles_enabled:
            from persianasr.backends.accelerated import FasterWhisperBackend
            from persianasr.profiles import execution_fingerprint, profile_config

            key = self.state.config.default_file_profile
            config = profile_config(self.state.file_config, key)
            if (
                self.state.config.streaming.backend
                != "faster-whisper/" + config.faster_whisper.model_size
            ):
                raise BackendError("Live profile and configured backend differ")
            self.state.registry.configure(
                self.state.config.streaming.backend,
                lambda: FasterWhisperBackend(config.faster_whisper),
                execution_fingerprint(self.state.file_config, key),
            )
        loaded = self.state.registry.load(self.state.config.streaming.backend)
        native = getattr(getattr(loaded, "_model", None), "model", None)
        self.loaded_instance = loaded
        self.execution = {
            "model": loaded.model_info().model_dump(mode="json"),
            "device": getattr(native, "device", getattr(loaded, "device", "cpu")),
            "precision": getattr(
                native, "compute_type", getattr(loaded, "precision", "not-applicable")
            ),
            "warnings": list(getattr(loaded, "warnings", ())),
        }
        return loaded

    def _run(self):
        try:
            asyncio.run(self._serve())
        except Exception:
            self.failure = "streaming_startup_failed"
            self.ready.set()

    async def _serve(self):
        from websockets.asyncio.server import serve

        self.loop = asyncio.get_running_loop()
        self.stop_event = asyncio.Event()
        # Suppress dependency DEBUG payload logs: secrets, PCM and transcripts are private.
        logger = logging.getLogger("persianasr.websocket.transport")
        logger.setLevel(logging.CRITICAL)
        self.server = await serve(
            self._handle,
            "127.0.0.1",
            0,
            origins=[f"http://127.0.0.1:{self.http_port}"],
            process_request=self._guard,
            compression=None,
            max_size=4096,
            max_queue=4,
            open_timeout=5,
            close_timeout=2,
            ping_interval=20,
            ping_timeout=20,
            logger=logger,
        )
        self.port = self.server.sockets[0].getsockname()[1]
        # Warm once at service startup, outside every audio/session request path.
        self.warmup = self.loop.run_in_executor(self.state.pool, self._load_backend)
        self.warmup.add_done_callback(lambda future: future.exception())
        self.ready.set()
        await self.stop_event.wait()
        self.server.close()
        await self.server.wait_closed()

    def _guard(self, connection, request):
        if request.path != PATH or request.headers.get("Host") != f"127.0.0.1:{self.port}":
            return connection.respond(HTTPStatus.FORBIDDEN, "Invalid local endpoint")
        if self.stopping or len(self.server.connections) >= 2:
            return connection.respond(HTTPStatus.SERVICE_UNAVAILABLE, "Connection limit")

    async def _handle(self, socket):
        from websockets.exceptions import ConnectionClosed

        session_id, serial = str(uuid4()), 0
        job = recognizer = worker = sender = discarder = canceller = None
        disconnected = cancelled = False
        reason = None
        peak_queue_depth = accepted_frames = 0
        rejected_frames = 0
        outgoing = asyncio.Queue(maxsize=64)
        config = self.state.config.streaming
        queue = asyncio.Queue(maxsize=config.queue_frames)
        validator = FrameValidator(config.max_session_seconds)

        def event(kind, fields):
            nonlocal serial
            serial += 1
            return {
                "version": "1.0",
                "type": kind,
                "session_id": session_id,
                "sequence": serial,
                "event_at": datetime.now(timezone.utc).isoformat(),
                **fields,
            }

        async def send(kind, **fields):
            if not disconnected:
                if config.measure_timings and "timing" in fields:
                    fields = {
                        **fields,
                        "timing": {
                            **fields["timing"],
                            "server_sent_ms": monotonic() * 1000,
                        },
                    }
                await asyncio.wait_for(
                    socket.send(
                        json.dumps(event(kind, fields), ensure_ascii=False, allow_nan=False)
                    ),
                    timeout=5,
                )

        async def send_events():
            nonlocal disconnected
            while True:
                kind, fields = await outgoing.get()
                try:
                    try:
                        await send(kind, **fields)
                    except (ConnectionClosed, TimeoutError):
                        disconnected = True
                finally:
                    outgoing.task_done()

        def emit(kind, fields):
            if kind == "transcript.final":
                job.final(fields)
            elif kind == "session.deferred":
                job.deferred(fields)
            elif kind == "session.unaligned":
                job.unaligned(fields)
            if config.measure_timings and "timing" in fields:
                fields = {
                    **fields,
                    "timing": {
                        **fields["timing"],
                        "persisted_ms": monotonic() * 1000,
                    },
                }
            # Cross-thread delivery is bounded and awaited; a slow/disconnected client
            # cannot create an unbounded list of pending callbacks.
            future = asyncio.run_coroutine_threadsafe(outgoing.put((kind, fields)), self.loop)
            try:
                future.result(timeout=6)
            except Exception as exc:
                future.cancel()
                raise StreamError("slow_client") from exc

        async def consume():
            nonlocal cancelled
            while True:
                frame = await queue.get()
                try:
                    if frame is None:
                        break
                    if self.state.cancellations[job.id].is_set():
                        cancelled = True
                    await self.loop.run_in_executor(self.state.pool, job.audio, frame)
                    if not cancelled:
                        await self.loop.run_in_executor(self.state.pool, recognizer.feed, frame)
                finally:
                    queue.task_done()
            await self.loop.run_in_executor(self.state.pool, job.seal_audio)
            if not cancelled:
                await self.loop.run_in_executor(self.state.pool, recognizer.finish)

        async def discard_after_error():
            nonlocal rejected_frames, disconnected
            try:
                async for payload in socket:
                    if isinstance(payload, bytes):
                        rejected_frames += 1
            except ConnectionClosed:
                disconnected = True

        async def watch_cancellation():
            while not self.state.cancellations[job.id].is_set():
                await asyncio.sleep(0.1)

        try:
            start = message(await asyncio.wait_for(socket.recv(), timeout=5))
            if set(start) != {"version", "type", "token", "sample_rate", "format"} or (
                start["version"] != "1.0"
                or start["type"] != "session.start"
                or type(start["sample_rate"]) is not int
                or start["sample_rate"] != RATE
                or start["format"] != "pcm_s16le"
                or not isinstance(start["token"], str)
            ):
                raise StreamError("invalid_start")
            if not secrets.compare_digest(start["token"].encode(), self.state.token.encode()):
                raise StreamError("authentication_failed")
            await asyncio.shield(self.warmup)
            job = LiveJob(self.state)
            session_id = job.id

            def initialize():
                self._load_backend()
                implementation = (
                    HybridRecognizer
                    if config.policy == "hybrid_utterance_finalization"
                    else StreamingRecognizer
                )
                instance = implementation(
                    self.state.registry,
                    config.backend,
                    config,
                    emit,
                    self.vad_factory(),
                )
                if isinstance(instance, HybridRecognizer):
                    instance.deferred_reader = job.read_pcm
                    instance.cancel_requested = self.state.cancellations[job.id].is_set
                return instance

            recognizer = await self.loop.run_in_executor(self.state.pool, initialize)
            sender = asyncio.create_task(send_events())
            worker = asyncio.create_task(consume())
            canceller = asyncio.create_task(watch_cancellation())
            await send(
                "session.ready",
                sample_rate=RATE,
                frame_samples=1600,
                queue_capacity=config.queue_frames,
                job_id=job.id,
                simulated=self.execution["model"]["simulated"],
                execution=self.execution,
            )
            deadline = self.loop.time() + config.max_session_seconds + 30
            while True:
                timeout = min(15, deadline - self.loop.time())
                if timeout <= 0:
                    raise StreamError("session_duration_exceeded")
                receive = asyncio.create_task(socket.recv())
                done, _ = await asyncio.wait(
                    {receive, worker, sender, canceller},
                    timeout=timeout,
                    return_when=asyncio.FIRST_COMPLETED,
                )
                if receive not in done:
                    receive.cancel()
                    await asyncio.gather(receive, return_exceptions=True)
                    if canceller.done():
                        cancelled = True
                        break
                    if worker.done():
                        await worker
                    if sender.done():
                        await sender
                    raise StreamError("input_timeout")
                payload = receive.result()
                if isinstance(payload, bytes):
                    frame = validator.accept(payload)
                    if config.measure_timings:
                        frame = replace(frame, received_ms=monotonic() * 1000)
                    try:
                        queue.put_nowait(frame)
                        accepted_frames += 1
                        peak_queue_depth = max(peak_queue_depth, queue.qsize())
                    except asyncio.QueueFull as exc:
                        raise StreamError("audio_backpressure") from exc
                else:
                    control = message(payload)
                    if set(control) != {"version", "type", "session_id"} or (
                        control["version"] != "1.0" or control["session_id"] != session_id
                    ):
                        raise StreamError("invalid_control")
                    if control["type"] == "session.ping":
                        await send(
                            "session.metrics",
                            processed_audio_seconds=recognizer.processed / RATE,
                            queue_depth=queue.qsize(),
                            rejected_frames=0,
                            inference_seconds=recognizer.inference_seconds,
                        )
                    elif control["type"] in ("session.stop", "session.cancel"):
                        cancelled = control["type"] == "session.cancel"
                        if cancelled:
                            self.state.cancellations[job.id].set()
                        break
                    else:
                        raise StreamError("unsupported_control")
        except ConnectionClosed:
            disconnected, reason = True, "disconnected"
        except (StreamError, StudioRequestError) as exc:
            reason = exc.code if isinstance(exc, StreamError) else "storage_quota"
        except TimeoutError:
            reason = "input_timeout"
        except Exception:
            reason = "local_processing_failed"
        finally:
            try:
                if reason and not disconnected:
                    rejected_frames += int(reason == "audio_backpressure")
                    # Notify immediately, before potentially slow native inference drains.
                    await send(
                        "session.error",
                        code=reason,
                        recoverable=reason
                        in ("hybrid_boundary_pending", "hybrid_boundary_unresolved"),
                        recovery="reprocess_saved_audio"
                        if reason in ("hybrid_boundary_pending", "hybrid_boundary_unresolved")
                        else None,
                        job_id=job.id if job else None,
                        rejected_frames=rejected_frames,
                        accepted_frames=accepted_frames,
                        processed_audio_seconds=job.samples / RATE if job else 0,
                        peak_queue_depth=peak_queue_depth,
                    )
                    if job:
                        # Read terminal traffic to service control/pong frames. Explicitly
                        # count all subsequent PCM as rejected, never enqueue it for inference.
                        discarder = asyncio.create_task(discard_after_error())
                if worker and not worker.done():
                    # Stop is ordered behind every accepted frame. Never cancel native inference.
                    put = asyncio.create_task(queue.put(None))
                    done, _ = await asyncio.wait({put, worker}, return_when=asyncio.FIRST_COMPLETED)
                    if worker in done and not put.done():
                        put.cancel()
                    await asyncio.gather(put, return_exceptions=True)
                    await worker
                elif worker:
                    await worker
                if sender:
                    if sender.done():
                        await sender
                    else:
                        await asyncio.wait_for(outgoing.join(), timeout=8)
                if job:
                    job_id = await self.loop.run_in_executor(
                        self.state.pool,
                        lambda: job.complete(recognizer, reason=reason, cancelled=cancelled),
                    )
                    job.release()
                    if not disconnected:
                        await send(
                            "session.completed",
                            job_id=job_id,
                            cancelled=cancelled,
                            audio_seconds=job.samples / RATE,
                            queue_depth=0,
                            inference_seconds=recognizer.inference_seconds,
                            inference_calls=recognizer.calls,
                            processed_audio_seconds=getattr(
                                recognizer,
                                "accounted",
                                recognizer.processed if cancelled else job.samples,
                            )
                            / RATE,
                            saved_audio_seconds=job.samples / RATE,
                            accepted_frames=accepted_frames,
                            rejected_frames=rejected_frames,
                            peak_queue_depth=peak_queue_depth,
                            execution=recognizer.execution,
                            coverage=recognizer.coverage_report()
                            if isinstance(recognizer, HybridRecognizer)
                            else None,
                            diagnostics={
                                "vad_seconds": recognizer.vad_seconds,
                                "max_context_samples": recognizer.max_context_samples,
                                "first_speech_sample": recognizer.first_speech_sample,
                                "last_speech_sample": recognizer.last_speech_sample,
                            }
                            if config.measure_timings
                            else None,
                            reason=reason,
                        )
            except Exception as exc:
                if job:
                    recovery_failed = False
                    try:
                        # A failed recognizer cannot consume its remaining queue. Preserve
                        # accepted PCM for explicit recovery without inventing transcripts.
                        # Only write after the single native worker has stopped.
                        if worker and worker.done() and not cancelled:
                            while not queue.empty():
                                pending = queue.get_nowait()
                                try:
                                    if pending is not None:
                                        await self.loop.run_in_executor(
                                            self.state.pool, job.audio, pending
                                        )
                                finally:
                                    queue.task_done()
                    except Exception:
                        recovery_failed = True
                    snapshot_failed = False
                    try:
                        if recognizer:
                            job.save_coverage(recognizer)
                    except Exception:
                        snapshot_failed = True
                    try:
                        self.state.update(
                            job.id,
                            status="failed",
                            error=(
                                (
                                    "Live processing failed; queued audio recovery also failed"
                                    if recovery_failed
                                    else "Live failed; confirmed segments retained in live.json"
                                )
                                + ("; coverage snapshot failed" if snapshot_failed else "")
                            ),
                        )
                    except Exception:
                        pass
                failure_code = (
                    exc.code if isinstance(exc, StreamError) else "local_processing_failed"
                )
                if not disconnected and failure_code != reason:
                    try:
                        await send(
                            "session.error",
                            code=failure_code,
                            recoverable=failure_code
                            in ("hybrid_boundary_pending", "hybrid_boundary_unresolved"),
                            recovery="reprocess_saved_audio"
                            if failure_code
                            in ("hybrid_boundary_pending", "hybrid_boundary_unresolved")
                            else None,
                            job_id=job.id if job else None,
                        )
                    except Exception:
                        pass
            finally:
                if canceller:
                    canceller.cancel()
                    await asyncio.gather(canceller, return_exceptions=True)
                if discarder:
                    discarder.cancel()
                    await asyncio.gather(discarder, return_exceptions=True)
                if sender:
                    sender.cancel()
                    await asyncio.gather(sender, return_exceptions=True)
                if job:
                    job.release()

    def close(self):
        if self.stopping:
            return
        self.stopping = True
        self.loop.call_soon_threadsafe(self.stop_event.set)
        self.thread.join()
