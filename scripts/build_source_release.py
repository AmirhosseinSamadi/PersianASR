"""Package an explicit source allowlist, never local models, environments or user outputs."""

import hashlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from persianasr import __version__

root = Path(__file__).resolve().parents[1]
archive = root / "releases/private" / f"PersianASR-v{__version__}-source-only.zip"
archive.parent.mkdir(parents=True, exist_ok=True)
# Do not traverse docs, tests, evaluation runs, examples or user data.
approved = (root / "scripts/windows_kit/package-files.txt").read_text().splitlines()
files = [root / "src" / name for name in approved]
files.extend(root / name for name in ("pyproject.toml", "SECURITY.md"))
manifest = {}
payloads = {}
for path in sorted(files):
    relative = path.relative_to(root)
    if not path.is_file() or path.is_symlink() or path.resolve() != path or ".." in relative.parts:
        raise ValueError("Unverified source input " + relative.as_posix())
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
