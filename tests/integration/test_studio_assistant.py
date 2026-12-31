"""Use authored transcript fixtures for service invariants. Native acceptance is separate."""

import json
from hashlib import sha256
from threading import Event

import pytest
from test_studio import request, submit
from test_studio_finding_review import make_fact, mutation
from test_studio_intelligence import put, running
from test_studio_reviewed_summary import seed_summary, summary_regions

from persianasr import studio_assistant
from persianasr.backends.mock import MockBackend
from persianasr.meeting_assistant import LexicalIndex, normalize, tokenize
from persianasr.meeting_local import RuntimeCleanupError
from persianasr.schemas import ModelInfo
from persianasr.studio_intelligence import FILENAME, _current


@pytest.fixture
def authored(monkeypatch, wav_factory):
    # This fixture deliberately substitutes authored ASR regions. Its verdicts are unit
    # and integration only; the native browser/LLM evidence never uses this substitution.
    monkeypatch.setattr(
        MockBackend,
        "model_info",
        lambda self: ModelInfo(
            id="mock", revision="test-fixture", runtime="authored-source-for-tests"
        ),
    )
    return wav_factory(frames=240000)


def ask(studio, base, question, previous=None):
    return request(
        studio,
        "POST",
        base,
        json.dumps({"question": question, "previous": previous}, ensure_ascii=False).encode(),
        headers={"Content-Type": "application/json"},
    )


def read(studio, base):
    return json.loads(request(studio, "GET", base)[1])


def conversation(job):
    return f"/api/jobs/{job}/meeting-assistant"


def intake_receipt(studio, job, wav):
    store = studio[1].store
    store.write(
        store.path(job, "speaker-audio-receipt.v1.json"),
        {
            "schema_version": "studio-speaker-audio-receipt-1.0",
            "job_id": job,
            "audio_sha256": sha256(wav.read_bytes()).hexdigest(),
        },
    )


def test_persian_unicode_and_rank_keep_original_text_separate():
    assert normalize("كتابِ‌۱۲٣ API") == "کتاب 123 api"
    index = LexicalIndex([("a", "پشتیبان‌گیری Gateway مرحلهٔ ۱۲"), ("b", "درس فارسی")])
    assert index.rank(tokenize("پشتیبان گیری گیتوی ١٢", query=True)) == ["a"]
    assert index.rank(["ناموجود"]) == []


def test_scoped_reviewed_answer_follow_up_copyable_evidence_and_restart(tmp_path, authored):
    with running(tmp_path, summary_regions()) as studio:
        studio[1].assistant.profile = None
        job, *_ = seed_summary(studio, authored)
        intake_receipt(studio, job, authored)
        route = conversation(job)
        report_path = studio[1].store.path(job, FILENAME)
        original = report_path.read_bytes()
        assert ask(studio, route, "تصمیم مشروط محیط داخلی چه بود؟")[0] == 202
        first = read(studio, route)["turns"][0]
        assert first["answer"]["kind"] == "reviewed"
        assert ("شرط", "تأیید کتبی واحد ایمنی") in [
            tuple(pair) for pair in first["answer"]["groups"][0]["fields"]
        ]
        assert ask(studio, route, "و شرطش؟", first["id"])[0] == 202
        assert read(studio, route)["turns"][-1]["answer"]["anchors"] == ["privacy-decision"]
        locator = f"{route}-citation?turn={first['id']}&group=0&citation=0"
        assert read(studio, locator)["region"]["text"].startswith("تصویب شد آزمون")
        status, audio = request(studio, "GET", locator + "&audio=1")
        assert status == 200 and audio == authored.read_bytes()
        assert report_path.read_bytes() == original
        second = submit(studio, authored)["id"]
        assert read(studio, conversation(second))["turns"] == []
        assert ask(studio, conversation(second), "و شرطش؟", first["id"])[0] == 409
        assert request(studio, "GET", locator, token=False)[0] == 403
        assert request(studio, "DELETE", route, token=False)[0] == 403
    with running(tmp_path, summary_regions()) as studio:
        assert len(read(studio, route)["turns"]) == 2
        assert request(studio, "DELETE", route)[0] == 200
        assert read(studio, route)["turns"] == []
        assert report_path.read_bytes() == original


def test_review_changes_mark_history_and_rejected_content_is_never_promoted(tmp_path, authored):
    with running(tmp_path, summary_regions()) as studio:
        studio[1].assistant.profile = None
        job, source, canonical, _ = seed_summary(studio, authored, finalize=False)
        route = conversation(job)
        assert ask(studio, route, "چه تصمیمی گزارش خام را منتشر کرد؟")[0] == 202
        current = read(studio, route)["turns"][0]
        assert "reject-public" not in current["answer"]["anchors"]
        assert ask(studio, route, "کدام تصمیم گزارش خام در کانال عمومی رد شد؟")[0] == 202
        rejected = read(studio, route)["turns"][-1]
        assert rejected["answer"]["groups"][0]["disposition"] == "rejected"
        status, _ = mutation(
            studio,
            canonical,
            source,
            2,
            [{"op": "add", "fact": make_fact(source.regions[34], "open_question", "open")}],
        )
        assert status == 200
        assert all(t["historical"] for t in read(studio, route)["turns"])
        assert ask(studio, route, "و همان؟", rejected["id"])[0] == 409
        locator = f"{route}-citation?turn={rejected['id']}&group=0&citation=0"
        assert request(studio, "GET", locator)[0] == 409
        assert request(studio, "GET", locator + "&audio=1")[0] == 409


def test_playback_rejects_replaced_retained_wav(tmp_path, authored):
    with running(tmp_path, summary_regions()) as studio:
        studio[1].assistant.profile = None
        job, *_ = seed_summary(studio, authored)
        intake_receipt(studio, job, authored)
        route = conversation(job)
        assert ask(studio, route, "مسئول رسید آزمون کیست؟")[0] == 202
        first = read(studio, route)["turns"][0]
        retained = studio[1].store.path(job, "input.wav")
        data = bytearray(retained.read_bytes())
        data[-1] ^= 0x01
        retained.write_bytes(data)
        locator = f"{route}-citation?turn={first['id']}&group=0&citation=0"
        assert request(studio, "GET", locator)[0] == 200
        assert request(studio, "GET", locator + "&audio=1")[0] == 409


@pytest.mark.parametrize("transition", ["cancel", "source-change", "cleanup-failure"])
def test_worker_admission_cancellation_and_no_stale_write(
    tmp_path,
    authored,
    monkeypatch,
    transition,
):
    begun, advance = Event(), Event()

    def fake_select(profile, question, candidates, cancel, metrics, ready):
        begun.set()
        assert advance.wait(5)
        if transition == "cleanup-failure":
            raise RuntimeCleanupError("injected cleanup failure")
        return [1]

    monkeypatch.setattr(studio_assistant, "native_select", fake_select)
    with running(tmp_path, summary_regions()) as studio:
        job, *_ = seed_summary(studio, authored)
        route = conversation(job)
        studio[1].assistant.profile = object()
        assert ask(studio, route, "چرا اعضا نسخهٔ نمونه راهنما را بررسی کردند؟")[0] == 202
        try:
            assert begun.wait(5)
            assert studio[1].analysis_busy
            assert request(studio, "DELETE", route)[0] == 409
            if transition == "cancel":
                assert request(studio, "POST", route + "-cancel")[0] == 202
            elif transition == "source-change":
                transcript, source = _current(studio[1], job)
                assert (
                    put(
                        studio,
                        f"/api/jobs/{job}/region-draft",
                        {
                            "revision": source.draft_revision,
                            "text": transcript.raw_text,
                            "title": "عنوان بازبینی شده",
                        },
                    )[0]
                    == 200
                )
        finally:
            advance.set()
        studio[1].pool.submit(lambda: None).result(timeout=6)
        view = read(studio, route)
        assert view["turns"] == []
        if transition == "cancel":
            assert view["task"]["status"] == "cancelled"
        else:
            assert view["task"]["error"] == transition.replace("-", "_").replace(
                "cleanup_failure", "runtime_cleanup"
            ).replace("source_change", "source_changed")
        assert studio[1].analysis_busy == (transition == "cleanup-failure")
