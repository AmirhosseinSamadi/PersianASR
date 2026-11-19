"""Trust-boundary and reference-dependency regressions, without model downloads."""

import json
from pathlib import Path

import pytest
from packaging.requirements import Requirement

from persianasr import __version__
from persianasr.backends import whisper_assets as assets
from persianasr.backends.whisper import WhisperBackend
from persianasr.config import WhisperConfig
from persianasr.errors import BackendError

ROOT = Path(__file__).resolve().parents[2]


def make_bundle(directory):
    directory.mkdir()
    for name in assets.ASSET_FILES:
        content = '{"model_type":"whisper","num_mel_bins":128}' if name == "config.json" else "fake"
        (directory / name).write_text(content, encoding="utf-8")
    manifest = {
        "model_id": assets.MODEL_ID,
        "revision": assets.REVISION,
        "files": {
            name: {
                "size_bytes": (directory / name).stat().st_size,
                "sha256": assets.sha256(directory / name),
            }
            for name in assets.ASSET_FILES
        },
    }
    (directory / assets.MANIFEST).write_text(json.dumps(manifest), encoding="utf-8")
    return manifest


def test_self_generated_manifest_is_only_local_integrity(tmp_path):
    directory = tmp_path / "fake"
    make_bundle(directory)
    report = assets.verify_assets(directory, hashes=True)["verification"]
    assert report == {
        "integrity": "sha256",
        "provenance": "manifest-claimed",
        "trusted_reference": "not-checked",
        "publisher_signature_verified": False,
    }
    with pytest.raises(BackendError, match="Trusted reference mismatch"):
        assets.verify_assets(directory, hashes=True, trusted=True)
    with pytest.raises(BackendError, match="Trusted reference mismatch"):
        WhisperBackend(WhisperConfig(model_directory=directory)).load()


def test_claimed_verification_flags_are_not_trusted(tmp_path):
    directory = tmp_path / "fake"
    manifest = make_bundle(directory)
    manifest["verification"] = {
        "publisher_signature_verified": True,
        "trusted_reference": "matched",
    }
    (directory / assets.MANIFEST).write_text(json.dumps(manifest), encoding="utf-8")
    assert (
        assets.verify_assets(directory, hashes=True)["verification"]["publisher_signature_verified"]
        is False
    )


def test_matching_injected_reference_and_extra_loader_inputs(tmp_path, monkeypatch):
    directory = tmp_path / "fake"
    reference = make_bundle(directory)
    monkeypatch.setattr(assets, "trusted_reference", lambda: reference)
    result = assets.verify_assets(directory, hashes=True, trusted=True)
    assert result["verification"]["trusted_reference"] == "matched"
    assert result["verification"]["publisher_signature_verified"] is False
    (directory / "processor_config.json").write_text("{}", encoding="utf-8")
    with pytest.raises(BackendError, match="extra loader inputs"):
        assets.verify_assets(directory, hashes=True, trusted=True)


def test_forging_both_config_and_local_manifest_cannot_replace_trusted_reference(
    tmp_path, monkeypatch
):
    directory = tmp_path / "fake"
    reference = make_bundle(directory)
    monkeypatch.setattr(assets, "trusted_reference", lambda: reference)
    config = directory / "config.json"
    config.write_text(
        '{"model_type":"whisper","num_mel_bins":128,"_attn_implementation_internal":"evil"}'
    )
    forged = json.loads(json.dumps(reference))
    forged["files"]["config.json"] = {
        "size_bytes": config.stat().st_size,
        "sha256": assets.sha256(config),
    }
    (directory / assets.MANIFEST).write_text(json.dumps(forged), encoding="utf-8")
    assets.verify_assets(directory, hashes=True)
    with pytest.raises(BackendError, match="Trusted reference mismatch"):
        assets.verify_assets(directory, hashes=True, trusted=True)


def test_trusted_reference_requires_reading_actual_hashes(tmp_path):
    directory = tmp_path / "fake"
    make_bundle(directory)
    with pytest.raises(BackendError, match="hashes=True"):
        assets.verify_assets(directory, trusted=True)


def test_packaged_reference_covers_selected_revision():
    reference = assets.trusted_reference()
    assert reference["publisher_signature_verified"] is False
    for file in reference["files"].values():
        assert len(file["sha256"]) == 64
        assert file["size_bytes"] > 0


def test_reference_pins_match_package_requirements():
    tomllib = pytest.importorskip("tomllib", reason="Reference installation uses Python 3.12")
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert project["project"]["version"] == __version__
    for filename, extras in [
        ("requirements-dev.lock", ["dev"]),
        ("requirements-whisper-cpu.lock", ["dev", "audio", "whisper"]),
        ("requirements-streaming-windows-py312.lock", ["dev", "audio", "whisper", "streaming"]),
    ]:
        locked = {}
        for line in (ROOT / filename).read_text().splitlines():
            if line and not line.startswith(("#", "--")):
                requirement = Requirement(line)
                locked[requirement.name.lower().replace("_", "-")] = str(requirement.specifier)[2:]
        declared = project["project"]["dependencies"] + project["build-system"]["requires"]
        for extra in extras:
            declared += project["project"]["optional-dependencies"][extra]
        for value in declared:
            requirement = Requirement(value)
            assert locked[requirement.name.lower().replace("_", "-")] in requirement.specifier
