import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from persianasr.meeting_assistant import Meeting, answer, prepare_question
from scripts.windows_kit.launch import verify


@pytest.mark.parametrize("mutation", ["changed", "added", "missing"])
def test_kit_integrity_is_closed(tmp_path, mutation):
    f = tmp_path / "module.py"
    f.write_bytes(b"abc")
    (tmp_path / "manifest.json").write_text(
        json.dumps({"module.py": hashlib.sha256(b"abc").hexdigest()})
    )
    assert len(verify(tmp_path)) == 64
    if mutation == "missing":
        f.rename(tmp_path.parent / (tmp_path.name + "-missing"))
    elif mutation == "added":
        (tmp_path / "unexpected.txt").write_bytes(b"extra")
    else:
        f.write_bytes(b"altered")
    with pytest.raises(ValueError):
        verify(tmp_path)


def test_closed_package_inputs():
    base = Path("scripts/windows_kit")
    names = (base / "package-files.txt").read_text().splitlines()
    assert names == sorted(set(names))
    for name in names:
        assert name.startswith("persianasr/") and ".." not in name
        assert (Path("src") / name).is_file()
        assert Path(name).suffix in {
            ".txt",
            ".py",
            ".js",
            ".css",
            ".html",
            ".jpg",
            ".woff2",
            ".json",
        }
    assert "persianasr/profile_probe.py" in names
    assert "persianasr/canvas/assistant.js" in names
    assert "persianasr/speaker_native.py" in names


def sample():
    texts = [
        "نتیجهٔ آزمایش شبکه و تأخیر سرویس بررسی شد.",
        "افت کیفیت شبکه و تأخیر سرویس به بررسی بیشتر نیاز دارد.",
        "خرید تجهیزات در دستور کار قرار گرفت.",
    ]
    regions = [
        SimpleNamespace(id=f"r-{i:032x}", text=t, start=i * 3, end=i * 3 + 2.5)
        for i, t in enumerate(texts)
    ]
    tracks = {str(i): {"ordinal": i, "label": None} for i in [1, 2]}
    attrs = {
        r.id: dict(state="single", speakers=[str(i % 2 + 1)], origin="model")
        for i, r in enumerate(regions)
    }
    return Meeting(SimpleNamespace(regions=regions), {}, {}, tracks, attrs)


def test_assistant_context_respects_scope():
    m = sample()
    q = "بحث نتیجهٔ آزمایش شبکه در سالن چه بود؟"
    reply = answer(prepare_question(m, q))
    assert [g["citations"][0]["quote"] for g in reply["groups"]] == [
        r.text for r in m.snapshot.regions[:2]
    ]
    for qualifier in ["گویندهٔ ۱ ", "00:01 "]:
        plan = prepare_question(m, qualifier + q)
        assert plan.retrieved == (m.snapshot.regions[0].id,)
        assert all(c["region_id"] == plan.retrieved[0] for c in plan.candidates)


def test_assistant_neighbor_does_not_establish_topic():
    plan = prepare_question(sample(), "بحث پرداخت ارزی بیمهٔ شبکه چه بود؟")
    assert plan.kind == "insufficient" and not plan.candidates
