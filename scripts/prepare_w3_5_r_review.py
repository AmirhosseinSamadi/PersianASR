"""Prepare separated Persian reviewer and coordinator files from executed cases."""

import argparse
import hashlib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from qualify_w3_5 import write
from qualify_w3_5_1 import read

GUIDE = """# راهنمای بازبینی فارسی

این متن‌ها برای آزمون نوشته شده‌اند. ابتدا فقط «متن منبع» هر جلسه را بخوانید و
یادداشت منبع‌محور را در بخش source_only_findings ثبت کنید. برای هر یافته نوع، وضعیت،
شرح کوتاه، شمارهٔ ناحیهٔ شاهد و در صورت وجود مسئول، موعد، شرط یا مصوبهٔ قبلی را بنویسید.
اگر تصمیم قطعی، پیشنهاد ردشده، تعهد شخصی یا ضرورت بدون مسئول دیدید، آن‌ها را جدا ثبت کنید.
تعارضی که در جلسه حل نشده در وضعیت حل‌نشده می‌ماند.

پس از ثبت و نگه‌داشتن یادداشت منبع‌محور، فایل گزارش همان جلسه را باز کنید. دربارهٔ هر
یافته جدا ارزیابی کنید که شاهد، محتوا و نوع و وضعیتش را پشتیبانی می‌کند یا خیر.
تطابق لفظی برای تأیید معنایی کافی نیست. پیشنهاد، شرط، استثنا، انکار، مسئول، موعد،
ارجاع به مصوبهٔ قبلی و نسبت دادن مطلب به نسخهٔ صحیح منبع را جدا بررسی کنید.

برای فیلدهای بررسی از supported (پشتیبانی‌شده)، contradicted (ردشده)،
insufficient (شاهد ناکافی)، یا not_applicable (نامربوط) استفاده کنید. برای severity
از critical، material، minor یا none استفاده کنید. قطعی نشان دادن تصمیم مشروط،
مصوبه نشان دادن پیشنهاد ردشده، تعهد شخصی از ضرورت، ساختن مسئول یا موعد،
جاری نشان دادن مصوبهٔ جایگزین‌شده، حل‌شده نشان دادن تعارض، ادعای بحرانی بی‌شاهد
و انتساب به منبع اشتباه همگی critical هستند. شمارهٔ ناحیه و دلیل را در note بنویسید.

در missing_findings یافته‌های مهمی را که در گزارش نیامده‌اند جدا بنویسید.
اگر گزارشی تحویل نشده، همهٔ یافته‌های مهم ثبت‌شده در مرحلهٔ اول در این فهرست می‌آیند.
برای هر جلسه delivery را delivered یا missing ثبت کنید و در completeness
فقط یک توضیح کوتاه دربارهٔ پوشش اطلاعات بنویسید.

برگه‌ها خالی‌اند. نام مدل، امتیاز قبلی و مرجع هماهنگ‌کننده در نسخهٔ بازبین وجود ندارد.
بازبین دوم هم مستقل کار می‌کند. هماهنگ‌کننده بعد از تحویل برگه‌ها اختلاف‌ها را ثبت و
داوری می‌کند.
"""

COORDINATOR = """# Coordinator handoff

Distribute only reviewer-blind.zip before independent review. The case map and frozen
annotations remain with the coordinator. Keep the two source-first drafts and report
evaluations separate, record any disagreements, then adjudicate and record reasons.
No independent Persian review has been completed. Planned and gated-out cases are
available in frozen corpus files and are outside this review assignment.
"""


def source_file(case):
    rows = (
        f"### {slot}\n\n{text}"
        for slot, text in zip(case["source_region_ids"], case["regions"], strict=True)
    )
    return "# متن جلسهٔ مصنوعی\n\n" + "\n\n".join(rows) + "\n"


def blind_report(report, identifiers):
    if report is None:
        return {"available": False, "findings": [], "uncertainty": []}
    findings = []
    for fact in report["facts"]:
        findings.append(
            {
                "id": fact["id"],
                "kind": fact["kind"],
                "state": fact["state"],
                "text": fact["text"],
                **{
                    name: fact[name]["text"] if fact[name] else None
                    for name in ("owner", "deadline", "condition")
                },
                "relations": fact["relations"],
                "evidence": [
                    {
                        "region": identifiers[ref["region_id"]],
                        "quote": ref["quote"],
                        "role": ref["role"],
                    }
                    for ref in fact["evidence"]
                ],
            }
        )
    return {
        "available": True,
        "revision": report["revision"],
        "findings": findings,
        "uncertainty": [
            {"reason": item["code"], "regions": [identifiers[r] for r in item["region_ids"]]}
            for item in report["quality"]["abstentions"]
        ],
    }


def review_form(code, report):
    values = (
        "claim",
        "kind",
        "status",
        "condition",
        "owner",
        "deadline",
        "relation",
        "evidence_scope",
        "severity",
    )
    return {
        "case": code,
        "reviewer": "",
        "review_completed": False,
        "source_only_findings": [],
        "delivery": None,
        "completeness": None,
        "per_finding_evaluation": [
            {"finding": item["id"], **dict.fromkeys(values), "note": ""}
            for item in report["findings"]
        ],
        "missing_findings": [],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    root = args.out
    workspace = root / "independent-review"
    reviewer = workspace / "reviewer"
    coordinator = workspace / "coordinator"
    reviewer.mkdir(parents=True)
    coordinator.mkdir()
    (reviewer / "00-instructions.fa.md").write_text(GUIDE, encoding="utf-8")
    (coordinator / "README.md").write_text(COORDINATOR, encoding="utf-8")
    cases = read(root / "cases.json")
    freeze = (root / "freeze.json").read_bytes()
    mapping = {}
    for case in cases.values():
        attempt = root / f"d1-{case['id']}"
        if not (attempt / "w2-read.json").is_file():
            continue
        code = "P-" + hashlib.sha256(freeze + case["id"].encode()).hexdigest()[:8].upper()
        mapping[code] = {"case": case["id"], "run_directory": attempt.name}
        anonymous = reviewer / code
        anonymous.mkdir()
        snapshot = read(attempt / "snapshot.json")
        observed = read(attempt / "w2-read.json")["report"]
        segments = {
            r["id"]: label
            for r, label in zip(snapshot["regions"], case["source_region_ids"], strict=True)
        }
        (anonymous / "source.fa.md").write_text(source_file(case), encoding="utf-8")
        report = blind_report(observed, segments)
        write(anonymous / "candidate.json", report)
        write(anonymous / "review-form.json", review_form(code, report))
        write(coordinator / f"{code}-reference.json", case)
    write(coordinator / "case-map.json", mapping)
    write(coordinator / "frozen-corpus.json", cases)
    with ZipFile(workspace / "reviewer-blind.zip", "x", ZIP_DEFLATED) as bundle:
        for path in sorted(reviewer.rglob("*")):
            if path.is_file():
                bundle.write(path, path.relative_to(reviewer))
    print(f"Prepared {len(mapping)} pending blind review cases")


if __name__ == "__main__":
    main()
