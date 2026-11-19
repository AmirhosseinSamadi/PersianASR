"""Explicit nonoverlapping chunk orchestration, with no text deduplication or fake timing."""

from collections.abc import Callable
from fractions import Fraction
from pathlib import Path
from time import perf_counter
from typing import Literal
from uuid import uuid4

from pydantic import Field, model_validator

from persianasr.audio import DecodedAudio, decode, pcm_sha256
from persianasr.config import AppConfig
from persianasr.errors import BackendError, CapabilityError
from persianasr.pipeline import TranscriptionPipeline
from persianasr.registry import ModelRegistry
from persianasr.schemas import AudioInfo, Contract, ProcessingInfo, Segment, TranscriptionResult
from persianasr.text import normalize


class ChunkRecord(Contract):
    index: int = Field(ge=0)
    start_frame: int = Field(ge=0)
    end_frame: int = Field(gt=0)
    pcm_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    local_result: TranscriptionResult

    @model_validator(mode="after")
    def frame_count(self) -> "ChunkRecord":
        if self.end_frame - self.start_frame != self.local_result.audio.frames:
            raise ValueError("Chunk frame interval differs from its audio metadata")
        return self


class LongAudioResult(Contract):
    schema_version: Literal["long-audio-1.0"] = "long-audio-1.0"
    strategy: Literal["fixed-nonoverlapping-frames"] = "fixed-nonoverlapping-frames"
    source_pcm_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    configured_chunk_seconds: float = Field(gt=0, le=30)
    alignment_complete: bool
    result: TranscriptionResult
    chunks: tuple[ChunkRecord, ...]

    @model_validator(mode="after")
    def coverage(self) -> "LongAudioResult":
        previous = 0
        for index, chunk in enumerate(self.chunks):
            if chunk.index != index or chunk.start_frame != previous:
                raise ValueError("Chunk intervals must cover source frames once, in order")
            if chunk.local_result.audio.sample_rate != self.result.audio.sample_rate:
                raise ValueError("Chunk and source sample rates differ")
            if (
                chunk.local_result.audio.channels != self.result.audio.channels
                or chunk.local_result.audio.sample_width_bytes
                != self.result.audio.sample_width_bytes
                or chunk.local_result.model != self.result.model
            ):
                raise ValueError("Chunk PCM interpretation or model differs from merged result")
            previous = chunk.end_frame
        if not self.chunks or previous != self.result.audio.frames:
            raise ValueError("Chunk intervals do not cover the complete source")
        if self.result.raw_text != "\n".join(
            c.local_result.raw_text for c in self.chunks if c.local_result.raw_text
        ):
            raise ValueError("Merged text differs from preserved chunk outputs")
        return self


def split_audio(
    audio: DecodedAudio, chunk_seconds: float, max_chunks: int
) -> tuple[tuple[int, int], ...]:
    """Plan integer frame ranges before any backend call. Every source frame occurs once."""
    from math import isfinite

    if not isfinite(chunk_seconds) or not 0 < chunk_seconds <= 30:
        raise ValueError("Chunk duration must be finite and in (0, 30] seconds")
    if type(max_chunks) is not int or max_chunks < 1:
        raise ValueError("max_chunks must be a positive integer")
    frames_per_chunk = int(Fraction(str(chunk_seconds)) * audio.metadata.sample_rate)
    if frames_per_chunk < 1:
        raise ValueError("Chunk duration permits no complete audio frame")
    count = (audio.metadata.frames + frames_per_chunk - 1) // frames_per_chunk
    if count > max_chunks:
        raise ValueError("Audio requires more than the configured max_chunks; no inference started")
    return tuple(
        (start, min(start + frames_per_chunk, audio.metadata.frames))
        for start in range(0, audio.metadata.frames, frames_per_chunk)
    )


def slice_audio(audio: DecodedAudio, start: int, end: int) -> DecodedAudio:
    info = audio.metadata
    if not 0 <= start < end <= info.frames:
        raise ValueError("Invalid audio frame interval")
    stride = info.channels * info.sample_width_bytes
    pcm = audio.pcm[start * stride : end * stride]
    if len(pcm) != (end - start) * stride:
        raise ValueError("PCM length differs from validated frame metadata")
    return DecodedAudio(
        AudioInfo(
            duration_seconds=(end - start) / info.sample_rate,
            sample_rate=info.sample_rate,
            channels=info.channels,
            sample_width_bytes=info.sample_width_bytes,
            frames=end - start,
            size_bytes=len(pcm) + 44,
        ),
        pcm,
    )


def _global_time(local: float, start: int, end: int, rate: int) -> float:
    # Boundary equality maps to the actual source frame, not a rounded sum of durations.
    if local == 0:
        return start / rate
    if local == (end - start) / rate:
        return end / rate
    return float(Fraction(start, rate) + Fraction(str(local)))


def transcribe_long(
    path: Path,
    backend_id: str,
    registry: ModelRegistry,
    config: AppConfig,
    *,
    progress: Callable[[int, int], None] | None = None,
    check_cancelled: Callable[[], None] | None = None,
    transcript_sink=None,
    journal=None,
) -> LongAudioResult:
    started = perf_counter()
    if config.inference.diarization or config.inference.timestamps == "word":
        raise CapabilityError(
            "Long audio currently supports segment/none timestamps, no diarization"
        )
    if check_cancelled:
        check_cancelled()
    source = decode(path, config.audio)
    source_hash = pcm_sha256(source)
    ranges = split_audio(source, config.long_audio.chunk_seconds, config.long_audio.max_chunks)
    pipeline = TranscriptionPipeline(registry, config)
    chunks = []
    transcripts = []
    mapped = []
    current_inference = 0.0
    reused = 0
    warnings = [
        "Fixed nonoverlapping chunks can split words and lose cross-chunk context; no VAD, "
        "overlap reconciliation or text deduplication was applied."
    ]
    alignment_complete = True
    for index, (start, end) in enumerate(ranges):
        if check_cancelled:
            check_cancelled()
        chunk = slice_audio(source, start, end)
        saved = journal.get(index, source) if journal is not None else None
        if saved is not None:
            journal.begin(index, "reusing")
            local = saved.payload.chunk.local_result
            if transcript_sink is not None:
                transcripts.append(saved.payload.transcript)
            local_transcript = saved.payload.transcript
            reused += 1
        else:
            if journal is not None:
                journal.begin(index, "inference")
            captured = []
            try:
                local = pipeline.transcribe_decoded(
                    chunk,
                    backend_id,
                    transcript_sink=captured.append
                    if transcript_sink is not None or journal is not None
                    else None,
                )
            except Exception as exc:
                raise BackendError(
                    f"Long-audio chunk {index + 1}/{len(ranges)} failed; "
                    "no merged success result or exports produced"
                ) from exc
            local_transcript = captured[0] if captured else None
            if transcript_sink is not None:
                transcripts.append(local_transcript)
            current_inference += local.processing.inference_seconds
        if journal is None and check_cancelled:
            check_cancelled()
        if chunks:
            first = chunks[0].local_result
            if (local.model, local.capabilities) != (
                first.model,
                first.capabilities,
            ):
                raise BackendError("Backend identity/capabilities changed between chunks")
            if (local.processing.device, local.processing.precision) != (
                first.processing.device,
                first.processing.precision,
            ):
                warnings.append(
                    f"Chunk {index + 1}: execution device/precision changed; "
                    "per-chunk metadata is authoritative, merged settings describe the final chunk"
                )
        record = ChunkRecord(
            index=index,
            start_frame=start,
            end_frame=end,
            pcm_sha256=pcm_sha256(chunk),
            local_result=local,
        )
        if journal is not None and saved is None:
            journal.commit(record, local_transcript)
        chunks.append(record)
        warnings.extend(f"Chunk {index + 1}: {warning}" for warning in local.warnings)
        if "".join(local.raw_text.split()) != "".join(
            "".join(segment.raw_text for segment in local.segments).split()
        ):
            alignment_complete = False
        for segment in local.segments:
            mapped.append(
                Segment(
                    start=_global_time(segment.start, start, end, source.metadata.sample_rate),
                    end=_global_time(segment.end, start, end, source.metadata.sample_rate),
                    raw_text=segment.raw_text,
                    display_text=segment.display_text,
                )
            )
        if progress:
            progress(len(journal.entries) if journal is not None else index + 1, len(ranges))
        if journal is not None and check_cancelled:
            # A valid result from an active native call is committed before honoring cancellation.
            check_cancelled()
    if not alignment_complete:
        mapped = []  # Partial SRT would silently omit recognized text from unaligned chunks.
        warnings.append(
            "Timestamps disabled; all text retained without alignment"
            if config.inference.timestamps == "none"
            else "At least one text chunk lacks alignment; merged SRT withheld, all text retained"
        )
    if reused:
        warnings.append(
            f"Reused {reused} validated checkpoints; merged processing times describe "
            "this attempt only, per-chunk provenance retains original execution times"
        )
    first = chunks[0].local_result
    raw = "\n".join(c.local_result.raw_text for c in chunks if c.local_result.raw_text)
    result = TranscriptionResult(
        job_id=uuid4(),
        language=first.language,
        model=first.model,
        capabilities=first.capabilities,
        audio=source.metadata,
        raw_text=raw,
        display_text=normalize(raw),
        segments=tuple(mapped),
        warnings=tuple(warnings),
        processing=ProcessingInfo(
            duration_seconds=perf_counter() - started,
            inference_seconds=current_inference
            if journal is not None
            else sum(c.local_result.processing.inference_seconds for c in chunks),
            device=chunks[-1].local_result.processing.device,
            precision=chunks[-1].local_result.processing.precision,
            # Execution settings differ per chunk (e.g. resampling and lengths); retain them there.
            execution=None,
        ),
    )
    if transcript_sink is not None:
        from persianasr.transcript import merge_transcripts

        transcript_sink(merge_transcripts(result, chunks, transcripts))
    return LongAudioResult(
        source_pcm_sha256=source_hash,
        configured_chunk_seconds=config.long_audio.chunk_seconds,
        alignment_complete=alignment_complete,
        result=result,
        chunks=tuple(chunks),
    )
