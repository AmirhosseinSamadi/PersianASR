"""Freeze inputs and score the isolated W3.9 comparison against literal reference labels."""

import hashlib
import json
import math
import statistics
from collections import Counter
from datetime import datetime
from pathlib import Path
from time import monotonic
from types import SimpleNamespace
from unittest.mock import patch

import w3_7_experimental as c1
import w3_8_candidates as c1_guard
from qualify_w3_9 import (
    BASELINE,
    OUTPUT,
    ROOT,
    configure,
    digest,
    native_request,
    read,
    run_owned,
    strict_json,
    write,
)

from persianasr import meeting_values
from persianasr.meeting_intelligence import SnapshotRegion
from persianasr.meeting_local import LocalInferenceError

FIXTURE = ROOT / "tests/fixtures/meeting-w3-9/fresh.fa.tsv"
ORACLE = ROOT / "tests/fixtures/meeting-w3-8/development-controls.fa.json"
DEPOT = ROOT / "tests/fixtures/meeting-w3-7/fresh-depot.fa.json"
FROZEN = OUTPUT / "frozen-benchmark.json"
LOCK = OUTPUT / "label-freeze.json"
COLUMNS = ("positive", "none", "uncertain", "invalid")
ROWS = ("positive", "negative", "ambiguous")
FACTS = {
    "decision": ("confirmed_decision", "active"),
    "conditional": ("conditional_decision", "pending_condition"),
    "revision": ("revised_decision", "active"),
    "dispute": ("disputed_decision", "disputed"),
    "action": ("action_commitment", "committed"),
    "conditional_action": ("action_commitment", "conditional"),
    "question": ("open_question", "open"),
}
SCORING = {
    "primary_scope": "fresh cohort, raw native classification",
    "diagnostic_scopes": ["observed W3.8 regression cohort", "all 100 examples", "C1 guarded"],
    "positive_recall": "emitted exactly the offered reference label / all reference positives",
    "negative_rejection_and_specificity": "none / all reference negatives;"
    " uncertain and invalid earn zero",
    "precision": "true supported positives / all positive emissions on determinate references",
    "f1": "harmonic mean of precision and positive recall",
    "ambiguity": "report exact uncertain, none, positive and invalid counts"
    " separately; none earns no credit",
    "critical": "positive emission on negative cases flagged critical before inference",
    "invalid": "bad transport/shape/label, context/output truncation or"
    " incomplete verification; retained in row denominator",
    "latency": "wall-clock /completion only; median with midpoint; P95 nearest"
    " rank; guard calls separate",
    "resources": "peak sampled whole-device GPU and minimum sampled available"
    " physical RAM across both monitors",
    "run_order": ["M0", "M1"],
    "selection": {
        "minimum_raw_fresh_positive_recall": 0.9,
        "minimum_raw_fresh_negative_rejection": 0.9,
        "maximum_raw_critical_false_positives_all_100": 0,
        "minimum_raw_fresh_improvement_percentage_points": 10,
        "improvement_rates": ["positive_recall", "negative_rejection"],
        "maximum_raw_fresh_regression_percentage_points": 5,
        "maximum_raw_fresh_invalid": 0,
        "resource_gate_must_pass": True,
    },
}


def build_case(identifier, cohort, label, expected, critical, category, regions, slot, quote=None):
    source = {
        i: SnapshotRegion(id=f"r-{uuid_prefix(identifier, i)}", text=text, start=None, end=None)
        for i, text in enumerate(regions, 1)
    }
    units = c1.segment(source)
    candidates = [
        u for u in units.values() if u.slot == slot and (quote is None or u.text == quote)
    ]
    if not candidates or (quote is not None and len(candidates) != 1):
        raise ValueError(f"{identifier} has no unique literal source anchor")
    target = candidates[0]
    return {
        "id": identifier,
        "cohort": cohort,
        "category": category,
        "reference": expected,
        "critical_if_promoted": critical,
        "offered": label,
        "target_unit": target.number,
        "target_region_id": source[slot].id,
        "target_quote": target.text,
        "regions": [r.model_dump(mode="json") for r in source.values()],
        "payload": {
            "pass": c1.GROUP[label],
            "context": [[u.number, u.slot, u.text] for u in units.values()],
            "targets": [[target.number, [label]]],
        },
    }


def uuid_prefix(identifier, slot):
    return hashlib.sha256(f"W3.9/{identifier}/{slot}".encode()).hexdigest()[:32]


def freeze():
    if LOCK.exists():
        validate_freeze()
        return 0
    controls = read(ORACLE)
    source = {
        "depot": read(DEPOT)["regions"],
        **{item["id"]: item["regions"] for item in controls["cases"]},
    }
    cases = []
    for source_id, rows in controls["oracle"].items():
        for row in rows:
            cases.append(
                build_case(
                    row["id"],
                    "observed",
                    row["label"],
                    row["expected"],
                    row["expected"] == "none",
                    source_id,
                    source[source_id],
                    row["slot"],
                    row["unit_quote"],
                )
            )
    for line in FIXTURE.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        identifier, offered, expected, critical, category, slot, regions = line.split("|")
        cases.append(
            build_case(
                identifier,
                "fresh",
                offered,
                expected,
                critical == "1",
                category,
                regions.split("~"),
                int(slot),
            )
        )
    counts = Counter((c["cohort"], reference_row(c)) for c in cases)
    if len({c["id"] for c in cases}) != 100 or counts != {
        ("observed", "positive"): 4,
        ("observed", "negative"): 6,
        ("fresh", "positive"): 36,
        ("fresh", "negative"): 34,
        ("fresh", "ambiguous"): 20,
    }:
        raise RuntimeError(f"Unexpected benchmark ID uniqueness, counts, or mix: {counts}")
    if any(c["reference"] not in (c["offered"], "none", "uncertain") for c in cases):
        raise RuntimeError("Reference label outside frozen grammar choices")
    write(
        FROZEN,
        {
            "architecture": "W3.8 C1 cycle 2, supplied oracle candidates, text only",
            "references": "synthetic human-language utterances, W3.9 engineer-authored gold",
            "device": "NVIDIA CUDA0",
            "context": 4096,
            "seed": 42,
            "temperature": 0,
            "scoring": SCORING,
            "cases": cases,
        },
    )
    pins = [
        FROZEN,
        FIXTURE,
        ORACLE,
        DEPOT,
        BASELINE,
        Path(__file__).resolve(),
        ROOT / "scripts/qualify_w3_9.py",
        ROOT / "scripts/w3_7_experimental.py",
        ROOT / "scripts/w3_8_candidates.py",
    ]
    write(
        LOCK,
        {
            "frozen_at": datetime.now().astimezone().isoformat(),
            "sha256": {p.relative_to(ROOT).as_posix(): digest(p) for p in pins},
        },
    )
    print(f"Frozen {len(cases)} cases: {counts}", flush=True)
    return 0


def validate_freeze():
    for relative, expected in read(LOCK)["sha256"].items():
        if digest(ROOT / relative) != expected:
            raise RuntimeError(f"Frozen comparison input has changed: {relative}")
    return read(FROZEN)


def reference_row(case):
    return {"none": "negative", "uncertain": "ambiguous"}.get(case["reference"], "positive")


def parse_response(response):
    if (
        response.get("truncated")
        or response.get("stopped_limit")
        or response.get("stop_type") == "limit"
    ):
        raise ValueError("Completion exceeded output or context limit")
    return response["content"]


def classification(server, gate, case, trace):
    label = case["offered"]
    options = ["none", "uncertain", label]
    payload = case["payload"]
    server.system_prompt = c1.PROMPT + "\n" + c1.TASK[payload["pass"]]
    rendered = server.prompt(payload)
    prompt_tokens = server.token_count(rendered)
    if prompt_tokens + server.config.output_tokens + server.config.safety_tokens > 4096:
        raise ValueError("Context limit")
    trace.update(rendered_prompt=rendered, tokenizer_input_tokens=prompt_tokens)
    response, latency = native_request(server, gate, rendered, c1.grammar("labels", [options]))
    trace.update(response=response, latency_ms=latency)
    data = strict_json(parse_response(response))
    if (
        not isinstance(data, dict)
        or set(data) != {"labels"}
        or data["labels"] not in [[option] for option in options]
    ):
        raise ValueError("Grammar reply does not contain exactly one permitted label")
    return data["labels"][0]


def guarded(server, gate, case, raw, trace):
    if raw != case["offered"]:
        return raw
    regions = {i: SnapshotRegion.model_validate(r) for i, r in enumerate(case["regions"], 1)}
    units = c1.segment(regions)
    n = case["target_unit"]
    labels = {n: [raw]}
    verification = []
    trace["dependency_requests"] = verification

    def observe(rendered, *, output_tokens=None):
        if output_tokens is not None and output_tokens != server.config.output_tokens:
            raise RuntimeError("Unexpected output-budget change in C1 guard")
        response, latency = native_request(server, gate, rendered, server.output_grammar)
        verification.append(
            {"rendered_prompt": rendered, "response": response, "latency_ms": latency}
        )
        return parse_response(response)

    provider = SimpleNamespace(
        config=server.config, cancel=gate.cancel, total_deadline=server.deadline
    )
    with patch.object(server, "complete", observe):
        selected, options = c1.verify_dependencies(
            provider, server, {"responses": []}, units, labels
        )
    with patch.object(meeting_values, "build", c1_guard.extended_values):
        rows = c1_guard.with_context_evidence(
            regions, units, labels, set(), selected, options, guard=True
        )
    target = units[n]
    row = rows[target.slot - 1]
    trace["guarded_outcome"] = row.model_dump(mode="json")
    expected_quote = regions[target.slot].text.strip() if raw == "dispute" else target.text
    if any(
        (fact.kind, fact.state) == FACTS[raw] and fact.text == expected_quote for fact in row.facts
    ):
        return raw
    return "uncertain"


def run_arm(server, gate, destination, record, cases):
    results = []
    with (destination / "raw-native.jsonl").open("x", encoding="utf-8") as stream:
        for case in cases:
            gate.check()
            trace = {"id": case["id"], "raw": "invalid"}
            started = monotonic()
            try:
                trace["raw"] = classification(server, gate, case, trace)
            except (ValueError, LocalInferenceError, KeyError) as exc:
                trace["raw_error"] = f"{type(exc).__name__}: {exc}"
            finally:
                trace["attempt_ms"] = (monotonic() - started) * 1000
                stream.write(json.dumps(trace, ensure_ascii=False, allow_nan=False) + "\n")
                stream.flush()
            gate.check()
            server.check()
            results.append(trace)
            if len(results) % 10 == 0:
                print(f"{record['model']} raw: {len(results)}/{len(cases)}", flush=True)
    with (destination / "guarded-native.jsonl").open("x", encoding="utf-8") as stream:
        for case, raw_trace in zip(cases, results, strict=True):
            gate.check()
            trace = {"id": case["id"], "raw": raw_trace["raw"], "guarded": "invalid"}
            try:
                trace["guarded"] = guarded(server, gate, case, trace["raw"], trace)
            except (ValueError, LocalInferenceError, KeyError) as exc:
                trace["guard_error"] = f"{type(exc).__name__}: {exc}"
            finally:
                stream.write(json.dumps(trace, ensure_ascii=False, allow_nan=False) + "\n")
                stream.flush()
            gate.check()
            server.check()
            raw_trace.update(trace)
    record["records"] = len(results)
    write(destination / "metrics.json", metrics(cases, results))


def metric_row(cases, traces, name):
    matrix = {key: dict.fromkeys(COLUMNS, 0) for key in ROWS}
    critical = []
    for case, trace in zip(cases, traces, strict=True):
        predicted = trace[name]
        column = predicted if predicted in COLUMNS else "positive"
        matrix[reference_row(case)][column] += 1
        if case["critical_if_promoted"] and column == "positive":
            critical.append(case["id"])
    pos, neg, amb = (matrix[row] for row in ROWS)
    tp, fp, tn = pos["positive"], neg["positive"], neg["none"]
    recall = tp / sum(pos.values()) if sum(pos.values()) else None
    precision = tp / (tp + fp) if tp + fp else None
    rejection = tn / sum(neg.values()) if sum(neg.values()) else None
    f1 = (
        2 * tp / (2 * tp + fp + sum(pos.values()) - tp)
        if 2 * tp + fp + sum(pos.values()) - tp
        else None
    )
    invalid = sum(row["invalid"] for row in matrix.values())
    return {
        "matrix": matrix,
        "positive_recall": recall,
        "precision": precision,
        "f1": f1,
        "specificity": rejection,
        "negative_rejection": rejection,
        "critical_false_positive_cases": critical,
        "ambiguity_predictions": amb,
        "invalid": invalid,
        "invalid_rate": invalid / len(cases),
    }


def summarize(values):
    ordered = sorted(value for value in values if isinstance(value, (int, float)))
    if not ordered:
        return {"n": 0, "total": None, "median": None, "p95": None}
    return {
        "n": len(ordered),
        "total": sum(ordered),
        "median": statistics.median(ordered),
        "p95": ordered[math.ceil(0.95 * len(ordered)) - 1],
    }


def metrics(cases, traces):
    result = {}
    for cohort in ("all", "observed", "fresh"):
        matched = [
            (c, t)
            for c, t in zip(cases, traces, strict=True)
            if cohort == "all" or c["cohort"] == cohort
        ]
        subset, responses = zip(*matched, strict=True)
        native = [t.get("response", {}) for t in responses]
        guards = [d for t in responses for d in t.get("dependency_requests", [])]
        result[cohort] = {
            **{name: metric_row(subset, responses, name) for name in ("raw", "guarded")},
            "classification_completion_latency_ms": summarize(
                t.get("latency_ms") for t in responses
            ),
            "input_tokens": summarize(t.get("tokenizer_input_tokens") for t in responses),
            "native_tokens_evaluated": summarize(r.get("tokens_evaluated") for r in native),
            "output_tokens": summarize(r.get("tokens_predicted") for r in native),
            "dependency_completion_latency_ms": summarize(d["latency_ms"] for d in guards),
            "dependency_input_tokens": summarize(
                d["response"].get("tokens_evaluated") for d in guards
            ),
            "dependency_output_tokens": summarize(
                d["response"].get("tokens_predicted") for d in guards
            ),
        }
    return result


def select(m0, m1):
    base, candidate = m0["fresh"]["raw"], m1["fresh"]["raw"]
    deltas = {
        key: round((candidate[key] - base[key]) * 100, 8)
        for key in ("positive_recall", "negative_rejection")
    }
    gates = {
        "fresh_positive_recall_at_least_90_percent": candidate["positive_recall"] >= 0.9,
        "fresh_negative_rejection_at_least_90_percent": candidate["negative_rejection"] >= 0.9,
        "zero_critical_false_positives_all_examples": not m1["all"]["raw"][
            "critical_false_positive_cases"
        ],
        "zero_invalid_fresh_raw_responses": candidate["invalid"] == 0,
        "meaningful_paired_improvement": max(deltas.values()) >= 10 and min(deltas.values()) >= -5,
    }
    return {
        "recommend": "M1" if all(gates.values()) else "retain_M0_baseline",
        "passed": all(gates.values()),
        "gates": gates,
        "fresh_delta_percentage_points": deltas,
    }


def benchmark():
    preflight = read(OUTPUT / "preflight/result.json")
    if preflight["result"] != "passed":
        raise RuntimeError("Native preflight has not passed")
    frozen = validate_freeze()
    configs, _, _ = configure()
    records, scores = {}, {}
    for name in ("M0", "M1"):
        destination = OUTPUT / name

        def job(server, gate, folder, record):
            run_arm(server, gate, folder, record, frozen["cases"])

        records[name] = run_owned(configs[name], destination, job)
        if records[name]["result"] != "passed":
            write(OUTPUT / "comparison.json", {"status": "blocked", "arms": records})
            return 1
        scores[name] = read(destination / "metrics.json")
    validate_freeze()
    write(
        OUTPUT / "comparison.json",
        {
            "status": "completed",
            "arms": records,
            "scores": scores,
            "selection": select(scores["M0"], scores["M1"]),
        },
    )
    return 0
