"""Build an offline Persian review packet from raw C1.2C reports, never agent edits."""

import hashlib
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AREA = ROOT / "external-assets/diagnostics/c12d"
FIELDS = {
    "factual_correctness": "درستی واقعی: آیا گفته‌های خلاصه با متن سازگارند؟",
    "topic_coverage": "پوشش موضوع‌ها: چه موضوع مهمی در خلاصه نیامده است؟",
    "missing_decisions": "مصوبه‌های جاافتاده: شناسهٔ بخش و عبارت دقیق را بنویسید.",
    "missing_actions": "کارهای جاافتاده: کار، مسئول/موعد صریح و شاهد را بنویسید.",
    "unsupported_claims": "ادعاهای بی‌شاهد یا خلاف متن: نفی، شرط و پرسش را بررسی کنید.",
    "incorrect_ownership": "مسئول نادرست: حضور یک نام در شاهد، انتساب کار را اثبات نمی‌کند.",
    "incorrect_deadlines": "موعد نادرست: تاریخِ کار دیگری یا تاریخ حدسی را نپذیرید.",
    "persian_writing_quality": "کیفیت نگارش فارسی: روانی، اختصار و انسجام را بسنجید.",
    "evidence_relevance": "ربط شاهد: آیا نقل‌قول واقعاً همان ادعا را پشتیبانی می‌کند؟",
}


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def esc(value):
    return html.escape(str(value))


def block(value):
    return '<pre dir="auto">' + esc(value) + "</pre>"


def main():
    output = AREA / "human-review-package"
    if output.exists():
        raise RuntimeError("Preserve review package; do not overwrite reviewer work")
    output.mkdir(parents=True)
    fixtures = load(AREA / "baseline/meeting-evaluation.fa.json")["cases"]
    cases, records = [], []
    for case in fixtures:
        path = ROOT / "external-assets/diagnostics/c12c/final-compact-ids" / (case["id"] + ".json")
        raw = load(path)
        cases.append(
            {
                "id": case["id"],
                "title": case["title"],
                "source": raw["source"]["regions"],
                "report": raw["content"],
                "reference_decisions": case["reference_decisions"],
                "reference_actions": case["reference_actions"],
                "reference_summary": case["reference_summary"],
                "raw_classifier_calls": raw["metrics"]["calls"],
                "origin": "آزمون ساختگی؛ حاشیه‌نویسی مرجع هنوز تأیید مستقل نشده است.",
            }
        )
        records.append(
            {
                "case_id": case["id"],
                "source_file": str(path.relative_to(ROOT)),
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
        )
    path = ROOT / "external-assets/diagnostics/c12c/real-report.json"
    cases.append(
        {
            "id": "real_asr",
            "title": "متن واقعی آزمون نرم‌افزار",
            "source": load(AREA / "baseline/source-real.json")["regions"],
            "report": load(path),
            "reference_decisions": None,
            "reference_actions": None,
            "reference_summary": None,
            "raw_classifier_calls": None,
            "origin": (
                "ضبط تک\u200cگویندهٔ آزمون نرم\u200cافزار؛ جلسهٔ چندنفرهٔ نماینده "
                "نیست. مرجع مستقل ندارد."
            ),
        }
    )
    records.append(
        {
            "case_id": "real_asr",
            "source_file": str(path.relative_to(ROOT)),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
    )
    (output / "raw-cases.json").write_text(
        json.dumps(cases, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    response = {
        "independent_human_review_status": "pending",
        "reviewer_name": None,
        "review_date": None,
        "independent_of_agent_edits_and_reference_authoring": None,
        "cases": [
            {
                "case_id": case["id"],
                "human_review_status": "pending",
                "judgments": {
                    k: {"rating_0_to_4": None, "notes_and_region_ids": None} for k in FIELDS
                },
                "reference_annotation_corrections": None,
                "critical_polarity_error": None,
                "decision_tp_fp_fn": None,
                "action_tp_fp_fn": None,
            }
            for case in cases
        ],
    }
    (output / "review-responses.template.json").write_text(
        json.dumps(response, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    css = (
        "body{max-width:1000px;margin:32px auto;padding:0 22px;f"
        "ont:17px/1.9 Tahoma,Arial,sans-serif;color:#152d26;back"
        "ground:#fff}h1,h2,h3{line-height:1.5}article{border-top"
        ":3px solid #35614f;margin-top:40px;padding-top:20px}pre"
        "{white-space:pre-wrap;overflow-wrap:anywhere;background"
        ":#f4f7f5;border:1px solid #d4dfd8;padding:14px;font:inh"
        "erit}code{direction:ltr;unicode-bidi:isolate}blockquote"
        "{border-right:4px solid #9db4a5;margin:12px 0;padding:4"
        "px 16px}table{width:100%;border-collapse:collapse}td,th"
        "{border:1px solid #acbdb2;padding:10px;text-align:right"
        "}summary{cursor:pointer;font-weight:bold}.notice{backgr"
        "ound:#fff4d4;padding:16px}.blank{height:70px}.ref{backg"
        "round:#f3f0ff}a{color:#195640}@media print{body{font-si"
        "ze:12pt;max-width:none;margin:0}article{break-before:pa"
        "ge}details> *{display:block!important}summary{display:b"
        "lock}pre,blockquote,tr{break-inside:avoid}.blank{height"
        ":45px}}"
    )
    parts = [
        '<!doctype html><html lang="fa" dir="rtl"><meta charset="utf-8">',
        (
            '<meta http-equiv="Content-Security-Policy" content="def'
            "ault-src 'none'; style-src 'unsafe-inline'\">"
        ),
        "<title>ارزیابی مستقل خلاصهٔ جلسه — PersianASR C1.2D</title><style>" + css + "</style>",
        "<h1>بستهٔ ارزیابی مستقل کیفیت خلاصهٔ جلسه</h1>",
        (
            "<p>مدل: Qwen3-4B Q4_K_M؛ اجرا: llama.cpp b12244. بسته ش"
            "امل هشت آزمون ثابت و یک متن واقعی است.</p>"
        ),
        (
            '<p class="notice">هیچ موردی تأیید انسانی نشده است. نسخه'
            "\u200cهای ویرایش\u200cشدهٔ عامل در این بسته استفاده نشده\u200cاند. اعت"
            "بار شناسه یا عین\u200cبودن نقل\u200cقول، درستی معنایی ادعا را ثاب"
            "ت نمی\u200cکند.</p>"
        ),
        "<h2>روش دقیق بازبینی</h2><ol>",
        (
            "<li>نسخه\u200cای از فایل پاسخ JSON را با نام خود نگه دارید؛ "
            "نام، تاریخ و استقلال خود از نویسندهٔ مرجع و ویرایش\u200cهای "
            "عامل را ثبت کنید.</li>"
        ),
        (
            "<li>ابتدا متن اصلی، خلاصه و یافته\u200cهای سامانه را بخوانید"
            ". پیش از بازکردن مرجع پیشنهادی، داوری اولیهٔ خود را ثبت"
            " کنید.</li>"
        ),
        (
            "<li>برای هر خطا، شناسهٔ بخش، عبارت دقیق ادعا، شاهد و اص"
            "لاح پیشنهادی را بنویسید. نبودن مسئول/موعد با null نشان "
            "داده می\u200cشود؛ آن را حدس نزنید.</li>"
        ),
        (
            "<li>مرجع پیشنهادی را جدا بازبینی کنید؛ اگر خطا دارد اصل"
            " مرجع را تغییر ندهید و اصلاح خود را در پاسخ ثبت کنید. م"
            "وضوع\u200cهای قبلی فقط عنوان آزمون\u200cاند، نه مرجع کامل پوشش مو"
            "ضوع.</li>"
        ),
        (
            "<li>امتیاز ۰ تا ۴ بدهید: ۰ خطای اساسی، ۱ ضعف جدی، ۲ مخت"
            "لط، ۳ خوب با خطای جزئی، ۴ بدون خطای مشاهده\u200cشده. برای فه"
            "رست خطاها، «هیچ موردی نیافتم» را صریح بنویسید؛ خانهٔ خا"
            "لی یعنی ارزیابی\u200cنشده.</li>"
        ),
        (
            "<li>مصوبهٔ لغوشده را مصوبهٔ جاری ندانید. پیشنهاد، شرط، "
            "پرسش، کار انجام\u200cشده و تکلیف آینده را جدا کنید. تصمیم به"
            " بررسی یک پرسش با خودِ پرسش فرق دارد.</li>"
        ),
        (
            "<li>در صورت ابهام صوت/متن، «شاهد ناکافی» ثبت کنید. برای"
            " اختلاف\u200cهای مهم داور دوم مستقل لازم است. نتیجه فقط پس ا"
            "ز بازبینی واقعی می\u200cتواند از pending تغییر کند.</li></ol"
            ">"
        ),
        (
            "<p>این سند برای مطالعه/چاپ است؛ نظرها را در فایل پاسخ J"
            "SON یا نسخهٔ چاپی ثبت کنید. این صفحه ذخیره یا ارسال این"
            "ترنتی ندارد.</p>"
        ),
        (
            "<p>خلاصهٔ خام سامانه در این نسخه از نقل\u200cقول\u200cها ساخته می"
            "\u200cشود؛ خروجی خام خود Qwen برچسب\u200cهای طبقه\u200cبندی است، نه یک"
            " خلاصهٔ آزاد. هر دو برای ممیزی جدا شده\u200cاند.</p>"
        ),
        "<nav>"
        + " · ".join(f'<a href="#case-{esc(x["id"])}">{esc(x["title"])}</a>' for x in cases)
        + "</nav>",
    ]
    for case in cases:
        report = case["report"]
        parts += [
            f'<article id="case-{esc(case["id"])}"><h2>{esc(case["id"])} '
            f"— {esc(case['title'])}</h2>",
            "<p>" + esc(case["origin"]) + "</p>",
            "<p>وضعیت داوری: <strong>در انتظار بازبینی مستقل</strong></p>",
            "<h3>متن اصلی و شناسه‌های ثابت</h3>",
        ]
        long = len(case["source"]) > 30
        if long:
            parts.append(
                (
                    "<p>متن بلند: همهٔ بخش\u200cها در زیر حفظ شده\u200cاند. دو بخش پای"
                    "انی برای آزمودن حفظ اطلاعات حیاتی مهم\u200cاند.</p>"
                )
            )
            for region in case["source"][-2:]:
                parts.append(
                    "<blockquote><code>"
                    + esc(region["id"])
                    + "</code>"
                    + block(region["text"])
                    + "</blockquote>"
                )
            parts.append(
                "<details><summary>نمایش متن کامل — " + str(len(case["source"])) + " بخش</summary>"
            )
        for region in case["source"]:
            parts.append(
                "<blockquote><code>"
                + esc(region["id"])
                + "</code> — "
                + esc(region.get("start") if region.get("start") is not None else "زمان نامعلوم")
                + block(region["text"])
                + "</blockquote>"
            )
        if long:
            parts.append("</details>")
        parts += [
            "<h3>خلاصهٔ خام سامانه — بدون ویرایش عامل</h3>",
            block(report["executive_summary"]),
        ]
        for field, title in (
            ("main_topics", "موضوع‌ها"),
            ("decisions", "مصوبه‌های جاری"),
            ("action_items", "کارهای آینده"),
        ):
            parts.append("<h3>" + title + "</h3>")
            if not report[field]:
                parts.append(
                    "<p>هیچ موردی استخراج نشده است؛ این به معنی نبودن مورد در منبع نیست.</p>"
                )
            for i, claim in enumerate(report[field], 1):
                parts.append("<p><b>" + str(i) + ".</b> " + esc(claim["text"]) + "</p>")
                if field == "action_items":
                    parts.append(
                        "<p>مسئول: "
                        + esc(claim["responsible_person"] or "نامشخص (null)")
                        + "؛ موعد: "
                        + esc(claim["due_date"] or "نامشخص (null)")
                        + "</p>"
                    )
                for ref in claim["evidence"]:
                    parts.append(
                        "<blockquote><code>"
                        + esc(ref["region_id"])
                        + "</code>"
                        + block(ref["quote"])
                        + "</blockquote>"
                    )
        parts += [
            '<details class="ref"><summary>مرجع پیشنهادی — خودش نیازمند تأیید مستقل است</summary>',
            block(case["reference_summary"] or "این مورد مرجع خلاصهٔ مستقل ندارد."),
            "<h4>مصوبه‌های مرجع</h4>",
            block(json.dumps(case["reference_decisions"], ensure_ascii=False, indent=2)),
            "<h4>کارهای مرجع</h4>",
            block(json.dumps(case["reference_actions"], ensure_ascii=False, indent=2)),
            "</details>",
            "<details><summary>دفتر کامل یافته‌ها و وضعیت ماشینی — مرجع حقیقت نیست</summary>",
            block(json.dumps(report.get("findings", []), ensure_ascii=False, indent=2)),
            "</details>",
            "<details><summary>خروجی خام طبقه‌بند و نگاشت شناسه‌ها</summary>",
            block(json.dumps(case["raw_classifier_calls"], ensure_ascii=False, indent=2)),
            "</details>",
            (
                "<h3>داوری مستقل این مورد</h3><table><tr><th>معیار</th><"
                "th>امتیاز / شناسهٔ بخش / توضیح</th></tr>"
            ),
        ]
        for title in FIELDS.values():
            parts.append("<tr><td>" + esc(title) + '</td><td class="blank"></td></tr>')
        parts.append(
            (
                "</table><p>نام داور: __________ تاریخ: __________ وضعیت"
                " نهایی: ارزیابی\u200cنشده / نیازمند اصلاح / تأیید داور</p></"
                "article>"
            )
        )
    parts.append("</html>")
    (output / "index.html").write_text("\n".join(parts), encoding="utf-8")
    (output / "manifest.json").write_text(
        json.dumps(
            {
                "phase": "C1.2D",
                "independent_human_review": "pending",
                "agent_edits_used_as_reference": False,
                "inputs": records,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print("Prepared 9-case Persian packet; all reviewer fields are blank and pending.")


if __name__ == "__main__":
    main()
