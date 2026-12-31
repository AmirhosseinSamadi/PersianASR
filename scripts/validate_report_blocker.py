"""C1.3C isolated native evaluation using the existing provider and unchanged G profile."""

import argparse
import hashlib
import importlib.util
import json
import sys
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
from time import monotonic
from uuid import NAMESPACE_URL, uuid5

from persianasr import meeting_synthesis
from persianasr.meeting import AnalysisInput, AnalysisRegion, analyze, verify
from persianasr.meeting_local import LlamaMeetingProvider, LocalLLMConfig, OwnedLlamaServer

ROOT = Path(__file__).resolve().parents[1]
AREA = ROOT / "external-assets/diagnostics/c13c"


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def cases():
    rows = json.loads((ROOT / "external-assets/diagnostics/c12i/baseline/cases.json").read_bytes())
    for row in rows:
        yield (
            row["case"],
            row["suite"],
            AnalysisInput.model_validate_json(json.dumps(row["source"])),
        )
    fixture = ROOT / "tests/fixtures/meeting-report-blocker-c.fa.json"
    for row in json.loads(fixture.read_bytes())["cases"]:
        identifier = uuid5(NAMESPACE_URL, "persianasr-c13c/" + row["id"])
        yield (
            row["id"],
            "fresh_c",
            AnalysisInput(
                job_id=identifier,
                transcript_id=identifier,
                draft_revision=0,
                original_fingerprint=hashlib.sha256(
                    json.dumps(row, ensure_ascii=False).encode()
                ).hexdigest(),
                regions=tuple(
                    AnalysisRegion(id=f"c-{row['id']}-{i:02}", text=t)
                    for i, t in enumerate(row["source"])
                ),
            ),
        )


class TraceServer(OwnedLlamaServer):
    def prompt(self, payload):
        self.payloads.append({"system": self.system_prompt, "data": deepcopy(payload)})
        return super().prompt(payload)


class TraceProvider(LlamaMeetingProvider):
    @contextmanager
    def runtime(self):
        config = self.config.model_copy(
            update={"timeout_seconds": self.total_deadline - monotonic()}
        )
        server = TraceServer(config, self.cancel)
        server.payloads = []
        try:
            with server:
                yield server
        finally:
            write(self.config.diagnostic_directory / "payloads.json", server.payloads)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True)
    parser.add_argument("--variant", choices=("baseline", "pilot", "current"), default="current")
    parser.add_argument("--case")
    args = parser.parse_args()
    folder = AREA / args.run
    if not folder.resolve().is_relative_to(AREA.resolve()) or folder.exists():
        raise ValueError("Use a fresh run inside C1.3C; preserve existing evidence")
    folder.mkdir(parents=True)
    if args.variant in ("baseline", "pilot"):
        name = "persianasr._c13c_baseline_synthesis"
        snapshot = AREA / (
            "meeting_synthesis.py." + ("before" if args.variant == "baseline" else "pilot")
        )
        # Preserved snapshots are intentionally not importable Python extensions.
        from importlib.machinery import SourceFileLoader

        spec = importlib.util.spec_from_loader(name, SourceFileLoader(name, str(snapshot)))
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        meeting_synthesis.synthesize = module.synthesize
    config = LocalLLMConfig.model_validate_json(
        (
            ROOT / "external-assets/diagnostics/c12i/scoped-acceptance/studio-profile/provider.json"
        ).read_bytes()
    )
    write(
        folder / "provenance.json",
        {
            "variant": args.variant,
            "facts_source_sha256": hashlib.sha256(
                (ROOT / "src/persianasr/meeting_facts.py").read_bytes()
            ).hexdigest(),
            "candidate_source_sha256": hashlib.sha256(
                Path(meeting_synthesis.__file__).read_bytes()
            ).hexdigest(),
            "baseline_source_sha256": hashlib.sha256(
                (AREA / "meeting_synthesis.py.before").read_bytes()
            ).hexdigest(),
            "fresh_fixture_sha256": hashlib.sha256(
                (ROOT / "tests/fixtures/meeting-report-blocker-c.fa.json").read_bytes()
            ).hexdigest(),
            "human_review": "pending",
        },
    )
    failures = 0
    for name, suite, source in cases():
        if args.case and name != args.case:
            continue
        native = folder / (name + "-native")
        native.mkdir()
        settings = config.model_copy(update={"diagnostic_directory": native})
        provider = TraceProvider(settings)
        started = monotonic()
        try:
            content = analyze(provider, source)
            verify(content, source)
            result = {"status": "completed", "content": content.model_dump(mode="json")}
        except Exception as exc:
            failures += 1
            result = {"status": "failed", "error": str(exc)}
        result.update(
            case=name,
            suite=suite,
            source=source.model_dump(mode="json"),
            metrics=provider.metrics,
            seconds=monotonic() - started,
        )
        write(folder / (name + ".json"), result)
        print(
            json.dumps(
                {
                    "case": name,
                    "status": result["status"],
                    "synthesis": result.get("content", {}).get("synthesis_status"),
                    "seconds": result["seconds"],
                }
            ),
            flush=True,
        )
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())
