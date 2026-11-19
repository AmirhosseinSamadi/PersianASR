"""Studio checkpoint recovery views and explicit, fully validated retry admission."""

from uuid import UUID

from persianasr.audio import decode, pcm_sha256
from persianasr.checkpoints import (
    DIRECTORY,
    Journal,
    PartialResult,
    RetrySource,
    identity,
    manifest,
    partial_chunks,
    read,
    scan,
)
from persianasr.studio_storage import StudioRequestError, linked


def configured_identity(state, job_id, audio=None, config=None, execution=None):
    job = state.get(job_id)
    execution = state.file_execution(job_id) if execution is None else execution
    if config is None:
        config = state.file_config
        if execution and execution.requested:
            from persianasr.profiles import execution_fingerprint, profile, profile_config

            if execution.requested != profile(
                execution.requested.id
            ) or execution.fingerprint != execution_fingerprint(config, execution.requested.id):
                raise ValueError(
                    "Execution profile/configuration changed; checkpoint reuse refused"
                )
            config = profile_config(config, execution.requested.id)
        if job["backend"] == "mock":
            config = config.model_copy(
                update={"inference": config.inference.model_copy(update={"beam_size": None})}
            )
    if audio is None:
        audio = decode(state.store.path(job_id, "input.wav"), config.audio)
    if execution and execution.requested:
        from persianasr.backends.accelerated import FasterWhisperBackend
        from persianasr.backends.whisper import WhisperBackend

        backend = (
            WhisperBackend(config.whisper)
            if execution.requested.backend == "transformers"
            else FasterWhisperBackend(config.faster_whisper)
        )
        model = backend.model_info()
    else:
        model = state.registry.model_info(job["backend"])
    return identity(audio, job["backend"], config, model, execution), audio


def prepare(state, job_id, audio, config, execution):
    expected, _ = configured_identity(state, job_id, audio, config, execution)

    def activity(index, phase):
        with state.lock:
            state.chunk_activity[job_id] = {"index": index, "phase": phase}

    journal = Journal(
        state.store,
        job_id,
        expected,
        parent_job_id=state.get(job_id)["retry_of"],
        activity=activity,
    )
    pointer = state.store.path(job_id, "checkpoint-source.v1.json")
    if pointer.exists():
        source = read(state.store, pointer, RetrySource)
        if (
            str(source.job_id) != state.get(job_id)["retry_of"]
            or source.identity_sha256 != journal.header.identity_sha256
        ):
            raise ValueError("Retry checkpoint source identity changed; no reuse permitted")
        journal.import_source(str(source.job_id), audio, lambda: state.check_cancelled(job_id))
    state.update(job_id, completed_chunks=len(journal.entries), total_chunks=len(expected.plan))
    return journal


def validate_reuse(state, job_id):
    header = manifest(state.store, job_id)
    if header is None:
        return None
    expected, audio = configured_identity(state, job_id)
    if expected != header.identity:
        before = header.identity.model_dump(mode="json")
        now = expected.model_dump(mode="json")
        changed = [key for key in now if now[key] != before[key]]
        raise ValueError("Checkpoint identity changed: " + ", ".join(changed) + "; reuse refused")
    if header.identity.required_device is None:
        raise ValueError(
            "Automatic/fallback execution cannot be resumed; submit a new explicit job"
        )
    entries, invalid, _ = scan(state.store, job_id, header, audio)
    if invalid:
        raise ValueError(
            "Corrupt committed checkpoint blocks reuse; indices: "
            + ", ".join(str(item["index"]) for item in invalid)
            + "; files preserved"
        )
    return header


def summary(state, job_id):
    directory = state.store.path(job_id, DIRECTORY)
    if not directory.exists():
        return None
    try:
        signature = []
        for i, p in enumerate(directory.iterdir()):
            if i >= 20010:
                raise ValueError("Checkpoint directory scan limit exceeded")
            if linked(p):
                raise ValueError("Linked checkpoint artifacts are forbidden")
            try:
                s = p.stat()
            except FileNotFoundError:
                continue
            signature.append((p.name, s.st_size, s.st_mtime_ns))
        key = tuple(sorted(signature))
        cached = state.checkpoint_views.get(job_id)
        if cached and cached[0] == key:
            facts = dict(cached[1])
        else:
            header = manifest(state.store, job_id)
            if header is None:
                raise ValueError("Checkpoint manifest unavailable; files preserved")
            entries, invalid, temporary = scan(state.store, job_id, header)
            facts = {
                "schema_version": "studio-checkpoint-view-1.0",
                "available": True,
                "identity_sha256": header.identity_sha256,
                "total_chunks": len(header.identity.plan),
                "durable_chunks": len(entries),
                "reused_chunks": sum(
                    str(e.payload.origin_job_id) != job_id for e in entries.values()
                ),
                "completed": [
                    r.model_dump(mode="json") for r in header.identity.plan if r.index in entries
                ],
                "missing": [
                    r.model_dump(mode="json")
                    for r in header.identity.plan
                    if r.index not in entries
                ],
                "invalid": invalid,
                "temporary_files": temporary,
                "blocker": "corrupt_checkpoint" if invalid else None,
                "compatibility": "requires_full_validation_before_retry",
            }
            state.checkpoint_views[job_id] = (key, dict(facts))
        facts["activity"] = state.chunk_activity.get(job_id)
        return facts
    except (ValueError, OSError, StudioRequestError) as exc:
        return {
            "schema_version": "studio-checkpoint-view-1.0",
            "available": True,
            "durable_chunks": 0,
            "blocker": str(exc),
            "activity": state.chunk_activity.get(job_id),
        }


def partial(state, job_id):
    job = state.get(job_id)
    if job["status"] == "done":
        raise StudioRequestError(409, "Completed jobs use the complete transcript endpoint")
    header = manifest(state.store, job_id)
    if header is None:
        raise StudioRequestError(404, "No checkpointed partial result is available")
    verified = False
    source = None
    try:
        import json

        from persianasr.config import AppConfig

        limits = AppConfig.model_validate_json(json.dumps(header.identity.configuration)).audio
        source = decode(state.store.path(job_id, "input.wav"), limits)
        verified = (
            pcm_sha256(source) == header.identity.source_pcm_sha256
            and source.metadata == header.identity.audio
        )
    except Exception:
        pass
    entries, invalid, _ = scan(state.store, job_id, header, source if verified else None)
    value = PartialResult(
        job_id=UUID(job_id),
        status=job["status"],
        identity_sha256=header.identity_sha256,
        audio=header.identity.audio,
        source_verified=verified,
        completed=tuple(r for r in header.identity.plan if r.index in entries),
        missing=tuple(r for r in header.identity.plan if r.index not in entries),
        invalid=tuple(invalid),
        chunks=partial_chunks(header, entries),
        error=job["error"],
    )
    data = value.model_dump_json().encode("utf-8")
    if len(data) > state.store.limits.max_export_bytes:
        raise StudioRequestError(
            413, "Partial result exceeds export byte limit; committed checkpoints remain intact"
        )
    return value
