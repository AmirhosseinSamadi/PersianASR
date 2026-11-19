"""Fresh isolated C1.2H Studio acceptance, preserving historical ASR/report stores."""

from pathlib import Path

from scripts import accept_meeting_recovery

if __name__ == "__main__":
    accept_meeting_recovery.AREA = (
        Path(__file__).resolve().parents[1] / "external-assets/diagnostics/c12h"
    )
    accept_meeting_recovery.main()
