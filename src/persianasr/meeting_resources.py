"""Windows child working-set/private RAM and sampled whole-device NVIDIA memory."""

import csv
import ctypes
import shutil
import subprocess
import tempfile
from threading import Event, Thread
from time import monotonic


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

        class Memory(ctypes.Structure):
            _fields_ = [
                ("length", wintypes.DWORD),
                ("load", wintypes.DWORD),
                *[
                    (name, ctypes.c_ulonglong)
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
            return
        try:
            while not self.stop.is_set():
                counters = Counters()
                counters.cb = ctypes.sizeof(counters)
                memory = Memory()
                memory.length = ctypes.sizeof(memory)
                if ctypes.windll.psapi.GetProcessMemoryInfo(
                    handle, ctypes.byref(counters), counters.cb
                ):
                    kernel.GlobalMemoryStatusEx(ctypes.byref(memory))
                    if memory.available < 256 * 1024**2:
                        self.ram_pressure = True
                    self.samples.append(
                        {
                            "time": monotonic(),
                            "working_set": counters.ws,
                            "private": counters.private,
                            "system_available": memory.available,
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
