"""Exercise the exact extracted media, never an editable installation."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

ROOT = Path.cwd()
PROOF = ROOT / "docs/product/release-checks"
RECEIPT = PROOF / "install.json"


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def install():
    kit = json.loads((PROOF / "kit.json").read_bytes())
    archive = ROOT / kit["archive"]
    if sha(archive) != kit["sha256"]:
        raise ValueError("Archive changed")
    base = Path(tempfile.mkdtemp(prefix="test kit ", dir=".test-temp")).resolve()
    app = base / "app"
    home = base / "user"
    with ZipFile(archive) as z:
        if sorted(z.namelist()) != sorted([*kit["manifest"], "manifest.json"]):
            raise ValueError("Extra files")
        z.extractall(app)
    for name, expected in kit["manifest"].items():
        if sha(app / name) != expected:
            raise ValueError(name)
    for _ in range(2):
        subprocess.run(
            [sys.executable, "-I", "-B", str(app / "launch.py"), "--check", "--home", str(home)],
            cwd=base,
            check=True,
        )
    (version,) = (home / "versions").glob("*/ready.json")
    env = version.parent / json.loads(version.read_bytes())["environment"]
    py = env / "Scripts/python.exe"
    subprocess.run(
        [
            str(py),
            "-I",
            "-B",
            "-c",
            "from pathlib import Path;import persianasr,sys;"
            "assert Path(persianasr.__file__).is_relative_to(Path(sys.prefix));"
            "import faster_whisper,websockets",
        ],
        cwd=app,
        check=True,
    )
    (ROOT / ".test-temp/kit-location.txt").write_text(str(base), encoding="utf8")
    RECEIPT.write_text(
        json.dumps(
            dict(
                archive_sha256=kit["sha256"],
                extracted=True,
                fresh_environment=True,
                preflight_calls=2,
                verified_imports=True,
            ),
            indent=2,
        )
    )


def browser():
    base = Path(".test-temp/kit-location.txt").read_text("utf8")
    app = Path(base) / "app"
    home = Path(base) / "user"
    (version,) = (home / "versions").glob("*/ready.json")
    env = version.parent / json.loads(version.read_bytes())["environment"]
    child_env = {
        **os.environ,
        "KIT_TEST_ROOT": str(app),
        "KIT_TEST_ENV": str(env),
        "PERSIANASR_SPEAKER_BUNDLE": str(env / "speakers"),
        "PYTHONIOENCODING": "utf8",
    }
    subprocess.run(["node", "scripts/accept_p2_canvas.cjs"], env=child_env, check=True)


def restore():
    """Use only the synthetic job created by this kit's own browser run."""
    run = json.loads((PROOF / "browser/browser-run.json").read_bytes())
    from uuid import UUID

    job = str(UUID(run["job"]))
    (source,) = Path(tempfile.gettempdir()).glob(f"p2-canvas-*/jobs/{job}")
    assert (source.parent.parent / "p2-test-store").read_bytes() == b"isolated"
    assert sha(source / "input.wav") == sha(ROOT / "design/canvas-edition/assets/garden.wav")
    assert all(not x.is_symlink() and not x.is_junction() for x in (source, *source.rglob("*")))
    fresh = Path(tempfile.mkdtemp(prefix="restore-", dir=".test-temp")).resolve()
    saved = shutil.copytree(source, fresh / "backup" / job)
    recovered = shutil.copytree(saved, fresh / "meetings" / job)

    def checksums(path):
        return {p.relative_to(path): sha(p) for p in path.rglob("*") if p.is_file()}

    hashes = checksums(source)
    assert hashes == checksums(saved) == checksums(recovered)
    base = Path((ROOT / ".test-temp/kit-location.txt").read_text("utf8"))
    (version,) = (base / "user/versions").glob("*/ready.json")
    env = version.parent / json.loads(version.read_bytes())["environment"]
    script = """
import sys, json, hashlib
from pathlib import Path
from persianasr.studio import StudioState
from persianasr.studio_intelligence import workspace_history
from persianasr.studio_reviewed_summary import export
from persianasr.config import AppConfig
from persianasr.profiles import profile_config
cfg = profile_config(AppConfig.from_file(Path("configs/whisper-long-cpu.json")), "small-cpu")
state = StudioState(Path(sys.argv[1]), cfg)
try:
    history = workspace_history(state, sys.argv[2])["revisions"]
    text = export(state, sys.argv[2], "summary=" + sys.argv[3])["text"]
    print(json.dumps(dict(revisions=[x["revision"] for x in history],
        status=history[0]["review_status"],
        export_sha256=hashlib.sha256(text.encode()).hexdigest())))
finally:
    state.close()
"""
    receipt = json.loads(
        subprocess.check_output(
            [
                str(env / "Scripts/python.exe"),
                "-I",
                "-B",
                "-c",
                script,
                str(recovered.parent),
                job,
                str(run["summaryRevision"]),
            ],
            cwd=base / "app",
            env={
                **os.environ,
                "HF_HUB_OFFLINE": "1",
                "TRANSFORMERS_OFFLINE": "1",
                "USE_TORCH": "0",
                "USE_TF": "0",
                "PERSIANASR_SPEAKER_BUNDLE": str(env / "speakers"),
            },
        )
    )
    assert receipt["revisions"] == list(range(run["reportRevision"], 0, -1))
    assert receipt["status"] == "reviewed"
    assert (
        receipt["export_sha256"]
        == run["exportSha256"]
        == sha(PROOF / "browser/reviewed-report.fa.md")
    )
    assert hashes == checksums(source) == checksums(saved)
    receipt.update(copied_files=len(hashes), input="isolated synthetic garden job")
    (PROOF / "restore.json").write_text(json.dumps(receipt, indent=2))
    print("Restored synthetic job, checked history and export.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("step", choices=["install", "browser", "restore"])
    {"install": install, "browser": browser, "restore": restore}[parser.parse_args().step]()
