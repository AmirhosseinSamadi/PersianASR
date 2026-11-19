"""Fresh isolated C1.2F Studio run; historical ASR/report artifacts are preserved."""

from pathlib import Path

from scripts import accept_meeting_recovery

if __name__ == "__main__":
    accept_meeting_recovery.AREA = (
        Path(__file__).resolve().parents[1] / "external-assets/diagnostics/c12f"
    )
    accept_meeting_recovery.main()
