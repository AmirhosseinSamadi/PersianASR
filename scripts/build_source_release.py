"""Package an explicit source allowlist, never local models, environments or user outputs."""

import hashlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from persianasr import __version__

root = Path(__file__).resolve().parents[1]
archive = root / "releases" / f"PersianASR-v{__version__}-preview.zip"
archive.parent.mkdir(parents=True, exist_ok=True)
folders = ("src", "tests", "scripts", "configs", "docs", "examples", ".github")
files = {
    root / name
    for name in (
        "README.md",
        "SECURITY.md",
        "pyproject.toml",
        "requirements-dev.lock",
        "requirements-whisper-cpu.lock",
        "requirements-streaming-windows-py312.lock",
        "requirements-cuda-windows-py312.lock",
        "start-studio.cmd",
        ".gitignore",
        ".env.example",
    )
}
for folder in folders:
    files.update((root / folder).rglob("*"))
manifest = {}
payloads = {}
for path in sorted(files):
    relative = path.relative_to(root)
    if not path.is_file() or path.is_symlink():
        continue
    if any(p.endswith(".egg-info") or p == "__pycache__" for p in relative.parts):
        continue
    if path.suffix in {".pyc", ".safetensors", ".mp3", ".flac", ".bin", ".onnx", ".pt", ".pth"}:
        continue
    if path.suffix == ".wav" and relative.as_posix() != "examples/sample.wav":
        continue
    data = path.read_bytes()
    name = relative.as_posix()
    payloads[name] = data
    manifest[name] = {"size_bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
with ZipFile(archive, "x", compression=ZIP_DEFLATED) as output:
    for name, data in payloads.items():
        output.writestr(name, data)
    output.writestr("SOURCE-MANIFEST.json", json.dumps(manifest, indent=2))
with ZipFile(archive) as check:
    assert check.testzip() is None
    for name, expected in manifest.items():
        assert hashlib.sha256(check.read(name)).hexdigest() == expected["sha256"]
digest = hashlib.sha256(archive.read_bytes()).hexdigest()
archive.with_suffix(archive.suffix + ".sha256").write_text(
    f"{digest}  {archive.name}\n", encoding="ascii"
)
print(f"Verified {len(manifest)} source files, ZIP CRC and per-file SHA256: {archive}")
print(digest)
