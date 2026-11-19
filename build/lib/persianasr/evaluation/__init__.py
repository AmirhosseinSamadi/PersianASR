"""Reproducible edit counts. Rates are fractions, not percentages."""

from dataclasses import asdict, dataclass
from math import isfinite
from typing import Sequence

from persianasr.errors import CapabilityError
from persianasr.schemas import TranscriptionResult


@dataclass(frozen=True)
class ErrorCounts:
    substitutions: int = 0
    deletions: int = 0
    insertions: int = 0
    reference_units: int = 0

    @property
    def errors(self) -> int:
        return self.substitutions + self.deletions + self.insertions

    @property
    def rate(self) -> float | None:
        # Empty/empty = zero; empty/nonempty = undefined (JSON null), with insertion counts.
        if not self.reference_units:
            return 0.0 if not self.errors else None
        return self.errors / self.reference_units

    def as_dict(self) -> dict[str, int | float | None]:
        return {**asdict(self), "errors": self.errors, "rate": self.rate}


def edit_counts(reference: Sequence[str], prediction: Sequence[str]) -> ErrorCounts:
    """Levenshtein with O(prediction length) memory.

    Ties choose substitution, then deletion, then insertion. Equal tokens match.
    """
    previous = [(i, 0, 0, i) for i in range(len(prediction) + 1)]
    for i, ref in enumerate(reference, start=1):
        current = [(i, 0, i, 0)]
        for j, pred in enumerate(prediction, start=1):
            if ref == pred:
                current.append(previous[j - 1])
                continue
            distance, sub, delete, insert = previous[j - 1]
            substitution = (distance + 1, sub + 1, delete, insert)
            distance, sub, delete, insert = previous[j]
            deletion = (distance + 1, sub, delete + 1, insert)
            distance, sub, delete, insert = current[j - 1]
            insertion = (distance + 1, sub, delete, insert + 1)
            current.append(min((substitution, deletion, insertion), key=lambda item: item[0]))
        previous = current
    _, sub, delete, insert = previous[-1]
    return ErrorCounts(sub, delete, insert, len(reference))


def wer(reference: str, prediction: str) -> ErrorCounts:
    return edit_counts(reference.split(), prediction.split())


def cer(reference: str, prediction: str) -> ErrorCounts:
    """CER counts Unicode code points, including whitespace and ZWNJ."""
    return edit_counts(reference, prediction)


def aggregate(counts: Sequence[ErrorCounts]) -> ErrorCounts:
    return ErrorCounts(
        sum(c.substitutions for c in counts),
        sum(c.deletions for c in counts),
        sum(c.insertions for c in counts),
        sum(c.reference_units for c in counts),
    )


def rtf(processing_seconds: float, audio_seconds: float) -> float:
    if not isfinite(processing_seconds) or not isfinite(audio_seconds):
        raise ValueError("timings must be finite")
    if processing_seconds < 0 or audio_seconds <= 0:
        raise ValueError("processing must be nonnegative; audio duration must be positive")
    return processing_seconds / audio_seconds


def score_result(reference: str, result: TranscriptionResult) -> dict[str, object]:
    """Raw scoring only; caller must record any external normalization policy."""
    if result.model.simulated:
        raise CapabilityError("Simulated results are excluded from ASR benchmarking")
    return {
        "wer": wer(reference, result.raw_text).as_dict(),
        "cer": cer(reference, result.raw_text).as_dict(),
    }
