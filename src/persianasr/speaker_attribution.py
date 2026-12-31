"""Versioned speaker overlays for canonical regions and original PCM frames."""

import hashlib
import json
from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import Field, StringConstraints, model_validator

from persianasr.meeting_intelligence import SourceIdentity
from persianasr.schemas import Contract

Digest = Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]
RegionKey = Annotated[str, StringConstraints(pattern=r"^r-[a-f0-9]{32}$")]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class AudioSource(Contract):
    audio_sha256: Digest
    sample_rate: int = Field(gt=0)
    frame_count: int = Field(gt=0)
    channels: int = Field(gt=0)
    sample_width_bytes: int = Field(ge=1, le=4)
    byte_length: int = Field(gt=0)
    integrity_origin: Literal["verified_at_intake"] = "verified_at_intake"


class Track(Contract):
    id: UUID
    ordinal: int = Field(ge=1)
    label: Label | None = None
    merged_into: UUID | None = None


class Turn(Contract):
    id: UUID
    speaker_id: UUID | None
    start_frame: int = Field(ge=0)
    end_frame: int = Field(gt=0)
    origin: Literal["model", "human"]
    event_id: UUID

    @model_validator(mode="after")
    def interval(self):
        if self.start_frame >= self.end_frame:
            raise ValueError("Empty speaker interval")
        return self


class NativeRun(Contract):
    id: UUID
    engine: Literal["sherpa-onnx-2.0.4-cpu"] = "sherpa-onnx-2.0.4-cpu"
    artifacts: tuple[Digest, Digest]
    source: SourceIdentity
    audio: AudioSource
    original_transcript_fingerprint: Digest
    speaker_count_request: int | None = Field(default=None, ge=1, le=16)
    settings_digest: Digest
    tracks: tuple[Track, ...] = Field(max_length=128)
    turns: tuple[Turn, ...] = Field(max_length=16000)

    @model_validator(mode="after")
    def geometry(self):
        ids = {track.id for track in self.tracks}
        if len(ids) != len(self.tracks) or any(
            t.ordinal != i for i, t in enumerate(self.tracks, 1)
        ):
            raise ValueError("Invalid speaker tracks")
        if any(t.label or t.merged_into for t in self.tracks):
            raise ValueError("A model run must start anonymous")
        if len({t.id for t in self.turns}) != len(self.turns):
            raise ValueError("Duplicate turn")
        if any(
            turn.speaker_id not in ids
            or turn.end_frame > self.audio.frame_count
            or turn.origin != "model"
            or turn.event_id != self.id
            for turn in self.turns
        ) or list(self.turns) != sorted(self.turns, key=turn_order):
            raise ValueError("Invalid machine attribution")
        return self


class Edit(Contract):
    operation: Literal["rename", "reassign", "merge", "split", "mark_reviewed", "rebind"]
    speaker: UUID | None = None
    target: UUID | None = None
    turns: tuple[UUID, ...] = Field(default=(), max_length=16000)
    label: Label | None = None
    start_frame: int | None = Field(default=None, ge=0)
    end_frame: int | None = Field(default=None, gt=0)
    region: RegionKey | None = None
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=400)] | None = None


class Event(Contract):
    id: UUID
    edit: Edit
    created_track: UUID | None = None
    actor_label: Label | None = None


class Revision(Contract):
    revision: int = Field(ge=1)
    parent_revision: int = Field(ge=0)
    digest: Digest
    created_at: str
    base_run_id: UUID
    source: SourceIdentity
    audio_sha256: Digest
    event: Event | None = None


class History(Contract):
    schema_version: Literal["studio-speaker-history-1.0"] = "studio-speaker-history-1.0"
    job_id: UUID
    runs: tuple[NativeRun, ...] = Field(default=(), max_length=32)
    revisions: tuple[Revision, ...] = Field(default=(), max_length=256)

    @model_validator(mode="after")
    def chain(self):
        runs = {run.id: run for run in self.runs}
        if len(runs) != len(self.runs) or any(
            run.source.job_id != self.job_id for run in self.runs
        ):
            raise ValueError("Invalid source ownership")
        previous = None
        for index, rev in enumerate(self.revisions, 1):
            run = runs.get(rev.base_run_id)
            if (
                rev.revision != index
                or rev.parent_revision != index - 1
                or not run
                or rev.audio_sha256 != run.audio.audio_sha256
                or rev.source.job_id != self.job_id
                or rev.source.transcript_id != run.source.transcript_id
                or rev.digest != revision_digest(rev, previous.digest if previous else None, run)
                or (not rev.event and rev.source != run.source)
                or (
                    rev.event
                    and (
                        not previous
                        or previous.base_run_id != run.id
                        or (rev.event.edit.operation != "rebind" and previous.source != rev.source)
                    )
                )
            ):
                raise ValueError("Invalid speaker history chain")
            previous = rev
        if set(runs) != {rev.base_run_id for rev in self.revisions}:
            raise ValueError("Orphan speaker run")
        return self


class SpeakerWrite(Contract):
    expected_revision: int = Field(ge=1)
    expected_audio_sha256: Digest
    expected_source_fingerprint: Digest
    edit: Edit
    actor_label: Label | None = None


def digest(value):
    raw = json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    )
    return hashlib.sha256(raw.encode()).hexdigest()


def revision_digest(rev, parent, run):
    return digest(
        [
            parent,
            rev.model_dump(mode="json", exclude={"digest"}),
            digest(run.model_dump(mode="json")),
        ]
    )


def append(history, run, source, timestamp, event=None):
    previous = history.revisions[-1] if history.revisions else None
    number = len(history.revisions)
    revision = Revision(
        revision=number + 1,
        parent_revision=number,
        digest="0" * 64,
        source=source,
        base_run_id=run.id,
        audio_sha256=run.audio.audio_sha256,
        created_at=timestamp,
        event=event,
    )
    revision = revision.model_copy(
        update={"digest": revision_digest(revision, previous.digest if previous else None, run)}
    )
    runs = history.runs if event else (*history.runs, run)
    return History(job_id=history.job_id, runs=runs, revisions=(*history.revisions, revision))


def turn_order(turn):
    return (turn.start_frame, turn.end_frame, str(turn.id))


def overlap_pieces(turns, start, end):
    boundaries = {}
    for turn in turns:
        lo, hi = max(start, turn.start_frame), min(end, turn.end_frame)
        if turn.speaker_id is None or lo >= hi:
            continue
        boundaries.setdefault(lo, []).append((turn.speaker_id, 1))
        boundaries.setdefault(hi, []).append((turn.speaker_id, -1))
    clock = start
    active = {}
    for edge, changes in sorted(boundaries.items()):
        if edge > clock and active:
            yield edge - clock, tuple(active)
        for speaker, delta in changes:
            count = active.get(speaker, 0) + delta
            if count:
                active[speaker] = count
            else:
                del active[speaker]
        clock = edge


def metrics(turns, start, end):
    support = {}
    voiced = overlap = 0
    for width, ids in overlap_pieces(turns, start, end):
        voiced += width
        if len(ids) > 1:
            overlap += width
        for speaker in ids:
            support[speaker] = support.get(speaker, 0) + width
    return support, voiced, overlap


def unpadded_bounds(wav, start, end, rate):
    """Exclude only sustained exact digital silence at PCM edges, never internal gaps."""
    unit = wav.getsampwidth()
    stride = unit * wav.getnchannels()
    zero = b"\x80" if unit == 1 else b"\x00"
    count = min(end - start, 2 * rate)

    def padding(leading):
        size = 0
        while size < end - start:
            block = min(count, end - start - size)
            wav.setpos(start + size if leading else end - size - block)
            raw = wav.readframes(block)
            if len(raw) != block * stride:
                raise ValueError("Incomplete alignment audio")
            active = raw.lstrip(zero) if leading else raw.rstrip(zero)
            size += (len(raw) - len(active)) // stride
            if active:
                break
        return size if size >= rate / 10 else 0

    return start + padding(True), end - padding(False)


def attribute(turns, region, rate, frames, manual, *, pcm=None):
    if region.id in manual:
        speaker, event = manual[region.id]
        return {
            "state": "single" if speaker else "unknown",
            "speakers": [str(speaker)] if speaker else [],
            "origin": "human",
            "event_id": str(event),
            "coverage": None,
        }
    if region.start is None or region.end is None:
        return {"state": "unknown", "speakers": [], "origin": None, "coverage": None}
    start, end = round(region.start * rate), min(frames, round(region.end * rate))
    width = end - start
    support, voiced, overlap = metrics(turns, start, end)
    ranks = sorted(support, key=lambda actor: (-support[actor], str(actor)))
    state, ids = "unknown", []
    if width > 0 and overlap >= max(rate / 10, width / 10):
        state, ids = "overlap", ranks
    elif voiced and width > 0 and voiced >= 0.75 * width:
        first = support[ranks[0]]
        second = support[ranks[1]] if len(ranks) > 1 else 0
        state = (
            "single" if first >= 0.8 * voiced and first - second >= 0.2 * voiced else "ambiguous"
        )
        ids = ranks[:1] if state == "single" else ranks
    if pcm is not None and width > 0 and state != "overlap":
        # A second track (even a short interjection) rules out whole-text ownership.
        if len(ranks) > 1:
            state, ids = "ambiguous", ranks
        elif any(
            t.speaker_id is None and t.start_frame < end and start < t.end_frame for t in turns
        ):
            state, ids = "unknown", []
        elif ranks:
            lo, hi = unpadded_bounds(pcm, start, end, rate)
            if hi <= lo or voiced < width / 2:
                state, ids = "unknown", []
            elif lo != start or hi != end:
                # Recompute BOTH numerator and denominator on the same interval.
                _, active, _ = metrics(turns, lo, hi)
                if hi - lo >= rate * 0.3 and active >= 0.75 * (hi - lo):
                    state, ids = "single", ranks
                else:
                    state, ids = "unknown", []
    edited = any(t.origin == "human" and t.start_frame < end and start < t.end_frame for t in turns)
    return {
        "state": state,
        "speakers": [str(actor) for actor in ids],
        "origin": "human" if edited else "model",
        "coverage": voiced / width if width > 0 else None,
    }


def piece_id(turn, event, start, end):
    from uuid import uuid5

    return uuid5(event.id, f"{turn.id}:{start}:{end}")


def project(history, number):
    revision = history.revisions[number - 1]
    run = next(run for run in history.runs if run.id == revision.base_run_id)
    tracks = {track.id: track for track in run.tracks}
    turns = {turn.id: turn for turn in run.turns}
    region_edits = {}
    reviewed = False
    for rev in history.revisions[:number]:
        if rev.base_run_id != run.id or not rev.event:
            continue
        event = rev.event
        edit = event.edit
        action = edit.operation
        if action == "mark_reviewed":
            reviewed = True
            continue
        reviewed = False
        if action == "rebind":
            region_edits.clear()
            continue
        for actor in (edit.speaker, edit.target):
            if actor is not None and (actor not in tracks or tracks[actor].merged_into):
                raise ValueError("Unknown or retired speaker")
        if action == "rename":
            if not edit.speaker or not edit.label:
                raise ValueError("Missing speaker label")
            tracks[edit.speaker] = tracks[edit.speaker].model_copy(update={"label": edit.label})
            continue
        selected = set(edit.turns)
        target = edit.target
        if action == "merge":
            if not edit.speaker or not target or target == edit.speaker:
                raise ValueError("Invalid merge")
            selected = {t.id for t in turns.values() if t.speaker_id == edit.speaker}
            tracks[edit.speaker] = tracks[edit.speaker].model_copy(update={"merged_into": target})
            region_edits = {
                key: (target, event.id) if value[0] == edit.speaker else value
                for key, value in region_edits.items()
            }
        elif action == "split":
            if not edit.speaker or not selected or not event.created_track or len(tracks) >= 128:
                raise ValueError("Invalid split")
            target = event.created_track
            tracks[target] = Track(id=target, ordinal=len(tracks) + 1, label=edit.label)
        elif edit.region:
            if (
                selected
                or edit.start_frame is not None
                or edit.end_frame is not None
                or not edit.note
            ):
                raise ValueError("Region attribution requires an explicit note")
            region_edits[edit.region] = (target, event.id)
            continue
        if not selected or not selected <= turns.keys():
            raise ValueError("Unknown or empty turn selection")
        for turn_id in selected:
            turn = turns.pop(turn_id)
            lo = turn.start_frame if edit.start_frame is None else edit.start_frame
            hi = turn.end_frame if edit.end_frame is None else edit.end_frame
            if not turn.start_frame <= lo < hi <= turn.end_frame or (
                action == "split" and turn.speaker_id != edit.speaker
            ):
                raise ValueError("Invalid correction interval")
            for start, end, speaker in (
                (turn.start_frame, lo, turn.speaker_id),
                (lo, hi, target),
                (hi, turn.end_frame, turn.speaker_id),
            ):
                if start >= end:
                    continue
                identifier = (
                    turn.id
                    if start == turn.start_frame and end == turn.end_frame
                    else piece_id(turn, event, start, end)
                )
                turns[identifier] = Turn(
                    id=identifier,
                    speaker_id=speaker,
                    start_frame=start,
                    end_frame=end,
                    origin="human" if (start, end) == (lo, hi) else turn.origin,
                    event_id=event.id if (start, end) == (lo, hi) else turn.event_id,
                )
    return run, tracks, tuple(sorted(turns.values(), key=turn_order)), region_edits, reviewed


def new_event(write):
    return Event(
        id=uuid4(),
        edit=write.edit,
        actor_label=write.actor_label,
        created_track=uuid4() if write.edit.operation == "split" else None,
    )
