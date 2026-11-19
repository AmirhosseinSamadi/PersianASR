"""Explicit revision-pinned preparation, never called by model loading or tests."""

import argparse
import hashlib
import json
import re
from pathlib import Path

from persianasr.backends.accelerated import FILES, OPTIONAL_FILES, TURBO_FILES, bundle_manifest


def prepare(size: str, revision: str, output: Path, *, approved: bool = False):
    if not approved or not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Explicit approval and immutable 40-character revision required")
    if size not in ("base", "small", "medium", "large-v3-turbo") or output.exists():
        raise ValueError(
            "Choose base/small/medium/large-v3-turbo and a new exclusive local directory"
        )
    from huggingface_hub import snapshot_download

    output.mkdir(parents=True, exist_ok=False)
    source = (
        "mobiuslabsgmbh/faster-whisper-large-v3-turbo"
        if size == "large-v3-turbo"
        else "Systran/faster-whisper-" + size
    )
    files = TURBO_FILES if size == "large-v3-turbo" else FILES + OPTIONAL_FILES
    snapshot_download(
        source,
        revision=revision,
        local_dir=str(output),
        allow_patterns=list(files),
    )
    hashes = {}
    for name in files:
        if name in OPTIONAL_FILES and not (output / name).is_file():
            continue
        digest = hashlib.sha256()
        with (output / name).open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        hashes[name] = digest.hexdigest()
    value = {
        "schema_version": "ct2-bundle-1.0",
        "model_size": size,
        "revision": revision,
        "source": source,
        "files": hashes,
        "publisher_signature_verified": False,
    }
    (output / "persianasr-bundle.json").write_text(json.dumps(value, indent=2), encoding="utf-8")
    return bundle_manifest(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--model", choices=("base", "small", "medium", "large-v3-turbo"), required=True
    )
    parser.add_argument("--revision", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--approve-download", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(
            prepare(
                args.model,
                args.revision,
                args.output,
                approved=args.approve_download,
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
