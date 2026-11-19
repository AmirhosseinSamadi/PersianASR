"""Reuse isolated Studio acceptance with C1.2D paths; never overwrite C1.2C evidence."""

from pathlib import Path

from scripts import accept_meeting_recovery

if __name__ == "__main__":
    accept_meeting_recovery.AREA = (
        Path(__file__).resolve().parents[1] / "external-assets/diagnostics/c12d"
    )
    accept_meeting_recovery.main()
