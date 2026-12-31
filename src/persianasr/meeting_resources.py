"""Windows child working-set/private RAM and sampled whole-device NVIDIA memory."""

import csv
import ctypes
import shutil
import subprocess
import tempfile
from threading import Event, Thread
from time import monotonic

MIN_AVAILABLE_RAM = 2 * 1024**3


def require_small_cpu_memory(wav_bytes):
    """Reserve measured cold-load headroom plus a conservative PCM decode allowance."""
    free = available_ram()
    required = MIN_AVAILABLE_RAM + 1152 * 1024**2 + 2 * wav_bytes
    if free is None or free < required:
        raise ValueError(f"Insufficient RAM before Small CPU load: {free} bytes, need {required}")

    _, headroom = system_commit()
    if headroom is not None and headroom < required - MIN_AVAILABLE_RAM:
        raise ValueError(
            f"Insufficient commit before Small CPU load: {headroom} bytes, "
            f"need {required - MIN_AVAILABLE_RAM}"
        )


def system_commit():
    """Global Windows commit charge and remaining headroom in bytes."""
    if not hasattr(ctypes, "windll"):
        return None, None

    class Info(ctypes.Structure):
        _fields_ = [
            ("size", ctypes.c_uint32),
            ("pages", ctypes.c_size_t * 10),
            ("counts", ctypes.c_uint32 * 3),
        ]

    info = Info()
    info.size = ctypes.sizeof(info)
    if not ctypes.windll.psapi.GetPerformanceInfo(ctypes.byref(info), info.size):
        return None, None
    used, limit = info.pages[:2]
    page_size = info.pages[9]
    return used * page_size, (limit - used) * page_size


class MemoryStatus(ctypes.Structure):
    _fields_ = [
        ("length", ctypes.c_uint32),
        ("load", ctypes.c_uint32),
        *[
            (name, ctypes.c_uint64)
            for name in (
                "total",
                "available",
                "total_page",
                "available_page",
                "total_virtual",
                "available_virtual",
                "extended",
            )
        ],
    ]


def available_ram():
    memory = MemoryStatus()
    memory.length = ctypes.sizeof(memory)
    if hasattr(ctypes, "windll") and ctypes.windll.kernel32.GlobalMemoryStatusEx(
        ctypes.byref(memory)
    ):
        return memory.available
    return None


class ResourceSampler:
    def __init__(self, pid):
        self.pid = pid
        self.samples = []
        self.ram_pressure = False
        self.stop = Event()
        self.gpu_file = tempfile.TemporaryFile(mode="w+b")
        self.gpu_process = None
        smi = shutil.which("nvidia-smi")
        if smi:
            self.gpu_process = subprocess.Popen(
                [
                    smi,
                    "--query-gpu=timestamp,memory.used",
                    "--format=csv,noheader,nounits",
                    "--loop-ms=200",
                ],
                stdout=self.gpu_file,
                stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        self.thread = Thread(target=self.run, daemon=True)
        self.thread.start()

    def run(self):
        if not hasattr(ctypes, "windll"):
            return
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("faults", wintypes.DWORD),
                *[
                    (name, ctypes.c_size_t)
                    for name in (
                        "peak_ws",
                        "ws",
                        "peak_paged",
                        "paged",
                        "peak_nonpaged",
                        "nonpaged",
                        "pagefile",
                        "peak_pagefile",
                        "private",
                    )
                ],
            ]

        kernel = ctypes.windll.kernel32
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        ctypes.windll.psapi.GetProcessMemoryInfo.argtypes = [
            wintypes.HANDLE,
            ctypes.c_void_p,
            wintypes.DWORD,
        ]
        handle = kernel.OpenProcess(0x410, False, self.pid)
        if not handle:
            self.ram_pressure = True
            return
        try:
            while not self.stop.is_set():
                counters = Counters()
                counters.cb = ctypes.sizeof(counters)
                available = available_ram()
                if available is None or available < MIN_AVAILABLE_RAM:
                    self.ram_pressure = True
                if ctypes.windll.psapi.GetProcessMemoryInfo(
                    handle, ctypes.byref(counters), counters.cb
                ):
                    if available is None:
                        return
                    self.samples.append(
                        {
                            "time": monotonic(),
                            "working_set": counters.ws,
                            "private": counters.private,
                            "system_available": available,
                        }
                    )
                self.stop.wait(0.2)
        finally:
            kernel.CloseHandle(handle)

    def close(self):
        self.stop.set()
        self.thread.join(timeout=2)
        if self.gpu_process:
            self.gpu_process.terminate()
            self.gpu_process.wait(timeout=5)
        self.gpu_file.seek(0)
        self.gpu_samples = self.gpu_file.read().decode(errors="replace")
        self.gpu_file.close()
        values = []
        for row in csv.reader(self.gpu_samples.splitlines()):
            try:
                values.append(float(row[-1].strip()))
            except (ValueError, IndexError):
                pass
        return {
            "peak_gpu_mib": max(values, default=None),
            "peak_ram_bytes": max((s["working_set"] for s in self.samples), default=None),
            "peak_private_bytes": max((s["private"] for s in self.samples), default=None),
            "minimum_system_available_bytes": min(
                (s["system_available"] for s in self.samples), default=None
            ),
            "ram_sample_count": len(self.samples),
            "gpu_sample_count": len(values),
            "memory_note": (
                "200 ms target; whole-device GPU and child working set/private RAM; "
                "sampled peaks, not allocator peaks."
            ),
        }
