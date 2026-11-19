"""Reproducible C1.2F comparisons and blank independent review materials."""

import argparse
import hashlib
import html
import json
from pathlib import Path

from persianasr.meeting import AnalysisContent, AnalysisInput, verify
from persianasr.meeting_synthesis import STRUCTURAL_PREFIX, norm
from scripts.prepare_meeting_human_review import FIELDS

ROOT = Path(__file__).resolve().parents[1]
AREA = ROOT / "external-assets/diagnostics/c12f"
NAMES = (
    "short",
    "no_decisions",
    "ambiguous",
    "revised",
    "asr_errors",
    "unaligned",
    "long",
    "multi_topic",
    "real_asr",
)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pre(data):
    if not isinstance(data, str):
        data = json.dumps(data, ensure_ascii=False, indent=2)
    return '<pre dir="auto">' + html.escape(data) + "</pre>"


def repeats(topics):
    texts = [norm(STRUCTURAL_PREFIX.sub("", c["text"])) for c in topics]
    return len(texts) - len(set(texts))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", default="final-v1")
    parser.add_argument("--packet")
    args = parser.parse_args()
    dest = AREA / (args.packet or args.run + "-review")
    if dest.exists():
        raise RuntimeError("Choose another review packet; never overwrite reviewer work")
    dest.mkdir()
    rows, raw, manifest = [], [], []
    md = [
        "# مقایسهٔ خام خلاصه‌ها — C1.2F",
        "",
        "تأیید مستقل انسانی انجام نشده است. مراجع پیشنهادی و کنترل‌های ماشینی مرجع حقیقت نیستند.",
        "",
    ]
    page = [
        '<!doctype html><html lang="fa" dir="rtl"><meta charset="utf-8">',
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
        "style-src 'unsafe-inline'\">",
        "<title>بازبینی مستقل C1.2F</title><style>body{font:17px Tahoma,sans-serif;"
        "max-width:1100px;margin:30px auto;padding:15px;line-height:1.8;background:#faf9f5;"
        "color:#172c2b}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:white;"
        "border:1px solid #ccd5cd;padding:14px}article{margin-bottom:60px}td,th{border:1px "
        "solid #aaa;padding:12px}table{border-collapse:collapse;width:100%}.blank{height:60px;"
        "width:48%}summary{cursor:pointer}h1,h2{color:#145f58}</style>",
        "<h1>بازبینی مستقل کیفیت خلاصهٔ فارسی</h1><p>همهٔ موارد ارزیابی‌نشده‌اند. "
        "ابتدا منبع را بخوانید و یادداشت مستقل بنویسید؛ سپس دو خروجی و در پایان مرجع پیشنهادی "
        "را بررسی کنید. ادعای دارای شاهد هم ممکن است نادرست باشد. این صفحه پاسخ‌ها را ذخیره "
        "نمی‌کند؛ پاسخ‌ها را در فایل پاسخ جداگانه یا نسخهٔ چاپی ثبت کنید.</p>",
        "<p>برای هر خطا شناسهٔ بخش، عبارت منبع و عبارت مشکل‌دار را ثبت کنید. "
        "نیاز به اصلاح / قابل قبول / نامطمئن را جدا از امتیاز نگارش ثبت کنید. "
        "ویرایش عامل یا نتیجهٔ ممیزی مدل، پاسخ مرجع نیست.</p>",
    ]
    for name in NAMES:
        bp, ap = AREA / "baseline" / (name + ".json"), AREA / args.run / (name + ".json")
        before, after = read(bp), read(ap)
        if after["status"] != "completed":
            raise RuntimeError(f"Native run failed: {name}; inspect preserved diagnostics")
        old, new = before["report"], after["content"]
        source = AnalysisInput.model_validate_json(json.dumps(after["source"]))
        content = AnalysisContent.model_validate_json(json.dumps(new))
        verify(content, source)
        metrics, baseline = after["metrics"], before["baseline_metrics"] or {}
        syn = metrics["synthesis"]
        row = {
            "case": name,
            "regions": len(source.regions),
            "source_identical": after["source"] == before["analysis_input"],
            "source_fingerprint": source.fingerprint,
            "covered_source_regions": metrics["covered_source_region_count"],
            "findings_identical": new["findings"] == old["findings"],
            "decisions_identical": new["decisions"] == old["decisions"],
            "actions_identical": new["action_items"] == old["action_items"],
            "decision_count": len(new["decisions"]),
            "action_count": len(new["action_items"]),
            "summary_characters_before": len(old["executive_summary"]),
            "summary_characters_after": len(new["executive_summary"]),
            "topics_before": len(old["main_topics"]),
            "topics_after": len(new["main_topics"]),
            "structural_duplicate_topics_before": repeats(old["main_topics"]),
            "structural_duplicate_topics_after": repeats(new["main_topics"]),
            "topic_evidence_regions_before": len(
                {e["region_id"] for c in old["main_topics"] for e in c["evidence"]}
            ),
            "topic_evidence_regions_after": len(
                {e["region_id"] for c in new["main_topics"] for e in c["evidence"]}
            ),
            "synthesis_status": new["synthesis_status"],
            "synthesis_calls": len(syn["calls"]),
            "rejected_attempts": syn["rejected_attempts"],
            "native_seconds_before": baseline.get("total_seconds"),
            "native_seconds_after": metrics["total_seconds"],
            "synthesis_seconds": syn.get("seconds"),
            "runtime_processes": metrics["runtime_process_count"],
            "peak_working_set_before": baseline.get("peak_ram_bytes"),
            "peak_working_set_after": metrics["peak_ram_bytes"],
            "peak_private_after": metrics["peak_private_bytes"],
            "min_available_ram_before": baseline.get("minimum_system_available_bytes"),
            "min_available_ram_after": min(
                metrics["minimum_system_available_bytes"], after["system_memory"]["available_min"]
            ),
            "available_ram_preload": after["memory_before"]["available"],
            "available_ram_after_cleanup": after["memory_after"]["available"],
            "peak_gpu_mib": metrics["peak_gpu_mib"],
            "placement": metrics["placement"],
            "ram_acceptance_passed": min(
                metrics["minimum_system_available_bytes"], after["system_memory"]["available_min"]
            )
            >= 2 * 1024**3,
            "reference_integrity_passed": True,
            "human_factual_correctness": None,
            "human_topic_coverage": None,
            "human_readability": None,
            "human_unsupported_claim_count": None,
            "independent_human_review": "pending",
        }
        rows.append(row)
        raw.append(
            {
                "case": name,
                "source": after["source"],
                "before": old,
                "after": new,
                "reference_summary": before["reference_summary"],
                "reference_decisions": before["reference_decisions"],
                "reference_actions": before["reference_actions"],
                "native_synthesis": syn,
                "comparison": row,
            }
        )
        manifest.append(
            {
                "case": name,
                "baseline": str(bp.relative_to(ROOT)),
                "baseline_sha256": sha(bp),
                "candidate": str(ap.relative_to(ROOT)),
                "candidate_sha256": sha(ap),
            }
        )
        md += [
            f"## {name}",
            "",
            "پیش از تغییر:",
            "",
            old["executive_summary"],
            "",
            f"پس از تغییر — `{new['synthesis_status']}`:",
            "",
            new["executive_summary"],
            "",
            f"موضوع‌ها: {row['topics_before']} ← {row['topics_after']}؛ "
            f"نویسه‌ها: {row['summary_characters_before']} ← {row['summary_characters_after']}.",
            "",
            "موضوع‌های پیشین:",
            "",
        ]
        md += [f"- {c['text']}" for c in old["main_topics"]] or ["- —"]
        md += ["", "موضوع‌های تازه:", ""]
        md += [f"- {c['text']}" for c in new["main_topics"]] or ["- —"]
        md += ["", "درستی معنایی و کیفیت نگارش: در انتظار داوری مستقل.", ""]
        page += [
            f'<article id="{name}"><h2>{name}</h2>',
            "<details><summary>متن کامل منبع با شناسهٔ بخش‌ها</summary>",
        ]
        for region in source.regions:
            page += ['<b dir="ltr">' + html.escape(region.id) + "</b>" + pre(region.text)]
        page += [
            "</details><h3>خروجی پیشین — خام</h3>",
            pre(old["executive_summary"]),
            "<h3>خروجی تازه — خام و بدون ویرایش</h3>",
            pre(new["executive_summary"]),
            "<p>وضعیت تولید: " + html.escape(new["synthesis_status"]) + "</p>",
        ]
        for key, title in (
            ("main_topics", "موضوع‌ها"),
            ("decisions", "تصمیم‌های جاری"),
            ("action_items", "کارها؛ مسئول و موعد نامشخص همان null است"),
            ("summary_evidence", "شاهدهای ادعایی جمله‌های خلاصه"),
        ):
            page.append("<h3>" + title + "</h3>")
            if not new[key]:
                page.append(
                    "<p>موردی استخراج نشده؛ نبودن مورد در منبع از این نتیجه ثابت نمی‌شود.</p>"
                )
            for i, entry in enumerate(new[key], 1):
                page.append("<p><b>" + str(i) + ". " + html.escape(entry["text"]) + "</b></p>")
                if key == "action_items":
                    page.append(
                        "<p>مسئول: "
                        + html.escape(entry["responsible_person"] or "نامشخص (null)")
                        + "؛ موعد: "
                        + html.escape(entry["due_date"] or "نامشخص (null)")
                        + "</p>"
                    )
                page.append(
                    "<details><summary>شاهدهای ادعایی: "
                    + str(len(entry["evidence"]))
                    + "</summary>"
                )
                for ref in entry["evidence"]:
                    page.append(
                        '<b dir="ltr">' + html.escape(ref["region_id"]) + "</b>" + pre(ref["quote"])
                    )
                page.append("</details>")
        page += [
            "<details><summary>دفتر کامل یافته‌ها و مصوبه‌های جایگزین‌شده</summary>",
            pre(new["findings"]),
            "</details>",
            "<details><summary>مرجع پیشنهادی — تأیید مستقل نشده؛ ابتدا منبع را بخوانید</summary>",
            pre(
                {
                    k: before[k]
                    for k in (
                        "reference_summary",
                        "reference_decisions",
                        "reference_actions",
                        "origin",
                    )
                }
            ),
            "</details>",
            "<details><summary>پیشنهادها و ممیزی خام مدل؛ مرجع حقیقت نیست</summary>",
            pre(syn),
            "</details><h3>داوری مستقل</h3><table>",
        ]
        for title in FIELDS.values():
            page.append("<tr><th>" + html.escape(title) + '</th><td class="blank"></td></tr>')
        page += [
            "</table><p>نام داور: ______ تاریخ: ______ نتیجه: ارزیابی‌نشده / نیازمند اصلاح / "
            "قابل قبول / نامطمئن</p></article>"
        ]
    page.append("</html>")
    write(dest / "comparison.json", rows)
    write(dest / "raw-cases.json", raw)
    write(
        dest / "manifest.json",
        {
            "inputs": manifest,
            "human_review_status": "pending",
            "agent_edits_used_as_reference": False,
        },
    )
    write(
        dest / "reviewer-responses.blank.json",
        {
            "independent_human_review_status": "pending",
            "reviewer_name": None,
            "review_date": None,
            "independent_of_agent_and_reference_authors": None,
            "cases": [
                {
                    "case": n,
                    "human_review_status": "pending",
                    "judgments": {k: None for k in FIELDS},
                }
                for n in NAMES
            ],
        },
    )
    (dest / "index.html").write_text("\n".join(page), encoding="utf-8")
    (dest / "before-after.fa.md").write_text("\n".join(md), encoding="utf-8")
    (ROOT / "docs/C1_2F_BEFORE_AFTER.fa.md").write_text("\n".join(md), encoding="utf-8")
    print(
        json.dumps(
            {
                "cases": len(rows),
                "drafts": sum(r["synthesis_status"] == "draft" for r in rows),
                "all_extraction_identical": all(
                    r["decisions_identical"] and r["actions_identical"] for r in rows
                ),
                "ram_passes": sum(r["ram_acceptance_passed"] for r in rows),
            }
        )
    )


if __name__ == "__main__":
    main()
