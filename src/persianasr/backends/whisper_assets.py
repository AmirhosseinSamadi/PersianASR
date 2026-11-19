"""Local integrity checks and separately pinned repository reference digests."""

import hashlib
import importlib.util
import json
from pathlib import Path

from persianasr.errors import BackendError

MODEL_ID = "openai/whisper-large-v3"
REVISION = "06f233fe06e710322aca913c1bc4249a0d71fce1"
ASSET_FILES = (
    "config.json",
    "generation_config.json",
    "preprocessor_config.json",
    "tokenizer_config.json",
    "vocab.json",
    "merges.txt",
    "normalizer.json",
    "added_tokens.json",
    "special_tokens_map.json",
    "model.safetensors",
)
MANIFEST = "persianasr-model.json"


def trusted_reference() -> dict:
    """Project-reviewed HTTPS/Hub reference, not a publisher signature or bundle manifest."""
    reference = json.loads(
        Path(__file__).with_name("whisper-trusted-assets.json").read_text(encoding="utf-8")
    )
    if (reference["model_id"], reference["revision"]) != (MODEL_ID, REVISION):
        raise ValueError("Trusted reference identity does not match the selected baseline")
    if set(reference["files"]) != set(ASSET_FILES):
        raise ValueError("Trusted reference does not cover all selected assets")
    return reference


def missing_dependencies() -> tuple[str, ...]:
    return tuple(
        name
        for name in ("torch", "transformers", "numpy", "scipy", "huggingface_hub", "safetensors")
        if importlib.util.find_spec(name) is None
    )


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_assets(directory: Path, *, hashes: bool = False, trusted: bool = False) -> dict:
    """Check local integrity; optionally require independent reference hashes, always offline.

    The default retains the integrity-only API for diagnostics. Runtime loading requires trusted
    hashes and rejects extra loader inputs. Neither check verifies a publisher signature.
    """
    try:
        if trusted and not hashes:
            raise ValueError("Trusted reference verification requires hashes=True")
        reference = trusted_reference() if trusted else None
        manifest = json.loads((directory / MANIFEST).read_text(encoding="utf-8"))
        if (manifest["model_id"], manifest["revision"]) != (MODEL_ID, REVISION):
            raise ValueError("Model identifier or revision differs from the selected baseline")
        for name in ASSET_FILES:
            entry = manifest["files"][name]
            path = directory / name
            if not path.is_file() or path.stat().st_size != entry["size_bytes"]:
                raise ValueError(f"Missing or size-mismatched asset: {name}")
            if hashes and sha256(path) != entry["sha256"]:
                raise ValueError(f"Checksum mismatch: {name}")
            if reference and entry != reference["files"][name]:
                raise ValueError(f"Trusted reference mismatch: {name}")
        if trusted:
            unexpected = {p.name for p in directory.iterdir()} - {*ASSET_FILES, MANIFEST, ".cache"}
            if unexpected:
                raise ValueError("Unverified extra loader inputs: " + ", ".join(sorted(unexpected)))
        config = json.loads((directory / "config.json").read_text(encoding="utf-8"))
        if config.get("model_type") != "whisper" or config.get("num_mel_bins") != 128:
            raise ValueError("Incompatible Whisper large-v3 configuration")
        return {
            **manifest,
            "verification": {
                "integrity": "sha256" if hashes else "size-only",
                "provenance": "manifest-claimed",
                "trusted_reference": "matched" if trusted else "not-checked",
                "publisher_signature_verified": False,
            },
        }
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise BackendError(
            "Local Whisper assets are absent or invalid. Run models prepare with explicit "
            "download approval, or models verify to inspect a prepared bundle. " + str(exc)
        ) from exc


def asset_status(directory: Path) -> tuple[bool, str]:
    missing = missing_dependencies()
    if missing:
        return False, "Whisper runtime missing: " + ", ".join(missing)
    try:
        verify_assets(directory)
    except BackendError:
        return False, "Adapter available; approved local weights not prepared"
    return True, (
        "Local manifest present; SHA256 and pinned reference rechecked on load; "
        "no publisher signature verification; CPU float32 only"
    )


def download_plan(directory: Path) -> dict[str, object]:
    return {
        "model_id": MODEL_ID,
        "revision": REVISION,
        "directory": str(directory.resolve()),
        "weight_file": "model.safetensors",
        "estimated_weight_bytes": 3_100_000_000,
        "size_is_estimate": True,
        "files": ASSET_FILES,
        "device": "cpu",
        "precision": "float32",
        "max_audio_seconds": 30,
        "downloads_started": False,
        "approval_required": "models prepare --approve-download",
    }


def prepare(directory: Path, *, approved: bool = False) -> dict:
    if not approved:
        raise BackendError("Model download requires explicit --approve-download")
    missing = missing_dependencies()
    if missing:
        raise BackendError("Install the optional Whisper runtime first: " + ", ".join(missing))
    # Never replace a different prepared model in-place.
    if (directory / MANIFEST).exists():
        return verify_assets(directory, hashes=True, trusted=True)
    from huggingface_hub import snapshot_download

    directory.mkdir(parents=True, exist_ok=True)
    try:
        snapshot_download(
            repo_id=MODEL_ID,
            revision=REVISION,
            local_dir=str(directory),
            allow_patterns=list(ASSET_FILES),
            token=False,
        )
    except Exception as exc:
        raise BackendError(
            "Approved model download failed. Partial files may remain for retry; "
            "the model has not been marked ready. " + type(exc).__name__
        ) from exc
    manifest = {
        "model_id": MODEL_ID,
        "revision": REVISION,
        "source": "https://huggingface.co/" + MODEL_ID,
        "files": {
            name: {
                "size_bytes": (directory / name).stat().st_size,
                "sha256": sha256(directory / name),
            }
            for name in ASSET_FILES
        },
    }
    (directory / MANIFEST).write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return verify_assets(directory, hashes=True, trusted=True)
