"""Check the recorded Windows trial. Never issues a public release approval."""

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

from windows_kit.launch import digest, verify

D = Path("docs/product/release-checks")


def read(name):
    return json.loads((D / (name + ".json")).read_bytes())


def check():
    if not __debug__:
        raise RuntimeError("Checks require a non-optimized interpreter")
    k, installation = read("kit"), read("install")
    archive = Path(k["archive"])
    assert digest(archive) == k["sha256"] == installation["archive_sha256"]
    assert installation["verified_imports"] and installation["preflight_calls"] == 2
    assert k["private"] and not k["distribution_approved"]
    tree = archive.parent / "Studio"
    assert verify(tree)[:16] == archive.parent.name
    assert json.loads((tree / "manifest.json").read_bytes()) == k["manifest"]
    with ZipFile(archive) as bundle:
        assert sorted(bundle.namelist()) == sorted([*k["manifest"], "manifest.json"])
        assert bundle.read("manifest.json") == (tree / "manifest.json").read_bytes()
        for name, expected in k["manifest"].items():
            with bundle.open(name) as fp:
                assert hashlib.file_digest(fp, "sha256").hexdigest() == expected
    origins = read("origins")
    assert len(origins) == 35 and all(o["status"] == "matched" for o in origins)
    for o in origins:
        assert k["manifest"]["wheels/" + o["file"]] == o["sha256"]
    (wheel,) = (tree / "wheels").glob("persianasr-*.whl")
    assert digest(wheel) == k["wheel_sha256"]
    subprocess.run([sys.executable, "-B", "scripts/check_wheel.py", wheel], check=True)
    with ZipFile(wheel) as app:
        for name in Path("scripts/windows_kit/package-files.txt").read_text().splitlines():
            assert app.read(name) == (Path("src") / name).read_bytes(), name
    prior = read("../W6_1_1_ACCEPTANCE")["evidence_sha256"]
    for name, expected in prior.items():
        assert digest(D.parent / name) == expected, name
    browser, restore = read("browser/browser-run"), read("restore")
    exported = digest(D / "browser/reviewed-report.fa.md")
    assert exported == browser["exportSha256"] == restore["export_sha256"]
    assert restore["status"] == "reviewed"
    assert restore["revisions"] == list(range(browser["reportRevision"], 0, -1))
    assert all((D / "browser" / name).is_file() for name in browser["captures"])
    speakers = read("installed-speakers")
    assert speakers["distinct_dominant"] and speakers["detected"] == 2
    speech, audit = read("speech"), read("speech-audit")
    rows = speech["observations"]
    assert [r["index"] for r in rows] == list(range(40)) and not speech["failures"]
    assert audit["exact_audio"] == audit["cases"] == 40 and audit["distances"] == 160
    assert all((r["device"], r["precision"]) == ("cpu", "int8_float32") for r in rows)
    for key, rate in speech["micro"].items():
        scores = [r["metrics"][key] for r in rows]
        assert sum(s["errors"] for s in scores) / sum(s["reference_units"] for s in scores) == rate
    for m in [
        *speech["resources"],
        *browser["resources"],
        speakers["resources"],
        speakers["speaker"]["metrics"],
    ]:
        assert m["minimum_system_available_bytes"] >= 2**31 and m["peak_gpu_mib"] <= 3584
    assistant, replay = read("assistant"), read("p5-questions")
    assert assistant["answers"]["complete"] == 48 and not assistant["answers"]["critical"]
    assert len(replay) == 12 and all(x["passed"] for x in replay)
    assert "981 passed, 11 deselected" in (D / "python.txt").read_text("utf8")
    assert "7 passed, 4 skipped, 981 deselected" in (D / "extra.txt").read_text("utf8")
    js = (D / "js.txt").read_text("utf8")
    assert re.search(r"pass 139\b", js) and re.search(r"fail 0\b", js)
    print("Private trial receipts verified. Public release HOLD.")
    return dict(
        date="2026-12-17",
        version="0.9.0",
        platform="Windows x64, Python 3.12",
        private_workflow="PASS controlled single-machine CPU trial",
        release_candidate="HOLD",
        published=False,
        automatic_extraction=False,
        archive=k["archive"],
        archive_sha256=k["sha256"],
        origin_checks=len(origins),
        prior_hashes_verified=len(prior),
        notices_pending=k["missing_notice_paths"],
        regression=dict(python=981, additional=7, javascript=139, skipped=4, remote_ci="unrun"),
        browser=dict(
            synthetic=True,
            restored_revisions=restore["revisions"],
            export_sha256=exported,
            screenshots=len(browser["captures"]),
        ),
        speaker_check=dict(joined_clips=True, detected=speakers["detected"], der=None),
        assistant_development_replay=dict(complete=48, total=48, p5=12, independent=False),
        spontaneous_speech=dict(
            dataset="shenasa/persian-colloquial-spontaneous-test",
            revision=speech["revision"],
            profile="small-cpu",
            count=len(rows),
            duration_seconds=sum(r["duration"] for r in rows),
            timed_job_seconds=sum(r["seconds"] for r in rows),
            metrics=speech["micro"],
            resources=speech["resources"],
            independent_review=False,
        ),
        blockers=[
            "Small CPU spontaneous Persian recognition errors",
            "Consented multi-party meeting qualification and independent review",
            "Second physical Windows machine, supported device and format matrix",
            "Distribution decision, rights, notices, signing and clean delivery",
        ],
        evidence_sha256={
            p.relative_to(D).as_posix(): digest(p)
            for p in sorted(D.rglob("*"))
            if p.is_file() and p.name != "acceptance.json"
        },
    )


if __name__ == "__main__":
    result = check()
    receipt = D / "acceptance.json"
    if receipt.exists():
        if json.loads(receipt.read_bytes()) != result:
            raise SystemExit("Evidence changed. Preserve the old trial and review the difference.")
    else:
        with receipt.open("x", encoding="utf8") as output:
            json.dump(result, output, indent=2)
