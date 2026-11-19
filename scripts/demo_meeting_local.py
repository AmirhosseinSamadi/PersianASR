"""Repeatable opt-in demonstration against an ISOLATED Studio store; no asset acquisition."""

import argparse
import json
from pathlib import Path

from persianasr.config import AppConfig
from persianasr.meeting_local import LlamaMeetingProvider, LocalLLMConfig
from persianasr.studio import StudioState
from persianasr.studio_meeting import generate, read_report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--isolated-store", type=Path, required=True)
    parser.add_argument("--job", required=True)
    parser.add_argument("--metrics", type=Path, required=True)
    args = parser.parse_args()
    config = LocalLLMConfig.model_validate_json(args.config.read_bytes())
    provider = LlamaMeetingProvider(config)
    state = StudioState(args.isolated_store, AppConfig())
    try:
        report = generate(state, args.job, provider=provider)
        assert read_report(state, args.job)["report"] == report
        args.metrics.write_text(
            json.dumps(
                {
                    "provider": provider.identity.model_dump(),
                    "metrics": provider.metrics,
                    "config": config.model_dump(mode="json"),
                    "review_needed": True,
                    "quality_acceptance": "pending human semantic review",
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
    finally:
        state.close()


if __name__ == "__main__":
    main()
