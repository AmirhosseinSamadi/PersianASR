"""One-worker Studio analysis admission, progress, cancellation and explicit opt-in."""

from threading import Event

from persianasr.meeting_local import LlamaMeetingProvider, LocalLLMConfig
from persianasr.studio_storage import StudioRequestError


def require_analysis_slot(state):
    """Check exclusive worker admission under the caller's Studio lock."""
    if state.closed or state.active is not None or state.analysis_busy:
        raise StudioRequestError(409, "Another ASR or meeting analysis is active")
    if state.streaming_service is not None:
        raise StudioRequestError(409, "Meeting analysis requires the file-only service")


def release_asr(state):
    """Unload ASR on the existing inference worker that owns the models."""
    for model in state.registry.list():
        if model["loaded"]:
            state.registry.unload(model["id"])


class MeetingService:
    def __init__(self, state, config):
        self.state = state
        self.config = config
        self.tasks = {}
        self.cancel = Event()

    def status(self, identifier):
        self.state.get(identifier)
        with self.state.lock:
            return dict(self.tasks.get(identifier, {"status": "idle"}))

    def start(self, identifier):
        from persianasr.studio_intelligence import protect_reviewed
        from persianasr.studio_meeting import prepare

        with self.state.lock:
            require_analysis_slot(self.state)
            source = prepare(self.state, identifier)
            from persianasr.studio_meeting import history

            saved = history(self.state, identifier)
            protect_reviewed(self.state, identifier)
            if saved.versions and saved.versions[-1].report.review_status == "reviewed":
                raise StudioRequestError(409, "Reviewed report is protected from regeneration")
            self.state.analysis_busy = True
            self.cancel = Event()
            self.tasks[identifier] = {
                "status": "queued",
                "model": self.config.model_id,
                "source_fingerprint": source.fingerprint,
            }
            self.state.pool.submit(self.run, identifier, source.fingerprint)
            return dict(self.tasks[identifier])

    def progress(self, identifier, status, **fields):
        with self.state.lock:
            self.tasks[identifier] = {**self.tasks[identifier], "status": status, **fields}

    def run(self, identifier, fingerprint):
        from persianasr.studio_meeting import generate, prepare

        provider = LlamaMeetingProvider(self.config, cancel=self.cancel)
        provider.progress = lambda **fields: self.progress(identifier, "running", **fields)
        try:
            self.progress(identifier, "running", stage="releasing_asr")
            release_asr(self.state)
            if self.cancel.is_set():
                raise StudioRequestError(409, "Meeting analysis cancelled")
            if prepare(self.state, identifier).fingerprint != fingerprint:
                raise StudioRequestError(
                    409, "Source changed while queued; reload before generation"
                )
            generate(self.state, identifier, provider=provider, _admitted=True)
            self.progress(
                identifier, "completed", stage="saved", metrics=getattr(provider, "metrics", {})
            )
        except Exception as exc:
            self.progress(
                identifier,
                "cancelled" if self.cancel.is_set() else "failed",
                error=getattr(exc, "message", str(exc)),
                stage="failed",
            )
        finally:
            with self.state.lock:
                self.state.analysis_busy = False

    def cancel_task(self, identifier):
        with self.state.lock:
            if self.tasks.get(identifier, {}).get("status") not in ("queued", "running"):
                raise StudioRequestError(409, "No active meeting analysis for this job")
            self.cancel.set()
            return {"status": "cancelling"}


def configured_service(state):
    if not state.config.meeting_generation_enabled or state.config.meeting_provider_config is None:
        return None
    settings = LocalLLMConfig.model_validate_json(state.config.meeting_provider_config.read_bytes())
    return MeetingService(state, settings)
