"""C1.2H raw before/after comparisons and untouched blank human judgment forms."""

import hashlib
import html
import json
from pathlib import Path

from persianasr.meeting import AnalysisContent, AnalysisInput, verify
from persianasr.meeting_synthesis import norm
from scripts.prepare_meeting_human_review import FIELDS
from scripts.validate_meeting_quality_gate import NAMES

ROOT = Path(__file__).resolve().parents[1]
AREA = ROOT / "external-assets/diagnostics/c12h"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def esc(value):
    return html.escape(str(value))


def pre(value):
    if not isinstance(value, str):
        value = json.dumps(value, ensure_ascii=False, indent=2)
    return '<pre dir="auto">' + esc(value) + "</pre>"


def claims_html(claims, source, mapping=None):
    result = []
    lookup = {r["id"]: r["text"] for r in source["regions"]}
    for claim in claims:
        result.append("<p><b>" + esc(claim["text"]) + "</b></p>")
        if "responsible_person" in claim:
            result.append(
                "<p>مسئول: "
                + esc(claim["responsible_person"] or "نامشخص")
                + "؛ موعد: "
                + esc(claim["due_date"] or "نامشخص")
                + "</p>"
            )
        refs = claim.get("evidence", [])
        if mapping is not None:
            ids = dict.fromkeys(r for k in claim["ids"] for r in mapping.get(k, []))
            refs = [{"region_id": r, "quote": lookup[r]} for r in ids]
        result.append("<details><summary>شاهدهای ادعایی: " + str(len(refs)) + "</summary>")
        for ref in refs:
            result.append(
                '<code dir="ltr">' + esc(ref["region_id"]) + "</code>" + pre(ref["quote"])
            )
        result.append("</details>")
    return (
        "".join(result)
        or "<p>موردی استخراج نشده است؛ این نتیجه نبودن مورد در منبع را ثابت نمی‌کند.</p>"
    )


def raw_model_html(run):
    syn = run.get("metrics", {}).get("synthesis", {})
    mapping = syn.get("unit_sources", {})
    parts = []
    for i, call in enumerate(syn.get("calls", []), 1):
        parts.append(
            "<h4>" + esc(f"{i}: {call['stage']} / {call.get('status', 'unknown')}") + "</h4>"
        )
        value = call.get("raw")
        if call["stage"] == "synthesis" and isinstance(value, dict):
            parts.append(
                "<p>موضوع‌های خام مدل:</p>"
                + claims_html(value.get("topics", []), run["source"], mapping)
            )
            parts.append(
                "<p>جمله‌های خام مدل:</p>"
                + claims_html(value.get("sentences", []), run["source"], mapping)
            )
        else:
            parts.append(pre(value))
        if call.get("error"):
            parts.append(pre(call["error"]))
    parts.append(
        "<h4>تشخیص‌های دقیق رد / بازگشت محافظه‌کارانه</h4>" + pre(syn.get("rejected_attempts", []))
    )
    parts.append(
        "<details><summary>کنترل هر ادعا و پاسخ ممیزی ماشینی؛ تأیید انسانی نیست</summary>"
        + pre(syn.get("validation_records", []))
        + "</details>"
    )
    return "".join(parts)


def runtime_evidence(folder, run):
    observations = run.get("native_observations", [])
    maps = [x["memory"] for s in observations for x in s["maps"]]
    logs = list((folder / "native").glob("*.log"))
    # Run folder logs are shared by cases; every owned server must use the G configuration.
    cache_disabled = bool(logs) and all(
        "prompt cache is disabled" in p.read_text(encoding="utf-8", errors="replace") for p in logs
    )
    m = run.get("metrics", {})
    minimums = [run["system_memory"]["available_min"], m.get("minimum_system_available_bytes")]
    minimum = min(v for v in minimums if v is not None)
    return {
        "minimum_available_ram_bytes": minimum,
        "ram_gate_passed": minimum >= 2 * 1024**3,
        "peak_working_set_bytes": m.get("peak_ram_bytes"),
        "peak_private_bytes": m.get("peak_private_bytes"),
        "peak_gpu_mib": m.get("peak_gpu_mib"),
        "gguf_mapped_bytes_max": max((x["gguf_mapped_virtual_bytes"] for x in maps), default=None),
        "mapping_queries_complete": bool(maps) and all(x["unqueried_pages"] == 0 for x in maps),
        "prompt_cache_disabled_in_all_run_logs": cache_disabled,
        "placement": [s["placement"] for s in observations],
    }


def main():
    dest = AREA / "human-review-package"
    if dest.exists():
        raise RuntimeError("Preserve reviewer work; never overwrite this packet")
    cases = [*NAMES, *(r["id"] for r in read(AREA / "baseline/heldout.fa.json")["cases"])]
    baseline_dir, candidate_dir = AREA / "baseline-g-runtime", AREA / "candidate-final"
    # Load once; native diagnostic logs can be large.
    cache_checks = {
        folder: bool(list((folder / "native").glob("*.log")))
        and all(
            "prompt cache is disabled" in p.read_text(encoding="utf-8", errors="replace")
            for p in (folder / "native").glob("*.log")
        )
        for folder in (baseline_dir, candidate_dir)
    }
    rows, raw, provenance = [], [], []
    page = [
        '<!doctype html><html lang="fa" dir="rtl"><meta charset="utf-8">',
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
        "style-src 'unsafe-inline'\">",
        "<title>C1.2H — مقایسهٔ مستقل کیفیت</title><style>body{font:16px Tahoma,sans-serif;"
        "max-width:1200px;margin:32px auto;padding:16px;line-height:1.9;background:#faf9f5;"
        "color:#203531}.pair{display:grid;grid-template-columns:1fr 1fr;gap:18px}.box{"
        "background:white;border:1px solid #bbc9c4;padding:18px;min-width:0}pre{"
        "white-space:pre-wrap;overflow-wrap:anywhere;font:inherit;background:#f2f5f2;padding:12px}"
        "article{border-top:3px solid #3b7468;margin:36px 0;padding-top:12px}"
        "summary{cursor:pointer;"
        "color:#1c6659}table{border-collapse:collapse;width:100%}td,th{border:1px solid #aab8b1;"
        "padding:10px}.blank{height:48px;width:50%}@media(max-width:700px){.pair{grid-template-columns:1fr}}"
        "@media print{details>*{display:block!important}.pair{display:block}"
        "article{break-before:page}}"
        "</style><h1>مقایسهٔ کیفیت خلاصهٔ فارسی — C1.2H</h1>",
        "<p>همهٔ داوری‌های انسانی خالی و در انتظار بررسی‌اند. ابتدا منبع را بخوانید و یادداشت مستقل"
        " تهیه کنید؛ سپس دو خروجی را مقایسه کنید. draft فقط پذیرش ماشینی است. fallback خلاصهٔ مولد "
        "موفق نیست. این صفحه پاسخ ذخیره یا ارسال نمی‌کند؛ فایل پاسخ را با نام تازه تکمیل کنید.</p>",
    ]
    md = [
        "# C1.2H — مقایسهٔ خلاصه‌های خام",
        "",
        "پذیرش ماشینی پیش‌نویس، تأیید مستقل صحت یا نگارش نیست. "
        "بازگشت محافظه‌کارانه موفقیت مدل شمرده نمی‌شود.",
        "",
    ]
    for name in cases:
        bp, cp = baseline_dir / (name + ".json"), candidate_dir / (name + ".json")
        before, after = read(bp), read(cp)
        assert before["source"] == after["source"]
        content = after.get("content", {})
        if after["status"] == "completed":
            verify(
                AnalysisContent.model_validate_json(json.dumps(content)),
                AnalysisInput.model_validate_json(json.dumps(after["source"])),
            )
        same = {
            k: before.get("content", {}).get(k) == content.get(k)
            for k in ("decisions", "action_items", "findings")
        }
        resources = {}
        for label, folder, data in [
            ("before", baseline_dir, before),
            ("after", candidate_dir, after),
        ]:
            # Avoid rereading all shared logs per case.
            maps = [x["memory"] for s in data["native_observations"] for x in s["maps"]]
            m = data["metrics"]
            minimum = min(
                data["system_memory"]["available_min"],
                m.get("minimum_system_available_bytes", 2**64),
            )
            resources[label] = {
                "minimum_available_ram_bytes": minimum,
                "ram_gate_passed": minimum >= 2 * 1024**3,
                "peak_working_set_bytes": m.get("peak_ram_bytes"),
                "peak_private_bytes": m.get("peak_private_bytes"),
                "peak_gpu_mib": m.get("peak_gpu_mib"),
                "all_loads_unmapped": bool(maps)
                and all(
                    x["gguf_mapped_virtual_bytes"] == 0 and x["unqueried_pages"] == 0 for x in maps
                ),
                "cache_disabled_in_logs": cache_checks[folder],
                "all_loads_offloaded_37_layers": all(
                    s["placement"][-1] == ["37", "37"] for s in data["native_observations"]
                ),
            }
        src_text = norm("\n".join(r["text"] for r in after["source"]["regions"]))
        quote_sentences = [
            c for c in content.get("summary_evidence", []) if norm(c["text"]) in src_text
        ]
        row = {
            "case": name,
            "suite": "original" if name in NAMES else "heldout",
            "baseline_status": before.get("content", {}).get("synthesis_status"),
            "candidate_status": content.get("synthesis_status"),
            "execution_status": after["status"],
            "source_regions": len(after["source"]["regions"]),
            "covered_source_regions": after["metrics"].get("covered_source_region_count"),
            "preservation": same,
            "evidence_references_valid": after["status"] == "completed",
            "topics_before": len(before.get("content", {}).get("main_topics", [])),
            "topics_after": len(content.get("main_topics", [])),
            "topic_source_regions_before": len(
                {
                    e["region_id"]
                    for c in before.get("content", {}).get("main_topics", [])
                    for e in c["evidence"]
                }
            ),
            "topic_source_regions_after": len(
                {e["region_id"] for c in content.get("main_topics", []) for e in c["evidence"]}
            ),
            "summary_characters_before": len(
                before.get("content", {}).get("executive_summary", "")
            ),
            "summary_characters_after": len(content.get("executive_summary", "")),
            "exact_source_substring_summary_claims": len(quote_sentences),
            "summary_claim_count": len(content.get("summary_evidence", [])),
            "self_quote_style_flag": "گفت من" in norm(content.get("executive_summary", "")),
            "rejections_before": before["metrics"]
            .get("synthesis", {})
            .get("rejected_attempts", []),
            "rejections_after": after["metrics"].get("synthesis", {}).get("rejected_attempts", []),
            "seconds_before": before["elapsed_seconds"],
            "seconds_after": after["elapsed_seconds"],
            "resources": resources,
            "human_topic_coverage": None,
            "human_unsupported_claims": None,
            "human_readability": None,
            "independent_human_review": "pending",
        }
        rows.append(row)
        raw.append({"case": name, "baseline": before, "candidate": after, "comparison": row})
        provenance.append(
            {
                "case": name,
                "baseline_sha256": hashlib.sha256(bp.read_bytes()).hexdigest(),
                "candidate_sha256": hashlib.sha256(cp.read_bytes()).hexdigest(),
            }
        )
        page.append(
            '<article id="'
            + esc(name)
            + '"><h2>'
            + esc(name)
            + "</h2><details><summary>متن کامل منبع؛ "
            + str(row["source_regions"])
            + " بخش</summary>"
        )
        for region in after["source"]["regions"]:
            page.append('<code dir="ltr">' + esc(region["id"]) + "</code>" + pre(region["text"]))
        page.append('</details><div class="pair">')
        for label, data in [("خروجی پیشین با تنظیم G", before), ("خروجی تازهٔ خام", after)]:
            c = data.get("content", {})
            page.append(
                '<div class="box"><h3>'
                + label
                + "</h3><p>وضعیت: "
                + esc(c.get("synthesis_status", data["status"]))
                + "</p>"
                + pre(c.get("executive_summary", data.get("error", "")))
                + "<details><summary>خروجی خام مدل پیش از fallback و تشخیص‌ها</summary>"
                + raw_model_html(data)
                + "</details></div>"
            )
        page.append(
            "</div><details><summary>موضوع‌ها، تصمیم‌ها، کارها و شواهد جمله‌های نسخهٔ تازه</summary>"
        )
        for key, title in [
            ("main_topics", "موضوع‌ها"),
            ("decisions", "تصمیم‌های جاری"),
            ("action_items", "کارها"),
            ("summary_evidence", "جمله‌های خلاصه و شاهد"),
        ]:
            page.append(
                "<h3>" + title + "</h3>" + claims_html(content.get(key, []), after["source"])
            )
        page.append(
            "</details><p>پوشش شناسه‌های منبع در موضوع‌ها: "
            + str(row["topic_source_regions_after"])
            + "؛ این شمارش، پوشش معنایی را اثبات نمی‌کند. مقایسهٔ تصمیم/کار/دفتر یافته‌ها: "
            + esc("بدون تغییر" if all(same.values()) else "تغییر کرده؛ نیازمند بررسی")
            + "</p><table>"
        )
        for title in FIELDS.values():
            page.append("<tr><th>" + esc(title) + '</th><td class="blank"></td></tr>')
        page.append(
            "</table><p>نام داور: ______ تاریخ: ______ استقلال: ______ نتیجه: "
            "ارزیابی‌نشده / نیازمند اصلاح / قابل قبول / نامطمئن</p></article>"
        )
        md += [
            f"## {name}",
            "",
            f"پیشین: `{row['baseline_status']}`",
            "",
            before.get("content", {}).get("executive_summary", ""),
            "",
            f"تازه: `{row['candidate_status']}`",
            "",
            content.get("executive_summary", after.get("error", "")),
            "",
            "ردهای خودکار تازه: " + json.dumps(row["rejections_after"], ensure_ascii=False),
            "",
        ]
    dest.mkdir()
    write(dest / "comparison.json", rows)
    write(dest / "raw-cases.json", raw)
    write(
        dest / "manifest.json",
        {
            "cases": provenance,
            "independent_human_review": "pending",
            "agent_edits_used_as_reference": False,
        },
    )
    write(
        dest / "reviewer-responses.blank.json",
        {
            "reviewer_name": None,
            "review_date": None,
            "independent_of_agent_and_reference_authors": None,
            "independent_human_review_status": "pending",
            "cases": [
                {
                    "case": n,
                    "human_review_status": "pending",
                    "judgments": {k: None for k in FIELDS},
                }
                for n in cases
            ],
        },
    )
    (dest / "index.html").write_text("\n".join(page) + "</html>", encoding="utf-8")
    (dest / "before-after.fa.md").write_text("\n".join(md), encoding="utf-8")
    (ROOT / "docs/C1_2H_BEFORE_AFTER.fa.md").write_text("\n".join(md), encoding="utf-8")
    print(
        json.dumps(
            {
                "cases": len(rows),
                "drafts_before": sum(r["baseline_status"] == "draft" for r in rows),
                "drafts_after": sum(r["candidate_status"] == "draft" for r in rows),
                "unchanged_extraction": all(all(r["preservation"].values()) for r in rows),
            }
        )
    )


if __name__ == "__main__":
    main()
