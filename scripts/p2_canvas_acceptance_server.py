"""Isolated real Studio for the Windows Canvas browser acceptance run."""

import faulthandler
import json
import os
import sys
import threading
from pathlib import Path
from time import sleep

from persianasr.config import AppConfig
from persianasr.meeting_resources import MIN_AVAILABLE_RAM, ResourceSampler, available_ram
from persianasr.profiles import profile_config
from persianasr.studio import StudioServer, StudioState

if __name__ == "__main__":
    reserve_mib = 1536
    if os.environ.get("PERSIANASR_SPEAKER_BUNDLE"):
        reserve_mib = 512 if os.environ.get("P3_CANVAS_RESUME") else 1024
    if (available_ram() or 0) < MIN_AVAILABLE_RAM + reserve_mib * 1024**2:
        raise SystemExit("Insufficient headroom for the bounded CPU transcription.")
    root = Path(sys.argv[1])
    if not (root.parent / "p2-test-store").exists():
        raise SystemExit("An isolated test directory is required.")
    stop_file = root.parent / "stop-studio"
    stop_file.unlink(missing_ok=True)
    config = profile_config(AppConfig(), "small-cpu")
    assert not config.meeting_generation_enabled and config.inference.device == "cpu"
    state = StudioState(root, config)
    server = StudioServer(state, 0)
    sampler = ResourceSampler(os.getpid())
    thread = threading.Thread(target=server.serve_forever)
    thread.start()
    try:
        print(server.server_port, flush=True)
        faulthandler.dump_traceback_later(120)
        # Native library imports on Windows may inspect standard streams.
        # A local shutdown flag leaves those streams free throughout initialization.
        while not stop_file.exists() and not sampler.ram_pressure:
            sleep(0.2)
    finally:
        faulthandler.cancel_dump_traceback_later()
        server.shutdown()
        thread.join()
        server.server_close()
        state.close()
        values = sampler.close()
        print(json.dumps(values), flush=True)
        if (values["minimum_system_available_bytes"] or 0) < MIN_AVAILABLE_RAM:
            raise SystemExit("RAM minimum breached.")
        if values["peak_gpu_mib"] is None or values["peak_gpu_mib"] > 3584:
            raise SystemExit("GPU gate failed.")
