"""Preflight for the existing Windows entry point; never install or download anything."""

import importlib.metadata as metadata
import re
import subprocess
import sys
from pathlib import Path

from persianasr import __version__
from persianasr.cli import main as cli_main
from persianasr.config import AppConfig


def preflight(config_path: Path, profile_id: str | None = None, *, live: bool = False) -> None:
    if sys.version_info[:2] != (3, 12):
        raise ValueError("Launcher requires the verified Python 3.12 environment; see README.md")
    if metadata.version("persianasr") != __version__:
        raise ValueError("Installed metadata differs from source; reinstall this checkout editable")
    config = AppConfig.from_file(config_path)
    if live and not profile_id:
        raise ValueError("--live requires an explicit --profile")
    if config.file_profiles_enabled and profile_id is None:
        profile_id = config.default_file_profile
    if profile_id:
        from persianasr.profiles import profile_config

        config = profile_config(config, profile_id)
    if live:
        # Exercise the bundled VAD offline; no capture, model download or service startup.
        from persianasr.streaming import SileroVAD

        if (
            metadata.version("websockets") != "15.0.1"
            or metadata.version("onnxruntime") != "1.23.2"
        ):
            raise ValueError("Incompatible WebSocket/VAD runtime")
        if SileroVAD().probability(bytes(1024)) >= 0.5:
            raise ValueError("Bundled VAD silence preflight failed")
        print(
            "Experimental live requested; continuous finalization may be deferred until Stop",
            flush=True,
        )
    selected_extra = "streaming" if config.faster_whisper.enabled else "whisper"
    # Require the installed project's pinned core + Whisper requirements, without importing Torch.
    for requirement in metadata.requires("persianasr") or []:
        if ";" in requirement and f'extra == "{selected_extra}"' not in requirement:
            continue
        match = re.match(r"([\w-]+)==([^;\s]+)", requirement)
        if match:
            name, expected = match.groups()
            if metadata.version(name).split("+")[0] != expected:
                raise ValueError(f"Incompatible {name}; expected {expected}; see CPU lock file")
    check = subprocess.run([sys.executable, "-m", "pip", "check"], capture_output=True, text=True)
    if check.returncode:
        raise ValueError("Dependency consistency check failed; run this Python with -m pip check")
    if config.faster_whisper.enabled:
        from persianasr.backends.accelerated import bundle_manifest

        bundle_manifest(config.faster_whisper.model_directory)
        model_directory = config.faster_whisper.model_directory
    else:
        from persianasr.backends.whisper_assets import verify_assets

        # Structural availability only here; the legacy backend hashes trusted bytes on load.
        verify_assets(config.whisper.model_directory, hashes=False)
        model_directory = config.whisper.model_directory
    print(
        f"PersianASR {__version__} | Python {sys.version.split()[0]} | {sys.executable}", flush=True
    )
    print(f"Configuration: {config_path.resolve()}", flush=True)
    if profile_id:
        from persianasr.profiles import readiness

        state = readiness(config, profile_id)
        if not state["available"]:
            raise ValueError("File profile unavailable: " + str(state["reason"]))
        print(
            f"File profile: {profile_id} | requested {state['device']} {state['compute_type']}",
            flush=True,
        )
    print(
        f"Model directory: {model_directory.resolve()} (verified on load)",
        flush=True,
    )


def select_runtime(arguments: list[str], root: Path) -> tuple[Path, list[str]]:
    import argparse
    import os

    options = argparse.ArgumentParser(add_help=False)
    options.add_argument("--runtime", choices=("reference", "accelerated"))
    options.add_argument("--profile")
    parsed, remaining = options.parse_known_args(arguments)
    if parsed.profile:
        from persianasr.profiles import profile

        profile(parsed.profile)
    runtime = parsed.runtime or ("accelerated" if parsed.profile else "reference")
    explicit = os.environ.get("PERSIANASR_PYTHON")
    executable = (
        Path(explicit)
        if explicit
        else root
        / (".venv312" if runtime == "accelerated" else ".venv-verify")
        / "Scripts/python.exe"
    )
    if not executable.is_file():
        raise ValueError("Selected interpreter does not exist: " + str(executable))
    forwarded = (
        remaining
        + ["--runtime", runtime]
        + (["--profile", parsed.profile] if parsed.profile else [])
    )
    return executable.resolve(), forwarded


def main() -> int:
    root = Path(__file__).resolve().parents[2]
    try:
        executable, forwarded = select_runtime(sys.argv[1:], root)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    if executable != Path(sys.executable).resolve():
        print(f"Selected interpreter: {executable}", flush=True)
        child = subprocess.Popen(
            [str(executable), "-B", "-m", "persianasr.studio_launcher", *forwarded], cwd=root
        )
        while True:
            try:
                return child.wait()
            except KeyboardInterrupt:
                # The shared console also delivers Ctrl+C to Studio. Let its worker
                # finish native teardown instead of abandoning the child after 250 ms.
                print("Waiting for Studio to release its worker and model resources...", flush=True)
    # Defaults agree with the documented direct CLI; explicit CLI options still work.
    arguments = [
        "studio",
        "--config",
        "configs/whisper-long-cpu.json",
        "--output",
        "outputs/studio-data",
        "--storage-limits",
        "configs/studio-storage-limits.json",
        "--port",
        "8765",
        *[
            value
            for i, value in enumerate(forwarded)
            if value != "--runtime" and (i == 0 or forwarded[i - 1] != "--runtime")
        ],
    ]
    from persianasr.cli import parser

    args = parser().parse_args(arguments)
    try:
        if args.live:
            preflight(args.config, args.profile, live=True)
        elif args.profile:
            preflight(args.config, args.profile)
        else:
            preflight(args.config)
    except Exception as exc:
        print(f"Studio prerequisite check failed ({type(exc).__name__}).", file=sys.stderr)
        if type(exc) is ValueError:
            print(str(exc), file=sys.stderr)
        elif isinstance(exc, metadata.PackageNotFoundError):
            print(f"Required package missing: {exc.name}", file=sys.stderr)
        print(
            "Check Python 3.12, editable installation, requirements-whisper-cpu.lock, config and "
            "prepared local model assets. No download or environment change was attempted.",
            file=sys.stderr,
        )
        return 1
    result = cli_main(arguments)
    if result:
        print(
            f"If Studio is already running, open http://127.0.0.1:{args.port} in its existing "
            "browser tab. Otherwise review the error above; use --port with a separate --output "
            "for an independent instance. Do not delete an active .studio.lock.",
            file=sys.stderr,
        )
    return result


if __name__ == "__main__":
    raise SystemExit(main())
