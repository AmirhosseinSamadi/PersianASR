"""Versioned Studio transcript/draft boundary, separate from legacy stored records."""

import json

from persianasr.errors import CapabilityError
from persianasr.exporters import render
from persianasr.schemas import Segment, TranscriptionResult
from persianasr.studio_storage import StudioRequestError, utc_now
from persianasr.transcript import RegionDraft, Transcript


def read_transcript(state, identifier):
    job = state.get(identifier)
    path = state.store.path(identifier, "transcript.v1.json")
    if job["status"] != "done" or not path.exists():
        return None
    try:
        value = Transcript.model_validate_json(state.store.read(path))
        result = job["result"]
        if (
            str(value.result_id) != result["job_id"]
            or value.raw_text != result["raw_text"]
            or value.frames != result["audio"]["frames"]
            or value.sample_rate != result["audio"]["sample_rate"]
            or value.model.model_dump(mode="json") != result["model"]
        ):
            raise ValueError("Transcript identity differs from original result")
        return value
    except (ValueError, OSError) as exc:
        raise StudioRequestError(
            409, "Transcript sidecar unreadable; original result preserved"
        ) from exc


def require_transcript(state, identifier):
    value = read_transcript(state, identifier)
    if value is None:
        raise StudioRequestError(404, "Versioned transcript unavailable for this job")
    return value


def check_edits(transcript, text, edits):
    if edits is not None:
        if set(edits) != {r.id for r in transcript.regions}:
            raise StudioRequestError(400, "Region edits require every original region identity")
        if "".join(edits[r.id] for r in transcript.regions) != text:
            raise StudioRequestError(400, "Region edits must cover the complete edited text")


def region_draft(state, identifier):
    transcript = require_transcript(state, identifier)
    # An older application may write its own draft during rollback. Preserve both
    # independent files and require explicit review instead of picking a winner.
    if state.store.path(identifier, "draft.json").exists():
        raise StudioRequestError(
            409, "Legacy draft exists; preserve both versions and review before region editing"
        )
    path = state.store.path(identifier, "region-draft.v1.json")
    if not path.exists():
        return {"text": None, "revision": 0, "updated_at": None, "region_texts": None}
    try:
        draft = RegionDraft.model_validate_json(state.store.read(path))
        if draft.transcript_id != transcript.result_id:
            raise ValueError("Draft transcript identity mismatch")
        check_edits(transcript, draft.text, draft.region_texts)
        return draft.model_dump(mode="json")
    except (ValueError, OSError) as exc:
        raise StudioRequestError(409, "Region draft unreadable; original file preserved") from exc


def save_region_draft(state, identifier, value):
    with state.lock:
        transcript = require_transcript(state, identifier)
        old = region_draft(state, identifier)
        if value.revision != old["revision"]:
            raise StudioRequestError(409, "Draft changed in another tab; reload saved draft")
        if len(value.text) > state.store.limits.max_draft_characters:
            raise StudioRequestError(413, "Draft exceeds configured text limit")
        check_edits(transcript, value.text, value.region_texts)
        draft = RegionDraft(
            text=value.text,
            revision=value.revision + 1,
            title=value.title if "title" in value.model_fields_set else old.get("title"),
            region_texts=value.region_texts,
            transcript_id=transcript.result_id,
            updated_at=utc_now(),
        )
        state.store.write(
            state.store.path(identifier, "region-draft.v1.json"), draft.model_dump(mode="json")
        )
        return draft.model_dump(mode="json")


def subtitles(state, identifier, kind):
    transcript = require_transcript(state, identifier)
    saved = region_draft(state, identifier)
    if not transcript.alignment_complete:
        raise StudioRequestError(
            409, "Complete subtitles unavailable: some recognized text has no validated timing"
        )
    edits = saved.get("region_texts")
    if edits is None and saved["text"] not in (None, transcript.raw_text):
        raise StudioRequestError(409, "Whole-text edits have no verified region alignment")
    check_edits(transcript, saved["text"], edits)
    segments = []
    for region in transcript.regions:
        text = edits[region.id] if edits is not None else region.text
        if region.alignment != "aligned":
            if text.strip():
                raise StudioRequestError(409, "Untimed region cannot supply subtitle text")
            continue
        segments.append(
            Segment(
                start=region.start,
                end=region.end,
                raw_text=region.text,
                display_text=region.text,
                edited_text=text if edits is not None else None,
            )
        )
    original = TranscriptionResult.model_validate_json(json.dumps(state.get(identifier)["result"]))
    projection = original.model_copy(
        update={
            "segments": tuple(segments),
            "display_text": transcript.raw_text,
            "edited_text": saved["text"] if edits is not None else None,
            "warnings": (),
        }
    )
    try:
        data = render(projection, kind, edited=edits is not None).encode("utf-8")
    except CapabilityError as exc:
        raise StudioRequestError(409, str(exc)) from exc
    if len(data) > state.store.limits.max_export_bytes:
        raise StudioRequestError(413, "Subtitle export exceeds byte limit")
    return data
