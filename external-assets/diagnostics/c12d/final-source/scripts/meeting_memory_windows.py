"""Read-only Windows memory observations for C1.2D; no trimming or OS settings changes."""

import ctypes as c
from ctypes import wintypes as w


class Memory(c.Structure):
    _fields_ = [("length", w.DWORD), ("load", w.DWORD)] + [
        (name, c.c_ulonglong)
        for name in (
            "total",
            "available",
            "commit_limit",
            "commit_available",
            "virtual_total",
            "virtual_available",
            "extended",
        )
    ]


class Counters(c.Structure):
    _fields_ = [("size", w.DWORD), ("faults", w.DWORD)] + [
        (name, c.c_size_t)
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
    ]


def system_memory():
    value = Memory()
    value.length = c.sizeof(value)
    if not c.windll.kernel32.GlobalMemoryStatusEx(c.byref(value)):
        raise c.WinError()
    return {
        "physical_total": value.total,
        "available": value.available,
        "physical_load_percent": value.load,
        "commit_limit": value.commit_limit,
        "commit_available": value.commit_available,
        "commit_used": value.commit_limit - value.commit_available,
    }


def process_memory(pid):
    kernel = c.windll.kernel32
    kernel.OpenProcess.restype = w.HANDLE
    kernel.CloseHandle.argtypes = [w.HANDLE]
    handle = kernel.OpenProcess(0x410, False, pid)
    if not handle:
        return None
    try:
        value = Counters()
        value.size = c.sizeof(value)
        c.windll.psapi.GetProcessMemoryInfo.argtypes = [w.HANDLE, c.c_void_p, w.DWORD]
        if not c.windll.psapi.GetProcessMemoryInfo(handle, c.byref(value), value.size):
            return None
        return {
            "working_set": value.ws,
            "private": value.private,
            "peak_working_set": value.peak_ws,
            "page_fault_count": value.faults,
        }
    finally:
        kernel.CloseHandle(handle)


def process_inventory():
    class Entry(c.Structure):
        _fields_ = [
            ("size", w.DWORD),
            ("usage", w.DWORD),
            ("pid", w.DWORD),
            ("heap", c.c_size_t),
            ("module", w.DWORD),
            ("threads", w.DWORD),
            ("parent", w.DWORD),
            ("priority", w.LONG),
            ("flags", w.DWORD),
            ("exe", w.WCHAR * 260),
        ]

    kernel = c.windll.kernel32
    kernel.CreateToolhelp32Snapshot.restype = w.HANDLE
    kernel.Process32FirstW.argtypes = [w.HANDLE, c.c_void_p]
    kernel.Process32NextW.argtypes = [w.HANDLE, c.c_void_p]
    kernel.CloseHandle.argtypes = [w.HANDLE]
    handle = kernel.CreateToolhelp32Snapshot(2, 0)
    if handle == w.HANDLE(-1).value:
        raise c.WinError()
    items, inaccessible = [], 0
    try:
        entry = Entry()
        entry.size = c.sizeof(entry)
        okay = kernel.Process32FirstW(handle, c.byref(entry))
        while okay:
            memory = process_memory(entry.pid)
            if memory:
                items.append(
                    {"pid": entry.pid, "parent_pid": entry.parent, "name": entry.exe, **memory}
                )
            else:
                inaccessible += 1
            okay = kernel.Process32NextW(handle, c.byref(entry))
    finally:
        kernel.CloseHandle(handle)
    return {
        "processes": sorted(items, key=lambda x: x["working_set"], reverse=True),
        "inaccessible_count": inaccessible,
        "note": "Names/PIDs only; no command lines. Shared working sets are not additive.",
    }


def mapped_model_memory(pid):
    """Count committed mappings and actual resident GGUF pages without faulting them in."""

    class Region(c.Structure):
        _fields_ = [
            ("base", c.c_void_p),
            ("allocation", c.c_void_p),
            ("allocation_protection", w.DWORD),
            ("partition", w.WORD),
            ("size", c.c_size_t),
            ("state", w.DWORD),
            ("protection", w.DWORD),
            ("kind", w.DWORD),
        ]

    class Page(c.Structure):
        _fields_ = [("address", c.c_void_p), ("attributes", c.c_size_t)]

    kernel, psapi = c.windll.kernel32, c.windll.psapi
    kernel.OpenProcess.restype = w.HANDLE
    kernel.VirtualQueryEx.argtypes = [w.HANDLE, c.c_void_p, c.c_void_p, c.c_size_t]
    kernel.VirtualQueryEx.restype = c.c_size_t
    psapi.GetMappedFileNameW.argtypes = [w.HANDLE, c.c_void_p, w.LPWSTR, w.DWORD]
    psapi.QueryWorkingSetEx.argtypes = [w.HANDLE, c.c_void_p, w.DWORD]
    handle = kernel.OpenProcess(0x410, False, pid)
    if not handle:
        return {"error": "Cannot open owned native process"}
    totals, gguf, resident, errors = {}, [], 0, 0
    try:
        address = 0
        while address < 0x7FFFFFFFFFFF:
            region = Region()
            if not kernel.VirtualQueryEx(handle, address, c.byref(region), c.sizeof(region)):
                break
            if not region.size:
                break
            if region.state == 0x1000:
                kind = {0x20000: "private", 0x40000: "mapped", 0x1000000: "image"}.get(
                    region.kind, "other"
                )
                totals[kind] = totals.get(kind, 0) + region.size
                if region.kind == 0x40000:
                    filename = c.create_unicode_buffer(2048)
                    if psapi.GetMappedFileNameW(handle, region.base, filename, len(filename)):
                        if filename.value.lower().endswith(".gguf"):
                            gguf.append((region.base, region.size))
            address = (region.base or 0) + region.size
        for base, size in gguf:
            for offset in range(0, size, 4096 * 65536):
                count = min(65536, (size - offset + 4095) // 4096)
                pages = (Page * count)()
                for i in range(count):
                    pages[i].address = base + offset + i * 4096
                if psapi.QueryWorkingSetEx(handle, pages, c.sizeof(pages)):
                    resident += sum(bool(page.attributes & 1) for page in pages) * 4096
                else:
                    errors += count
    finally:
        kernel.CloseHandle(handle)
    return {
        "committed_virtual_by_type": totals,
        "gguf_mapped_virtual_bytes": sum(size for _, size in gguf),
        "gguf_resident_bytes": resident if not errors else None,
        "unqueried_pages": errors,
        "note": "Private commit overlaps working set. Mapping size is not resident RAM.",
    }
