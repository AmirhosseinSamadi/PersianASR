"""Single local transcription workflow with measured stages and no silent fallback."""

import logging
from pathlib import Path
from time import perf_counter
from uuid import UUID, uuid4

from persianasr.audio import DecodedAudio, decode
from persianasr.backends import validate_capabilities
from persianasr.config import AppConfig
from persianasr.errors import BackendError, PersianASRError
from persianasr.registry import ModelRegistry
from persianasr.schemas import ProcessingInfo, TranscriptionResult
from persianasr.text import normalize

logger = logging.getLogger(__name__)


class TranscriptionPipeline:
    def __init__(self, registry: ModelRegistry, config: AppConfig | None = None) -> None:
        self.registry = registry
        self.config = config or AppConfig()

    def transcribe(
        self, audio_path: Path, backend_id: str, *, transcript_sink=None
    ) -> TranscriptionResult:
        started = perf_counter()
        job_id = uuid4()
        logger.info("audio_validation_started", extra={"job_id": str(job_id)})
        audio = decode(audio_path, self.config.audio)
        logger.info("audio_decoded", extra={"job_id": str(job_id)})
        return self.transcribe_decoded(
            audio, backend_id, started=started, job_id=job_id, transcript_sink=transcript_sink
        )

    def transcribe_decoded(
        self,
        audio: DecodedAudio,
        backend_id: str,
        *,
        started: float | None = None,
        job_id: UUID | None = None,
        transcript_sink=None,
    ) -> TranscriptionResult:
        """Run already validated PCM; used by the bounded long-audio orchestrator."""
        started = perf_counter() if started is None else started
        job_id = job_id or uuid4()
        with self.registry.lease(backend_id) as backend:
            validate_capabilities(backend.capabilities(), self.config.inference)
            inference_started = perf_counter()
            try:
                output = backend.transcribe(audio, self.config.inference)
            except MemoryError as exc:
                raise BackendError(
                    "Inference ran out of memory; no fallback was attempted"
                ) from exc
            except PersianASRError:
                raise
            except Exception as exc:
                logger.error("inference_failed", extra={"job_id": str(job_id)})
                raise BackendError("Inference failed; no fallback was attempted") from exc
            adapter_seconds = perf_counter() - inference_started
            inference_seconds = (
                output.inference_seconds
                if output.inference_seconds is not None
                else adapter_seconds
            )
            if inference_seconds > adapter_seconds:
                raise BackendError("Backend reported inference time greater than its measured call")
            segments = tuple(
                segment.model_copy(
                    update={
                        "display_text": normalize(segment.raw_text),
                    }
                )
                for segment in output.segments
            )
            model = backend.model_info()
            result = TranscriptionResult(
                job_id=job_id,
                language=self.config.inference.language,
                model=model,
                capabilities=backend.capabilities(),
                audio=audio.metadata,
                raw_text=output.raw_text,
                display_text=normalize(output.raw_text),
                segments=segments,
                warnings=output.warnings
                + (("SIMULATED: no speech recognition was performed",) if model.simulated else ()),
                processing=ProcessingInfo(
                    duration_seconds=perf_counter() - started,
                    inference_seconds=inference_seconds,
                    device=output.device or self.config.inference.device,
                    precision=output.precision,
                    execution=output.execution,
                ),
            )
        # Include schema validation in the measured pipeline boundary; exclude export/teardown.
        result = result.model_copy(
            update={
                "processing": ProcessingInfo(
                    duration_seconds=perf_counter() - started,
                    inference_seconds=inference_seconds,
                    device=output.device or self.config.inference.device,
                    precision=output.precision,
                    execution=output.execution,
                ),
            }
        )
        if transcript_sink is not None:
            from persianasr.transcript import build_transcript

            transcript = build_transcript(result, output.alignment_candidates)
            if not transcript.alignment_complete:
                # Legacy readers cannot represent partial alignment. Keep their
                # conservative projection while publishing the separate sidecar.
                result = result.model_copy(
                    update={
                        "segments": (),
                        "warnings": result.warnings
                        + (
                            "Incomplete segment alignment; valid regions retained "
                            "in versioned transcript",
                        ),
                    }
                )
            transcript_sink(transcript)
        logger.info("transcription_completed", extra={"job_id": str(job_id)})
        return result
