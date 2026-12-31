"""Opt-in acquisition of the public Shenasa test set. Keep all media outside the kit."""

import hashlib
import json
import re
import time
from pathlib import Path
from urllib.request import urlopen

REV = "434379cbe6c44e5cd5e66bd8a8704b0c580d41ba"
NAME = "shenasa/persian-colloquial-spontaneous-test"
DATA = Path(".test-temp/release-speech")


def fetch(url):
    for i in range(4):
        try:
            with urlopen(url, timeout=35) as stream:
                return stream.read(5_000_001)
        except OSError:
            if i == 3:
                raise
            time.sleep(i + 1)


def acquire():
    DATA.mkdir(exist_ok=True, parents=True)
    url = f"https://huggingface.co/api/datasets/{NAME}/revision/{REV}?blobs=true"
    meta = json.loads(fetch(url))
    if meta["sha"] != REV or meta["cardData"]["license"] != "cc-by-4.0":
        raise ValueError("Source revision or license changed")
    paths = []
    for row in meta["siblings"]:
        name = row["rfilename"]
        if not re.fullmatch(
            r"spontaneous/(metadata\.csv|audio/[A-Za-z0-9_-]+\.ogg)|README\.md", name
        ):
            continue
        p = DATA / name
        p.parent.mkdir(exist_ok=True, parents=True)
        data = (
            p.read_bytes()
            if p.exists()
            else fetch(f"https://huggingface.co/datasets/{NAME}/resolve/{REV}/{name}")
        )
        if not len(data) == row["size"] <= 5_000_000:
            raise ValueError("Length mismatch")
        digest = hashlib.sha256(data).hexdigest()
        if "lfs" in row:
            ok = digest == row["lfs"]["sha256"]
        else:
            git = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
            ok = git == row["blobId"]
        if not ok:
            raise ValueError("Dataset integrity mismatch")
        if not p.exists():
            with p.open("xb") as f:
                f.write(data)
        paths.append(dict(name=name, bytes=len(data), sha256=digest))
        print(len(paths), flush=True)
    if len(paths) != 42:
        raise ValueError("Incomplete test set")
    (DATA / "receipt.json").write_text(json.dumps(paths, indent=2))


if __name__ == "__main__":
    acquire()
