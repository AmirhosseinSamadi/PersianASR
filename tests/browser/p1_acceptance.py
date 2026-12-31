"""Exercise finding review with actual checkout Studio assets and isolated Chrome."""

import argparse
import json
import shutil
import subprocess
import sys
import wave
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]


def browser(studio, case, mode, scratch, audio, chrome, output):
    subprocess.run(
        [
            "node",
            str(ROOT / "tests/browser/w2_browser.cjs"),
            str(chrome),
            str(scratch / mode),
            f"http://127.0.0.1:{studio[0].server_port}",
            case,
            str(output),
            str(audio),
            mode,
        ],
        check=True,
    )


def archived_native(chrome, output, case):
    sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests"), str(ROOT / "tests/integration")]
    from test_studio_intelligence import get, running

    original = case / "meeting-intelligence.v1.json"
    original_bytes = original.read_bytes()
    report = json.loads(original_bytes)["versions"][-1]["report"]
    assert report["generation"]["provider"]["simulated"] is False
    with TemporaryDirectory(prefix="persianasr-p1-native-archive-") as directory:
        scratch = Path(directory)
        root = scratch / "studio"
        copied = root / case.name
        copied.mkdir(parents=True)
        for name in (
            "execution.json",
            "input.wav",
            "meeting-intelligence.v1.json",
            "region-draft.v1.json",
            "routing-request.json",
            "routing.json",
            "status.json",
            "transcript.v1.json",
        ):
            shutil.copyfile(case / name, copied / name)
        with running(root) as studio:
            route = f"/api/jobs/{case.name}/meeting-intelligence"
            browser(studio, case.name, "p1-native", scratch, copied / "input.wav", chrome, output)
            final = get(studio, route)
            assert final["report"]["quality"]["review"]["status"] == "reviewed"
            assert get(studio, route + "?revision=1")["report"] == report
        with running(root) as restarted:
            assert get(restarted, route) == final
            browser(
                restarted,
                case.name,
                "p1-native-restart",
                scratch,
                copied / "input.wav",
                chrome,
                output,
            )
    assert original.read_bytes() == original_bytes
    (output / "native-origin-acceptance.json").write_text(
        json.dumps(
            {
                "status": "passed",
                "source": case.relative_to(ROOT).as_posix(),
                "original_bytes_preserved": True,
                "native_inference_runs_this_milestone": 0,
                "reopened": True,
                "final_revision": final["report"]["revision"],
                "external_page_requests": 0,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def scenario(chrome, output):
    sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests"), str(ROOT / "tests/integration")]
    from test_studio_finding_review import approval, fixture_regions, make_fact, seed
    from test_studio_intelligence import get, put, running

    with TemporaryDirectory(prefix="persianasr-p1-browser-") as directory:
        scratch = Path(directory)
        audio = scratch / "synthetic.wav"
        with wave.open(str(audio), "wb") as stream:
            stream.setparams((1, 2, 16000, 240000, "NONE", "not compressed"))
            stream.writeframes(b"\x01\x00" * 240000)
        root = scratch / "studio"
        with running(root, fixture_regions(), analysis_replay=True) as studio:
            replay, _, replay_route = seed(studio, audio)
            manual, source, route = seed(studio, audio, replay=False)
            initial = {
                "expected_revision": 0,
                "expected_source_fingerprint": source.fingerprint,
                "overview": {
                    "title": "آزمون نهایی انسانی",
                    "meeting_date": None,
                    "context_fact_ids": [],
                },
                "facts": [
                    {
                        "id": "legacy-manual",
                        **make_fact(source.regions[3], "confirmed_decision", "active"),
                    }
                ],
                "presentation": {"quick_recap": [], "topics": []},
                "assessed_region_ids": [region.id for region in source.regions],
            }
            assert put(studio, route, initial)[0] == 200
            assert approval(studio, route, source, 1)[0] == 200
            browser(studio, replay, "p1-review", scratch, audio, chrome, output)
            browser(studio, manual, "p1-final", scratch, audio, chrome, output)
            final = get(studio, route)
            corrected = get(studio, replay_route)
            assert final["report"]["quality"]["review"]["status"] == "reviewed"
            assert corrected["finding_review"]["ai-wrong"]["disposition"] == "rejected"
        with running(root) as restarted:
            assert get(restarted, route) == final
            assert get(restarted, replay_route) == corrected
            browser(restarted, manual, "p1-restart", scratch, audio, chrome, output)
    with (output / "browser-acceptance.json").open("x", encoding="utf-8") as file:
        json.dump(
            {
                "status": "passed",
                "build": "current checkout production assets",
                "ai_origin": "actual controlled worker with explicitly simulated replay",
                "approval_origin": "separate synthetic manual report eligible for local approval",
                "external_page_requests": 0,
                "reopened_both_jobs": True,
                "screenshots": sorted(path.name for path in output.glob("p1-*.png")),
            },
            file,
            ensure_ascii=False,
            indent=2,
        )
        file.write("\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chrome", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--native-case", type=Path, help="Copy a previously qualified synthetic job"
    )
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    if args.native_case:
        archived_native(args.chrome.resolve(), args.output.resolve(), args.native_case.resolve())
    else:
        scenario(args.chrome.resolve(), args.output.resolve())
