"""Thread-safe lazy loading with bounded inference and explicit failure states."""

import logging
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from threading import BoundedSemaphore, RLock

from persianasr.backends import ASRBackend
from persianasr.backends.mock import MockBackend
from persianasr.backends.whisper_assets import MODEL_ID, asset_status
from persianasr.config import WhisperConfig
from persianasr.errors import BackendError

logger = logging.getLogger(__name__)


@dataclass
class Entry:
    factory: Callable[[], ASRBackend] | None
    reason: str | None = None
    instance: ASRBackend | None = None
    failure: str | None = None


class ModelRegistry:
    def __init__(self, max_concurrent_jobs: int = 1) -> None:
        if type(max_concurrent_jobs) is not int or max_concurrent_jobs < 1:
            raise ValueError("max_concurrent_jobs must be a positive integer")
        self._entries: dict[str, Entry] = {}
        self._lock = RLock()
        self._slots = BoundedSemaphore(max_concurrent_jobs)
        # A backend instance is never used concurrently, even if the global limit is raised.
        self._backend_locks: dict[str, RLock] = {}

    def register(
        self, model_id: str, factory: Callable[[], ASRBackend] | None, reason: str | None = None
    ) -> None:
        with self._lock:
            if not model_id or model_id in self._entries:
                raise BackendError("Backend identifier is empty or already registered")
            self._entries[model_id] = Entry(factory=factory, reason=reason)
            self._backend_locks[model_id] = RLock()

    def _entry(self, model_id: str) -> Entry:
        try:
            return self._entries[model_id]
        except KeyError as exc:
            raise BackendError(f"Unknown backend: {model_id}") from exc

    def list(self) -> list[dict[str, object]]:
        with self._lock:
            return [
                {
                    "id": key,
                    "installed": entry.factory is not None,
                    "loaded": entry.instance is not None,
                    "failure": entry.failure,
                    "reason": entry.reason,
                }
                for key, entry in self._entries.items()
            ]

    def load(self, model_id: str) -> ASRBackend:
        with self._lock:
            entry = self._entry(model_id)
            if entry.failure:
                raise BackendError("Backend is quarantined after failure; unload before retry")
            if entry.instance is not None:
                return entry.instance
            if entry.factory is None:
                raise BackendError(f"Backend unavailable: {entry.reason}")
            backend = None
            try:
                backend = entry.factory()
                if backend.model_info().id != model_id:
                    raise BackendError("Factory returned a different model identifier")
                backend.load()
            except Exception as exc:
                if backend is not None:
                    # Retain the instance if cleanup fails so unload can be retried.
                    entry.instance = backend
                    try:
                        backend.unload()
                        entry.instance = None
                    except Exception:
                        logger.error("backend_cleanup_failed", extra={"model_id": model_id})
                entry.failure = "initialization_failed"
                logger.error("backend_load_failed", extra={"model_id": model_id})
                raise BackendError(f"Backend initialization failed: {model_id}: {exc}") from exc
            entry.instance = backend
            logger.info("backend_loaded", extra={"model_id": model_id})
            return backend

    def unload(self, model_id: str) -> None:
        with self._lock:
            self._entry(model_id)
            backend_lock = self._backend_locks[model_id]
        # Lock ordering matches lease: backend lock before registry lock.
        with backend_lock, self._lock:
            entry = self._entry(model_id)
            if entry.instance is not None:
                try:
                    entry.instance.unload()
                except Exception as exc:
                    entry.failure = "unload_failed"
                    raise BackendError(f"Backend unload failed: {model_id}") from exc
            entry.instance = None
            entry.failure = None

    @contextmanager
    def lease(self, model_id: str) -> Iterator[ASRBackend]:
        with self._lock:
            self._entry(model_id)
            backend_lock = self._backend_locks[model_id]
        with self._slots, backend_lock:
            yield self.load(model_id)


def default_registry(
    max_concurrent_jobs: int = 1,
    whisper: WhisperConfig | None = None,
) -> ModelRegistry:
    registry = ModelRegistry(max_concurrent_jobs)
    registry.register("mock", MockBackend, "SIMULATED; excluded from ASR benchmarking")
    settings = whisper or WhisperConfig()
    available, reason = asset_status(settings.model_directory)
    if available:
        from persianasr.backends.whisper import WhisperBackend

        registry.register(MODEL_ID, lambda: WhisperBackend(settings), reason)
    else:
        registry.register(MODEL_ID, None, reason)
    for model_id in (
        "openai/whisper-large-v3-turbo",
        "BuzzASR/persian",
        "nvidia/stt_fa_fastconformer_hybrid_large",
    ):
        registry.register(model_id, None, "Candidate only; real adapter and weights not installed")
    return registry
