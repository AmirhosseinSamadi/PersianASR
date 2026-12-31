"""Construct a private CPU pilot kit from pinned inputs only, offline."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile, ZipInfo

from packaging.utils import parse_wheel_filename

KIT = Path("scripts/windows_kit")
CHECKS = Path("docs/product/release-checks")
CACHE = Path("outputs/release-qualification/wheelhouse")
STAGED = Path(".test-temp/release-wheels")


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def copy(source, target, expected=None):
    if source.is_symlink() or source.resolve() != source.absolute() or not source.is_file():
        raise ValueError(f"Linked or missing input {source}")
    if target.exists():
        raise FileExistsError(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    if expected and sha(target) != expected:
        raise ValueError(f"Digest mismatch for {source}")


def build():
    directory = Path(tempfile.mkdtemp(dir=".test-temp", prefix="kit-build-")).resolve()
    files = (KIT / "package-files.txt").read_text().splitlines()
    for name in files:
        if not name.startswith("persianasr/") or ".." in name or "\\" in name:
            raise ValueError(name)
        copy(Path("src") / name, directory / "src" / name)
    copy(Path("pyproject.toml"), directory / "pyproject.toml")
    subprocess.run(
        [
            sys.executable,
            "-I",
            "-B",
            "-c",
            "from setuptools.build_meta import build_wheel; build_wheel('wheel')",
        ],
        cwd=directory,
        env={**os.environ, "SOURCE_DATE_EPOCH": "1704067200", "PIP_NO_INDEX": "1"},
        check=True,
        stdout=subprocess.DEVNULL,
    )
    (wheel,) = (directory / "wheel").glob("*.whl")
    subprocess.run([sys.executable, "-B", "scripts/check_wheel.py", wheel], check=True)
    with ZipFile(wheel) as z:
        shipped = [name for name in z.namelist() if ".dist-info/" not in name]
        if sorted(shipped) != files or any(
            z.read(n) != (Path("src") / n).read_bytes() for n in files
        ):
            raise ValueError("Unexpected or changed wheel payload")
    return wheel


def lock_row(path):
    name, version, *_ = parse_wheel_filename(path.name)
    return f"{name}=={version} --hash=sha256:{sha(path)}\n"


def make():
    a, b = build(), build()
    if sha(a) != sha(b):
        raise ValueError("Wheel is not reproducible")
    temp = Path(tempfile.mkdtemp(dir=".test-temp", prefix="windows-"))
    wheels = temp / "wheels"
    copy(a, wheels / a.name)
    app = [lock_row(a)]
    speakers = []
    origins = {
        r["file"]: r["sha256"] for r in read(CHECKS / "origins.json") if r["status"] == "matched"
    }
    pins = read(KIT / "wheels.json")
    for name, expected in pins.items():
        if Path(name).name != name or origins.get(name) != expected:
            raise ValueError(name)
        path = STAGED / name
        if not path.exists():
            path = CACHE / name
        copy(path, wheels / name, expected)
        app.append(lock_row(wheels / name))
    models = []
    for row in read(Path("docs/product/w6/inventory.json"))["files"]:
        if row["group"] not in ("small", "speaker", "speaker-wheels"):
            continue
        source = Path(row["path"])
        if row["group"] == "speaker-wheels":
            if origins.get(source.name) != row["sha256"]:
                raise ValueError(source)
            copy(source, wheels / source.name, row["sha256"])
            speakers.append(lock_row(wheels / source.name))
        else:
            dest = (
                Path("models/faster-whisper-small" if row["group"] == "small" else "speakers")
                / source.name
            )
            copy(source, temp / dest, row["sha256"])
            models.append(dest.as_posix())
    if (len(app), len(speakers), len(models)) != (34, 2, 7):
        raise ValueError("Incomplete offline input set")
    for name in ["whisper-long-cpu.json", "studio-storage-limits.json"]:
        copy(Path("configs") / name, temp / "configs" / name)
    for name in ["Start.cmd", "launch.py", "README.fa.txt", "NOTICE.txt"]:
        copy(KIT / name, temp / name)
    copy(
        Path("outputs/p3-speakers-approved/SEGMENTATION-LICENSE.txt"),
        temp / "SEGMENTATION-LICENSE.txt",
    )
    copy(Path("src/persianasr/assets/Vazirmatn-OFL.txt"), temp / "Vazirmatn-OFL.txt")
    (temp / "app.lock").write_text("".join(app))
    (temp / "speakers.lock").write_text("".join(speakers))
    packages = []
    for file in sorted(wheels.glob("*.whl")):
        name, version, *_ = parse_wheel_filename(file.name)
        with ZipFile(file) as z:
            notices = [
                n
                for n in z.namelist()
                if any(k in n.lower() for k in ("license", "notice", "copying"))
            ]
        packages.append(
            dict(name=name, version=str(version), file=file.name, sha256=sha(file), notices=notices)
        )
    (temp / "components.json").write_text(json.dumps(packages, indent=2))
    manifest = {
        f.relative_to(temp).as_posix(): sha(f) for f in sorted(temp.rglob("*")) if f.is_file()
    }
    (temp / "manifest.json").write_text(json.dumps(manifest, indent=2))
    identifier = sha(temp / "manifest.json")[:16]
    folder = Path("releases/private") / identifier
    folder.mkdir(parents=True)
    archive = folder / "PersianASR-Windows-CPU-private.zip"
    with ZipFile(archive, "x", compression=ZIP_STORED) as z:
        for name in sorted([*manifest, "manifest.json"]):
            with (
                z.open(ZipInfo(name, (2026, 1, 1, 0, 0, 0)), "w") as output,
                (temp / name).open("rb") as stream,
            ):
                shutil.copyfileobj(stream, output, 1024**2)
    with ZipFile(archive) as z:
        if z.testzip() or sorted(z.namelist()) != sorted([*manifest, "manifest.json"]):
            raise ValueError("Archive verification failed")
    archive.with_suffix(".zip.sha256").write_text(sha(archive) + "  " + archive.name + "\n")
    receipt = dict(
        private=True,
        distribution_approved=False,
        wheel_sha256=sha(a),
        identical_builds=2,
        archive=archive.as_posix(),
        bytes=archive.stat().st_size,
        sha256=sha(archive),
        missing_notice_paths=[r["name"] for r in packages if not r["notices"]],
        manifest=manifest,
    )
    (CHECKS / "kit.json").write_text(json.dumps(receipt, indent=2))
    print(archive, receipt["sha256"])


if __name__ == "__main__":
    make()
