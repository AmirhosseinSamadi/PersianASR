"""Build immutable, self-contained reviewer folders from frozen C1.2I data; no inference."""

import argparse
import hashlib
import json
import random
import shutil
from pathlib import Path

from scripts.meeting_review_contract import ReviewRecord, blank_record

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "evaluation/meeting-review"


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def digest(value):
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def blind_case(run, case_id):
    regions = run["source"]["regions"]
    mapping = {r["id"]: f"s{i + 1:03}" for i, r in enumerate(regions)}
    source = [
        {"id": mapping[r["id"]], "text": r["text"], "start": r.get("start"), "end": r.get("end")}
        for r in regions
    ]
    text_by_id = {r["id"]: r["text"] for r in regions}

    def refs(values):
        result = []
        for r in values:
            if r["region_id"] not in mapping or r["quote"] != text_by_id[r["region_id"]]:
                raise ValueError("Frozen report evidence does not exactly match its source")
            result.append({"region_id": mapping[r["region_id"]], "quote": r["quote"]})
        return result

    content = run["content"]
    report = {}
    summary_refs = {r["text"]: r["evidence"] for r in content["summary_evidence"]}
    lines = content["executive_summary"].splitlines()
    if content["synthesis_status"] == "evidence_composed":
        # A quoted passage may contain several transcript regions and newlines.
        # Keep each exact composed claim together with its citations.
        header = content["executive_summary"].partition("\n\n")[0]
        lines = [header, *summary_refs]
        if "\n\n".join(lines) != content["executive_summary"]:
            raise ValueError("Composed summary and cited passages differ")
    report["summary"] = [
        {"id": f"E{i + 1:02}", "text": line, "evidence": refs(summary_refs.get(line, []))}
        for i, line in enumerate(lines)
        if line
    ]
    for key, target, prefix in (
        ("main_topics", "topics", "T"),
        ("decisions", "decisions", "D"),
        ("action_items", "actions", "A"),
    ):
        report[target] = []
        for i, c in enumerate(content[key]):
            entry = {
                "id": f"{prefix}{i + 1:02}",
                "text": c["text"],
                "evidence": refs(c["evidence"]),
            }
            if target == "actions":
                entry.update(owner=c["responsible_person"], deadline=c["due_date"])
            report[target].append(entry)
    syn = run["metrics"]["synthesis"]
    raw = [
        {"attempt": i + 1, "content": c.get("raw")}
        for i, c in enumerate([v for v in syn["calls"] if v["stage"] == "synthesis"])
    ]
    item = {
        "case_id": case_id,
        "source": source,
        "report": report,
        "executive_summary_text": content["executive_summary"],
        "raw_model_attempts": raw,
        "raw_source_map": {
            k: [mapping[x] for x in values] for k, values in syn["unit_sources"].items()
        },
    }
    item["case_hash"] = digest(item)
    return item, mapping


def build(destination, runs, *, test_only=False):
    """Runs contain actual data, or explicitly synthetic QA data. Never overwrite a package."""
    if destination.exists():
        raise ValueError("Preserve existing review folders; choose a new package directory")
    destination.mkdir(parents=True)
    coordinator = destination / "coordinator"
    originals = coordinator / "originals"
    originals.mkdir(parents=True)
    ordered = sorted(
        runs,
        key=lambda r: hashlib.sha256(("C1.2J-source-order-1:" + r["case"]).encode()).hexdigest(),
    )
    cases, mapping = [], []
    for i, row in enumerate(ordered):
        case_id = f"J-{i + 1:03}"
        item, regions = blind_case(row["run"], case_id)
        cases.append(item)
        path = row.get("path")
        if path:
            shutil.copy2(path, originals / (case_id + ".json"))
            sha = hashlib.sha256(path.read_bytes()).hexdigest()
        else:
            write(originals / (case_id + ".json"), row["run"])
            sha = hashlib.sha256((originals / (case_id + ".json")).read_bytes()).hexdigest()
        mapping.append(
            {
                "case_id": case_id,
                "original_case": row["case"],
                "suite": row["suite"],
                "original_path": str(path) if path else None,
                "original_sha256": sha,
                "automatic_group": {
                    "draft": "accepted_model_draft",
                    "fallback_needs_review": "conservative_fallback",
                    "evidence_composed": "evidence_composed",
                }[row["run"]["content"]["synthesis_status"]],
                "original_to_review_region_ids": regions,
            }
        )
    dataset_hash = digest(sorted(cases, key=lambda c: c["case_id"]))
    package = {
        "schema_version": 1,
        "package_id": "c12j-" + dataset_hash[:16],
        "dataset_sha256": dataset_hash,
        "test_only": test_only,
        "cases": cases,
    }
    write(coordinator / "dataset.json", package)
    write(coordinator / "case-map.json", mapping)
    template = (ASSETS / "index.html").read_text(encoding="utf-8")
    css = (ASSETS / "review.css").read_text(encoding="utf-8")
    js = (ASSETS / "review.js").read_text(encoding="utf-8")
    schema = ReviewRecord.model_json_schema()
    schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    write(destination / "response.schema.json", schema)
    for role, folder in (("A", "reviewer-A"), ("B", "reviewer-B"), ("ADJUDICATOR", "adjudicator")):
        dest = destination / folder
        dest.mkdir()
        record = blank_record(package, role)
        write(dest / "response.blank.json", record)
        write(dest / "response.schema.json", schema)
        shuffled = list(cases)
        random.Random("C1.2J-display-order:" + role).shuffle(shuffled)
        data = {"package": {**package, "cases": shuffled}, "record": record, "schema": schema}
        # Source and raw model text cannot terminate the data script or become markup.
        encoded = canonical(data).replace("<", "\\u003c").replace("&", "\\u0026")
        page = template.replace("/* REVIEW_CSS */", css).replace("/* REVIEW_JS */", js)
        page = page.replace("REVIEW_DATA_JSON", encoded)
        (dest / "index.html").write_text(page, encoding="utf-8")
        shutil.copy2(ROOT / "docs/C1_2J_REVIEWER_GUIDE.fa.md", dest / "راهنمای-داوری.fa.md")
    write(
        coordinator / "manifest.json",
        {
            "package_id": package["package_id"],
            "dataset_sha256": dataset_hash,
            "case_map_sha256": digest(mapping),
            "original_files": [
                {"case_id": row["case_id"], "sha256": row["original_sha256"]} for row in mapping
            ],
            "reviewer_judgments_generated": False,
            "edited_reports_included": False,
        },
    )
    return package, mapping


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, default=ROOT / "external-assets/diagnostics/c12j/package"
    )
    args = parser.parse_args()
    area = ROOT / "external-assets/diagnostics/c12i"
    definitions = json.loads((area / "baseline/cases.json").read_text(encoding="utf-8"))
    runs = []
    for row in definitions:
        path = area / "candidate-scoped-final" / (row["case"] + ".json")
        run = json.loads(path.read_text(encoding="utf-8"))
        if run["status"] != "completed":
            raise ValueError("Only frozen completed pipeline outputs may enter this review")
        runs.append({"case": row["case"], "suite": row["suite"], "path": path, "run": run})
    package, mapping = build(args.output, runs)
    print(
        json.dumps(
            {
                "package_id": package["package_id"],
                "cases": len(mapping),
                "human_review": "pending",
                "test_only": False,
            }
        )
    )


if __name__ == "__main__":
    main()
