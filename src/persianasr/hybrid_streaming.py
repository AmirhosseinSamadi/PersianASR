"""Opt-in VAD utterances: mutable previews, immutable sample-owned final records."""

import hashlib
import math
from collections import deque
from dataclasses import asdict, dataclass
from time import monotonic, perf_counter
from uuid import uuid4

from persianasr.audio import DecodedAudio
from persianasr.config import InferenceConfig
from persianasr.schemas import AudioInfo
from persianasr.streaming import RATE, SileroVAD, StreamError
from persianasr.text import normalize


@dataclass(frozen=True)
class AudioRegion:
    start_sample: int
    end_sample: int


@dataclass(frozen=True)
class InferenceHypothesis:
    request: int
    utterance_id: str
    region: AudioRegion
    raw_text: str
    device: str
    precision: str
    model_id: str
    model_revision: str
    beam_size: int | None
    elapsed_seconds: float
    pcm_sha256: str
    runtime: str
    runtime_version: str
    timestamps: str
    language: str = "fa"
    temperature: float = 0
    condition_on_previous_text: bool = False


@dataclass(frozen=True)
class TentativePreview:
    utterance_id: str
    revision: int
    hypothesis: InferenceHypothesis


@dataclass(frozen=True)
class FinalizedUtterance:
    utterance_id: str
    region: AudioRegion
    hypothesis: InferenceHypothesis
    reason: str
    revision: int = 1
    state: str = "finalized"


class HybridRecognizer:
    """Single inference owner; final audio cores never overlap or depend on text matches.

    Context overlap is retained for previews after a forced split. Final decoding
    sees only its authoritative core, never concatenated overlap hypotheses. Forced
    splits require an observed VAD gap; unresolved continuous speech fails safely.
    """

    def __init__(self, registry, backend_id, config, emit, vad=None):
        self.registry, self.backend_id, self.config, self.emit = registry, backend_id, config, emit
        self.vad = vad if vad is not None else SileroVAD()
        self.pending = bytearray()
        self.pre = deque()
        self.pre_samples = 0
        self.audio = bytearray()
        self.offset = self.core_start = self.processed = self.received = 0
        self.active = False
        self.speech = self.silence = 0
        self.last_inference = 0
        self.interval = config.inference_interval_ms * 16
        self.inference_seconds = self.vad_seconds = 0.0
        self.calls = 0
        self.max_context_samples = 0
        self.first_speech_sample = None
        self.last_speech_sample = 0
        self.capture_origin_ms = 0.0
        self.frame_trace = {}
        self.execution = {}
        self.utterance_id = None
        self.preview_revision = 0
        self.preview = None
        self.coverage = []
        self.accounted = 0
        self.gaps = deque()
        self.finished = False
        self.deferred_start = None
        self.deferred_reader = None
        self.cancel_requested = lambda: False

    def _account(self, end, kind, utterance_id=None):
        if end < self.accounted or end > self.processed:
            raise StreamError("hybrid_coverage_error")
        if end == self.accounted:
            return
        value = {
            "start_sample": self.accounted,
            "end_sample": end,
            "kind": kind,
            "utterance_id": utterance_id,
        }
        if self.coverage and kind == "vad_non_speech" and self.coverage[-1]["kind"] == kind:
            self.coverage[-1]["end_sample"] = end
        else:
            self.coverage.append(value)
        self.accounted = end

    def coverage_report(self):
        return {
            "schema_version": "hybrid-coverage-1.0",
            "sample_rate": RATE,
            "received_samples": self.received,
            "accounted_samples": self.accounted,
            "unaccounted_samples": self.received - self.accounted,
            "complete": self.finished and self.accounted == self.received,
            "regions": [dict(region) for region in self.coverage],
            "deferred_start_sample": self.deferred_start,
            "deferred_pending_samples": max(0, self.received - self.accounted)
            if self.deferred_start is not None
            else 0,
        }

    def feed(self, frame):
        if self.finished or frame.offset != self.received:
            raise StreamError("out_of_order_audio")
        self.received += len(frame.pcm) // 2
        self.capture_origin_ms = frame.captured_ms - self.received / 16
        if self.config.measure_timings:
            self.frame_trace = {
                "server_received_ms": frame.received_ms,
                "worker_started_ms": monotonic() * 1000,
                "frame_capture_end_ms": frame.captured_ms,
            }
        if self.deferred_start is not None:
            self.processed = self.received
            return  # LiveJob already persisted this frame; do not grow the inference buffer.
        self.pending.extend(frame.pcm)
        while len(self.pending) >= 1024:
            block = bytes(self.pending[:1024])
            del self.pending[:1024]
            self._block(block)

    def _activate(self):
        self.audio = bytearray(b"".join(pcm for pcm, _ in self.pre))
        self.offset = self.core_start = self.processed - len(self.audio) // 2
        self._account(self.core_start, "vad_non_speech")
        self.pre.clear()
        self.pre_samples = 0
        self.active = True
        self.utterance_id = str(uuid4())
        self.preview_revision = 0
        self.last_inference = self.core_start

    def _block(self, pcm):
        count = len(pcm) // 2
        start = self.processed
        began = perf_counter()
        probability = self.vad.probability(pcm + bytes(1024 - len(pcm)))
        self.vad_seconds += perf_counter() - began
        speech = probability >= self.config.speech_threshold
        self.processed += count
        if speech:
            if self.first_speech_sample is None:
                self.first_speech_sample = start
            self.last_speech_sample = self.processed
        if not self.active:
            self.pre.append((pcm, speech))
            self.pre_samples += count
            maximum = max(self.config.pre_speech_ms, self.config.min_speech_ms) * 16
            while self.pre_samples > maximum and len(self.pre) > 1:
                old, _ = self.pre.popleft()
                self.pre_samples -= len(old) // 2
            self.speech = self.speech + count if speech else 0
            if self.speech < self.config.min_speech_ms * 16:
                self._account(self.processed - self.pre_samples, "vad_non_speech")
                return
            self._activate()
        else:
            self.audio.extend(pcm)
        self.silence = 0 if speech else self.silence + count
        if not speech:
            if self.gaps and self.gaps[-1][1] == start:
                self.gaps[-1] = (self.gaps[-1][0], self.processed)
            else:
                self.gaps.append((start, self.processed))
        self.max_context_samples = max(self.max_context_samples, len(self.audio) // 2)
        if self.silence >= self.config.min_silence_ms * 16:
            end = max(
                self.core_start + 1, self.processed - self.silence + self.config.post_speech_ms * 16
            )
            self._finalize(min(end, self.processed), "vad_endpoint")
            self._account(self.processed, "vad_non_speech")
            self._reset()
        elif len(self.audio) // 2 >= self.config.hybrid_window_seconds * RATE:
            self._split()
        elif not self.silence and self.processed - self.last_inference >= self.interval:
            self._preview()

    def _reset(self):
        self.audio.clear()
        self.pre.clear()
        self.pre_samples = 0
        self.gaps.clear()
        self.active = False
        self.speech = self.silence = 0
        self.preview = None

    def _split(self):
        overlap = self.config.hybrid_overlap_ms * 16
        minimum = self.core_start + self.config.hybrid_window_seconds * RATE // 2
        limit = self.processed - overlap
        candidates = [
            (a, b) for a, b in self.gaps if a >= minimum and b <= limit and b - a >= 2048
        ]  # >=128 ms of observed non-speech
        if not candidates:
            if self.config.defer_on_boundary and self.deferred_reader is not None:
                self._defer()
                return
            # Never guess a word boundary or delete speech to satisfy a duration limit.
            raise StreamError("hybrid_boundary_unresolved")
        a, b = candidates[-1]
        cut = (a + b) // 2
        self._finalize(cut, "bounded_vad_gap")
        keep = max(self.offset, cut - overlap)
        del self.audio[: (keep - self.offset) * 2]
        self.offset = keep
        self.core_start = cut
        self.utterance_id = str(uuid4())
        self.preview_revision = 0
        self.last_inference = self.processed
        self.gaps = deque((a, b) for a, b in self.gaps if b > cut)

    def _decode(self, region):
        if not self.offset <= region.start_sample < region.end_sample <= self.processed:
            raise StreamError("hybrid_coverage_error")
        pcm = bytes(
            self.audio[
                (region.start_sample - self.offset) * 2 : (region.end_sample - self.offset) * 2
            ]
        )
        frames = len(pcm) // 2
        audio = DecodedAudio(
            AudioInfo(
                duration_seconds=frames / RATE,
                sample_rate=RATE,
                channels=1,
                sample_width_bytes=2,
                frames=frames,
                size_bytes=len(pcm) + 44,
            ),
            pcm,
        )
        began = perf_counter()
        stamp = monotonic() * 1000
        with self.registry.lease(self.backend_id) as backend:
            caps = backend.capabilities()
            config = InferenceConfig(
                timestamps="word" if caps.word_timestamps else "segment",
                beam_size=self.config.beam_size if "beam_size" in caps.decoding_options else None,
            )
            output = backend.transcribe(audio, config)
            model = backend.model_info()
            self.execution = {
                "model": model.model_dump(mode="json"),
                "capabilities": caps.model_dump(mode="json"),
                "device": output.device or "cpu",
                "precision": output.precision,
                "warnings": list(output.warnings),
                "beam_size": config.beam_size,
            }
        elapsed = perf_counter() - began
        self.inference_seconds += elapsed
        self.calls += 1
        self.last_inference = self.processed
        if self.config.adaptive_scheduling:
            self.interval = max(
                self.config.inference_interval_ms * 16,
                min(self.config.context_seconds * RATE // 2, math.ceil(elapsed * RATE * 1.5)),
            )
        hypothesis = InferenceHypothesis(
            self.calls,
            self.utterance_id,
            region,
            output.raw_text,
            output.device or "cpu",
            output.precision or "unknown",
            model.id,
            model.revision or "unknown",
            config.beam_size,
            elapsed,
            hashlib.sha256(pcm).hexdigest(),
            model.runtime,
            model.runtime_version or "unknown",
            config.timestamps,
        )
        timing = {
            "timing": {
                **self.frame_trace,
                "inference_started_ms": stamp,
                "inference_finished_ms": monotonic() * 1000,
                "stabilized_ms": monotonic() * 1000,
                "inference_seconds": elapsed,
                "context_seconds": frames / RATE,
                "trigger_audio_end": self.processed / RATE,
                "last_speech_audio_end": self.last_speech_sample / RATE,
            }
        }
        return hypothesis, output, timing if self.config.measure_timings else {}

    def _preview(self):
        # Rolling preview context is bounded independently of the complete final core.
        start = max(self.offset, self.processed - self.config.context_seconds * RATE)
        hypothesis, output, timing = self._decode(AudioRegion(start, self.processed))
        text = output.raw_text
        if start < self.core_start:
            words = [w for s in output.segments for w in s.words or ()]
            boundary = (self.core_start - start) / RATE
            if not words or any(w.start < boundary < w.end for w in words):
                text = ""  # Withhold an ambiguous overlap preview; it is never final evidence.
            else:
                text = " ".join(w.text.strip() for w in words if w.start >= boundary)
        self.preview_revision += 1
        self.preview = TentativePreview(self.utterance_id, self.preview_revision, hypothesis)
        source = asdict(hypothesis)
        source.pop("raw_text")
        self.emit(
            "transcript.partial",
            {
                "segment_id": None,
                "utterance_id": self.utterance_id,
                "revision": self.preview_revision,
                "finalization_state": "tentative",
                "source_inference": source,
                "text": normalize(text),
                "audio_start": self.core_start / RATE,
                "audio_end": self.processed / RATE,
                "capture_end_ms": self.capture_origin_ms + self.processed / 16,
                **timing,
            },
        )

    def _finalize(self, end, reason):
        region = AudioRegion(self.core_start, end)
        hypothesis, _, timing = self._decode(region)
        record = FinalizedUtterance(self.utterance_id, region, hypothesis, reason)
        value = asdict(record)
        # Keep raw hypotheses internal; persistent final text is the authoritative core decode.
        source = value.pop("hypothesis")
        source.pop("raw_text")
        if timing:
            timing["timing"]["endpoint"] = True
        self.emit(
            "transcript.final",
            {
                "segment_id": record.utterance_id,
                "utterance_id": record.utterance_id,
                "audio_start": region.start_sample / RATE,
                "audio_end": region.end_sample / RATE,
                "start_sample": region.start_sample,
                "end_sample": region.end_sample,
                "revision": 1,
                "finalization_state": record.state,
                "record_schema_version": "hybrid-utterance-1.0",
                "sample_rate": RATE,
                "source_inference": source,
                "finalization_reason": reason,
                "raw_text": hypothesis.raw_text.strip(),
                "text": normalize(hypothesis.raw_text),
                "capture_end_ms": self.capture_origin_ms + end / 16,
                "policy": "hybrid_utterance_finalization",
                **timing,
            },
        )
        # Advance ownership only after decoding, persistence and bounded delivery succeed.
        self._account(end, "finalized_utterance", record.utterance_id)
        self.core_start = end
        self.preview = None

    def _defer(self):
        self.deferred_start = self.core_start
        self.processed = self.received
        self.pending.clear()
        self.audio.clear()
        self.pre.clear()
        self.gaps.clear()
        self.pre_samples = 0
        self.active = False
        self.emit(
            "session.deferred",
            {
                "code": "hybrid_boundary_unresolved",
                "start_sample": self.deferred_start,
                "sample_rate": RATE,
                "recovery": "finalize_after_stop",
            },
        )

    def _finish_deferred(self):
        """Process only unowned persisted PCM. Chunk limits are not speech timestamps."""
        cursor = self.accounted
        while cursor < self.received:
            if self.cancel_requested():
                return
            end = min(cursor + 20 * RATE, self.received)
            pcm = self.deferred_reader(cursor, end)
            if len(pcm) != (end - cursor) * 2:
                raise StreamError("deferred_audio_incomplete")
            self.offset = self.core_start = cursor
            self.audio = bytearray(pcm)
            self.utterance_id = "deferred-" + str(cursor)
            try:
                hypothesis, output, _ = self._decode(AudioRegion(cursor, end))
            finally:
                self.audio.clear()
            segments = output.segments

            def text(value):
                return "".join(value.split())

            previous = 0.0
            valid = True
            for segment in segments:
                if not (
                    math.isfinite(segment.start)
                    and math.isfinite(segment.end)
                    and previous <= segment.start < segment.end <= (end - cursor) / RATE
                ):
                    valid = False
                previous = segment.end
            if not valid or text(output.raw_text) != text("".join(s.raw_text for s in segments)):
                self.emit(
                    "session.unaligned",
                    {
                        "code": "deferred_alignment_unavailable",
                        "raw_text": output.raw_text,
                        "start_sample": cursor,
                        "end_sample": end,
                    },
                )
                raise StreamError("deferred_alignment_unavailable")
            for index, segment in enumerate(segments):
                identifier = self.utterance_id + "-" + str(index)
                self.emit(
                    "transcript.final",
                    {
                        "segment_id": identifier,
                        "utterance_id": identifier,
                        "revision": 1,
                        "audio_start": cursor / RATE + segment.start,
                        "audio_end": cursor / RATE + segment.end,
                        "raw_text": segment.raw_text,
                        "text": normalize(segment.raw_text),
                        "policy": "deferred_after_stop",
                        "finalization_reason": "deferred_after_stop",
                        "capture_end_ms": self.capture_origin_ms
                        + (cursor / RATE + segment.end) * 1000,
                        "sample_rate": RATE,
                        "finalization_state": "finalized",
                        "record_schema_version": "deferred-segment-1.0",
                        "source_inference": {
                            k: v for k, v in asdict(hypothesis).items() if k != "raw_text"
                        },
                        "source_audio_start_sample": cursor,
                        "source_audio_end_sample": end,
                    },
                )
            self._account(end, "deferred_processed", self.utterance_id)
            cursor = end
        self.finished = True

    def finish(self):
        if self.finished:
            return
        if self.deferred_start is not None:
            self._finish_deferred()
            return
        if self.pending:
            tail = bytes(self.pending)
            self.pending.clear()
            self._block(tail)
        if self.deferred_start is not None:
            self._finish_deferred()
            return
        if not self.active and any(speech for _, speech in self.pre):
            self._activate()
        if self.active:
            self._finalize(self.processed, "session_stop")
            self._reset()
        self._account(self.processed, "vad_non_speech")
        self.finished = True
        if self.processed != self.received or self.accounted != self.received:
            raise StreamError("hybrid_coverage_error")
