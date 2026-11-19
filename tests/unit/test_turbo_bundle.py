"""Turbo uses a verified JSON vocabulary and preprocessor, with explicit opt-in."""

import hashlib
import json

import pytest

from persianasr.backends.accelerated import TURBO_FILES, FasterWhisperBackend, bundle_manifest
from persianasr.config import AppConfig, FasterWhisperConfig
from persianasr.errors import BackendError


def test_turbo_requires_opt_in_before_loading():
    backend = FasterWhisperBackend(FasterWhisperConfig(model_size="large-v3-turbo"))
    with pytest.raises(BackendError, match="experimental_turbo=true"):
        backend.load()
    defaults = AppConfig()
    assert defaults.faster_whisper.model_size == "small"
    assert not defaults.faster_whisper.experimental_turbo
    assert not defaults.streaming.enabled
    assert defaults.streaming.policy == "local_agreement"


def test_turbo_manifest_requires_verified_preprocessor_and_single_vocabulary(tmp_path):
    files = {}
    for name in TURBO_FILES:
        (tmp_path / name).write_bytes(b"fixture")
        files[name] = hashlib.sha256(b"fixture").hexdigest()
    manifest = {
        "schema_version": "ct2-bundle-1.0",
        "model_size": "large-v3-turbo",
        "revision": "a" * 40,
        "files": files,
    }
    path = tmp_path / "persianasr-bundle.json"
    path.write_text(json.dumps(manifest))
    assert bundle_manifest(tmp_path)["model_size"] == "large-v3-turbo"
    (tmp_path / "vocabulary.txt").write_bytes(b"unverified alternative")
    with pytest.raises(BackendError, match="alternative vocabulary"):
        bundle_manifest(tmp_path)
    (tmp_path / "vocabulary.txt").unlink()
    files.pop("preprocessor_config.json")
    path.write_text(json.dumps(manifest))
    with pytest.raises(BackendError, match="Invalid accelerated model identity"):
        bundle_manifest(tmp_path)
