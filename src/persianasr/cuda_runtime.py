"""Expose optional NVIDIA wheel DLLs to this Windows process, without changing PATH.

Only packages installed inside this Python environment are discovered. Directory
and library handles stay alive for the process lifetime, including native dynamic
loads performed by CTranslate2/cuDNN after Python has returned from initialization.
"""

import ctypes
import importlib.metadata
import os
import sys
from pathlib import Path
from threading import RLock

_lock = RLock()
_directory_handles = {}
_library_handles = {}
_PACKAGES = (
    ("nvidia-cuda-runtime-cu12", "nvidia/cuda_runtime/bin"),
    ("nvidia-cuda-nvrtc-cu12", "nvidia/cuda_nvrtc/bin"),
    ("nvidia-cublas-cu12", "nvidia/cublas/bin"),
    ("nvidia-cudnn-cu12", "nvidia/cudnn/bin"),
)


def cuda_library_directories() -> tuple[Path, ...]:
    if sys.platform != "win32":
        return ()
    directories = []
    prefix = Path(sys.prefix).resolve()
    for package, relative in _PACKAGES:
        try:
            distribution = importlib.metadata.distribution(package)
        except importlib.metadata.PackageNotFoundError:
            continue
        directory = Path(distribution.locate_file(relative)).resolve()
        if directory.is_relative_to(prefix) and directory.is_dir():
            directories.append(directory)
    return tuple(directories)


def load_cuda_library(name: str):
    """Prefer environment-local NVIDIA DLLs, retaining normal system-DLL support.

    Preloading by absolute filename also makes the module available to native
    LoadLibrary calls that do not honor Python's added DLL search directories.
    """
    if Path(name).name != name or "/" in name or "\\" in name:
        raise ValueError("CUDA library must be a basename")
    with _lock:
        directories = cuda_library_directories()
        for directory in directories:
            key = str(directory)
            if key not in _directory_handles:
                _directory_handles[key] = os.add_dll_directory(key)
        path = next((str(d / name) for d in directories if (d / name).is_file()), name)
        if path not in _library_handles:
            _library_handles[path] = ctypes.CDLL(path)
        return _library_handles[path]
