"""Launcher checks fail closed without changing environments or starting a model."""

from pathlib import Path
from types import SimpleNamespace

import pytest

from persianasr import __version__
from persianasr import studio_launcher as launcher


@pytest.fixture
def prerequisites(monkeypatch):
    from persianasr.backends import whisper_assets

    monkeypatch.setattr(launcher.sys, "version_info", (3, 12))
    monkeypatch.setattr(launcher.metadata, "version", lambda _: __version__)
    monkeypatch.setattr(launcher.metadata, "requires", lambda _: [])
    monkeypatch.setattr(launcher.subprocess, "run", lambda *a, **kw: SimpleNamespace(returncode=0))
    monkeypatch.setattr(whisper_assets, "verify_assets", lambda *a, **kw: {})


def test_launcher_prints_effective_environment(prerequisites, capsys):
    launcher.preflight(Path("configs/whisper-long-cpu.json"))
    assert __version__ in capsys.readouterr().out


def test_launcher_rejects_metadata_mismatch(prerequisites, monkeypatch):
    monkeypatch.setattr(launcher.metadata, "version", lambda _: "0.8.3")
    with pytest.raises(ValueError, match="metadata"):
        launcher.preflight(Path("configs/whisper-long-cpu.json"))


def test_launcher_rejects_inconsistent_dependencies(prerequisites, monkeypatch):
    monkeypatch.setattr(launcher.subprocess, "run", lambda *a, **kw: SimpleNamespace(returncode=1))
    with pytest.raises(ValueError, match="consistency"):
        launcher.preflight(Path("configs/whisper-long-cpu.json"))


def test_launcher_rejects_wrong_pinned_whisper_runtime(prerequisites, monkeypatch):
    monkeypatch.setattr(
        launcher.metadata, "requires", lambda _: ['transformers==4.57.6; extra == "whisper"']
    )
    with pytest.raises(ValueError, match="Incompatible transformers"):
        launcher.preflight(Path("configs/whisper-long-cpu.json"))


def test_launcher_preserves_explicit_options_and_returns_startup_failure(monkeypatch, capsys):
    monkeypatch.setattr(launcher.sys, "argv", ["launcher", "--port", "8766", "--output", "other"])
    monkeypatch.setattr(launcher, "preflight", lambda _: None)
    monkeypatch.setattr(
        launcher,
        "select_runtime",
        lambda args, root: (Path(launcher.sys.executable).resolve(), args),
    )
    arguments = []
    monkeypatch.setattr(launcher, "cli_main", lambda args: arguments.extend(args) or 2)
    assert launcher.main() == 2
    assert arguments[-4:] == ["--port", "8766", "--output", "other"]
    assert "http://127.0.0.1:8766" in capsys.readouterr().err
