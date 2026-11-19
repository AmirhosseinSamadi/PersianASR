"""DLL discovery tests use fake files/loaders, without importing a native runtime."""

import importlib.metadata
from types import SimpleNamespace

import pytest

from persianasr import cuda_runtime as runtime


@pytest.fixture
def windows_environment(tmp_path, monkeypatch):
    prefix = tmp_path / "env"
    library = prefix / "Lib/site-packages/nvidia/cublas/bin"
    library.mkdir(parents=True)
    (library / "cublas64_12.dll").write_bytes(b"fixture")
    monkeypatch.setattr(runtime, "sys", SimpleNamespace(platform="win32", prefix=str(prefix)))

    def distribution(name):
        if name != "nvidia-cublas-cu12":
            raise importlib.metadata.PackageNotFoundError(name)
        return SimpleNamespace(locate_file=lambda relative: prefix / "Lib/site-packages" / relative)

    monkeypatch.setattr(runtime.importlib.metadata, "distribution", distribution)
    monkeypatch.setattr(runtime, "_directory_handles", {})
    monkeypatch.setattr(runtime, "_library_handles", {})
    return prefix, library


def test_registers_local_directories_and_preloads_once(windows_environment, monkeypatch):
    _, directory = windows_environment
    registered, loaded = [], []
    monkeypatch.setattr(
        runtime.os,
        "add_dll_directory",
        lambda path: registered.append(path) or object(),
        raising=False,
    )
    monkeypatch.setattr(runtime.ctypes, "CDLL", lambda path: loaded.append(path) or object())
    first = runtime.load_cuda_library("cublas64_12.dll")
    assert runtime.load_cuda_library("cublas64_12.dll") is first
    assert registered == [str(directory)]
    assert loaded == [str(directory / "cublas64_12.dll")]


def test_does_not_register_packages_outside_environment(windows_environment, monkeypatch, tmp_path):
    external = tmp_path / "external"
    external.mkdir()
    monkeypatch.setattr(
        runtime.importlib.metadata,
        "distribution",
        lambda name: SimpleNamespace(locate_file=lambda path: external),
    )
    assert runtime.cuda_library_directories() == ()


def test_system_library_fallback_and_basename_validation(windows_environment, monkeypatch):
    monkeypatch.setattr(runtime.os, "add_dll_directory", lambda path: object(), raising=False)
    loaded = []
    monkeypatch.setattr(runtime.ctypes, "CDLL", lambda path: loaded.append(path) or object())
    runtime.load_cuda_library("system-cuda.dll")
    assert loaded == ["system-cuda.dll"]
    with pytest.raises(ValueError):
        runtime.load_cuda_library("../arbitrary.dll")


def test_non_windows_discovers_nothing(monkeypatch):
    monkeypatch.setattr(runtime, "sys", SimpleNamespace(platform="linux"))
    assert runtime.cuda_library_directories() == ()
