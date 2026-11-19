"""Read-only native-runtime and sampled device-memory diagnostics. Unknown stays null."""

import ctypes
import importlib.metadata
import json
import shutil
import subprocess
import sys
from threading import Event, Thread

from persianasr.cuda_runtime import cuda_library_directories, load_cuda_library


def gpu_snapshot():
    smi = shutil.which("nvidia-smi")
    if not smi:
        return {"available": False, "error": "nvidia_smi_missing", "devices": []}
    try:
        result = subprocess.run(
            [
                smi,
                "--query-gpu=name,memory.total,memory.free,memory.used,driver_version",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        if result.returncode:
            return {"available": False, "error": "nvidia_smi_access_failed", "devices": []}
        devices = []
        for line in result.stdout.strip().splitlines():
            name, total, free, used, driver = [v.strip() for v in line.split(",")]
            devices.append(
                {
                    "name": name,
                    "vram_mib": int(total),
                    "free_mib": int(free),
                    "used_mib": int(used),
                    "driver": driver,
                }
            )
        return {"available": True, "error": None, "devices": devices}
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return {"available": False, "error": "nvidia_smi_probe_failed", "devices": []}


def inspect_accelerator():
    result = {
        "schema_version": "accelerator-diagnostics-1.0",
        "gpu": gpu_snapshot(),
        "versions": {},
        "cuda_device_count": None,
        "supported_compute_types": {},
        "libraries": {},
        "hardware_acceptance": "unverified",
        "environment_cuda_directories": [str(p) for p in cuda_library_directories()],
    }
    for name in (
        "faster-whisper",
        "ctranslate2",
        "onnxruntime",
        "websockets",
        "nvidia-cuda-runtime-cu12",
        "nvidia-cuda-nvrtc-cu12",
        "nvidia-cublas-cu12",
        "nvidia-cudnn-cu12",
    ):
        try:
            result["versions"][name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            result["versions"][name] = None
    if result["versions"]["ctranslate2"]:
        try:
            import ctranslate2

            count = ctranslate2.get_cuda_device_count()
            result["cuda_device_count"] = count
            for device in ("cpu", "cuda") if count else ("cpu",):
                result["supported_compute_types"][device] = sorted(
                    ctranslate2.get_supported_compute_types(device)
                )
        except Exception as exc:
            result["runtime_error"] = type(exc).__name__
    libraries = (
        ("cudart64_12.dll", "cublas64_12.dll", "cudnn64_9.dll")
        if sys.platform == "win32"
        else ("libcudart.so.12", "libcublas.so.12", "libcudnn.so.9")
    )
    for library in libraries:
        try:
            handle = load_cuda_library(library) if sys.platform == "win32" else ctypes.CDLL(library)
            details = {"loadable": True, "version": None}
            if "cudart" in library:
                version = ctypes.c_int()
                if handle.cudaRuntimeGetVersion(ctypes.byref(version)) == 0:
                    details["version"] = version.value
            # Do not call cuDNN symbols here: some Windows shim libraries abort the
            # process when a secondary graph DLL is missing. Only real model execution
            # establishes functional cuDNN compatibility; loadability alone does not.
            result["libraries"][library] = details
        except (OSError, AttributeError):
            result["libraries"][library] = {"loadable": False, "version": None}
    return result


class GpuSampler:
    """Lower-bound sampled whole-device peak, never mislabeled as exact per-process VRAM."""

    def __init__(self):
        self.stop = Event()
        self.samples = 0
        self.peak = None
        self.thread = Thread(target=self._run, name="persianasr-vram-sampler", daemon=True)

    def _run(self):
        while not self.stop.is_set():
            snapshot = gpu_snapshot()
            if not snapshot["available"]:
                return
            self.samples += 1
            used = sum(d["used_mib"] for d in snapshot["devices"])
            self.peak = max(self.peak or 0, used)
            self.stop.wait(0.5)

    def start(self):
        self.thread.start()

    def finish(self):
        self.stop.set()
        self.thread.join()
        return {
            "peak_gpu_memory_mib_sampled": self.peak,
            "samples": self.samples,
            "scope": "sum across all devices; sampled whole-device usage, not exact process peak",
            "sample_interval_seconds": 0.5,
        }


if __name__ == "__main__":
    print(json.dumps(inspect_accelerator(), indent=2))
