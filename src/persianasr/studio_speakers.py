"""Opt-in Studio speaker worker and evidence-bound history."""

import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path
from threading import Event
from uuid import UUID, uuid4

from pydantic import TypeAdapter

from persianasr.audio import DecodedAudio, decode
from persianasr.audio.waveform import to_mono_float32
from persianasr.meeting_intelligence import SourceIdentity
from persianasr.meeting_resources import MIN_AVAILABLE_RAM, ResourceSampler, available_ram
from persianasr.speaker_attribution import (
    AudioSource,
    Digest,
    History,
    NativeRun,
    SpeakerWrite,
    Track,
    Turn,
    append,
    attribute,
    digest,
    metrics,
    new_event,
    project,
    turn_order,
)
from persianasr.studio_intelligence import _current
from persianasr.studio_meeting_service import release_asr, require_analysis_slot
from persianasr.studio_storage import StudioRequestError, utc_now

PCM_SETTINGS = digest(
    {
        "window_shift_ratio": 0.1,
        "min_duration_on": 0.3,
        "min_duration_off": 0.5,
        "cluster_threshold": 0.5,
        "num_threads": 2,
        "projection": "pcm-edges-v1",
    }
)


def projection(run, turns, current, manual, data):
    def rows(pcm):
        return {
            r.id: attribute(turns, r, run.audio.sample_rate, run.audio.frame_count, manual, pcm=pcm)
            for r in current.regions
        }

    if run.settings_digest != PCM_SETTINGS:
        return rows(None)
    with wave.open(io.BytesIO(data), "rb") as wav:
        if (wav.getframerate(), wav.getnframes(), wav.getnchannels(), wav.getsampwidth()) != (
            run.audio.sample_rate,
            run.audio.frame_count,
            run.audio.channels,
            run.audio.sample_width_bytes,
        ):
            raise ValueError("Alignment audio geometry changed")
        return rows(wav)


ARTIFACTS = {
    "segmentation-fp32.onnx": "220ad67ca923bef2fa91f2390c786097bf305bceb5e261d4af67b38e938e1079",
    "wespeaker_en_voxceleb_resnet34_LM.onnx": (
        "ce2c5db3fb2c438f1d58de35577c951bc27ea0d41ef74968de4a480a1a59e39b"
    ),
}
PILOT_SECONDS = 3600


def normalize_blocks(audio, target, cancel):
    """Whole-second boundaries preserve rational resampling phase. Trim filter margins."""
    meta = audio.metadata
    rate = meta.sample_rate
    stride = meta.channels * meta.sample_width_bytes
    with wave.open(str(target), "wb") as stream:
        stream.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        for start in range(0, meta.frames, rate * 10):
            if cancel.is_set() or (available_ram() or 0) < MIN_AVAILABLE_RAM:
                raise RuntimeError("Speaker conversion cancelled or insufficient RAM")
            end = min(start + rate * 10, meta.frames)
            lo, hi = max(0, start - rate), min(meta.frames, end + rate)
            block = DecodedAudio(meta, audio.pcm[lo * stride : hi * stride])
            left = (start - lo) * 16000 // rate
            right = ((end - lo) * 16000 + rate - 1) // rate
            samples = to_mono_float32(block)[left:right].clip(-1, 32767 / 32768)
            stream.writeframesraw((samples * 32768).astype("<i2").tobytes())


def speaker_budget(seconds):
    if not 0 < seconds <= PILOT_SECONDS:
        raise ValueError("Outside supported speaker duration")
    # Native float input, vector conversion and clustering workspace.
    return MIN_AVAILABLE_RAM + 320 * 1024**2 + int(seconds * 16000 * 16)


def audio_digest(data):
    return hashlib.sha256(data).hexdigest()


def runtime_bundle():
    location = os.environ.get("PERSIANASR_SPEAKER_BUNDLE")
    return Path(location).resolve() if location else None


def frame(seconds, source):
    result = round(seconds * source.sample_rate)
    if not -1 <= result <= source.frame_count + 1:
        raise ValueError("Native timestamp outside authorized source")
    return min(source.frame_count, max(0, result))


def tracks_and_turns(rows, run_id, source):
    if len(rows) > 16000:
        raise ValueError("Too many native turns")
    tracks = {}
    turns = []
    for row in rows:
        cluster = row["speaker"]
        if type(cluster) is not int or cluster < 0:
            raise ValueError("Invalid native cluster")
        if cluster not in tracks:
            tracks[cluster] = Track(id=uuid4(), ordinal=len(tracks) + 1)
        turns.append(
            Turn(
                id=uuid4(),
                speaker_id=tracks[cluster].id,
                start_frame=frame(row["start"], source),
                end_frame=frame(row["end"], source),
                origin="model",
                event_id=run_id,
            )
        )
    return tuple(tracks.values()), tuple(sorted(turns, key=turn_order))


class SpeakerService:
    def __init__(self, state):
        self.state = state
        self.bundle = runtime_bundle()
        self.tasks = {}
        self.cancellation = Event()

    def path(self, job):
        return self.state.store.path(job, "speaker-history.v1.json")

    def history(self, job):
        self.state.get(job)
        path = self.path(job)
        if not path.exists():
            return History(job_id=UUID(job))
        try:
            history = History.model_validate_json(self.state.store.read(path))
            if str(history.job_id) != job:
                raise ValueError("Speaker history belongs to another job")
            return history
        except (ValueError, OSError) as exc:
            raise StudioRequestError(
                409, "Speaker history is unreadable; original bytes preserved"
            ) from exc

    def source(self, job):
        stored = self.state.get(job)
        if stored["status"] != "done" or stored["result"]["model"]["simulated"]:
            raise StudioRequestError(409, "Speaker analysis requires a completed native job")
        receipt = self.state.store.path(job, "speaker-audio-receipt.v1.json")
        if not receipt.exists():
            raise StudioRequestError(409, "Retained WAV has no speaker intake receipt")
        raw = json.loads(self.state.store.read(receipt))
        if (
            raw.get("schema_version") != "studio-speaker-audio-receipt-1.0"
            or raw.get("job_id") != job
        ):
            raise StudioRequestError(409, "Invalid speaker intake receipt")
        sha = TypeAdapter(Digest).validate_python(raw.get("audio_sha256"))
        audio = stored["result"]["audio"]
        record = AudioSource(
            audio_sha256=sha,
            sample_rate=audio["sample_rate"],
            frame_count=audio["frames"],
            channels=audio["channels"],
            sample_width_bytes=audio["sample_width_bytes"],
            byte_length=audio["size_bytes"],
        )
        return record, _current(self.state, job)[1]

    def verified_audio(self, job, source):
        data = self.state.audio(job)
        if len(data) != source.byte_length or audio_digest(data) != source.audio_sha256:
            raise StudioRequestError(409, "Retained WAV bytes differ from speaker source")
        return data

    def status(self, job):
        self.state.get(job)
        with self.state.lock:
            return self.tasks.get(job, {"status": "idle", "enabled": self.bundle is not None})

    def start(self, job, count):
        if not self.bundle:
            raise StudioRequestError(503, "Offline speaker runtime is disabled")
        with self.state.lock:
            require_analysis_slot(self.state)
            source, snapshot = self.source(job)
            if source.frame_count / source.sample_rate > PILOT_SECONDS:
                raise StudioRequestError(409, "Outside supported speaker duration")
            number = len(self.history(job).revisions)
            self.state.analysis_busy = True
            self.cancellation = Event()
            attempt = str(uuid4())
            self.tasks[job] = {"status": "running", "phase": "preparing", "attempt": attempt}
            self.state.pool.submit(self.run, job, source, snapshot, count, number, attempt)
            return self.tasks[job].copy()

    def cancel(self, job):
        with self.state.lock:
            task = self.status(job)
            if task["status"] != "running":
                raise StudioRequestError(409, "No active speaker analysis for this job")
            self.cancellation.set()
            self.tasks[job] = {**task, "status": "cancelling"}
            return self.tasks[job].copy()

    def stage(self, job, phase):
        with self.state.lock:
            self.tasks[job] = {**self.tasks[job], "phase": phase}

    def run(self, job, source, snapshot, count, number, attempt):
        status = "failed"
        error = None
        try:
            release_asr(self.state)
            budget = speaker_budget(source.frame_count / source.sample_rate)
            if (available_ram() or 0) < budget or self.cancellation.is_set():
                raise RuntimeError("Speaker resource gate or cancellation")
            with tempfile.TemporaryDirectory(prefix="speaker-", dir=self.state.root) as scratch:
                folder = Path(scratch)
                original = folder / "source.wav"
                original.write_bytes(self.verified_audio(job, source))
                native_audio = folder / "mono.wav"
                audio = decode(original, self.state.config.audio)
                normalize_blocks(audio, native_audio, self.cancellation)
                del audio
                self.stage(job, "diarizing")
                value, resources = self.native(native_audio, count, folder)
            run_id = uuid4()
            tracks, turns = tracks_and_turns(value["turns"], run_id, source)
            run = NativeRun(
                id=run_id,
                artifacts=tuple(ARTIFACTS.values()),
                source=SourceIdentity.bind(snapshot),
                audio=source,
                original_transcript_fingerprint=snapshot.original_fingerprint,
                speaker_count_request=count,
                settings_digest=PCM_SETTINGS,
                tracks=tracks,
                turns=turns,
            )
            with self.state.lock:
                current, snap = self.source(job)
                history = self.history(job)
                if (
                    self.cancellation.is_set()
                    or current != source
                    or snap.fingerprint != snapshot.fingerprint
                    or len(history.revisions) != number
                ):
                    raise RuntimeError("Source or revision changed while processing")
                self.verified_audio(job, source)
                self.state.store.write(
                    self.path(job),
                    append(history, run, run.source, utc_now()).model_dump(mode="json"),
                )
                self.tasks[job]["metrics"] = resources
                status = "completed"
        except Exception as exc:
            error = type(exc).__name__
            if isinstance(exc, (RuntimeError, ValueError, StudioRequestError)):
                error = str(exc)
            if self.cancellation.is_set():
                status = "cancelled"
        finally:
            with self.state.lock:
                self.tasks[job] = {
                    **self.tasks[job],
                    "status": status,
                    "attempt": attempt,
                    "error": error,
                }
                self.state.analysis_busy = False

    def native(self, audio, count, scratch):
        with wave.open(str(audio), "rb") as wav:
            seconds = wav.getnframes() / wav.getframerate()
        if (available_ram() or 0) < speaker_budget(seconds):
            raise RuntimeError("Insufficient RAM for whole-recording speaker analysis")
        for name, expected in ARTIFACTS.items():
            with (self.bundle / name).open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                    raise RuntimeError("Speaker model hash mismatch")
        flag = scratch / "cancel"
        output = scratch / "result.jsonl"
        with output.open("w", encoding="utf-8") as log:
            args = [
                sys._base_executable,
                "-B",
                "-I",
                "-S",
                str(Path(__file__).with_name("speaker_native.py")),
                str(self.bundle),
                str(audio),
                str(count or -1),
                str(flag),
                "startup-test",
            ]
            if self.cancellation.is_set():
                raise RuntimeError("Cancelled")
            with subprocess.Popen(
                args,
                stdout=log,
                stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            ) as child:
                sampler = ResourceSampler(child.pid)
                grace = None
                deadline = time.monotonic() + max(120, 60 + seconds)
                breached = False
                try:
                    while child.poll() is None:
                        if sampler.ram_pressure or (available_ram() or 0) < MIN_AVAILABLE_RAM:
                            breached = True
                            child.kill()
                            break
                        if self.cancellation.is_set() and grace is None:
                            flag.touch()
                            grace = time.monotonic() + 2
                        if time.monotonic() >= (grace or deadline):
                            child.kill()
                            break
                        time.sleep(0.15)
                    child.wait()
                finally:
                    resources = sampler.close()
        if (
            breached
            or (resources["minimum_system_available_bytes"] or 0) < MIN_AVAILABLE_RAM
            or (resources["peak_gpu_mib"] is None or resources["peak_gpu_mib"] > 3584)
        ):
            raise RuntimeError("Speaker processing did not satisfy resource limits")
        if child.returncode or output.stat().st_size > 512 * 1024 or self.cancellation.is_set():
            raise RuntimeError("Speaker worker interrupted or failed")
        events = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
        final = events[-1]
        if final.get("phase") != "complete" or final.get("network_attempts"):
            raise RuntimeError("Speaker worker returned no valid local result")
        return final, resources

    def read(self, job, query=""):
        with self.state.lock:
            history = self.history(job)
            if query and not re.fullmatch(r"revision=[1-9][0-9]{0,2}", query):
                raise StudioRequestError(400, "Invalid speaker revision")
            number = int(query[9:]) if query else len(history.revisions)
            enabled = self.bundle is not None
            if not number and not query:
                eligible = False
                try:
                    audio, _ = self.source(job)
                    eligible = audio.frame_count / audio.sample_rate <= PILOT_SECONDS
                except (StudioRequestError, ValueError, OSError):
                    pass
                return {
                    "status": "unavailable",
                    "enabled": enabled,
                    "eligible": eligible,
                    "pilot_seconds": PILOT_SECONDS,
                    "task": self.status(job),
                }
            if number > len(history.revisions):
                raise StudioRequestError(404, "Speaker revision unavailable")
            rev = history.revisions[number - 1]
            run, tracks, turns, manual, reviewed = project(history, number)
            current = None
            try:
                source, current = self.source(job)
                if source != run.audio:
                    current = None
                else:
                    data = self.verified_audio(job, source)
            except (StudioRequestError, ValueError, OSError):
                current = None
            aligned = current is not None and current.fingerprint == rev.source.fingerprint
            support, voiced, overlap = metrics(turns, 0, run.audio.frame_count)
            scale = run.audio.sample_rate
            return {
                "status": "ready" if aligned else "stale",
                "enabled": enabled,
                "eligible": enabled and current is not None,
                "revision": rev.model_dump(mode="json"),
                "latest_revision": len(history.revisions),
                "reviewed": reviewed,
                "audio_bound": current is not None,
                "sample_rate": scale,
                "frame_count": run.audio.frame_count,
                "task": self.status(job),
                "current_source_fingerprint": current.fingerprint if current else None,
                "history": [record.model_dump(mode="json") for record in history.revisions],
                "tracks": [
                    {**t.model_dump(mode="json"), "seconds": support.get(t.id, 0) / scale}
                    for t in tracks.values()
                ],
                "turns": [turn.model_dump(mode="json") for turn in turns],
                "voiced_seconds": voiced / scale,
                "overlap_seconds": overlap / scale,
                "attribution": projection(run, turns, current, manual, data) if aligned else {},
            }

    def edit(self, job, body):
        write = SpeakerWrite.model_validate_json(body)
        with self.state.lock:
            history = self.history(job)
            if not history.revisions or len(history.revisions) != write.expected_revision:
                raise StudioRequestError(409, "Speaker revision changed")
            if self.status(job)["status"] in ("running", "cancelling"):
                raise StudioRequestError(409, "Speaker analysis is still active")
            rev = history.revisions[-1]
            run, *_ = project(history, rev.revision)
            audio, snap = self.source(job)
            if (
                audio != run.audio
                or audio.audio_sha256 != write.expected_audio_sha256
                or snap.fingerprint != write.expected_source_fingerprint
            ):
                raise StudioRequestError(409, "Speaker source changed")
            self.verified_audio(job, audio)
            requested = write.edit
            if requested.operation == "rebind":
                if (
                    snap.original_fingerprint != run.original_transcript_fingerprint
                    or snap.fingerprint == rev.source.fingerprint
                ):
                    raise StudioRequestError(409, "Cannot rebind speaker projection")
            elif snap.fingerprint != rev.source.fingerprint:
                raise StudioRequestError(409, "Speaker projection needs explicit rebinding")
            if requested.region and requested.region not in {r.id for r in snap.regions}:
                raise StudioRequestError(400, "Unknown region")
            saved = append(history, run, SourceIdentity.bind(snap), utc_now(), new_event(write))
            project(saved, len(saved.revisions))
            self.state.store.write(self.path(job), saved.model_dump(mode="json"))
            return self.read(job)

    def audio(self, job, query):
        if not re.fullmatch(r"revision=[1-9][0-9]{0,2}", query):
            raise StudioRequestError(400, "A speaker revision is required")
        with self.state.lock:
            history = self.history(job)
            number = int(query[9:])
            if not 1 <= number <= len(history.revisions):
                raise StudioRequestError(404, "Speaker revision unavailable")
            run, *_ = project(history, number)
            return self.verified_audio(job, run.audio)

    def experimental_context(self, job, source: SourceIdentity):
        """Return anonymous attribution only for the caller's exact current source."""
        view = self.read(job)
        if view["status"] != "ready" or view["revision"]["source"] != source.model_dump(
            mode="json"
        ):
            return None
        return {
            "speaker_revision": view["revision"]["revision"],
            "audio_sha256": view["revision"]["audio_sha256"],
            "source": view["revision"]["source"],
            "regions": {
                region: {
                    "state": row["state"],
                    "speaker_ids": row["speakers"],
                    "origin": row["origin"],
                }
                for region, row in view["attribution"].items()
            },
        }
