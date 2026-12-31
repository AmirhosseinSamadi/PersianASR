"""Compare hashes to publisher index metadata. Never download or execute wheels."""

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen

from packaging.utils import parse_wheel_filename


def compare(item):
    file, sha = item
    name, version, *_ = parse_wheel_filename(file)
    url = f"https://pypi.org/pypi/{name}/{version}/json"
    try:
        with urlopen(url, timeout=18) as stream:
            data = json.load(stream)
        match = any(
            row["filename"] == file and row["digests"]["sha256"] == sha and not row["yanked"]
            for row in data["urls"]
        )
        status = "matched" if match else "not confirmed"
    except (OSError, ValueError) as exc:
        status = type(exc).__name__
    return {"file": file, "sha256": sha, "metadata": url, "status": status}


if __name__ == "__main__":
    files = json.loads(Path("scripts/windows_kit/wheels.json").read_bytes())
    rows = json.loads(Path("docs/product/w6/inventory.json").read_bytes())
    files.update(
        {
            Path(item["path"]).name: item["sha256"]
            for item in rows["files"]
            if item["group"] == "speaker-wheels"
        }
    )
    with ThreadPoolExecutor(max_workers=3) as workers:
        results = list(workers.map(compare, files.items()))
    Path("docs/product/release-checks/origins.json").write_text(json.dumps(results, indent=2))
    print(len(results), sum(r["status"] == "matched" for r in results))
