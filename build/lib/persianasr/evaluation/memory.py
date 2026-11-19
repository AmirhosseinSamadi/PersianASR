"""Optional Windows process memory sampling, without an additional dependency."""

import ctypes
import sys
from threading import Event, Thread
from time import monotonic


def process_memory():
    if sys.platform != "win32":
        return None

    class Counters(ctypes.Structure):
        _fields_ = [("cb", ctypes.c_ulong), ("faults", ctypes.c_ulong)] + [
            (name, ctypes.c_size_t)
            for name in (
                "peak_working_set",
                "working_set",
                "peak_paged",
                "paged",
                "peak_nonpaged",
                "nonpaged",
                "pagefile",
                "peak_pagefile",
                "private",
            )
        ]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    kernel.GetCurrentProcess.restype = ctypes.c_void_p
    psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong]
    counters = Counters()
    counters.cb = ctypes.sizeof(counters)
    if not psapi.GetProcessMemoryInfo(
        kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb
    ):
        return None
    return {
        "working_set_mib": counters.working_set / 1048576,
        "private_mib": counters.private / 1048576,
    }


class ProcessSampler:
    def __init__(self):
        self.stop = Event()
        self.samples = []
        self.thread = Thread(target=self._run, name="persianasr-memory-sampler", daemon=True)

    def _run(self):
        began = monotonic()
        while not self.stop.is_set():
            value = process_memory()
            if value is None:
                return
            self.samples.append({"elapsed_seconds": monotonic() - began, **value})
            self.stop.wait(5)

    def start(self):
        self.thread.start()

    def finish(self):
        self.stop.set()
        self.thread.join()
        return {
            "scope": "combined replay client and Studio process; sampled every 5s",
            "peak_working_set_mib": max((s["working_set_mib"] for s in self.samples), default=None),
            "peak_private_mib": max((s["private_mib"] for s in self.samples), default=None),
            "samples": self.samples,
        }
