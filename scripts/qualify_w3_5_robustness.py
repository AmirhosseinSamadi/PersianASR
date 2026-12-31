"""Exercise native context rejection and cooperative cancellation of the owned child."""

import argparse
import json
from contextlib import contextmanager
from pathlib import Path
from threading import Thread
from time import sleep
from unittest.mock import patch

import qualify_w3_5 as harness

from persianasr.meeting_intelligence import IntelligenceWrite
from persianasr.meeting_local import OwnedLlamaServer
from persianasr.meeting_resources import MIN_AVAILABLE_RAM
from persianasr.studio_intelligence import FILENAME, save


def cases():
    sentence = "گزارش وضعیت دسترسی تیم عملیات هنوز نیاز به بررسی مستقل دارد."
    return (
        {
            "id": "context-rejection",
            "cohort": "robustness",
            "title": "آزمون مصنوعی W3.5 | ظرفیت متن",
            "regions": [" ".join([sentence] * 350)],
            "gold": [],
            "constraints": [],
        },
        {
            "id": "owned-child-cancellation",
            "cohort": "robustness",
            "title": "آزمون مصنوعی W3.5 | لغو تحلیل",
            "regions": ["تصویب شد گزارش داخلی بماند."],
            "gold": [],
            "constraints": [],
        },
    )


def cancel_with_baseline(output, case, config, artifacts):
    baseline = {}
    seed = harness.seed
    observe = harness.observing_native

    def seeded(state, input_case):
        identifier, snapshot = seed(state, input_case)
        value = IntelligenceWrite.model_validate_json(
            json.dumps(
                {
                    "expected_revision": 0,
                    "expected_source_fingerprint": snapshot.fingerprint,
                    "overview": {"meeting_date": None, "context_fact_ids": []},
                    "facts": [],
                    "presentation": {"quick_recap": [], "topics": []},
                }
            )
        )
        save(state, identifier, value)
        baseline["path"] = state.store.path(identifier, FILENAME)
        baseline["sha256"] = harness.digest(baseline["path"])
        baseline["job"] = identifier
        return identifier, snapshot

    @contextmanager
    def observed(state, trace):
        with observe(state, trace):
            request = OwnedLlamaServer.request
            cancellations = []

            def cancel():
                sleep(0.35)
                baseline["cancel_receipt"] = state.controlled_analysis.cancel_task(baseline["job"])

            def during_request(server, route, body=None):
                if route == "/completion" and not cancellations:
                    thread = Thread(target=cancel, daemon=True)
                    cancellations.append(thread)
                    thread.start()
                return request(server, route, body)

            with patch.object(OwnedLlamaServer, "request", during_request):
                yield
            for thread in cancellations:
                thread.join(3)

    with patch.object(harness, "seed", seeded), patch.object(harness, "observing_native", observed):
        trace = harness.run_case(output, case, config, artifacts, case["id"])
    result = {
        "cancel_receipt": baseline.get("cancel_receipt"),
        "prior_manual_report_sha256": baseline.get("sha256"),
        "committed_history_preserved": bool(
            baseline.get("path") and harness.digest(baseline["path"]) == baseline["sha256"]
        ),
        "terminal": trace.get("terminal"),
    }
    harness.write(output / case["id"] / "preservation.json", result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    output = args.out.resolve()
    parent = (harness.ROOT / "outputs").resolve()
    if not output.is_relative_to(parent) or output == parent:
        parser.error("Use a new robustness directory under the repository outputs/ directory")
    output.mkdir(parents=True)
    harness.freeze(output)
    context, cancellation = cases()
    harness.write(
        output / "robustness-reference.json",
        {"harness_sha256": harness.digest(Path(__file__)), "cases": [context, cancellation]},
    )
    config, artifacts = harness.runtime_settings()
    trace = harness.run_case(output, context, config, artifacts, context["id"])
    cycles = trace["runtime_cycles"]
    if (
        trace.get("harness_error")
        or trace.get("remaining_llama_processes")
        or len(cycles) != 1
        or not cycles[0].get("ready")
        or not cycles[0].get("process_exited")
        or cycles[0].get("ram_pressure_latched")
    ):
        return
    metrics = cycles[0].get("resource_metrics") or {}
    if (metrics.get("minimum_system_available_bytes") or 0) < MIN_AVAILABLE_RAM:
        return
    if metrics.get("peak_gpu_mib") is None or not 0 <= metrics["peak_gpu_mib"] <= 3584:
        return
    cancel_with_baseline(output, cancellation, config, artifacts)


if __name__ == "__main__":
    main()
