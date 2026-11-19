"""Real isolated audio -> ASR -> local meeting report -> edit/save/reopen acceptance."""

import argparse
import hashlib
import json
import time
from http.client import HTTPConnection
from threading import Thread

from persianasr.config import AppConfig
from persianasr.studio import StudioServer, StudioState
from scripts.acquire_meeting_assets import ASSETS, ROOT
from scripts.validate_meeting_native import settings


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--layers", type=int, default=37)
    parser.add_argument("--existing-job", default=None)
    args = parser.parse_args()
    cfg = settings("cuda", args.layers).model_copy(
        update={
            "context_tokens": 4096,
            "output_tokens": 1536,
            "timeout_seconds": 1800.0,
            "kv_offload": True,
            "mmap": True,
        }
    )
    path = ASSETS / "diagnostics/validated-provider.json"
    path.write_text(cfg.model_dump_json(indent=2), encoding="utf-8")
    config = AppConfig(
        file_profiles_enabled=True,
        default_file_profile="turbo-gpu-strict",
        meeting_generation_enabled=True,
        meeting_provider_config=path,
    )
    app_path = ASSETS / "diagnostics/validation-studio.json"
    app_path.write_text(config.model_dump_json(indent=2), encoding="utf-8")
    store = ROOT / ".test-temp/c12b-real-studio"
    state = StudioState(store, config)
    server = StudioServer(state, 0)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()

    def request(method, path, body=None):
        conn = HTTPConnection("127.0.0.1", server.server_port, timeout=30)
        try:
            conn.request(
                method,
                path,
                body=body,
                headers={
                    "X-PersianASR-Token": state.token,
                    "Content-Type": "application/json"
                    if method == "PUT"
                    else "application/octet-stream",
                },
            )
            result = conn.getresponse()
            raw = result.read()
            value = json.loads(raw)
            if result.status >= 400:
                raise RuntimeError(f"{result.status}: {value}")
            return value
        finally:
            conn.close()

    source = ROOT / "outputs/studio-data/437ba8f3-6be2-44fb-bd0c-c9dd4245856a/input.wav"
    original_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    started = time.monotonic()
    try:
        if args.existing_job:
            job = args.existing_job
            record = request("GET", "/api/jobs/" + job)
            assert (
                hashlib.sha256((store / job / "input.wav").read_bytes()).hexdigest()
                == original_hash
            )
        else:
            job = request(
                "POST", "/api/jobs?profile=turbo-gpu-strict&mode=auto", source.read_bytes()
            )["id"]
            while True:
                record = request("GET", "/api/jobs/" + job)
                if record["status"] in ("done", "failed", "cancelled"):
                    break
                if time.monotonic() - started > 600:
                    raise TimeoutError("ASR timeout")
                time.sleep(0.5)
            assert record["status"] == "done", record
            assert record["execution"]["actual_device"] == "cuda", record["execution"]
        while request("GET", "/api/info").get("active_job_id") is not None:
            time.sleep(0.1)
        asr_elapsed = (
            record["result"]["processing"]["duration_seconds"]
            if args.existing_job
            else time.monotonic() - started
        )
        print("Real ASR completed: " + job, flush=True)
        directory = store / job
        hashes = {
            str(p.relative_to(directory)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in directory.rglob("*")
            if p.is_file()
        }
        request("POST", "/api/jobs/" + job + "/meeting-report")
        previous = None
        analysis_start = time.monotonic()
        while True:
            progress = request("GET", "/api/jobs/" + job + "/meeting-analysis")
            marker = (progress["status"], progress.get("stage"), progress.get("batch"))
            if marker != previous:
                print(json.dumps(progress, ensure_ascii=True), flush=True)
                previous = marker
            if progress["status"] not in ("queued", "running"):
                break
            if time.monotonic() - analysis_start > 1900:
                raise TimeoutError("Analysis timeout")
            time.sleep(1)
        assert progress["status"] == "completed", progress
        response = request("GET", "/api/jobs/" + job + "/meeting-report")
        report = response["report"]
        assert not report["provider"]["simulated"]
        (ASSETS / "diagnostics/first-real-report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        fields = [
            "revision",
            "source_fingerprint",
            "executive_summary",
            "main_topics",
            "decisions",
            "action_items",
            "warnings",
            "review_status",
        ]
        edited = {k: report[k] for k in fields}
        edited.update(
            executive_summary=report["executive_summary"] + "\nیادداشت آزمایشی ذخیره‌سازی.",
            review_status="edited",
        )
        saved = request(
            "PUT",
            "/api/jobs/" + job + "/meeting-report",
            json.dumps(edited, ensure_ascii=False).encode(),
        )
        assert saved["revision"] == report["revision"] + 1
        assert request("GET", "/api/jobs/" + job + "/meeting-report")["report"] == saved
        for name, digest in hashes.items():
            assert hashlib.sha256((directory / name).read_bytes()).hexdigest() == digest
        assert hashlib.sha256(source.read_bytes()).hexdigest() == original_hash
        evidence = {
            "status": "passed",
            "audio_kind": "authorized Persian software-test recording; not a multi-speaker meeting",
            "job_id": job,
            "store": str(store),
            "source_audio": str(source),
            "source_audio_sha256": original_hash,
            "asr_execution": record["execution"],
            "asr_seconds": asr_elapsed,
            "asr_timing_scope": "stored core processing duration"
            if args.existing_job
            else "upload-to-completion wall time",
            "asr_reused_from_native_attempt": args.existing_job is not None,
            "analysis": progress,
            "report_id": report["report_id"],
            "report_revision": saved["revision"],
            "source_fingerprint": report["source_fingerprint"],
            "source_files_unchanged": True,
            "automated_edit_save_reload": True,
            "human_quality_review": "pending",
        }
    finally:
        server.shutdown()
        server.server_close()
        state.close()
        thread.join(timeout=3)
    rollback = StudioState(store, AppConfig())
    try:
        from persianasr.studio_meeting import read_report

        assert read_report(rollback, job)["report"] == saved
        evidence["default_cpu_restart_readback"] = True
    finally:
        rollback.close()
    (ASSETS / "diagnostics/studio-acceptance.json").write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("Audio/ASR/LLM/API/edit/restart acceptance passed", flush=True)


if __name__ == "__main__":
    main()
