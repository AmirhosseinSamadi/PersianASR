"""Prepare a fresh C1.3A development store and serve the existing Studio, offline."""

import argparse
from pathlib import Path

from persianasr.config import AppConfig
from persianasr.meeting_local import LocalLLMConfig

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "configs/meeting-demo-profile.json"


def prepare(directory: Path, provider_path: Path | None = None) -> Path:
    directory = directory.resolve()
    if not directory.is_relative_to((ROOT / "outputs").resolve()):
        raise ValueError("Use a new development directory inside this repository's outputs folder")
    if directory.exists():
        raise ValueError("Development directory already exists; preserve it and choose a new name")
    provider = LocalLLMConfig.model_validate_json((provider_path or PROFILE).read_bytes())
    if (
        provider.mmap
        or provider.cache_ram_mib != 0
        or provider.pipeline != "evidence_first"
        or not provider.synthesis
        or provider.context_tokens != 4096
    ):
        raise ValueError("Expected the frozen I/G development runtime profile; no substitution")
    locations = {
        key: (ROOT / getattr(provider, key)).resolve()
        for key in ("executable", "model_file", "dependency_directory", "runtime_manifest")
        if getattr(provider, key) is not None
    }
    provider = provider.model_copy(
        update={**locations, "diagnostic_directory": directory / "native"}
    )
    config = AppConfig(
        file_profiles_enabled=True,
        default_file_profile="turbo-gpu-strict",
        meeting_generation_enabled=True,
        meeting_provider_config=directory / "provider.json",
    )
    directory.mkdir(parents=True, exist_ok=False)
    (directory / "provider.json").write_text(provider.model_dump_json(indent=2), encoding="utf-8")
    path = directory / "studio-development.json"
    path.write_text(config.model_dump_json(indent=2), encoding="utf-8")
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--port", type=int, default=18765)
    parser.add_argument("--serve", action="store_true", help="Serve the isolated development UI")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("Port must be between 1 and 65535")
    # Relative paths in existing configs resolve from the repository root.
    if Path.cwd().resolve() != ROOT:
        parser.error("Run from the PersianASR repository root")
    try:
        path = prepare(args.directory)
        print(f"Development-only configuration: {path}", flush=True)
        print("Production defaults unchanged. Reports always require human review.", flush=True)
        if args.serve:
            from persianasr.cli import main as cli_main
            from persianasr.studio_launcher import preflight

            preflight(path, "turbo-gpu-strict")
            return cli_main(
                [
                    "studio",
                    "--config",
                    str(path),
                    "--output",
                    str(path.parent / "data"),
                    "--port",
                    str(args.port),
                ]
            )
    except (OSError, ValueError) as exc:
        print(f"Development demo stopped: {exc}", flush=True)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
