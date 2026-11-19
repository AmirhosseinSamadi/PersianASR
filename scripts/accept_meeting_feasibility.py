"""Isolated C1.2G persistence/ASR regression using the existing Studio acceptance."""

from pathlib import Path
from time import perf_counter, sleep

from scripts import accept_meeting_recovery
from scripts.diagnose_meeting_memory import Timeline, interval
from scripts.investigate_meeting_feasibility import write
from scripts.meeting_memory_windows import process_inventory

if __name__ == "__main__":
    accept_meeting_recovery.AREA = (
        Path(__file__).resolve().parents[1] / "external-assets/diagnostics/c12g"
    )
    area = accept_meeting_recovery.AREA
    observer = Timeline()
    before = observer.mark("before_studio_acceptance")
    inventory = process_inventory()
    try:
        accept_meeting_recovery.main()
    finally:
        end = observer.mark("after_acceptance_and_native_cleanup")
        sleep(2)
        observer.mark("cleanup_observed")
        observer.stop.set()
        observer.thread.join(timeout=3)
        write(
            area / "studio-system-observations.json",
            {
                "before": before,
                "after": end,
                "samples": observer.samples,
                "during_acceptance": interval(observer.samples, before["time"], end["time"]),
                "after_cleanup": interval(observer.samples, end["time"], perf_counter()),
                "inventories": {"before": inventory, "after": process_inventory()},
                "note": (
                    "System/parent timeline; child WS/private and VRAM "
                    "are in native sampler evidence."
                ),
            },
        )
