"""Unicode TXT/JSON/SRT exports, preserving raw and edited text separately."""

from pathlib import Path
from typing import Literal

from persianasr.errors import CapabilityError
from persianasr.schemas import TranscriptionResult


def srt_timestamp(seconds: float) -> str:
    milliseconds = int(seconds * 1000 + 0.5)
    hours, remainder = divmod(milliseconds, 3600000)
    minutes, remainder = divmod(remainder, 60000)
    whole_seconds, fraction = divmod(remainder, 1000)
    return f"{hours:02}:{minutes:02}:{whole_seconds:02},{fraction:03}"


def render(
    result: TranscriptionResult, kind: Literal["txt", "json", "srt"], *, edited: bool = False
) -> str:
    if kind == "json":
        return result.model_dump_json(indent=2) + "\n"
    if kind == "txt":
        content = result.display_text
        if edited and result.edited_text is not None:
            content = result.edited_text
        label = "[SIMULATED — NOT SPEECH RECOGNITION]\n" if result.model.simulated else ""
        return label + content + "\n"
    if kind != "srt":
        raise ValueError("Unsupported export format")
    if not result.capabilities.segment_timestamps:
        raise CapabilityError("SRT requires backend segment timestamp support")
    if not result.segments and result.raw_text:
        raise CapabilityError("SRT requires timestamped segments; none were returned")
    if (
        edited
        and result.edited_text is not None
        and not any(segment.edited_text is not None for segment in result.segments)
    ):
        raise CapabilityError("SRT needs segment-level edits; whole-text edits cannot be aligned")
    blocks = []
    for segment in result.segments:
        text = segment.display_text
        if edited and segment.edited_text is not None:
            text = segment.edited_text
        text = " ".join(text.split())
        if not text:
            continue
        # Avoid invented timing when sub-millisecond intervals round to zero length.
        start, end = srt_timestamp(segment.start), srt_timestamp(segment.end)
        if start == end:
            raise CapabilityError("Segment interval is too short for SRT millisecond precision")
        if result.model.simulated:
            text = "[SIMULATED] " + text
        blocks.append(f"{len(blocks) + 1}\n{start} --> {end}\n{text}\n")
    return "\n".join(blocks)


def write_exports(
    result: TranscriptionResult, directory: Path, formats: tuple[str, ...] = ("txt", "json", "srt")
) -> tuple[Path, ...]:
    # Render everything before writing, so unsupported formats cannot cause partial output.
    rendered = {kind: render(result, kind) for kind in formats}
    directory.mkdir(parents=True, exist_ok=True)
    paths = []
    for kind, content in rendered.items():
        path = directory / f"{result.job_id}.{kind}"
        with path.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
        paths.append(path)
    return tuple(paths)
