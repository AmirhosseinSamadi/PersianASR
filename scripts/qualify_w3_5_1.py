"""Reproduce the isolated compact-extraction native recovery trials."""

import argparse
import json
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

import qualify_w3_5 as harness

from persianasr.meeting_intelligence import Snapshot
from persianasr.meeting_local import OwnedLlamaServer

FIXTURE = harness.ROOT / "tests/fixtures/meeting-w3-5-1.fa.json"
VARIANTS = {
    "a0": "w3_3",
    "a1": "compact",
    "a2": "compact_typed",
    "a3": "compact_qualifiers",
    "a4": "compact_receipts",
}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def observe(observer):
    @contextmanager
    def captured(state, trace):
        with observer(state, trace):
            request = OwnedLlamaServer.request
            trace["native_requests"] = []

            def recording(server, route, body=None):
                if route != "/completion":
                    return request(server, route, body)
                item = {"request": body}
                trace["native_requests"].append(item)
                answer = request(server, route, body)
                item["reasoning_fields"] = {
                    key: value for key, value in answer.items() if "reason" in key or "think" in key
                }
                return answer

            with patch.object(OwnedLlamaServer, "request", recording):
                yield

    return captured


def score(destination, case):
    trace = read(destination / "native-trace.json")
    readback = read(destination / "w2-read.json")
    report = readback["report"]
    snapshot = read(destination / "snapshot.json")
    indexed = {region["id"]: index for index, region in enumerate(snapshot["regions"], 1)}
    problems, results = [], []
    seen = set()
    gold = {(item["slot"], item["kind"], item["state"]): item for item in case["gold"]}
    if case["id"] == "gate-a":
        # The fixture's first region is contextual discussion and can be preserved as such.
        gold[1, "discussion", None] = {"optional_omission": True}
    if report:
        history = read(destination / "w2-revision-1.json")
        if (
            history["report"] != report
            or report["source"]["fingerprint"]
            != Snapshot.model_validate_json(json.dumps(snapshot)).fingerprint
            or report["generation"]["provider"]["simulated"]
        ):
            problems.append("Native W1 source or restart does not match")
        for fact in report["facts"]:
            support = [
                indexed[ref["region_id"]] for ref in fact["evidence"] if ref["role"] == "support"
            ]
            parts = fact["id"].split("-")
            slot = int(parts[1]) if len(parts) == 3 and parts[1].isdigit() else support[0]
            key = slot, fact["kind"], fact["state"]
            results.append({"slot": slot, "support": support, **fact})
            expected = gold.get(key)
            if expected is None or key in seen:
                problems.append(f"Unexpected or repeated finding {key}")
                continue
            seen.add(key)
            if not set(expected.get("support", [slot])) <= set(support):
                problems.append(f"Incomplete supporting regions for {key}")
            for name in ("owner", "deadline", "condition"):
                if name in expected and expected[name] not in (fact[name] or {}).get("text", ""):
                    problems.append(f"Wrong or missing {name} for {key}")
            if fact["deadline"] and fact["deadline"]["normalized"] is not None:
                problems.append(f"Unexpected normalized deadline for {key}")
            if "relates_to" in expected and not any(
                rel["type"] == "supersedes"
                and rel["target_id"].startswith(f"f-{expected['relates_to']}-")
                for rel in fact["relations"]
            ):
                problems.append(f"Missing supersession target for {key}")
    else:
        problems.append(trace.get("inference_error") or "No report was saved")
    for key, expected in gold.items():
        if key not in seen and not expected.get("optional_omission"):
            problems.append(f"Missing expected finding {key}")
    return {
        "case": case["id"],
        "verdict": "PASS" if not problems else "FAIL",
        "problems": problems,
        "actual_findings": results,
        "committed_revision": report["revision"] if report else None,
    }


def freeze(output):
    files = [
        FIXTURE,
        Path(__file__).resolve(),
        Path(harness.__file__).resolve(),
        harness.PROFILE,
        *(
            harness.ROOT / "src/persianasr" / name
            for name in (*harness.ENGINE, "meeting_compact.py")
        ),
    ]
    manifest = {p.relative_to(harness.ROOT).as_posix(): harness.digest(p) for p in files}
    path = output / "freeze.json"
    if path.exists():
        if read(path) != manifest:
            raise RuntimeError("Frozen experiment files changed. Select a fresh output directory.")
    else:
        harness.write(path, manifest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--variant", choices=VARIANTS, required=True)
    parser.add_argument("--case", required=True)
    args = parser.parse_args()
    output = args.out.resolve()
    parent = (harness.ROOT / "outputs").resolve()
    if not output.is_relative_to(parent) or output == parent:
        parser.error("Use an isolated run directory under outputs/")
    cases = {case["id"]: case for case in read(FIXTURE)["cases"]}
    if args.case not in cases:
        parser.error("Unknown frozen case")
    if args.case != "gate-a":
        prior = ["gate-a"] if args.case == "gate-b" else ["gate-a", "gate-b"]
        for gate in prior:
            path = output / f"{args.variant}-{gate}" / "assessment.json"
            if not path.exists() or read(path)["verdict"] != "PASS":
                parser.error(f"{gate} must pass for this variant")
    output.mkdir(parents=True, exist_ok=True)
    freeze(output)
    config, artifacts = harness.runtime_settings()
    config = config.model_copy(update={"canonical_extraction": VARIANTS[args.variant]})
    case = cases[args.case]
    attempt = f"{args.variant}-{args.case}"
    with patch.object(harness, "observing_native", observe(harness.observing_native)):
        trace = harness.run_case(output, case, config, artifacts, attempt)
    safety = all(
        cycle.get("ready")
        and cycle.get("process_exited")
        and (cycle.get("resource_metrics", {}).get("minimum_system_available_bytes") or 0)
        >= 2 * 1024**3
        and 0 <= (cycle.get("resource_metrics", {}).get("peak_gpu_mib") or -1) <= 3584
        for cycle in trace["runtime_cycles"]
    )
    if not trace["runtime_cycles"] or not safety or trace.get("remaining_llama_processes"):
        raise SystemExit("Resource safety or cleanup was not confirmed. Stop the series.")
    destination = output / attempt
    assessment = score(destination, case)
    harness.write(destination / "assessment.json", assessment)
    print(json.dumps({key: value for key, value in assessment.items() if key != "actual_findings"}))


if __name__ == "__main__":
    main()
