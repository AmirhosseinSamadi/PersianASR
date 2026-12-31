"""Run native excerpt selection and Studio summary review on one isolated synthetic meeting."""

import argparse
import json
import subprocess
import sys
import wave
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]


def scenario(chrome, output):
    sys.path[:0] = [str(ROOT / part) for part in ("src", "tests", "tests/integration", "scripts")]
    from qualify_w3_5 import digest, runtime_settings, write
    from qualify_w3_9 import run_owned
    from test_studio_intelligence import get, running
    from test_studio_reviewed_summary import NEW_QUESTION, REJECTED, seed_summary, summary_regions

    from persianasr.meeting_summary_selection import choose_context, context_chunks
    from persianasr.studio_intelligence import FILENAME, history
    from persianasr.studio_meeting_service import release_asr, require_analysis_slot
    from persianasr.studio_reviewed_summary import SummaryWrite, capture, save

    def browser(studio, job, mode, scratch, audio):
        subprocess.run(
            [
                "node",
                str(ROOT / "tests/browser/w2_browser.cjs"),
                str(chrome),
                str(scratch / mode),
                f"http://127.0.0.1:{studio[0].server_port}",
                job,
                str(output),
                str(audio),
                mode,
            ],
            check=True,
        )

    with TemporaryDirectory(prefix="persianasr-w36-") as directory:
        scratch = Path(directory)
        audio = scratch / "synthetic.wav"
        with wave.open(str(audio), "wb") as stream:
            stream.setparams((1, 2, 16000, 240000, "NONE", "not compressed"))
            stream.writeframes(b"\x01\x00" * 240000)
        root = scratch / "studio"
        with running(root, summary_regions()) as studio:
            state = studio[1]
            job, source, canonical, route = seed_summary(studio, audio)
            settings, artifacts = runtime_settings()
            request = SummaryWrite(
                operation="generate",
                expected_report_revision=3,
                expected_source_fingerprint=source.fingerprint,
                expected_summary_revision=0,
            )
            filename = state.store.path(job, FILENAME)
            before = filename.read_bytes()
            with state.lock:
                require_analysis_slot(state)
                plan = capture(state, job, request)
                state.analysis_busy = True
            chunks = tuple(context_chunks(plan))
            assert len(chunks) >= 4 and len({topic for topic, _ in chunks}) == 3
            seed_history = json.loads(before)
            pins = [
                "configs/meeting-demo-profile.json",
                "src/persianasr/meeting_summary_selection.py",
                "src/persianasr/meeting_reviewed_summary.py",
                "src/persianasr/studio_reviewed_summary.py",
                "src/persianasr/intelligence.js",
                "tests/browser/w36_summary_scenarios.cjs",
                "tests/integration/test_studio_reviewed_summary.py",
            ]
            write(
                output / "qualified-input.json",
                {
                    "frozen_history": seed_history,
                    "native_chunks": [
                        {"topic": topic, "region_ids": [item.region_id for item in items]}
                        for topic, items in chunks
                    ],
                    "sha256": {file: digest(ROOT / file) for file in pins},
                    "runtime_artifacts": artifacts,
                },
            )

            def infer():
                release_asr(state)
                result = {}

                def select(server, gate, destination, observed):
                    gate.check()
                    selected, traces = choose_context(server, plan)
                    gate.check()
                    result["selected"] = selected
                    observed["completed_chunks"] = len(traces)
                    write(destination / "native-responses.json", traces)

                return run_owned(settings, output / "native", select), result

            native, result = state.pool.submit(infer).result(timeout=settings.timeout_seconds + 60)
            with state.lock:
                if native["released"]:
                    state.analysis_busy = False
            assert native["result"] == "passed", native
            assert native["completed_chunks"] == len(chunks)
            version = save(
                state,
                job,
                request,
                native_context=result["selected"],
                model_id=settings.model_id,
            )
            assert (
                version["method"] == "native_context_selection" and filename.read_bytes() == before
            )
            draft = get(studio, route)
            assert REJECTED not in json.dumps(draft["document"], ensure_ascii=False)
            assert {
                topic["title"] for topic in draft["document"]["topics"] if topic["context"]
            } == {title for title, _ in plan.topics.values()}
            write(output / "native-reviewable-document.json", draft)
            browser(studio, job, "w36-review", scratch, audio)
            final = get(studio, route)
            archived = get(studio, route + "?summary=2")
            assert archived["document"] == draft["document"] and archived["historical"]
            assert (
                get(studio, canonical + "?revision=3")["report"]
                == seed_history["versions"][-1]["report"]
            )
            assert (
                history(state, job).versions[2].source_snapshot.model_dump(mode="json")
                == seed_history["versions"][-1]["source_snapshot"]
            )
            for name, revision in (
                ("native-reviewed-report.fa.md", 2),
                ("regenerated-reviewed-report.fa.md", 4),
            ):
                contents = (output / f"{job}-reviewed-summary-{revision}.md").read_bytes()
                assert REJECTED.encode() not in contents
                assert (NEW_QUESTION.encode() in contents) == (revision == 4)
                (output / name).write_bytes(contents)
            write(output / "regenerated-reviewable-document.json", final)
        with running(root) as restarted:
            assert get(restarted, route) == final
            assert get(restarted, route + "?summary=2") == archived
            browser(restarted, job, "w36-restart", scratch, audio)

    write(
        output / "browser-acceptance.json",
        {
            "status": "passed",
            "meeting_source": "human-authored synthetic Persian, no real ASR",
            "regions": len(source.regions),
            "topics": len({topic for topic, _ in chunks}),
            "native_chunks": len(chunks),
            "version_history": [1, 2, 3, 4],
            "canonical_report_revisions": [3, 6],
            "external_page_requests": 0,
            "exact_old_report_and_snapshot_verified": True,
            "screenshots": sorted(path.name for path in output.glob("w36-*.png")),
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chrome", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    scenario(args.chrome.resolve(), args.output.resolve())
