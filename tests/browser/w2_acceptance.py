"""Run the real Studio and Chrome against temporary, synthetic data for W2."""

import argparse
import json
import os
import subprocess
import sys
import wave
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]


def scenario(chrome, output, package):
    sys.path[:0] = [str(package), str(ROOT / "tests"), str(ROOT / "tests/integration")]
    from conftest import bound_example
    from test_studio import submit
    from test_studio_intelligence import get, put, running, write_body

    import persianasr
    from persianasr.studio_intelligence import FILENAME
    from persianasr.studio_meeting import prepare

    assert Path(persianasr.__file__).is_relative_to(package)
    print(
        "Application module root verified:",
        "packaged wheel" if package != ROOT / "src" else "checkout",
        flush=True,
    )

    example = json.loads(
        (ROOT / "tests/fixtures/meeting-intelligence-v1.fa.json").read_text(encoding="utf-8")
    )[0]
    # Extend the approved practice meeting with independently cited synthetic notes.
    regions_template = example["source_snapshot"]["regions"]
    ledger = example["report"]["facts"]
    topics = example["report"]["presentation"]["topics"]
    for group, unit in enumerate(("ورودی", "گزارش", "پشتیبان"), 1):
        fact_ids = []
        for sample in range(1, 7):
            member = f"w2-{group}-{sample}"
            phrase = (
                f"در آزمون {unit}، فایل نمونهٔ شمارهٔ {sample} بررسی شد. "
                f"زمان ثبت نتیجه برای این فایل {sample + group} ثانیه بود."
            )
            regions_template.append({"id": member, "text": phrase, "start": None, "end": None})
            ledger.append(
                {
                    "id": member,
                    "kind": "discussion",
                    "state": None,
                    "text": phrase,
                    "evidence": [{"region_id": member, "quote": phrase, "role": "support"}],
                    "condition": None,
                    "owner": None,
                    "deadline": None,
                    "relations": [],
                }
            )
            fact_ids.append(member)
        topics.append(
            {"id": f"w2-topic-{group}", "title": f"نتایج آزمون {unit}", "fact_ids": fact_ids}
        )
    regions = [
        dict(region, start=region["start"] / 4, end=region["end"] / 4)
        if region["start"] is not None
        else region
        for region in example["source_snapshot"]["regions"]
    ]
    with TemporaryDirectory(prefix="persianasr-w2-browser-") as scratch:
        scratch = Path(scratch)
        wav_path = scratch / "synthetic.wav"
        with wave.open(str(wav_path), "wb") as wav:
            wav.setparams((1, 2, 16000, 240000, "NONE", "not compressed"))
            wav.writeframes(b"\x01\x00" * 240000)
        with running(scratch / "studio", regions) as studio:
            job = submit(studio, wav_path)
            assert job["status"] == "done", job.get("error")
            identifier = job["id"]
            base = "/api/jobs/" + identifier + "/meeting-intelligence"
            source = prepare(studio[1], identifier)
            report = bound_example.__wrapped__()(example, source)["report"]
            body = write_body(report, source)
            assert put(studio, base, body)[0] == 200
            body["expected_revision"] = 1
            body["overview"]["title"] = "آمادگی گزارش آزمایشی آفلاین"
            assert put(studio, base, body)[0] == 200
            report_path = studio[1].store.path(identifier, FILENAME)
            replace = Path.replace
            failures = []

            def fail_selected_replace(path, target):
                if target == report_path:
                    latest = json.loads(path.read_text(encoding="utf-8"))["versions"][-1]
                    if latest["report"]["overview"]["title"] == "آزمون شکست ذخیره":
                        failures.append(target)
                        raise OSError("Injected test failure before replacing the committed report")
                return replace(path, target)

            with patch.object(Path, "replace", fail_selected_replace):
                subprocess.run(
                    [
                        "node",
                        str(ROOT / "tests/browser/w2_browser.cjs"),
                        str(chrome),
                        str(scratch / "chrome"),
                        f"http://127.0.0.1:{studio[0].server_port}",
                        identifier,
                        str(output),
                        str(wav_path),
                    ],
                    check=True,
                    env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
                )
            assert failures == [report_path]
            (studio[1].store.path(identifier, "input.wav")).rename(scratch / "retained-test.wav")
            subprocess.run(
                [
                    "node",
                    str(ROOT / "tests/browser/w2_browser.cjs"),
                    str(chrome),
                    str(scratch / "chrome-missing"),
                    f"http://127.0.0.1:{studio[0].server_port}",
                    identifier,
                    str(output),
                    str(wav_path),
                    "missing",
                ],
                check=True,
            )
        with running(scratch / "studio") as studio:
            report = get(studio, base)["report"]
            assert report["revision"] == 5
            assert get(studio, base + "?revision=4")["report"]["quality"]["review"]["status"] == (
                "reviewed"
            )
            assert get(studio, base)["source_state"] == "stale"
            assert len(get(studio, base + "-history")["revisions"]) == 5
            print("PASS J: Studio restart retained all five revisions and the reviewed revision")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chrome", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--wheel", type=Path, help="Exercise an unpacked offline-built wheel")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    if args.wheel:
        with TemporaryDirectory(prefix="persianasr-w2-wheel-") as installed:
            with ZipFile(args.wheel) as wheel:
                wheel.extractall(installed)
            scenario(args.chrome.resolve(), args.output.resolve(), Path(installed).resolve())
    else:
        scenario(args.chrome.resolve(), args.output.resolve(), ROOT / "src")
