"""Private offline build and integrity receipt. Run from the checkout with Python 3.12."""

import hashlib
import importlib.metadata as md
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

from persianasr.studio_speakers import ARTIFACTS


def read(path):
    return json.loads(Path(path).read_bytes())


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def build():
    if md.version("setuptools") != "80.9.0" or md.version("wheel") != "0.45.1":
        raise RuntimeError("Use the pinned build environment")
    folder = Path(tempfile.mkdtemp(dir=".test-temp", prefix="w6-private-")).resolve()
    for item in ["README.md", "pyproject.toml"]:
        shutil.copy(item, folder)
    shutil.copytree(
        "src/persianasr",
        folder / "src/persianasr",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    subprocess.run(
        [
            sys.executable,
            "-B",
            "-c",
            "from setuptools.build_meta import build_wheel; build_wheel('wheel')",
        ],
        check=True,
        cwd=folder,
        stdout=subprocess.DEVNULL,
        env={**os.environ, "SOURCE_DATE_EPOCH": "1704067200", "PIP_NO_INDEX": "1"},
    )
    (wheel,) = (folder / "wheel").glob("*.whl")
    subprocess.run([sys.executable, "-B", "scripts/check_wheel.py", wheel], check=True)
    with ZipFile(wheel) as archive:
        for name in archive.namelist():
            if name.startswith("persianasr/"):
                assert archive.read(name) == (Path("src") / name).read_bytes()
    print(wheel)
    return wheel


def inventory():
    rows = []

    def add(group, path, expected=None):
        path = Path(path)
        assert path.resolve().is_relative_to(Path.cwd())
        sha = digest(path)
        if expected and sha != expected:
            raise ValueError(f"Mismatch in {path}")
        rows.append(
            dict(
                group=group,
                path=path.as_posix(),
                bytes=path.stat().st_size,
                sha256=sha,
                reference_checked=bool(expected),
            )
        )

    for model in ["small", "large-v3-turbo"]:
        root = Path("models/faster-whisper-" + model)
        manifest = root / "persianasr-bundle.json"
        add(model, manifest)
        for name, sha in read(manifest)["files"].items():
            add(model, root / name, sha)
    cfg = read("configs/meeting-demo-profile.json")
    add("qwen3", cfg["model_file"], cfg["model_sha256"])
    add("runtime", cfg["runtime_manifest"], cfg["runtime_manifest_sha256"])
    for row in read(cfg["runtime_manifest"])["installed_files"]:
        path = Path("external-assets") / row["path"]
        if path != Path(cfg["model_file"]):
            add("runtime", path, row["sha256"])
    assert digest(Path(cfg["executable"])) == cfg["runtime_sha256"]
    root = Path("outputs/p3-speakers-approved")
    for name, sha in ARTIFACTS.items():
        add("speaker", root / name, sha)
    for row in read("docs/product/p3-speakers/acquisition-scope.json")["artifacts"]:
        if row["name"].endswith(".whl"):
            add("speaker-wheels", root / row["name"], row["sha256"])
    exp = read("outputs/w3_9-2026-12-06/acquisition/manifest.json")
    add("excluded-experimental", exp["file"], exp["expected_sha256"])
    totals = {
        g: sum(r["bytes"] for r in rows if r["group"] == g)
        for g in sorted({r["group"] for r in rows})
    }
    deps = []
    for line in Path("requirements-demo-windows-py312.lock").read_text().splitlines():
        if "==" not in line or line.startswith("#"):
            continue
        name, pin = line.split("==")
        try:
            d = md.distribution(name)
        except md.PackageNotFoundError:
            deps.append(dict(name=name, pinned=pin, installed=None))
            continue
        meta = d.metadata
        label = (
            meta.get("License-Expression")
            or meta.get("License")
            or next(
                (v for v in meta.get_all("Classifier", []) if v.startswith("License ::")), "unknown"
            )
        )
        deps.append(
            dict(
                name=name,
                pinned=pin,
                installed=d.version,
                declared=label.splitlines()[0][:130],
                notices=[
                    str(p)
                    for p in d.files or []
                    if any(k in p.name.lower() for k in ("license", "notice"))
                ],
            )
        )
    a, b = build(), build()
    if digest(a) != digest(b):
        raise ValueError("Non-reproducible wheel")
    print(totals, a.stat().st_size)
    return dict(
        wheel=dict(name=a.name, bytes=a.stat().st_size, sha256=digest(a), identical_builds=2),
        totals=totals,
        files=rows,
        dependencies=deps,
    )


if __name__ == "__main__":
    Path("docs/product/w6/inventory.json").write_text(
        json.dumps(inventory(), indent=2), encoding="utf8"
    )
