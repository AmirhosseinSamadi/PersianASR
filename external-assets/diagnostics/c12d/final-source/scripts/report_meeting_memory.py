"""Summarize C1.2D measurements without turning machine checks into human approval."""

import json
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
AREA = ROOT / "external-assets/diagnostics/c12d"
GIB = 1024**3


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    reference = read(AREA / "baseline/real-report.json")
    fields = ("executive_summary", "main_topics", "decisions", "action_items", "findings")
    rows = []
    for name in ("a1", "b1", "c1", "c2", "b2", "a2"):
        value = read(AREA / name / "result.json")
        assert value["status"] == "completed"
        events = {e["stage"]: e for e in value["events"]}
        phase = value["phases"]["during_analysis"]
        available = min(phase["available_min"], value["metrics"]["minimum_system_available_bytes"])
        exact = all(value["content"][k] == reference[k] for k in fields)
        unique_raw = {json.dumps(r["raw"], sort_keys=True) for r in value["requests"]}
        children = [s["child"] for s in value["samples"] if s["child"]]
        min_sample = min(value["samples"], key=lambda s: s["system"]["available"])
        before = value["inventories"]["before"]["processes"]
        ready = value["inventories"]["loaded"][0]["processes"]
        row = {
            "run": name,
            "profile": value["profile"],
            "available_before_loading": events["before_model_loading"]["system"]["available"],
            "available_during_initialization": value["phases"]["initialization_0"]["available_min"],
            "available_minimum": available,
            "available_after_last_request": events["request_3_idle"]["system"]["available"],
            "available_after_cleanup": value["phases"]["after_cleanup"]["available_min"],
            "sampled_working_set_peak": phase["working_set_peak"],
            "os_lifetime_working_set_peak": max(c["peak_working_set"] for c in children),
            "sampled_private_peak": phase["private_peak"],
            "parent_working_set_peak": phase["parent_working_set_peak"],
            "gguf_resident_bytes": value["mappings"][0]["memory"]["gguf_resident_bytes"],
            "gpu_peak_mib": value["metrics"]["peak_gpu_mib"],
            "placement": value["metrics"]["placement"],
            "loaded_native_processes": [
                p["pid"] for p in ready if p["name"].lower() == "llama-server.exe"
            ],
            "largest_other_processes_before": before[:10],
            "inaccessible_process_count": value["inventories"]["before"]["inaccessible_count"],
            "three_request_seconds": value["elapsed_seconds"],
            "single_request_seconds": [r["seconds"] for r in value["requests"]],
            "prompt_memory": [r["prompt_memory"] for r in value["requests"]],
            "generation_memory": [r["generation_memory"] for r in value["requests"]],
            "idle_memory": [events[f"request_{i}_idle"]["child"] for i in (1, 2, 3)],
            "minimum_sample": min_sample,
            "physical_load_percent_at_minimum": min_sample["system"]["physical_load_percent"],
            "commit_before": events["before_model_loading"]["system"]["commit_used"],
            "commit_at_minimum": min_sample["system"]["commit_used"],
            "commit_after": events["cleanup_observed"]["system"]["commit_used"],
            "identical_c12c_content_except_resource_warnings": exact,
            "identical_repeated_raw_outputs": len(unique_raw) == 1,
            "complete_source_coverage": value["metrics"]["covered_source_region_count"] == 24,
            "ram_gate_passed": available >= 2 * GIB,
            "vram_gate_passed": value["metrics"]["peak_gpu_mib"] <= 3584,
        }
        assert exact and row["complete_source_coverage"] and row["placement"] == [["37", "37"]]
        rows.append(row)
    by_profile = {}
    for profile in ("baseline", "nocache", "nohost"):
        selected = [r for r in rows if r["profile"] == profile]
        by_profile[profile] = {
            "runs": len(selected),
            "mean_sampled_working_set_peak": mean(r["sampled_working_set_peak"] for r in selected),
            "mean_private_peak": mean(r["sampled_private_peak"] for r in selected),
            "worst_available_ram": min(r["available_minimum"] for r in selected),
            "mean_request_seconds": mean(t for r in selected for t in r["single_request_seconds"]),
            "all_resource_repetitions_passed": all(r["ram_gate_passed"] for r in selected),
        }
    result = {
        "phase": "C1.2D",
        "date": "2026-11-12",
        "workload": "unchanged C1.2C real transcript; 24 regions",
        "source_fingerprint": read(AREA / "a1/result.json")["source_fingerprint"],
        "sequence": [r["run"] for r in rows],
        "matched_repetitions": rows,
        "profile_summary": by_profile,
        "runtime_adjustment_selected": "none; baseline retained",
        "ram_threshold_bytes": 2 * GIB,
        "vram_threshold_mib": 3584,
        "all_experiments_resource_accepted": all(r["ram_gate_passed"] for r in rows),
        "historical_failure_attribution": (
            "C1.2C lacks pre-load/process snapshots; exact retrospective culprit unknown"
        ),
        "independent_human_review": "pending",
        "human_quality_scores": None,
        "production_generation_enabled": False,
    }
    (AREA / "memory-comparison.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(by_profile))


if __name__ == "__main__":
    main()
