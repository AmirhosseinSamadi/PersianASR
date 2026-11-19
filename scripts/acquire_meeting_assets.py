"""Acquire only the four C1.2B approved pinned artifacts; verify before installation."""

import hashlib
import json
import shutil
import subprocess
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "external-assets"


def sha(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def acquire(item, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)

    def valid(path):
        return (
            path.is_file() and path.stat().st_size == item["bytes"] and sha(path) == item["sha256"]
        )

    if destination.exists():
        if not valid(destination):
            raise ValueError(f"Existing artifact mismatch, preserved: {destination}")
        return destination
    partial = destination.with_suffix(destination.suffix + ".partial")
    for attempt in range(3):
        if partial.exists() and partial.stat().st_size == item["bytes"]:
            if not valid(partial):
                raise ValueError(f"Hash mismatch, preserved: {partial}")
            partial.replace(destination)
            return destination
        command = [
            "curl.exe",
            "--fail",
            "--location",
            "--retry",
            "3",
            "--connect-timeout",
            "30",
            "--max-time",
            "1800",
            "--silent",
            "--show-error",
            "--continue-at",
            "-",
            "--output",
            str(partial),
            item["url"],
        ]
        completed = subprocess.run(command, check=False)
        if completed.returncode == 0 and valid(partial):
            partial.replace(destination)
            return destination
        print(
            f"Retry {attempt + 1} for {destination.name}; curl={completed.returncode}", flush=True
        )
        time.sleep(2)
    raise RuntimeError(f"Failed verified acquisition: {destination}; partial preserved")


def extract(archive, destination):
    with zipfile.ZipFile(archive) as bundle:
        for entry in bundle.infolist():
            name = entry.filename.replace("\\", "/")
            target = (destination / name).resolve()
            if (
                not target.is_relative_to(destination.resolve())
                or ":" in name
                or name.startswith("/")
                or (entry.external_attr >> 16) & 0o170000 == 0o120000
            ):
                raise ValueError("Unsafe archive path")
        if sum(e.file_size for e in bundle.infolist()) > 8 * 1024**3:
            raise ValueError("Expanded archive exceeds budget")
        for entry in bundle.infolist():
            target = destination / entry.filename
            if entry.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                data = bundle.read(entry)
                if target.exists() and target.read_bytes() != data:
                    raise ValueError(f"Existing installation mismatch: {target}")
                if not target.exists():
                    target.write_bytes(data)


def main():
    if shutil.disk_usage(ROOT).free < 10 * 1024**3:
        raise RuntimeError("At least 10 GiB free required")
    manifest = json.loads((ROOT / "docs/C1_2A_ARTIFACT_MANIFEST.json").read_text())
    tasks = [
        (
            manifest["model"],
            ASSETS / "models" / manifest["model"]["revision"] / manifest["model"]["file"],
        )
    ]
    tasks += [(item, ASSETS / "archives" / item["file"]) for item in manifest["runtime"]["assets"]]
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {pool.submit(acquire, item, destination): item for item, destination in tasks}
        for future in as_completed(futures):
            print("Verified " + str(future.result()), flush=True)
    for item in manifest["runtime"]["assets"]:
        extract(ASSETS / "archives" / item["file"], ASSETS / "runtime" / item["role"])
    files = [
        {"path": str(p.relative_to(ASSETS)), "bytes": p.stat().st_size, "sha256": sha(p)}
        for p in (ASSETS / "runtime").rglob("*")
        if p.is_file()
    ]
    reports = ASSETS / "diagnostics"
    reports.mkdir(parents=True, exist_ok=True)
    (reports / "installation.json").write_text(
        json.dumps({"artifacts": [item for item, _ in tasks], "installed_files": files}, indent=2)
        + "\n",
        encoding="utf-8",
    )
    print("Verified isolated installation complete", flush=True)


if __name__ == "__main__":
    main()
