"""Freeze and run the bounded W3.5.3 native experiments."""

import argparse
from pathlib import Path

import assess_w3_5_r as assessment
import qualify_w3_5 as harness
import qualify_w3_5_r as extended
from qualify_w3_5_1 import read

ROOT = harness.ROOT
FIXTURES = ROOT / "tests/fixtures/meeting-w3-5-3"
OLD = ROOT / "outputs/w3_5_r-2026-12-02-trial"
MODES = {
    "values": {"canonical_extraction": "compact_source_spans", "semantic_verification": "focused"},
    "typed": {
        "canonical_extraction": "compact_source_spans",
        "semantic_verification": "source_typed",
    },
}
RULES = {
    "decisions_and_actions_min_precision_and_recall_each": 0.90,
    "all_fresh_delivered": True,
    "maximum_critical_semantic_errors_and_unresolved_candidates": 0,
    "maximum_unsupported_owners_and_invalid_evidence": 0,
    "systematic_requirement_error": (
        "Two or more requirement-to-finding promotions, or regression in either previous case"
    ),
    "reference_matching": (
        "W3.5-R slot, kind and state with provisional source and qualifier checks. "
        "Missing reports contribute all reference FNs."
    ),
    "qualifiers": (
        "Exact source text or null, over matched commitments. "
        "Report literal recoveries over all annotated opportunities separately."
    ),
}


def load(fresh):
    files = sorted(FIXTURES.glob("fresh-*.fa.json" if fresh else "dev-*.fa.json"))
    cases = {}
    if not fresh:
        cases = {key: value for key, value in extended.load_cases().items() if value["level"] == 1}
    for path in files:
        case = read(path)
        case.update(
            level=1,
            variant="fresh-independent-of-engine" if fresh else "targeted-development",
            cohort="w3-5-3-fresh" if fresh else "w3-5-3-development",
            word_count=len(" ".join(case["regions"]).split()),
            source_region_ids=[f"R{n:02}" for n in range(1, len(case["regions"]) + 1)],
        )
        if case["id"] in cases or (fresh and not 150 <= case["word_count"] <= 300):
            raise ValueError(f"Invalid case {case['id']}, words={case['word_count']}")
        valid_slots = set(range(1, len(case["regions"]) + 1))
        if any(
            not entry["regions"] or not set(entry["regions"]) <= valid_slots
            for entry in case["gold"]
        ):
            raise ValueError(f"Invalid annotation slots in {case['id']}")
        cases[case["id"]] = case
    order = ("l1-qa-access", "l1-paper-archive")
    if fresh and not 6 <= len(cases) <= 8:
        raise ValueError("Fresh phase requires six to eight cases")
    remaining = [key for key in cases if key not in order]
    return cases if fresh else {key: cases[key] for key in (*order, *remaining)}


def freeze(output, cases, fresh, fresh_mode):
    files = [
        Path(__file__).resolve(),
        Path(extended.__file__).resolve(),
        Path(harness.__file__).resolve(),
        Path(assessment.__file__).resolve(),
        ROOT / "scripts/qualify_w3_5_1.py",
        harness.PROFILE,
        *(
            ROOT / "src/persianasr" / name
            for name in (
                *harness.ENGINE,
                "meeting_compact.py",
                "meeting_semantics.py",
                "meeting_values.py",
            )
        ),
        *sorted(FIXTURES.glob("fresh-*.fa.json" if fresh else "dev-*.fa.json")),
        FIXTURES / "PROTOCOL.md",
        *([] if fresh else sorted(extended.FIXTURES.glob("l1-*.fa.json"))),
    ]
    manifest = {
        "phase": "fresh" if fresh else "development",
        "modes": {fresh_mode: MODES[fresh_mode]} if fresh else MODES,
        "rules": RULES,
        "sha256": {file.relative_to(ROOT).as_posix(): harness.digest(file) for file in files},
    }
    if (output / "freeze.json").exists():
        if read(output / "freeze.json") != manifest or read(output / "cases.json") != cases:
            raise RuntimeError("Frozen experiment inputs differ")
    else:
        harness.write(output / "freeze.json", manifest)
        harness.write(output / "cases.json", cases)


def score(directory, case):
    result = assessment.measure(directory, case)
    persisted = read(directory / "w2-read.json")["report"]
    actual = (persisted or {}).get("facts", [])
    by_id = {fact["id"]: fact for fact in actual}
    matched = result["matched"]
    for field in ("owner", "deadline"):
        expected = [entry for entry in case["gold"] if entry.get(field) is not None]
        counts = result["qualifiers"][field]
        assessed = [
            (entry, (by_id[matched[entry["id"]]][field] or {}).get("text"))
            for entry in case["gold"]
            if field in entry and entry["id"] in matched
        ]
        counts["all_explicit_opportunities"] = len(expected)
        counts["correct"] = sum(entry[field] == value for entry, value in assessed)
        counts["explicit_correct"] = sum(
            entry[field] == value for entry, value in assessed if entry[field] is not None
        )
        counts["accuracy"] = assessment.ratio(counts["correct"], len(assessed))
        counts["explicit_accuracy"] = assessment.ratio(
            counts["explicit_correct"], sum(entry[field] is not None for entry, _ in assessed)
        )
        counts["all_exact_explicit_recoveries"] = counts["explicit_correct"]
    requirements = [
        item["regions"][0]
        for item in case["gold"]
        if item["kind"] in {"unassigned_requirement", "general_necessity"}
    ]
    result["requirement_typing"] = {
        "annotated": len(requirements),
        "assessed_on_delivery": len(requirements) if persisted else 0,
        "correct": sum(
            not any(assessment.group(fact) and assessment.primary(fact) == slot for fact in actual)
            for slot in requirements
        )
        if persisted
        else 0,
        "promotions": [
            {"slot": assessment.primary(fact), "id": fact["id"], "kind": fact["kind"]}
            for fact in actual
            if assessment.group(fact) and assessment.primary(fact) in requirements
        ],
    }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--phase", choices=("development", "fresh"), required=True)
    parser.add_argument("--freeze-only", action="store_true")
    parser.add_argument("--typed-only", action="store_true", help="Run only C in development")
    parser.add_argument("--fresh-mode", choices=MODES)
    args = parser.parse_args()
    output = args.out.resolve()
    outputs = ROOT / "outputs"
    if output.parent != outputs:
        parser.error("Use a new direct child of outputs/")
    fresh = args.phase == "fresh"
    if fresh and args.fresh_mode is None:
        parser.error("Choose the development-selected fresh mode explicitly")
    cases = load(fresh)
    output.mkdir(exist_ok=True, parents=True)
    freeze(output, cases, fresh, args.fresh_mode)
    if args.freeze_only:
        for case in cases.values():
            print(case["id"], case["word_count"])
        return
    harness.write(output / "execution-started.json", {"phase": args.phase, "attempts_per_mode": 1})
    modes = (
        {"d1": MODES[args.fresh_mode]}
        if fresh
        else {"typed": MODES["typed"]}
        if args.typed_only
        else MODES
    )
    results = {}
    if not fresh:
        results["archived_baseline"] = [
            score(OLD / f"d1-{key}", cases[key]) for key in ("l1-qa-access", "l1-paper-archive")
        ]
    for mode, profile in modes.items():
        rows = results[mode] = []
        for case in cases.values():
            extended.run_case(output, case, mode, {"native_modes": {mode: profile}})
            dest = output / f"{mode}-{case['id']}"
            row = score(dest, case)
            harness.write(dest / "assessment.json", row)
            rows.append(row)
    harness.write(
        output / "assessment.json",
        {mode: assessment.summary(rows) for mode, rows in results.items()},
    )


if __name__ == "__main__":
    main()
