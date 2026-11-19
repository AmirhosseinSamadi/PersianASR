"""Lossless, opt-in file transcript sidecar. Legacy recognition contracts stay unchanged."""

from math import isfinite
from typing import Literal
from unicodedata import combining, normalize
from uuid import UUID, uuid5

from pydantic import Field, model_validator

from persianasr.schemas import Contract, ModelInfo, ProcessingInfo, TranscriptionResult

Issue = Literal[
    "missing_timestamps",
    "invalid_interval",
    "nonfinite_timestamp",
    "out_of_range",
    "overlap",
    "temporal_order",
    "ambiguous_text",
    "unmapped_text",
    "separator",
]


def utf16(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


class Candidate(Contract):
    text: str
    start: float | None = None
    end: float | None = None
    issues: tuple[Issue, ...] = ()

    @classmethod
    def capture(cls, text, start=None, end=None):
        issues = []
        values = []
        for value in (start, end):
            if value is None:
                issues.append("missing_timestamps")
                values.append(None)
            elif isinstance(value, bool) or not isinstance(value, (int, float)):
                issues.append("invalid_interval")
                values.append(None)
            elif not isfinite(value):
                issues.append("nonfinite_timestamp")
                values.append(None)
            else:
                values.append(float(value))
        return cls(text=text, start=values[0], end=values[1], issues=tuple(dict.fromkeys(issues)))


class Region(Contract):
    id: str
    raw_start: int = Field(ge=0)
    raw_end: int = Field(gt=0)
    utf16_start: int = Field(ge=0)
    utf16_end: int = Field(gt=0)
    text: str
    start: float | None = None
    end: float | None = None
    alignment: Literal["aligned", "unaligned"]
    issues: tuple[Issue, ...] = ()
    source_chunk: int = Field(ge=0)
    speaker_id: None = None


class SourceChunk(Contract):
    index: int = Field(ge=0)
    start_frame: int = Field(ge=0)
    end_frame: int = Field(gt=0)
    result_id: UUID
    model: ModelInfo
    processing: ProcessingInfo


class Transcript(Contract):
    schema_version: Literal["persianasr-transcript-1.0"] = "persianasr-transcript-1.0"
    result_id: UUID
    offset_unit: Literal["unicode-code-point"] = "unicode-code-point"
    raw_text: str
    model: ModelInfo
    processing: ProcessingInfo
    duration_seconds: float = Field(gt=0)
    sample_rate: int = Field(gt=0)
    frames: int = Field(gt=0)
    alignment_complete: bool
    regions: tuple[Region, ...]
    sources: tuple[SourceChunk, ...]

    @model_validator(mode="after")
    def invariants(self):
        if abs(self.duration_seconds - self.frames / self.sample_rate) > 1e-6:
            raise ValueError("Transcript duration differs from source frames")
        frame = 0
        for i, source in enumerate(self.sources):
            if (
                source.index != i
                or source.start_frame != frame
                or source.end_frame <= frame
                or source.model != self.model
            ):
                raise ValueError("Sources must cover source frames in order")
            frame = source.end_frame
        if frame != self.frames:
            raise ValueError("Incomplete source references")
        cursor, units, previous, last_source = 0, 0, 0.0, 0
        ids = set()
        for region in self.regions:
            if (
                region.id in ids
                or region.id != region_id(self.result_id, region.raw_start, region.raw_end)
                or region.raw_start != cursor
                or region.raw_end <= cursor
                or region.text != self.raw_text[cursor : region.raw_end]
                or region.utf16_start != units
                or region.utf16_end != units + utf16(region.text)
            ):
                raise ValueError(
                    "Regions must partition exact raw text once with stable identities"
                )
            ids.add(region.id)
            cursor = region.raw_end
            units = region.utf16_end
            if not last_source <= region.source_chunk < len(self.sources):
                raise ValueError("Invalid or unordered region source reference")
            last_source = region.source_chunk
            if region.alignment == "aligned":
                source = self.sources[region.source_chunk]
                if (
                    region.start is None
                    or region.end is None
                    or region.issues
                    or not source.start_frame / self.sample_rate
                    <= region.start
                    < region.end
                    <= source.end_frame / self.sample_rate
                    or region.start < previous
                ):
                    raise ValueError("Unsafe aligned interval")
                previous = region.end
            elif region.start is not None or region.end is not None or not region.issues:
                raise ValueError("Unaligned regions require null timestamps and issue codes")
        if cursor != len(self.raw_text):
            raise ValueError("Regions omit recognized text")
        complete = all(r.alignment == "aligned" or not r.text.strip() for r in self.regions)
        if self.alignment_complete != complete:
            raise ValueError("Incorrect alignment completeness")
        return self


class RegionDraftWrite(Contract):
    text: str = Field(max_length=1000000)
    revision: int = Field(ge=0)
    title: str | None = Field(default=None, max_length=200)
    region_texts: dict[str, str] | None = None


class RegionDraft(RegionDraftWrite):
    schema_version: Literal["persianasr-region-draft-1.0"] = "persianasr-region-draft-1.0"
    transcript_id: UUID
    updated_at: str


def region_id(result_id, start, end):
    return "r-" + uuid5(result_id, f"{start}:{end}").hex


def _comparison(text):
    # NFC clusters preserve source offsets through composed/decomposed spellings.
    # Only orthographic Arabic/Persian variants and whitespace are folded. No
    # punctuation/ZWNJ removal, fuzzy matching or position inferred from timing.
    clusters = []
    for i, char in enumerate(text):
        if combining(char) and clusters:
            clusters[-1][1] += char
            clusters[-1][2] = i + 1
        else:
            clusters.append([i, char, i + 1])
    chars, spans = [], []
    for start, cluster, end in clusters:
        for char in normalize("NFC", cluster).translate(str.maketrans("يك", "یک")):
            if not char.isspace():
                chars.append(char)
                spans.append((start, end))
    return "".join(chars), spans


def build_transcript(result: TranscriptionResult, candidates=None) -> Transcript:
    raw = result.raw_text
    if candidates is None:
        uncertain = any(
            "segment alignment" in w.lower()
            or (
                ("timing" in w.lower() or "timestamp" in w.lower())
                and any(x in w.lower() for x in ("uncertain", "invalid", "missing", "incomplete"))
            )
            for w in result.warnings
        )
        candidates = tuple(
            Candidate.capture(
                s.raw_text, None if uncertain else s.start, None if uncertain else s.end
            )
            for s in result.segments
        )
    candidates = tuple(candidates)
    target, spans = _comparison(raw)
    needles = [_comparison(c.text)[0] for c in candidates]
    exact = "".join(needles) == target
    mapped, offset = [], 0
    for c, needle in zip(candidates, needles, strict=True):
        if not needle:
            continue
        if exact:
            at = offset
            offset += len(needle)
        else:
            at = target.find(needle)
            if at < 0 or target.find(needle, at + 1) >= 0:
                continue
        end = at + len(needle)
        # Never split a normalized grapheme cluster between two candidates.
        if (at and spans[at] == spans[at - 1]) or (
            end < len(spans) and spans[end] == spans[end - 1]
        ):
            continue
        mapped.append([spans[at][0], spans[end - 1][1], c, set(c.issues)])
    # Text mapping must agree with model output order; ambiguous participants lose
    # timing without moving or removing any recognized characters.
    for i, a in enumerate(mapped):
        for b in mapped[i + 1 :]:
            if a[1] > b[0]:
                a[3].add("ambiguous_text")
                b[3].add("ambiguous_text")
    for a in mapped:
        c, issues = a[2:]
        if c.start is None or c.end is None:
            issues.add("missing_timestamps")
        elif c.end <= c.start:
            issues.add("invalid_interval")
        elif c.start < 0 or c.end > result.audio.duration_seconds:
            issues.add("out_of_range")
    safe = [a for a in mapped if not a[3]]
    for i, a in enumerate(safe):
        for b in safe[i + 1 :]:
            if a[2].start > b[2].start:
                a[3].add("temporal_order")
                b[3].add("temporal_order")
            if max(a[2].start, b[2].start) < min(a[2].end, b[2].end):
                a[3].add("overlap")
                b[3].add("overlap")
    # Unique, nonoverlapping source spans only. Ambiguous mapping is represented
    # by the original raw gap, never by duplicate guessed matches.
    kept = []
    for a in sorted(mapped, key=lambda a: a[0]):
        if "ambiguous_text" not in a[3]:
            kept.append(a)
    parts, cursor = [], 0
    for start, end, c, issues in kept:
        if start < cursor:
            continue
        if start > cursor and raw[cursor:start].strip():
            parts.append((cursor, start, None, None, ("unmapped_text",)))
            cursor = start
        parts.append(
            (
                cursor,
                end,
                c.start if not issues else None,
                c.end if not issues else None,
                tuple(sorted(issues)),
            )
        )
        cursor = end
    if cursor < len(raw):
        if parts and not raw[cursor:].strip():
            a, b, s, e, issues = parts[-1]
            parts[-1] = (a, len(raw), s, e, issues)
        else:
            parts.append(
                (
                    cursor,
                    len(raw),
                    None,
                    None,
                    ("ambiguous_text" if not exact and candidates else "unmapped_text",),
                )
            )
    regions = tuple(
        Region(
            id=region_id(result.job_id, a, b),
            raw_start=a,
            raw_end=b,
            utf16_start=utf16(raw[:a]),
            utf16_end=utf16(raw[:b]),
            text=raw[a:b],
            start=s,
            end=e,
            alignment="unaligned" if issues else "aligned",
            issues=issues,
            source_chunk=0,
        )
        for a, b, s, e, issues in parts
    )
    return Transcript(
        result_id=result.job_id,
        raw_text=raw,
        model=result.model,
        processing=result.processing,
        duration_seconds=result.audio.duration_seconds,
        sample_rate=result.audio.sample_rate,
        frames=result.audio.frames,
        regions=regions,
        sources=(
            SourceChunk(
                index=0,
                start_frame=0,
                end_frame=result.audio.frames,
                result_id=result.job_id,
                model=result.model,
                processing=result.processing,
            ),
        ),
        alignment_complete=all(r.alignment == "aligned" or not r.text.strip() for r in regions),
    )


def merge_transcripts(result, chunks, transcripts):
    from persianasr.pipeline.long_audio import _global_time

    regions, sources, cursor, units = [], [], 0, 0
    for chunk, transcript in zip(chunks, transcripts, strict=True):
        if chunk.index and transcript.raw_text and cursor:
            # The merger's literal newline has no spoken content. Keep it with
            # the preceding raw slice instead of creating an empty editor row.
            previous = regions[-1]
            regions[-1] = previous.model_copy(
                update={
                    "id": region_id(result.job_id, previous.raw_start, cursor + 1),
                    "raw_end": cursor + 1,
                    "utf16_end": units + 1,
                    "text": previous.text + "\n",
                }
            )
            cursor += 1
            units += 1
        for region in transcript.regions:
            a, b = cursor + region.raw_start, cursor + region.raw_end
            regions.append(
                region.model_copy(
                    update={
                        "id": region_id(result.job_id, a, b),
                        "raw_start": a,
                        "raw_end": b,
                        "utf16_start": units + region.utf16_start,
                        "utf16_end": units + region.utf16_end,
                        "source_chunk": chunk.index,
                        "start": None
                        if region.start is None
                        else _global_time(
                            region.start,
                            chunk.start_frame,
                            chunk.end_frame,
                            result.audio.sample_rate,
                        ),
                        "end": None
                        if region.end is None
                        else _global_time(
                            region.end, chunk.start_frame, chunk.end_frame, result.audio.sample_rate
                        ),
                    }
                )
            )
        cursor += len(transcript.raw_text)
        units += utf16(transcript.raw_text)
        sources.append(
            SourceChunk(
                index=chunk.index,
                start_frame=chunk.start_frame,
                end_frame=chunk.end_frame,
                result_id=chunk.local_result.job_id,
                model=chunk.local_result.model,
                processing=chunk.local_result.processing,
            )
        )
    return Transcript(
        result_id=result.job_id,
        raw_text=result.raw_text,
        model=result.model,
        processing=result.processing,
        duration_seconds=result.audio.duration_seconds,
        sample_rate=result.audio.sample_rate,
        frames=result.audio.frames,
        regions=tuple(regions),
        sources=tuple(sources),
        alignment_complete=all(r.alignment == "aligned" or not r.text.strip() for r in regions),
    )
