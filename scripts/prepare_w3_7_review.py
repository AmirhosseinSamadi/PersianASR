"""Prepare source-first Persian review of W3.7 development or a selected holdout."""

import argparse
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from prepare_w3_5_r_review import GUIDE, blind_report, review_form, source_file
from qualify_w3_5 import write
from qualify_w3_5_1 import read

ADDENDUM = """
ممکن است برای هر متن چند گزارش با شناسه‌های کور وجود داشته باشد. ابتدا یادداشت واحد
منبع‌محور را برای همان جلسه تکمیل کنید. سپس هر گزارش را مستقل از بقیه ارزیابی کنید.
اگر نوع یافته یا حدود شاهد بیش از یک تفسیر دارد، در بخش ambiguous_source_issues
شمارهٔ ناحیه، تفسیرهای ممکن و دلیل را بنویسید. ابهام منبع را با خطای قطعی یکی نگیرید.
"""
HANDOFF = """# W3.7 independent review coordination

Share only reviewer-blind.zip. The unblinding map and reference set are coordinator-only.
Each reviewer first completes the source sheet and then scores each candidate independently.
After both independent forms are returned, compare labels and missing findings by region.
Record reviewer disagreement, ambiguous reference annotations, adjudication and rationale
in a new record before unblinding any aggregate. Preserve the original forms and references.
Independent review has not been completed.
"""


def code(*fields):
    return sha256("\x00".join(fields).encode()).hexdigest()[:10].upper()


def prepare(output, inputs):
    if not inputs:
        raise ValueError("Provide at least one labeled run directory")
    cases = read(inputs[0][1] / "cases.json")
    if any(read(directory / "cases.json") != cases for _, directory in inputs):
        raise ValueError("Blinded comparisons must use exactly the same sources and references")
    reviewer = output / "reviewer"
    coordinator = output / "coordinator"
    reviewer.mkdir(parents=True)
    coordinator.mkdir()
    (reviewer / "00-instructions.fa.md").write_text(GUIDE + ADDENDUM, encoding="utf-8")
    (coordinator / "README.md").write_text(HANDOFF, encoding="utf-8")
    lookup = {}
    for key, case in cases.items():
        group = "S-" + code(output.name, key)
        path = reviewer / group
        path.mkdir()
        (path / "source.fa.md").write_text(source_file(case), encoding="utf-8")
        write(
            path / "source-only-form.json",
            {"case": group, "source_only_findings": [], "ambiguous_source_issues": []},
        )
        lookup[group] = {"original_case": key, "candidates": {}}
        for label, directory in inputs:
            trial = directory / f"{label}-{key}"
            snapshot = read(trial / "snapshot.json")
            report = read(trial / "w2-read.json")["report"]
            snapshot_regions = snapshot["regions"]
            if [r["text"].strip("\n") for r in snapshot_regions] != case["regions"]:
                raise ValueError("Review source differs from the native snapshot")
            labels = {
                r["id"]: slot
                for r, slot in zip(snapshot_regions, case["source_region_ids"], strict=True)
            }
            blind = blind_report(report, labels)
            candidate = "P-" + code(output.name, group, label)
            folder = path / candidate
            folder.mkdir()
            write(folder / "candidate.json", blind)
            form = review_form(candidate, blind)
            form.pop("source_only_findings")
            form["ambiguous_source_issues"] = []
            write(folder / "review-form.json", form)
            lookup[group]["candidates"][candidate] = str(trial)
    write(coordinator / "case-map.json", lookup)
    write(coordinator / "frozen-references.json", cases)
    with ZipFile(output / "reviewer-blind.zip", "x", ZIP_DEFLATED) as bundle:
        for file in sorted(reviewer.rglob("*")):
            if file.is_file():
                bundle.write(file, file.relative_to(reviewer))
    print(f"{len(cases)} sources and {len(cases) * len(inputs)} blinded outcomes; review pending")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--run", nargs=2, metavar=("PREFIX", "DIRECTORY"), action="append")
    args = parser.parse_args()
    prepare(args.out, [(prefix, Path(directory)) for prefix, directory in args.run])


if __name__ == "__main__":
    main()
