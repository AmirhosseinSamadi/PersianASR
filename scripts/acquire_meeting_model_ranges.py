"""Recover the approved model using resumable, validated byte-range parts."""

import json
import math
import shutil
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

from scripts.acquire_meeting_assets import ASSETS, ROOT, sha


def main():
    item = json.loads((ROOT / "docs/C1_2A_ARTIFACT_MANIFEST.json").read_text())["model"]
    destination = ASSETS / "models" / item["revision"] / item["file"]
    parts = destination.parent / "parts"
    parts.mkdir(exist_ok=True)
    size = 16 * 1024 * 1024

    def get(index):
        start = index * size
        end = min(item["bytes"], start + size) - 1
        path = parts / str(index)
        if path.exists() and path.stat().st_size == end - start + 1:
            return index
        for attempt in range(4):
            try:
                req = urllib.request.Request(item["url"], headers={"Range": f"bytes={start}-{end}"})
                with urllib.request.urlopen(req, timeout=90) as response:
                    if (
                        response.status != 206
                        or response.headers.get("Content-Range")
                        != f"bytes {start}-{end}/{item['bytes']}"
                    ):
                        raise ValueError("Server range identity mismatch")
                    data = response.read(end - start + 2)
                if len(data) != end - start + 1:
                    raise ValueError("Incomplete range")
                path.write_bytes(data)
                return index
            except Exception:
                if attempt == 3:
                    raise
                time.sleep(2)

    count = math.ceil(item["bytes"] / size)
    with ThreadPoolExecutor(max_workers=4) as pool:
        for i, future in enumerate(as_completed([pool.submit(get, j) for j in range(count)]), 1):
            future.result()
            if i % 10 == 0 or i == count:
                print(f"Validated model ranges {i}/{count}", flush=True)
    assembled = destination.with_suffix(".assembled.partial")
    with assembled.open("wb") as output:
        for i in range(count):
            with (parts / str(i)).open("rb") as part:
                shutil.copyfileobj(part, output)
    if assembled.stat().st_size != item["bytes"] or sha(assembled) != item["sha256"]:
        raise ValueError("Assembled artifact hash mismatch; not promoted")
    assembled.replace(destination)
    print("Pinned model SHA-256 verified", flush=True)


if __name__ == "__main__":
    main()
