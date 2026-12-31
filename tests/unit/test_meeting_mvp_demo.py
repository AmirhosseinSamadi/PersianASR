"""Development launcher isolation; no model execution or historical-store writes."""

import json

import pytest

from persianasr.config import AppConfig
from persianasr.meeting_local import LocalLLMConfig
from scripts import demo_meeting_mvp as demo


@pytest.fixture(autouse=True)
def isolated_profile(tmp_path, monkeypatch):
    path = tmp_path / "frozen-test-profile.json"
    config = LocalLLMConfig(
        executable=tmp_path / "not-executed.exe",
        model_file=tmp_path / "not-loaded.gguf",
        model_id="test-only",
        model_sha256="a" * 64,
        runtime_sha256="b" * 64,
        mmap=False,
        cache_ram_mib=0,
        pipeline="evidence_first",
        synthesis=True,
    )
    path.write_text(config.model_dump_json(), encoding="utf-8")
    monkeypatch.setattr(demo, "PROFILE", path)


def test_demo_uses_existing_profile_in_a_fresh_isolated_store(tmp_path, monkeypatch):
    monkeypatch.setattr(demo, "ROOT", tmp_path)
    before = demo.PROFILE.read_bytes()
    directory = tmp_path / "outputs/demo"
    path = demo.prepare(directory)
    app = AppConfig.from_file(path)
    provider = json.loads(app.meeting_provider_config.read_bytes())
    assert app.meeting_generation_enabled
    assert app.default_file_profile == "turbo-gpu-strict"
    assert app.max_concurrent_jobs == 1
    assert not app.streaming.enabled and not app.inference.diarization
    assert not provider["mmap"] and provider["cache_ram_mib"] == 0
    assert provider["diagnostic_directory"] == str(directory / "native")
    assert demo.PROFILE.read_bytes() == before
    assert not AppConfig().meeting_generation_enabled
    saved = path.read_bytes()
    with pytest.raises(ValueError, match="already exists"):
        demo.prepare(directory)
    assert path.read_bytes() == saved


def test_demo_rejects_historical_store_paths(tmp_path, monkeypatch):
    monkeypatch.setattr(demo, "ROOT", tmp_path)
    with pytest.raises(ValueError, match="outputs"):
        demo.prepare(tmp_path / "external-assets/history")
    assert not (tmp_path / "external-assets").exists()


def test_demo_rejects_unproven_profile_before_writing(tmp_path, monkeypatch):
    monkeypatch.setattr(demo, "ROOT", tmp_path)
    data = json.loads(demo.PROFILE.read_bytes())
    data["mmap"] = True
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(data), encoding="utf-8")
    directory = tmp_path / "outputs/demo"
    with pytest.raises(ValueError, match="frozen"):
        demo.prepare(directory, bad)
    assert not directory.exists()
