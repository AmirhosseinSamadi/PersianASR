"""Bounded streaming recognizer, independent of WebSocket transport and persistence."""

import math
import struct
import unicodedata
from collections import deque
from dataclasses import dataclass
from time import monotonic, perf_counter

from persianasr.audio import DecodedAudio
from persianasr.config import InferenceConfig, StreamingConfig
from persianasr.schemas import AudioInfo
from persianasr.text import normalize

RATE = 16000
HEADER = struct.Struct("<IQd")


class StreamError(Exception):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class AudioFrame:
    sequence: int
    offset: int
    captured_ms: float
    pcm: bytes
    received_ms: float | None = None


class FrameValidator:
    def __init__(self, max_seconds: int):
        self.sequence = self.samples = 0
        self.captured_ms = -1.0
        self.maximum = max_seconds * RATE

    def accept(self, data: bytes) -> AudioFrame:
        if not HEADER.size + 2 <= len(data) <= HEADER.size + 3200 or len(data) % 2:
            raise StreamError("invalid_audio_frame")
        seq, offset, captured_ms = HEADER.unpack_from(data)
        count = (len(data) - HEADER.size) // 2
        if seq != self.sequence or offset != self.samples:
            raise StreamError("out_of_order_audio")
        if not math.isfinite(captured_ms) or captured_ms < 0 or captured_ms < self.captured_ms:
            raise StreamError("invalid_capture_timestamp")
        if self.sequence and abs(captured_ms - self.captured_ms - count / 16) > 5:
            raise StreamError("capture_clock_drift")
        if self.samples + count > self.maximum:
            raise StreamError("session_duration_exceeded")
        frame = AudioFrame(seq, offset, captured_ms, data[HEADER.size :])
        self.samples += count
        self.sequence += 1
        self.captured_ms = captured_ms
        return frame


class SileroVAD:
    """Per-session recurrent state with the pinned faster-whisper bundled Silero v6 ONNX.

    InferenceSession is shared and read-only; recurrent tensors belong to this session.
    No network or PyTorch dependency, 32 ms windows, one CPU thread in upstream loader.
    """

    def __init__(self):
        import numpy as np
        from faster_whisper.vad import get_vad_model

        self.session = get_vad_model().session
        self.h = np.zeros((1, 1, 128), dtype=np.float32)
        self.c = np.zeros_like(self.h)
        self.context = np.zeros(64, dtype=np.float32)

    def probability(self, pcm: bytes) -> float:
        import numpy as np

        audio = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768
        if audio.size != 512:
            raise ValueError("Silero requires exactly 512 samples")
        inputs = np.concatenate((self.context, audio))[None, :]
        output, self.h, self.c = self.session.run(
            None,
            {"input": inputs, "h": self.h, "c": self.c},
        )
        self.context = audio[-64:].copy()
        return float(output.reshape(-1)[0])


@dataclass(frozen=True)
class HypothesisWord:
    text: str
    start: float
    end: float


def token_key(text: str) -> str:
    value = unicodedata.normalize("NFC", text).translate(str.maketrans("يك", "یک")).strip()
    # Preserve Persian letters, repeated words and ZWNJ; ignore punctuation variation.
    return "".join(c for c in value if not unicodedata.category(c).startswith("P"))


class Agreement:
    """Confirm whole word prefixes across two hypotheses, leaving the newest word tentative."""

    def __init__(self):
        self.previous: list[HypothesisWord] = []
        self.committed: list[HypothesisWord] = []
        self.conflicts = 0

    def update(self, words: list[HypothesisWord], *, final: bool = False):
        fixed = len(self.committed)
        if [token_key(w.text) for w in words[:fixed]] != [
            token_key(w.text) for w in self.committed
        ]:
            self.conflicts += 1
            if final:
                # Never guess where changed words belong: preserve confirmed text and fail visibly.
                raise StreamError("unstable_committed_prefix")
            self.previous = []
            return [], []
        pending = words[fixed:]
        count = len(pending) if final else 0
        if not final:
            for old, new in zip(self.previous, pending, strict=False):
                if not token_key(new.text) or token_key(old.text) != token_key(new.text):
                    break
                count += 1
            count = min(count, max(0, len(pending) - 1))
        accepted = pending[:count]
        self.committed.extend(accepted)
        self.previous = pending[count:]
        return accepted, pending[count:]


class StreamingRecognizer:
    """Single-owner worker: bounded PCM context and VAD-driven repeated inference.

    Emits records incrementally; full session PCM is written separately by StudioStore.
    The transcript/event budgets are enforced by the transport persistence boundary.
    """

    def __init__(self, registry, backend_id: str, config: StreamingConfig, emit, vad=None):
        self.registry, self.backend_id, self.config, self.emit = registry, backend_id, config, emit
        self.vad = vad if vad is not None else SileroVAD()
        self.pending = bytearray()
        self.pre = deque(
            maxlen=max(1, math.ceil(max(config.pre_speech_ms, config.min_speech_ms) / 32))
        )
        self.audio = bytearray()
        self.offset = self.processed = 0
        self.speech = self.silence = 0
        self.active = False
        self.last_inference = 0
        self.next_interval_samples = config.inference_interval_ms * 16
        self.agreement = Agreement()
        self.segment_serial = 0
        self.inference_seconds = 0.0
        self.calls = 0
        self.final_end = 0.0
        self.last_capture_ms = 0.0
        self.capture_origin_ms = 0.0
        self.execution = {}
        self.max_context_samples = 0
        self.vad_seconds = 0.0
        self.first_speech_sample = None
        self.last_speech_sample = 0
        self.frame_trace = {}

    def feed(self, frame: AudioFrame):
        if self.config.measure_timings:
            self.frame_trace = {
                "server_received_ms": frame.received_ms,
                "worker_started_ms": monotonic() * 1000,
                "frame_capture_end_ms": frame.captured_ms,
            }
        self.last_capture_ms = frame.captured_ms
        self.capture_origin_ms = frame.captured_ms - (
            (frame.offset + len(frame.pcm) // 2) / RATE * 1000
        )
        self.pending.extend(frame.pcm)
        while len(self.pending) >= 1024:
            pcm = bytes(self.pending[:1024])
            del self.pending[:1024]
            self._block(pcm)

    def _block(self, pcm: bytes):
        count = len(pcm) // 2
        vad_started = monotonic()
        probability = self.vad.probability(pcm)
        self.vad_seconds += monotonic() - vad_started
        speech = probability >= self.config.speech_threshold
        self.processed += count
        if speech:
            if self.first_speech_sample is None:
                self.first_speech_sample = self.processed - count
            self.last_speech_sample = self.processed
        if not self.active:
            self.pre.append(pcm)
            self.speech = self.speech + count if speech else 0
            if self.speech < self.config.min_speech_ms * 16:
                return
            self.active = True
            self.audio = bytearray(b"".join(self.pre))
            self.offset = self.processed - len(self.audio) // 2
            self.pre.clear()
            self.last_inference = 0
        else:
            self.audio.extend(pcm)
        self.silence = 0 if speech else self.silence + count
        self.max_context_samples = max(self.max_context_samples, len(self.audio) // 2)
        if self.silence >= self.config.min_silence_ms * 16:
            # Retain configured post-speech context, not the entire endpoint wait.
            trim = max(0, self.silence - self.config.post_speech_ms * 16)
            if trim:
                del self.audio[-trim * 2 :]
            self._infer(final=True)
            self._reset()
        elif len(self.audio) // 2 >= (self.config.context_seconds * RATE - 512):
            if self.execution.get("capabilities", {}).get("word_timestamps"):
                self._infer(final=False)
                if self.agreement.committed:
                    # Trim only audio covered by confirmed words. Carry every unconfirmed
                    # sample, including the uncertain last word, into the next window.
                    cut = min(len(self.audio) // 2, int(self.agreement.committed[-1].end * RATE))
                    if cut < 1:
                        raise StreamError("unstable_context_limit")
                    del self.audio[: cut * 2]
                    self.offset += cut
                    self.last_inference = max(0, self.last_inference - cut)
                    self.agreement = Agreement()
                else:
                    # Do not silently discard speech if no safe trimming point exists.
                    raise StreamError("unstable_context_limit")
            else:
                # Segment-only legacy adapters need an explicit bounded endpoint.
                self._infer(final=True)
                self._reset()
        elif len(self.audio) // 2 - self.last_inference >= self.next_interval_samples:
            self._infer(final=False)

    def _reset(self):
        self.audio.clear()
        self.pre.clear()
        self.active = False
        self.speech = self.silence = 0
        self.agreement = Agreement()

    def _infer(self, *, final: bool):
        frames = len(self.audio) // 2
        if not frames:
            return
        audio = DecodedAudio(
            AudioInfo(
                duration_seconds=frames / RATE,
                sample_rate=RATE,
                channels=1,
                sample_width_bytes=2,
                frames=frames,
                size_bytes=len(self.audio) + 44,
            ),
            bytes(self.audio),
        )
        started = perf_counter()
        trace_started = monotonic() * 1000 if self.config.measure_timings else None
        with self.registry.lease(self.backend_id) as backend:
            caps = backend.capabilities()
            timestamps = "word" if caps.word_timestamps else "segment"
            config = InferenceConfig(
                timestamps=timestamps,
                beam_size=(self.config.beam_size if "beam_size" in caps.decoding_options else None),
            )
            output = backend.transcribe(audio, config)
            self.execution = {
                "model": backend.model_info().model_dump(mode="json"),
                "capabilities": caps.model_dump(mode="json"),
                "device": output.device or "cpu",
                "precision": output.precision,
                "warnings": list(output.warnings),
                "beam_size": config.beam_size,
            }
        elapsed = perf_counter() - started
        trace_finished = monotonic() * 1000 if self.config.measure_timings else None
        self.inference_seconds += elapsed
        if self.config.adaptive_scheduling:
            # Coalesce tentative updates when inference is slower than the minimum
            # interval. Every sample still reaches the evolving context and endpoint.
            self.next_interval_samples = max(
                self.config.inference_interval_ms * 16,
                min(self.config.context_seconds * RATE // 2, math.ceil(elapsed * RATE * 1.5)),
            )
        self.calls += 1
        self.last_inference = frames
        words = []
        for segment in output.segments:
            for word in segment.words or ():
                words.append(HypothesisWord(word.text, word.start, word.end))
        if not words and output.raw_text.strip():
            # Existing segment-only adapters cannot safely confirm partial words.
            # Keep their entire utterance tentative until endpoint; no invented word alignment.
            words = [HypothesisWord(output.raw_text, 0, frames / RATE)]
        accepted, tentative = self.agreement.update(words, final=final)
        trace = {}
        if self.config.measure_timings:
            trace = {
                "timing": {
                    **self.frame_trace,
                    "inference_started_ms": trace_started,
                    "inference_finished_ms": trace_finished,
                    "stabilized_ms": monotonic() * 1000,
                    "inference_seconds": elapsed,
                    "context_seconds": frames / RATE,
                    "trigger_audio_end": self.processed / RATE,
                    "last_speech_audio_end": self.last_speech_sample / RATE,
                    "endpoint": final,
                    "agreement_conflicts": self.agreement.conflicts,
                }
            }
        if accepted:
            start = max(self.final_end, self.offset / RATE + accepted[0].start)
            end = min((self.offset + frames) / RATE, self.offset / RATE + accepted[-1].end)
            if end <= start:
                raise StreamError("invalid_model_timestamps")
            self.segment_serial += 1
            raw = " ".join(w.text.strip() for w in accepted)
            self.emit(
                "transcript.final",
                {
                    "segment_id": str(self.segment_serial),
                    "audio_start": start,
                    "audio_end": end,
                    "raw_text": raw,
                    "text": normalize(raw),
                    "capture_end_ms": self.capture_origin_ms + end * 1000,
                    "policy": "endpoint" if final else "agreement-2",
                    **trace,
                },
            )
            self.final_end = end
        self.emit(
            "transcript.partial",
            {
                "segment_id": None,
                "audio_start": self.final_end,
                "audio_end": max(self.final_end, (self.offset + frames) / RATE),
                "text": normalize(" ".join(w.text.strip() for w in tentative)),
                "capture_end_ms": self.capture_origin_ms + (self.offset + frames) / RATE * 1000,
                **trace,
            },
        )

    def finish(self):
        if self.pending:
            # VAD sees a padded last 32ms window; ASR receives only actual captured samples.
            pcm = bytes(self.pending)
            self.pending.clear()
            if self.active:
                self.audio.extend(pcm)
            else:
                padded = pcm + bytes(1024 - len(pcm))
                if self.vad.probability(padded) >= self.config.speech_threshold:
                    self.audio = bytearray(b"".join(self.pre) + pcm)
                    self.offset = self.processed - sum(len(p) // 2 for p in self.pre)
                    self.active = True
        if self.active:
            self._infer(final=True)
        self._reset()


def strict_message(data: str) -> dict:
    from persianasr.evaluation.inputs import strict_json

    if not isinstance(data, str) or len(data.encode("utf-8")) > 4096:
        raise StreamError("invalid_message")
    try:
        value = strict_json(data)
    except (TypeError, ValueError) as exc:
        raise StreamError("invalid_message") from exc
    if not isinstance(value, dict):
        raise StreamError("invalid_message")
    return value
