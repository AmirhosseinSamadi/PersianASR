"""Preflight for the existing Windows entry point; never install or download anything."""

import importlib.metadata as metadata
import re
import subprocess
import sys
from pathlib import Path

from persianasr import __version__
from persianasr.cli import main as cli_main
from persianasr.config import AppConfig


def preflight(config_path: Path) -> None:
    if sys.version_info[:2] != (3, 12):
        raise ValueError("Launcher requires the verified Python 3.12 environment; see README.md")
    if metadata.version("persianasr") != __version__:
        raise ValueError("Installed metadata differs from source; reinstall this checkout editable")
    config = AppConfig.from_file(config_path)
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
    print(
        f"Model directory: {model_directory.resolve()} (verified on load)",
        flush=True,
    )


def main() -> int:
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
        *sys.argv[1:],
    ]
    from persianasr.cli import parser

    args = parser().parse_args(arguments)
    try:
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
