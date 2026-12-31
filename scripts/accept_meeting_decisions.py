"""C1.2I isolated Studio generation/persistence check; original stores are read-only."""

from pathlib import Path

from scripts import accept_meeting_recovery

if __name__ == "__main__":
    accept_meeting_recovery.AREA = (
        Path(__file__).resolve().parents[1] / "external-assets/diagnostics/c12i/scoped-acceptance"
    )
    accept_meeting_recovery.main()
