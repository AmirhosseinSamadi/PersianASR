"""Acquire only the approved P3 files and verify their identity before use."""

import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
SCOPE = ROOT / "docs/product/p3-speakers/acquisition-scope.json"
STORE = ROOT / "outputs/p3-speakers-approved"


def verify(path, expected):
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if path.stat().st_size != expected["bytes"] or digest != expected["sha256"]:
        raise ValueError(f"File identity mismatch: {path.name}")


def acquire(item):
    path = STORE / item["name"]
    if path.exists():
        verify(path, item)
        return "existing_verified"
    scratch = path.with_suffix(path.suffix + ".partial")
    request = Request(item["url"], headers={"User-Agent": "PersianASR P3 approved acquisition"})
    with urlopen(request, timeout=30) as response:
        origin = urlparse(response.geturl())
        if origin.scheme != "https" or origin.hostname not in (
            "release-assets.githubusercontent.com",
            "objects.githubusercontent.com",
            "files.pythonhosted.org",
            "github.com",
        ):
            raise ValueError("Unexpected publisher redirect")
        with scratch.open("wb") as stream:
            written = 0
            while block := response.read(1024 * 1024):
                written += len(block)
                if written > item["bytes"]:
                    raise ValueError(f"Publisher response exceeds expected bytes: {path.name}")
                stream.write(block)
    verify(scratch, item)
    scratch.replace(path)
    return "downloaded_and_verified"


def main():
    scope = json.loads(SCOPE.read_text(encoding="utf-8"))
    artifacts = scope["artifacts"]
    if len(artifacts) != 4 or sum(item["bytes"] for item in artifacts) != 54_674_222:
        raise ValueError("Invalid acquisition scope")
    STORE.mkdir(parents=True, exist_ok=True)
    receipt = {"total_approved_bytes": scope["total_bytes"], "artifacts": []}
    for item in artifacts:
        if Path(item["name"]).name != item["name"] or not re.fullmatch(
            "[a-f0-9]{64}", item["sha256"]
        ):
            raise ValueError("Invalid artifact identity")
        try:
            status = acquire(item)
        except (OSError, ValueError) as error:
            status = f"failed: {type(error).__name__}: {error}"
        print(item["name"], status, flush=True)
        receipt["artifacts"].append({**item, "status": status})
        receipt["verified"] = all(
            not row["status"].startswith("failed") for row in receipt["artifacts"]
        )
        target = STORE / "acquisition-receipt.json"
        temporary = target.with_suffix(".tmp")
        temporary.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        temporary.replace(target)
    return 0 if receipt["verified"] else 1


if __name__ == "__main__":
    sys.exit(main())
