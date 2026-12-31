"""Offline Windows bootstrap. Requires a trusted, extracted kit and CPython 3.12 x64."""

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify(root):
    manifest = root / "manifest.json"
    expected = json.loads(manifest.read_bytes())
    found = set()
    for path in root.rglob("*"):
        if path.is_symlink() or path.is_junction():
            raise ValueError("Unexpected link in package")
        if path.is_dir() or path == manifest:
            continue
        key = path.relative_to(root).as_posix()
        if key not in expected or digest(path) != expected[key]:
            raise ValueError("Package integrity check failed: " + key)
        found.add(key)
    if found != expected.keys():
        raise ValueError("Incomplete package")
    return digest(manifest)


def install(directory, fingerprint):
    directory.mkdir(parents=True, exist_ok=True)
    marker = directory / "ready.json"
    if marker.exists():
        record = json.loads(marker.read_bytes())
        target = directory / record["environment"]
        if (
            record["fingerprint"] != fingerprint
            or target.parent.resolve() != directory.resolve()
            or not target.name.startswith("env-")
            or target.is_junction()
            or target.is_symlink()
        ):
            raise ValueError("Unexpected environment. Use a fresh installation folder.")
        return target
    if shutil.disk_usage(directory).free < 2 * 1024**3:
        raise ValueError("Free at least 2 GiB to install Studio")
    env = Path(tempfile.mkdtemp(dir=directory, prefix="env-"))
    print("Installing verified local files. This can take a few minutes.", flush=True)
    subprocess.run([sys.executable, "-I", "-B", "-m", "venv", str(env)], check=True)
    python = env / "Scripts/python.exe"
    pip = [str(python), "-I", "-B", "-m", "pip", "--isolated", "--disable-pip-version-check"]
    base = [
        *pip,
        "install",
        "--quiet",
        "--no-index",
        "--no-cache-dir",
        "--no-compile",
        "--require-hashes",
        "--only-binary=:all:",
        "--find-links",
        str(ROOT / "wheels"),
    ]
    subprocess.run([*base, "-r", "app.lock"], check=True)
    subprocess.run(
        [*base, "--target", str(env / "speakers/runtime"), "-r", "speakers.lock"], check=True
    )
    subprocess.run([*pip, "check"], check=True)
    for model in (ROOT / "speakers").glob("*.onnx"):
        shutil.copyfile(model, env / "speakers" / model.name)
    with marker.open("x", encoding="utf8") as output:
        json.dump(dict(environment=env.name, fingerprint=fingerprint), output)
    return env


def serve(flags):
    from persianasr.config import AppConfig
    from persianasr.profiles import profile_config
    from persianasr.studio import StudioServer, StudioState
    from persianasr.studio_launcher import preflight
    from persianasr.studio_speakers import ARTIFACTS
    from persianasr.studio_storage import StudioLimits

    cfg = ROOT / "configs/whisper-long-cpu.json"
    config = profile_config(AppConfig.from_file(cfg), "small-cpu")
    if config.meeting_generation_enabled or config.streaming.enabled:
        raise ValueError("Unsupported configuration")
    preflight(cfg, "small-cpu")
    bundle = Path(sys.prefix) / "speakers"
    for name, expected in ARTIFACTS.items():
        if digest(bundle / name) != expected:
            raise ValueError("Speaker model mismatch")
    os.environ["PERSIANASR_SPEAKER_BUNDLE"] = str(bundle)
    if flags.check:
        print("Offline preflight passed.")
        return
    limits = StudioLimits.model_validate_json(
        (ROOT / "configs/studio-storage-limits.json").read_bytes()
    )
    state = StudioState(flags.home / "meetings", config, limits=limits)
    try:
        with StudioServer(state, 0) as server:
            origin = f"http://127.0.0.1:{server.server_port}"
            print("PersianASR Studio: " + origin, flush=True)
            print("Keep this window open. Press Ctrl+C to stop.", flush=True)
            if not flags.no_browser:
                webbrowser.open(origin)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                print("Stopping safely...")
    finally:
        state.close()


def main():
    if (
        sys.version_info[:2] != (3, 12)
        or platform.machine().lower() not in ("amd64", "x86_64")
        or sys.maxsize <= 2**32
    ):
        raise ValueError("Use 64-bit CPython 3.12")
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument(
        "--home", type=Path, default=Path(os.environ["LOCALAPPDATA"]) / "PersianASR"
    )
    flags = parser.parse_args()
    flags.home = flags.home.resolve()
    os.chdir(ROOT)
    if flags.home.is_relative_to(ROOT):
        raise ValueError("Keep the user store separate from the installation kit")
    os.environ.update(
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        USE_TORCH="0",
        USE_TF="0",
        PYTHONNOUSERSITE="1",
        PYTHONPATH="",
        PIP_NO_INDEX="1",
    )
    fingerprint = verify(ROOT)
    target = install(flags.home / "versions" / fingerprint[:16], fingerprint)
    exe = target / "Scripts/python.exe"
    if Path(sys.executable).resolve() != exe.resolve():
        child = subprocess.Popen(
            [
                str(exe),
                "-I",
                "-B",
                __file__,
                "--home",
                str(flags.home),
                *(["--check"] if flags.check else []),
                *(["--no-browser"] if flags.no_browser else []),
            ]
        )
        while True:
            try:
                return child.wait()
            except KeyboardInterrupt:
                print("Waiting for Studio shutdown...")
    serve(flags)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print("Studio could not start:", exc, file=sys.stderr)
        sys.exit(1)
