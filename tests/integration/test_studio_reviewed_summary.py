"""Verify the W3.6 derivative against actual local Studio report history."""

import json
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_studio import request, submit
from test_studio_analysis_worker import edit_source
from test_studio_finding_review import approval, make_fact, mutation
from test_studio_intelligence import get, put, running

from persianasr.meeting_reviewed_summary import build_plan, compose, default_context
from persianasr.meeting_summary_selection import choose_context, context_chunks
from persianasr.studio_intelligence import FILENAME as CANONICAL
from persianasr.studio_intelligence import _current, history
from persianasr.studio_reviewed_summary import FILENAME

TOPICS = ("حریم داده و آزمون", "آموزش و راهنما", "پشتیبانی و زمان‌بندی")
REJECTED = "گزارش خام در کانال عمومی منتشر می‌شود"
NEW_QUESTION = "نسخهٔ نمونه در چه تاریخی بایگانی می‌شود؟"
SOURCE = (
    "بحث نخست دربارهٔ محیط اجرای آزمون و حریم داده بود.",
    "پیشنهاد شد گزارش خام در کانال عمومی منتشر شود. اعضا آن را رد کردند.",
    "تصویب شد آزمون در محیط داخلی اجرا شود، به شرط تأیید کتبی واحد ایمنی.",
    "مهسا پذیرفت رسید آزمون را تا چهارشنبه بفرستد.",
    "فهرست دسترسی‌ها در جلسه خوانده شد و اعضا دربارهٔ شیوهٔ ثبت آن گفت‌وگو کردند.",
    "آیا نگهبان به خروجی آزمون دسترسی خواندن دارد؟ پاسخی ثبت نشد.",
    "فرم بررسی دستگاه برای اعضا نمایش داده شد.",
    "دربارهٔ تفاوت دسترسی مهمان و ناظر توضیح داده شد.",
    "نمونهٔ ثبت رخداد در محیط داخلی بررسی شد.",
    "اعتبار فرم موجود هنوز موضوع گفت‌وگو بود.",
    "دبیر مسیر نگهداری ضمیمه‌ها را روی نقشه نشان داد.",
    "اعضا نمونهٔ بدون اطلاعات شخصی را مرور کردند.",
    "بخش دوم جلسه به آموزش کاربران و راهنمای کاربردی اختصاص داشت.",
    "دو شکل ارائهٔ راهنما از نظر خوانایی مقایسه شد.",
    "اعضا ثبت برخط بازخورد آموزش را تصویب کردند.",
    "نمونهٔ صفحهٔ نخست راهنما در جلسه نمایش داده شد.",
    "تهیهٔ نسخهٔ درشت‌خط را یکی از داوطلبان به عهده گرفت. نام و موعد گفته نشد.",
    "پرسیدند راهنما چند صفحه باشد؟ دبیر گفت دو صفحه و گروه پاسخ را ثبت کرد.",
    "شماره‌گذاری در نمونهٔ چاپی و نسخهٔ برخط مقایسه شد.",
    "برای واژه‌های تخصصی چند معادل پیشنهادی بررسی شد.",
    "اعضا تجربهٔ خواندن متن روی نمایشگر کوچک را گفتند.",
    "نمونه‌ای از ترتیب بخش‌ها برای خواندن سریع ارائه شد.",
    "دبیر دربارهٔ شیوهٔ گردآوری بازخورد توضیح داد.",
    "بخش پایانی مربوط به پشتیبانی و بازبینی زمان‌بندی بود.",
    "تقویم نمایشی پشتیبانی روی میز قرار گرفت.",
    "دو مسیر جداگانه برای گزارش خطا به بحث گذاشته شد.",
    "صورت‌جلسهٔ پیشین را برای مقایسهٔ زبان پیام خواندند.",
    "تصویب شد ثبت خرابی از مسیر داخلی انجام شود.",
    "پیمانه پذیرفت اگر سامانه باز شد، فهرست را تا شنبه آماده کند.",
    "آیا پیمانکار می‌تواند نسخهٔ قدیمی را بخواند؟ پرسش باز ماند.",
    "مسیر فعلی دریافت درخواست‌ها روی تخته رسم شد.",
    "در جلسه دربارهٔ خوانایی برچسب‌های خطا گفت‌وگو شد.",
    "نسخهٔ فرم فنی به عنوان نمونه در جلسه نمایش داده شد.",
    "دبیر شیوهٔ یافتن نسخه‌های بایگانی را شرح داد.",
    NEW_QUESTION + " پاسخی ثبت نشد.",
    "اعضا اطلاعات روی برگهٔ زمان‌بندی را مقایسه کردند.",
)


def summary_regions():
    return [
        {"text": text, "start": index * 0.4, "end": index * 0.4 + 0.3}
        for index, text in enumerate(SOURCE)
    ]


def seed_summary(studio, audio, *, finalize=True):
    job = submit(studio, audio)
    assert job["status"] == "done"
    identifier = job["id"]
    _, source = _current(studio[1], identifier)
    base = f"/api/jobs/{identifier}"
    canonical = base + "/meeting-intelligence"
    route = base + "/meeting-reviewed-summary"

    def row(identifier, index, kind, status, **values):
        return {"id": identifier, **make_fact(source.regions[index], kind, status, **values)}

    facts = [
        row("reject-public", 1, "confirmed_decision", "active", text=REJECTED),
        row(
            "privacy-decision",
            2,
            "conditional_decision",
            "pending_condition",
            text="آزمون در محیط داخلی اجرا شود.",
            condition="تأیید کتبی واحد ایمنی",
        ),
        row(
            "privacy-action",
            3,
            "action_commitment",
            "committed",
            text="مهسا رسید آزمون را می‌فرستد.",
            owner="مهسا",
            deadline="تا چهارشنبه",
        ),
        row(
            "privacy-question",
            5,
            "open_question",
            "open",
            text="آیا نگهبان به خروجی آزمون دسترسی خواندن دارد؟",
        ),
        row(
            "training-decision",
            14,
            "confirmed_decision",
            "active",
            text="بازخورد آموزش به‌صورت برخط ثبت شود.",
        ),
        row(
            "training-action",
            16,
            "action_commitment",
            "committed",
            text="یکی از داوطلبان نسخهٔ درشت‌خط را تهیه می‌کند.",
        ),
        row(
            "support-decision",
            27,
            "confirmed_decision",
            "active",
            text="خرابی از مسیر داخلی ثبت شود.",
        ),
        row(
            "support-action",
            28,
            "action_commitment",
            "conditional",
            text="پیمانه فهرست را آماده می‌کند.",
            owner="پیمانه",
            deadline="تا شنبه",
            condition="اگر سامانه باز شد",
        ),
        row(
            "support-question",
            29,
            "open_question",
            "open",
            text="آیا پیمانکار می‌تواند نسخهٔ قدیمی را بخواند؟",
        ),
    ]
    topics = [
        {"id": f"topic-{index}", "title": title, "fact_ids": [f["id"] for f in group]}
        for index, (title, group) in enumerate(
            zip(TOPICS, (facts[:4], facts[4:6], facts[6:]), strict=True)
        )
    ]
    status, raw = put(
        studio,
        canonical,
        {
            "expected_revision": 0,
            "expected_source_fingerprint": source.fingerprint,
            "overview": {
                "title": "نشست آزمون و آموزش و پشتیبانی",
                "meeting_date": None,
                "context_fact_ids": [],
            },
            "facts": facts,
            "presentation": {
                "quick_recap": [{"text": REJECTED, "fact_ids": ["reject-public"]}],
                "topics": topics,
            },
            "assessed_region_ids": [region.id for region in source.regions],
            "abstentions": [
                {"code": "insufficient_evidence", "region_ids": [source.regions[9].id]}
            ],
        },
    )
    assert status == 200, raw
    status, saved = mutation(
        studio,
        canonical,
        source,
        1,
        [
            {"op": "reject", "target_fact_id": "reject-public", "reason": "پیشنهاد صریحاً رد شد."},
            *({"op": "accept", "target_fact_id": item["id"]} for item in facts[1:]),
        ],
    )
    assert status == 200, saved
    if finalize:
        assert approval(studio, canonical, source, 2)[0] == 200
    return identifier, source, canonical, route


def operation(studio, route, source, report_revision, version, action="generate", **fields):
    payload = {
        "operation": action,
        "expected_report_revision": report_revision,
        "expected_source_fingerprint": source.fingerprint,
        "expected_summary_revision": version,
        **fields,
    }
    code, raw = put(studio, route, payload)
    return code, json.loads(raw)


def test_summary_grounding_versions_and_stale_inputs(tmp_path, wav_factory):
    root = tmp_path / "studio"
    with running(root, summary_regions()) as studio:
        identifier, source, canonical, route = seed_summary(
            studio, wav_factory(frames=240000), finalize=False
        )
        assert operation(studio, route, source, 2, 0)[0] == 409
        assert not get(studio, route)["can_generate"]
        assert approval(studio, canonical, source, 2)[0] == 200
        wire = studio[1].store.path(identifier, CANONICAL)
        original = wire.read_bytes()
        assert operation(studio, route, source, 3, 0)[0] == 200
        assert wire.read_bytes() == original
        view = get(studio, route)
        doc = view["document"]
        assert [topic["title"] for topic in doc["topics"]] == list(TOPICS)
        assert len(doc["details"]) == 8
        assert len(doc["executive"]) <= 6
        assert doc["findings"]["privacy-decision"]["state"] == "pending_condition"
        assert "تأیید کتبی واحد ایمنی" in doc["findings"]["privacy-decision"]["text"]
        assert "مسئول: نامشخص" in doc["findings"]["training-action"]["text"]
        assert "موعد: نامشخص" in doc["findings"]["training-action"]["text"]
        assert "تا شنبه" in doc["findings"]["support-action"]["text"]
        assert doc["findings"]["privacy-action"]["provenance"] == "ثبت انسانی"
        assert REJECTED not in json.dumps(doc, ensure_ascii=False)
        sources = {region.id: region.text for region in source.regions}
        for item in doc["findings"].values():
            assert all(ref["quote"] in sources[ref["region_id"]] for ref in item["evidence"])
        for topic in doc["topics"]:
            for ref in topic["context"]:
                assert ref["role"] == "context" and ref["quote"] in sources[ref["region_id"]]
                assert ref["region_id"] != source.regions[1].id
        assert request(studio, "GET", route + "-export?summary=1")[0] == 409
        assert operation(studio, route, source, 3, 1, "review")[0] == 409
        assert operation(studio, route, source, 3, 1, "review", acknowledge_review=True)[0] == 200
        assert (
            get(studio, route)["version"]["document_fingerprint"]
            == view["version"]["document_fingerprint"]
        )
        assert operation(studio, route, source, 3, 1)[0] == 409
        old_export = get(studio, route + "-export?summary=2")["text"]
        assert REJECTED not in old_export and "تأیید کتبی واحد ایمنی" in old_export
        assert all(label in old_export for label in TOPICS)

        question = {
            "op": "add",
            "fact": make_fact(source.regions[34], "open_question", "open", text=NEW_QUESTION),
        }
        status, saved = mutation(
            studio, canonical, source, 3, [question], create_revision_from_reviewed=True
        )
        assert status == 200
        assert get(studio, route)["invalidated"] and not get(studio, route)["can_generate"]
        assert get(studio, route + "?summary=2")["historical"]
        assert operation(studio, route, source, 3, 2)[0] == 409
        identifier_new = saved["finding_changes"][0]["fact_id"]
        assert (
            mutation(
                studio, canonical, source, 4, [{"op": "accept", "target_fact_id": identifier_new}]
            )[0]
            == 200
        )
        assert approval(studio, canonical, source, 5)[0] == 200
        assert operation(studio, route, source, 6, 2)[0] == 200
        current = get(studio, route)
        assert current["document"]["findings"][identifier_new]["state"] == "open"
        assert not current["historical"] and current["version"]["review_of"] is None
        assert get(studio, route + "?summary=2")["document"] == doc
        assert "تاریخی" in get(studio, route + "-export?summary=2")["text"]
        edit_source(studio, identifier, source, region=source.regions[2])
        assert operation(studio, route, source, 6, 3)[0] == 409
    with running(root) as restarted:
        assert get(restarted, route + "?summary=2")["document"] == doc
        assert get(restarted, route)["source_state"] == "stale"


def test_summary_atomic_failure_and_context_scope(tmp_path, wav_factory, monkeypatch):
    with running(tmp_path / "studio", summary_regions()) as studio:
        identifier, source, _, route = seed_summary(studio, wav_factory(frames=240000))
        store = studio[1].store.path(identifier, FILENAME)
        assert operation(studio, route, source, 3, 0)[0] == 200
        before = store.read_bytes()
        real_replace = Path.replace

        def fail(path, destination):
            if destination == store:
                raise OSError("Injected summary sidecar replace failure")
            return real_replace(path, destination)

        with monkeypatch.context() as override:
            override.setattr(Path, "replace", fail)
            assert operation(studio, route, source, 3, 1)[0] == 400
        assert store.read_bytes() == before
        with studio[1].lock:
            plan = build_plan(history(studio[1], identifier).versions, 3)
        assert len(list(context_chunks(plan))) > 3
        assert len(default_context(plan)) == 6
        with pytest.raises(ValueError, match="unauthorized"):
            compose(plan, (source.regions[1].id,))
        bad = deepcopy(json.loads(before))
        bad["versions"][0]["document_fingerprint"] = "0" * 64
        store.write_text(json.dumps(bad), encoding="utf-8")
        assert request(studio, "GET", route)[0] == 409
        assert operation(studio, route, source, 3, 1)[0] == 409
        bad = deepcopy(json.loads(before))
        bad["versions"][0]["context_regions"] = [source.regions[1].id]
        store.write_text(json.dumps(bad), encoding="utf-8")
        assert request(studio, "GET", route)[0] == 409


def test_native_selection_refuses_unoffered_ids():
    item = SimpleNamespace(topic="t", quote="بحث کوتاه", region_id="r-" + "0" * 32)
    plan = SimpleNamespace(topics={"t": ("نمونه", ())}, candidates=(item,))
    server = SimpleNamespace(
        config=SimpleNamespace(context_tokens=4096, output_tokens=768, safety_tokens=128),
        prompt=lambda payload: str(payload),
        token_count=lambda _: 10,
        complete=lambda _: '{"selection":2}',
        last_completion={},
    )
    with pytest.raises(ValueError, match="outside"):
        choose_context(server, plan)
