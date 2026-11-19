"""Pinned acquisition must preserve mismatches and reject escaping archives."""

import hashlib
import zipfile

import pytest

from scripts.acquire_meeting_assets import acquire, extract


def test_existing_verified_asset_is_reused_without_network(tmp_path, monkeypatch):
    path = tmp_path / "asset"
    path.write_bytes(b"approved")
    item = {
        "bytes": 8,
        "sha256": hashlib.sha256(b"approved").hexdigest(),
        "url": "https://invalid.example",
    }

    def forbidden(*args, **kwargs):
        raise AssertionError("Existing verified files must not be fetched")

    monkeypatch.setattr("scripts.acquire_meeting_assets.subprocess.run", forbidden)
    assert acquire(item, path) == path
    item["sha256"] = "0" * 64
    with pytest.raises(ValueError, match="mismatch"):
        acquire(item, path)
    assert path.read_bytes() == b"approved"


@pytest.mark.parametrize("name", ["../outside", "/absolute", "C:/outside"])
def test_archive_escape_is_rejected_before_any_extraction(tmp_path, name):
    archive = tmp_path / "archive.zip"
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr("valid.txt", "valid")
        bundle.writestr(name, "bad")
    destination = tmp_path / "install"
    with pytest.raises(ValueError, match="Unsafe"):
        extract(archive, destination)
    assert not destination.exists()


def test_existing_installation_is_not_silently_overwritten(tmp_path):
    archive = tmp_path / "archive.zip"
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr("file.dll", b"new")
    destination = tmp_path / "install"
    destination.mkdir()
    (destination / "file.dll").write_bytes(b"user")
    with pytest.raises(ValueError, match="mismatch"):
        extract(archive, destination)
    assert (destination / "file.dll").read_bytes() == b"user"
