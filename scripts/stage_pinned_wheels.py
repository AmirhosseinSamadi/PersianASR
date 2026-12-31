"""Opt-in staging only. Match existing pins and official hashes without installing."""

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import urlopen

from packaging.utils import parse_wheel_filename

DEST = Path(".test-temp/release-wheels")
CACHE = Path("outputs/release-qualification/wheelhouse")


def stage(entry):
    filename, old = entry
    name, version, _, tags = parse_wheel_filename(filename)
    url = f"https://pypi.org/pypi/{name}/{version}/json"
    with urlopen(url, timeout=30) as stream:
        data = json.load(stream)
    for row in data["urls"]:
        if row["yanked"] or row["packagetype"] != "bdist_wheel":
            continue
        actual = row["filename"]
        if actual != Path(actual).name:
            continue
        key, ver, _, wheel_tags = parse_wheel_filename(actual)
        if key != name or version != ver or not tags.intersection(wheel_tags):
            continue
        sha = row["digests"]["sha256"]
        if (
            actual == filename
            and sha == old
            and (CACHE / actual).is_file()
            and hashlib.sha256((CACHE / actual).read_bytes()).hexdigest() == sha
        ):
            return actual, sha
        target = DEST / actual
        address = urlsplit(row["url"])
        if (
            address.scheme != "https"
            or address.hostname != "files.pythonhosted.org"
            or row["size"] > 8000000
        ):
            raise ValueError(actual)
        if not target.exists():
            with urlopen(row["url"], timeout=45) as response:
                blob = response.read(row["size"] + 1)
            if len(blob) != row["size"] or hashlib.sha256(blob).hexdigest() != sha:
                raise ValueError(actual)
            with target.open("xb") as f:
                f.write(blob)
        if hashlib.sha256(target.read_bytes()).hexdigest() != sha:
            raise ValueError(actual)
        print("staged", actual, flush=True)
        return actual, sha
    raise ValueError(filename)


if __name__ == "__main__":
    DEST.mkdir(parents=True, exist_ok=True)
    pins = json.loads(Path("scripts/windows_kit/wheels.json").read_bytes())
    with ThreadPoolExecutor(max_workers=3) as workers:
        results = dict(workers.map(stage, pins.items()))
    (DEST / "verified.json").write_text(json.dumps(results, indent=2))
    print("verified", len(results))
