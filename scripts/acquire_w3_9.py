"""Acquire only the approved, pinned W3.9 GGUF; verify before exposing the final filename."""

import hashlib
import json
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "outputs/w3_9-2026-12-06/acquisition"
REPO = "unsloth/Qwen3.5-4B-GGUF"
FILE = "Qwen3.5-4B-Q4_K_M.gguf"
REV = "720bb031aae5488eae5d6a78768e6d826662b2ae"
SHA = "00fe7986ff5f6b463e62455821146049db6f9313603938a70800d1fb69ef11a4"
BYTES = 2_740_937_888
URL = f"https://huggingface.co/{REPO}/resolve/{REV}/{FILE}"
CHUNK_SIZE = 24 * 1024**2


def verify_origin():
    response = subprocess.run(
        ["curl.exe", "--proto", "=https", "-fsSI", "--max-time", "25", URL + "?download=true"],
        text=True,
        capture_output=True,
        check=True,
    )
    metadata = {}
    for line in response.stdout.splitlines():
        if ":" in line:
            name, content = line.split(":", 1)
            if name.lower() in ("x-repo-commit", "x-linked-size", "x-linked-etag"):
                metadata[name.lower()] = content.strip().strip('"')
    expected = {"x-repo-commit": REV, "x-linked-size": str(BYTES), "x-linked-etag": SHA}
    if metadata != expected:
        raise RuntimeError(f"Pinned origin metadata mismatch: {metadata}")
    return metadata


def download_range(start, stop):
    part = DEST / "ranges" / f"{start:010}-{stop:010}.piece"
    verified = part.with_suffix(".verified")
    length = stop - start + 1
    expected = f"206|bytes {start}-{stop}/{BYTES}"
    if verified.exists() and verified.stat().st_size == length:
        return start, verified
    for attempt in range(1, 5):
        response = subprocess.run(
            [
                "curl.exe",
                "--proto",
                "=https",
                "--proto-redir",
                "=https",
                "-fLsS",
                "--connect-timeout",
                "18",
                "--max-time",
                "150",
                "--max-filesize",
                str(length),
                "--range",
                f"{start}-{stop}",
                "--output",
                str(part),
                "--write-out",
                "%{response_code}|%header{content-range}",
                URL + "?download=true",
            ],
            text=True,
            capture_output=True,
        )
        if (
            response.returncode == 0
            and response.stdout.strip() == expected
            and part.exists()
            and part.stat().st_size == length
        ):
            part.replace(verified)
            return start, verified
        print(
            f"Range {start}-{stop}, attempt {attempt}: curl={response.returncode}, "
            f"response={response.stdout.strip()}",
            flush=True,
        )
    raise RuntimeError(f"Unable to verify HTTP byte range {start}-{stop}")


def main():
    DEST.mkdir(parents=True, exist_ok=True)
    manifest_path = DEST / "manifest.json"
    final = DEST / FILE
    if manifest_path.exists() or final.exists():
        raise RuntimeError("Completed acquisition already exists")
    metadata = verify_origin()
    (DEST / "ranges").mkdir(exist_ok=True)
    ranges = [
        (start, min(start + CHUNK_SIZE - 1, BYTES - 1)) for start in range(0, BYTES, CHUNK_SIZE)
    ]
    parts = dict()
    with ThreadPoolExecutor(max_workers=12) as executor:
        downloads = [executor.submit(download_range, *bounds) for bounds in ranges]
        for result in as_completed(downloads):
            start, part = result.result()
            parts[start] = part
            if len(parts) % 8 == 0 or len(parts) == len(ranges):
                print(f"{len(parts)}/{len(ranges)} verified HTTP ranges", flush=True)
    assembled = DEST / (FILE + ".assembly")
    with assembled.open("wb") as stream:
        for start, _ in ranges:
            with parts[start].open("rb") as part:
                shutil.copyfileobj(part, stream, length=1024**2)
    with assembled.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if assembled.stat().st_size != BYTES or actual != SHA:
        raise RuntimeError(
            f"Acquired file verification failed: {assembled.stat().st_size}, {actual}"
        )
    assembled.rename(final)
    with manifest_path.open("x", encoding="utf-8") as stream:
        json.dump(
            {
                "status": "verified",
                "model": "Qwen/Qwen3.5-4B",
                "publisher": "Unsloth",
                "repository": REPO,
                "revision": REV,
                "filename": FILE,
                "quantization": "Q4_K_M",
                "upstream_license": "Apache-2.0",
                "origin": URL,
                "file": final.relative_to(ROOT).as_posix(),
                "expected_bytes": BYTES,
                "verified_bytes": final.stat().st_size,
                "expected_sha256": SHA,
                "verified_sha256": actual,
                "origin_headers": metadata,
                "http_ranges_verified": len(ranges),
                "verified_at": datetime.now().astimezone().isoformat(),
            },
            stream,
            indent=2,
        )
        stream.write("\n")
    for part in parts.values():
        part.unlink()
    print(f"Verified {FILE}: {BYTES} bytes, SHA-256 {actual}", flush=True)


if __name__ == "__main__":
    main()
