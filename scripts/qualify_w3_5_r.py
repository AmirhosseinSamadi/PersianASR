"""Staged, instrument-only native qualification for the frozen W3.5.2 baseline."""

import argparse
import hashlib
import json
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

import qualify_w3_5 as harness
import qualify_w3_5_1 as compact_runner

from persianasr.meeting_intelligence_history import IntelligenceRecord
from persianasr.meeting_local import OwnedLlamaServer

FIXTURES = harness.ROOT / "tests/fixtures/meeting-w3-5-r"
BASELINE = harness.ROOT / "outputs/w3_5_2-2026-12-02-qualification/freeze.json"
OBSERVE_NATIVE = harness.observing_native


def load_cases():
    cases = {}
    identifiers = set()
    limits = {1: (150, 300), 2: (500, 800), 3: (1000, 1500), 4: (1500, 2500)}
    for path in sorted(FIXTURES.glob("*.fa.json")):
        case = compact_runner.read(path)
        case["word_count"] = len(" ".join(case["regions"]).split())
        low, high = limits[case["level"]]
        if not low <= case["word_count"] <= high:
            raise ValueError(f"{case['id']} outside declared word range: {case['word_count']}")
        case["source_region_ids"] = [f"R{n:02d}" for n in range(1, len(case["regions"]) + 1)]
        for item in case["gold"]:
            if item["id"] in identifiers or not set(item["regions"]) <= set(
                range(1, len(case["regions"]) + 1)
            ):
                raise ValueError(f"Invalid reference entry in {case['id']}")
            identifiers.add(item["id"])
        cases[case["id"]] = case
    return cases


def freeze(output):
    baseline = compact_runner.read(BASELINE)
    for path, digest in baseline.items():
        if harness.digest(harness.ROOT / path) != digest:
            raise RuntimeError(f"Frozen W3.5.2 file differs: {path}")
    files = [Path(__file__).resolve(), BASELINE, *sorted(FIXTURES.iterdir())]
    data = {
        "baseline": baseline,
        "evaluation": {
            path.relative_to(harness.ROOT).as_posix(): harness.digest(path) for path in files
        },
        "native_modes": {
            "d1": {"canonical_extraction": "compact_receipts", "semantic_verification": "focused"},
            "compact": {"canonical_extraction": "compact_receipts", "semantic_verification": "off"},
        },
        "stage_gate": "Full valid delivery and source coverage with no unresolved critical failure",
    }
    manifest = output / "freeze.json"
    if manifest.exists():
        if compact_runner.read(manifest) != data:
            raise RuntimeError("Qualification freeze mismatch")
    else:
        harness.write(manifest, data)
        harness.write(output / "cases.json", load_cases())
    return data


def digest_text(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


@contextmanager
def observe(state, trace):
    with compact_runner.observe(OBSERVE_NATIVE)(state, trace):
        prompt = OwnedLlamaServer.prompt
        tokenize = OwnedLlamaServer.token_count
        trace["prompt_events"] = []

        def capture_prompt(server, payload):
            rendered = prompt(server, payload)
            trace["prompt_events"].append(
                {
                    "payload": payload,
                    "prompt_sha256": digest_text(rendered),
                    "tokenizations": [],
                }
            )
            return rendered

        def capture_tokens(server, text):
            count = tokenize(server, text)
            event = trace["prompt_events"][-1]
            event["tokenizations"].append(
                {
                    "kind": "prompt" if digest_text(text) == event["prompt_sha256"] else "reserve",
                    "tokens": count,
                }
            )
            return count

        with (
            patch.object(OwnedLlamaServer, "prompt", capture_prompt),
            patch.object(OwnedLlamaServer, "token_count", capture_tokens),
        ):
            yield


def response_json(entry):
    try:
        return json.loads(entry.get("content"))
    except (ValueError, TypeError):
        return None


def chunk_trace(trace, case, report, snapshot):
    prompts = {item["prompt_sha256"]: item for item in trace.get("prompt_events", [])}
    batches, verification, owners = [], [], {}
    for request, reply in zip(trace.get("native_requests", []), trace["completions"], strict=True):
        element = prompts[digest_text(request["request"]["prompt"])]
        payload = element["payload"]
        common = {
            "input_tokens": reply.get("tokens_evaluated"),
            "generated_tokens": reply.get("tokens_predicted"),
            "actual_prompt_tokenizations": element["tokenizations"],
            "eos_reason": reply.get("stop_type"),
            "response_json": response_json(reply),
            "generation_wall_seconds": reply["wall_seconds"],
        }
        if "own" not in payload:
            verification.append({"after_batch": batches[-1]["batch"], "checks": payload, **common})
            continue
        owned = [int(slot) for slot in payload["own"]]
        for slot in owned:
            owners[slot] = payload["b"]
        batches.append(
            {
                "batch": payload["b"],
                "owned": owned,
                "context": [int(k) for k in payload["ctx"]],
                **common,
            }
        )
    slot_by_id = {r["id"]: slot for slot, r in enumerate(snapshot["regions"], 1)}
    facts = [
        {
            "fact": fact["id"],
            "actual_state": fact["state"],
            "kind": fact["kind"],
            "source_batch": owners.get(int(fact["id"].split("-")[1])),
            "supporting_slots": [slot_by_id[ref["region_id"]] for ref in fact["evidence"]],
            "relations": fact["relations"],
        }
        for fact in (report or {}).get("facts", [])
    ]
    dependencies = []
    for item in case.get("dependencies", []):
        mapped = [owners.get(slot) for slot in item["slots"]]
        dependencies.append(
            {
                **item,
                "observed_owner_batches": mapped,
                "spans_observed_batches": len(set(mapped)) > 1 if None not in mapped else None,
                "final_findings": [
                    fact["fact"]
                    for fact in facts
                    if set(fact["supporting_slots"]) & set(item["slots"])
                ],
            }
        )
    return {
        "source_identity": (report or {}).get("source"),
        "observed_batches": batches,
        "verification": verification,
        "dependencies": dependencies,
        "final_findings": facts,
        "stage_diagnostics": trace.get("provider_metrics"),
        "terminal": trace.get("terminal"),
    }


def run_case(output, case, mode, manifest):
    config, checks = harness.runtime_settings()
    config = config.model_copy(update=manifest["native_modes"][mode])
    name = f"{mode}-{case['id']}"
    with patch.object(harness, "observing_native", observe):
        trace = harness.run_case(output, case, config, checks, name)
    destination = output / name
    readback = compact_runner.read(destination / "w2-read.json")
    snapshot = compact_runner.read(destination / "snapshot.json")
    report = readback["report"]
    if report:
        IntelligenceRecord.model_validate_json(
            json.dumps({"source_snapshot": snapshot, "report": report})
        )
        historical = compact_runner.read(destination / "w2-revision-1.json")
        if historical["report"] != report or readback["source_state"] != "current":
            raise RuntimeError("Current and reopened historical report differ")
    chunk_record = chunk_trace(trace, case, report, snapshot)
    harness.write(destination / "chunk-record.json", chunk_record)
    cycles = trace["runtime_cycles"]
    if (
        not cycles
        or trace.get("remaining_llama_processes")
        or any(
            not cycle.get("ready")
            or not cycle.get("process_exited")
            or (cycle.get("resource_metrics", {}).get("minimum_system_available_bytes") or 0)
            < 2 * 1024**3
            or not 0 <= (cycle.get("resource_metrics", {}).get("peak_gpu_mib") or -1) <= 3584
            for cycle in cycles
        )
    ):
        raise SystemExit("Resource safety or cleanup unverified. Stop the series.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--level", type=int, choices=range(1, 5))
    parser.add_argument("--compact-comparison", action="store_true")
    parser.add_argument("--freeze-only", action="store_true")
    args = parser.parse_args()
    root = args.out.resolve()
    parent = (harness.ROOT / "outputs").resolve()
    if not root.is_relative_to(parent) or root == parent:
        parser.error("Use an isolated run directory under outputs/")
    root.mkdir(exist_ok=True, parents=True)
    data = freeze(root)
    cases = load_cases()
    if args.freeze_only:
        for case in cases.values():
            print(case["id"], case["word_count"], len(case["regions"]))
        return
    if args.compact_comparison:
        run_case(root, cases["l1-qa-access"], "compact", data)
        return
    if not args.level:
        parser.error("Select a level")
    if args.level > 1:
        decision = root / f"level-{args.level - 1}-gate.json"
        if not decision.is_file() or compact_runner.read(decision)["verdict"] != "PASS":
            parser.error("Previous level must pass before escalation")
    for case in cases.values():
        if case["level"] == args.level:
            run_case(root, case, "d1", data)


if __name__ == "__main__":
    main()
