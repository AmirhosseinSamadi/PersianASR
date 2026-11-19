"""C1.2C isolated completed-ASR -> real provider -> edit/save/restart acceptance."""

import argparse
import hashlib
import json
import shutil
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread
from time import monotonic, sleep

from persianasr.config import AppConfig
from persianasr.studio import StudioServer, StudioState
from persianasr.studio_meeting import read_report

ROOT = Path(__file__).resolve().parents[1]
AREA = ROOT / "external-assets/diagnostics/c12c"
JOB = "1e717152-4824-4705-92c2-afcf88c687b4"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--store", default=".test-temp/c12c-studio-final")
    parser.add_argument("--candidate", default="final-compact-ids")
    args = parser.parse_args()
    origin = ROOT / ".test-temp/c12b-real-studio" / JOB
    store = ROOT / args.store
    target = store / JOB
    if target.exists():
        raise RuntimeError("Preserve existing C1.2C acceptance job; use a fresh isolated run")
    assert target.resolve().is_relative_to(ROOT.resolve())
    original_hashes = {}
    for src in origin.rglob("*"):
        if not src.is_file() or src.name == "meeting-report.v1.json":
            continue
        relative = src.relative_to(origin)
        original_hashes[str(relative)] = digest(src)
        dest = target / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
    config = AppConfig(
        meeting_generation_enabled=True,
        meeting_provider_config=AREA / args.candidate / "provider.json",
    )
    app = AREA / "studio-config.json"
    app.write_text(config.model_dump_json(indent=2), encoding="utf-8")
    state = StudioState(store, config)
    server = StudioServer(state, 0)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()

    def request(method, path, body=None):
        connection = HTTPConnection("127.0.0.1", server.server_port, timeout=30)
        try:
            connection.request(
                method,
                path,
                body=body,
                headers={"X-PersianASR-Token": state.token, "Content-Type": "application/json"},
            )
            response = connection.getresponse()
            result = json.loads(response.read())
            if response.status >= 400:
                raise RuntimeError(f"HTTP {response.status}: {result}")
            return result
        finally:
            connection.close()

    start = monotonic()
    try:
        assert request("GET", "/api/jobs/" + JOB)["status"] == "done"
        request("POST", "/api/jobs/" + JOB + "/meeting-report")
        while True:
            task = request("GET", "/api/jobs/" + JOB + "/meeting-analysis")
            if task["status"] not in ("queued", "running"):
                break
            if monotonic() - start > 1850:
                raise TimeoutError("Analysis exceeded acceptance deadline")
            sleep(0.5)
        assert task["status"] == "completed", task
        report = request("GET", "/api/jobs/" + JOB + "/meeting-report")["report"]
        assert report["review_status"] == "needs_review" and not report["provider"]["simulated"]
        assert len(report["findings"]) == 24
        (AREA / "real-report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        from persianasr.meeting import ReportWrite

        edited = {key: report[key] for key in ReportWrite.model_fields}
        edited["executive_summary"] += (
            "\nیادداشت آزمون ذخیره‌سازی عامل؛ تأیید انسانی انجام نشده است."
        )
        edited["review_status"] = "edited"
        saved = request(
            "PUT",
            "/api/jobs/" + JOB + "/meeting-report",
            json.dumps(edited, ensure_ascii=False).encode(),
        )
        assert saved["revision"] == 2
        assert request("GET", "/api/jobs/" + JOB + "/meeting-report")["report"] == saved
        assert saved["findings"] == report["findings"]
        for name, expected in original_hashes.items():
            assert digest(origin / name) == digest(target / name) == expected
        evidence = {
            "status": "technical API acceptance passed",
            "store": str(store),
            "job_id": JOB,
            "source_kind": "existing completed real ASR job; single-speaker software test",
            "new_asr_inference_run": False,
            "historical_asr_files_unchanged": True,
            "asr_file_sha256": original_hashes,
            "initial_review_status": report["review_status"],
            "saved_revision": 2,
            "saved_review_status": "edited",
            "independent_human_review": "pending",
            "model": report["provider"],
            "analysis": task,
            "workflow_seconds": monotonic() - start,
        }
    finally:
        server.shutdown()
        server.server_close()
        state.close()
        thread.join(timeout=3)
    rollback = StudioState(store, AppConfig())
    try:
        assert read_report(rollback, JOB)["report"] == saved
        evidence["default_configuration_restart_readback"] = True
    finally:
        rollback.close()
    (AREA / "studio-acceptance.json").write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (AREA / "real-report-agent-edited.json").write_text(
        json.dumps(saved, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("Real provider, findings, needs_review, edit/save/restart and ASR preservation passed.")


if __name__ == "__main__":
    main()
