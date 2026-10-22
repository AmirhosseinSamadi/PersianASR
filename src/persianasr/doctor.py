"""Read-only environment inspection. Unknown hardware is never guessed."""

import importlib.metadata
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path


def inspect_environment(include_torch: bool = False) -> dict[str, object]:
    report: dict[str, object] = {
        "os": platform.platform(),
        "python": sys.version,
        "executable": sys.executable,
        "cpu": platform.processor() or "unknown",
        "logical_cpus": os.cpu_count(),
        "ram_bytes": None,
        "gpu": "unknown",
        "cuda_available": None,
        "disk_free_bytes": shutil.disk_usage(Path.cwd()).free,
        "tools": {name: shutil.which(name) for name in ("git", "ffmpeg", "ffprobe", "docker")},
    }
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class MemoryStatus(ctypes.Structure):
            _fields_ = [("length", wintypes.DWORD), ("load", wintypes.DWORD)] + [
                (name, ctypes.c_ulonglong)
                for name in (
                    "total",
                    "available",
                    "page_total",
                    "page_available",
                    "virtual_total",
                    "virtual_available",
                    "extended_available",
                )
            ]

        status = MemoryStatus()
        status.length = ctypes.sizeof(status)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            report["ram_bytes"] = status.total
    smi = shutil.which("nvidia-smi")
    if smi:
        try:
            process = subprocess.run(
                [smi, "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            if process.returncode == 0:
                report["gpu"] = process.stdout.strip() or "unknown"
            else:
                report["gpu_probe_error"] = (process.stderr or process.stdout).strip()
        except (OSError, subprocess.TimeoutExpired) as exc:
            report["gpu_probe_error"] = type(exc).__name__
    try:
        report["torch_version"] = importlib.metadata.version("torch")
    except importlib.metadata.PackageNotFoundError:
        report["torch_version"] = None
    if include_torch and report["torch_version"]:
        try:
            import torch

            report["cuda_available"] = torch.cuda.is_available()
            report["torch_cuda_build"] = torch.version.cuda
        except Exception as exc:
            report["torch_probe_error"] = type(exc).__name__
    report["execution_mode"] = "B: local CPU (explicit default; no automatic device selection)"
    return report


def environment_json(include_torch: bool = False) -> str:
    return json.dumps(inspect_environment(include_torch), indent=2, ensure_ascii=False)
