"""Contract tests only: fake tokenizer/transport are not native quality acceptance."""

import json
from contextlib import contextmanager
from pathlib import Path
from threading import Event
from uuid import uuid4

import pytest

from persianasr.evaluation.meeting import human_metrics
from persianasr.meeting import AnalysisContent, AnalysisInput, AnalysisRegion, analyze
from persianasr.meeting_local import (
    LlamaMeetingProvider,
    LocalInferenceError,
    LocalLLMConfig,
    OwnedLlamaServer,
    file_digest,
)


def config(**changes):
    data = dict(
        executable=Path("D:/missing/llama-server.exe"),
        model_file=Path("D:/missing/a.gguf"),
        model_id="test-only",
        model_sha256="0" * 64,
        runtime_sha256="0" * 64,
        context_tokens=1024,
        output_tokens=128,
    )
    data.update(changes)
    return LocalLLMConfig(**data)


def source(count=3):
    return AnalysisInput(
        job_id=uuid4(),
        transcript_id=uuid4(),
        draft_revision=0,
        original_fingerprint="0" * 64,
        regions=tuple(
            AnalysisRegion(id=str(i), text="تصویب شد متن " + str(i)) for i in range(count)
        ),
    )


class FakeServer:
    def __init__(self, invalid=None):
        self.invalid = invalid
        self.prompts = []

    def prompt(self, payload):
        return json.dumps(payload, ensure_ascii=False)

    def token_count(self, prompt):
        # Test tokenizer deliberately has a different budget from character length.
        return len(json.loads(prompt)["regions"]) * 500

    def complete(self, prompt):
        self.prompts.append(prompt)
        region = json.loads(prompt)["regions"][0]
        if self.invalid is not None:
            return self.invalid
        return json.dumps(
            {
                "executive_summary": "خلاصهٔ آزمایشی",
                "decisions": [
                    {
                        "text": "تصمیم آزمایشی " + region["id"],
                        "support": "referenced",
                        "evidence": [{"region_id": region["id"], "quote": region["text"]}],
                    }
                ],
            }
        )


class FakeProvider(LlamaMeetingProvider):
    def __init__(self, cfg, server):
        super().__init__(cfg)
        self.server = server
        self.closed = False
        self.opens = 0

    @contextmanager
    def runtime(self):
        self.opens += 1
        try:
            yield self.server
        finally:
            self.closed = True


def test_token_map_reduce_preserves_conflicts_and_ids():
    server = FakeServer()
    provider = FakeProvider(config(), server)
    result = analyze(provider, source())
    assert len(result.decisions) == 3
    assert [d.evidence[0].region_id for d in result.decisions] == ["0", "1", "2"]
    assert provider.metrics["batch_input_tokens"] == [500, 500, 500]
    assert provider.opens == 3 and provider.metrics["runtime_process_count"] == 3
    assert provider.metrics["peak_gpu_mib"] is None and provider.closed
    assert result.warnings and all(json.loads(p)["source_fingerprint"] for p in server.prompts)


@pytest.mark.parametrize(
    "output",
    [
        "bad json",
        '{"executive_summary":"a","executive_summary":"b"}',
        '{"executive_summary":"a","decisions":[{"text":"bad"}]}',
        '{"executive_summary":"a","decisions":[{"text":"bad","support":"referenced",'
        '"evidence":[{"region_id":"foreign","quote":"text"}]}]}',
    ],
)
def test_invalid_or_unsupported_real_output_fails(output):
    provider = FakeProvider(config(), FakeServer(output))
    with pytest.raises((ValueError, LocalInferenceError)):
        analyze(provider, source())
    assert provider.closed


def test_context_batch_and_output_bounds():
    provider = FakeProvider(config(context_tokens=1024, output_tokens=800), FakeServer())
    with pytest.raises(LocalInferenceError, match="Single source region"):
        analyze(provider, source())
    provider = FakeProvider(config(max_batches=1), FakeServer())
    with pytest.raises(LocalInferenceError, match="batch limit"):
        analyze(provider, source())


def test_missing_assets_and_unvalidated_gpu_fail_closed():
    for cfg, message in [(config(), "Missing"), (config(gpu_layers=99), "GPU placement")]:
        with pytest.raises(LocalInferenceError, match=message):
            with OwnedLlamaServer(cfg, Event()):
                pytest.fail("must not enter")


def test_runtime_hashes_and_cancellation(tmp_path):
    binary = tmp_path / "server.exe"
    binary.write_bytes(b"test executable")
    model = tmp_path / "model.gguf"
    model.write_bytes(b"test weights")
    cfg = config(executable=binary, model_file=model, runtime_sha256=file_digest(binary))
    with pytest.raises(LocalInferenceError, match="fingerprint"):
        with OwnedLlamaServer(cfg, Event()):
            pytest.fail("hash mismatch")
    cancel = Event()
    cancel.set()
    runtime = OwnedLlamaServer(cfg, cancel)
    with pytest.raises(LocalInferenceError, match="cancelled"):
        runtime.check()


def test_completion_truncation_and_options():
    server = OwnedLlamaServer(config(), Event())
    calls = []

    def request(path, body):
        calls.append((path, body))
        return {"truncated": True, "content": "{}"}

    server.request = request
    with pytest.raises(LocalInferenceError, match="limit reached"):
        server.complete("prompt")
    assert calls[0][1]["json_schema"] == AnalysisContent.model_json_schema()
    assert calls[0][1]["n_predict"] == 128


def test_human_scoring_requires_review_and_handles_zero_denominators():
    with pytest.raises(ValueError, match="human review"):
        human_metrics({})
    values = {"human_review_status": "reviewed"}
    for kind in ("decision", "action"):
        values.update({kind + "_" + k: 0 for k in ("tp", "fp", "fn")})
    for kind in ("fact", "topic", "owner", "deadline", "citation"):
        values.update({kind + "_correct": 0, kind + "_total": 0})
    values.update(unsupported_claims=0, claim_total=0)
    assert all(v is None for v in human_metrics(values).values())
    values.update(decision_tp=2, decision_fp=1, decision_fn=2)
    assert human_metrics(values)["decision_precision"] == 2 / 3
    assert human_metrics(values)["decision_recall"] == 0.5
    values["fact_correct"] = 1
    with pytest.raises(ValueError):
        human_metrics(values)


def test_synthetic_evaluation_cases_are_explicitly_unreviewed():
    dataset = json.loads(Path("examples/meeting-evaluation.fa.json").read_text(encoding="utf-8"))
    assert len(dataset["cases"]) == 8
    for case in dataset["cases"]:
        assert case["human_review_status"].startswith("pending")
        ids = {r["id"]: r["text"] for r in case["regions"]}
        for item in (*case["reference_actions"], *case["reference_decisions"]):
            assert item["region_id"] in ids
            for field in ("responsible_person", "due_date"):
                assert item.get(field) is None or item[field] in ids[item["region_id"]]


@pytest.mark.parametrize("options", [{}, {"cache_ram_mib": 0}, {"host_buffer": False}])
def test_owned_runtime_process_cleanup_without_native_inference(tmp_path, monkeypatch, options):
    import persianasr.meeting_local as local

    binary = tmp_path / "server.exe"
    binary.write_bytes(b"fixture only")
    model = tmp_path / "model.gguf"
    model.write_bytes(b"fixture only")
    cfg = config(
        executable=binary,
        model_file=model,
        runtime_sha256=file_digest(binary),
        model_sha256=file_digest(model),
        **options,
    )

    class Process:
        def __init__(self):
            self.stopped = False

        def poll(self):
            return 0 if self.stopped else None

        def terminate(self):
            self.stopped = True

        def wait(self, timeout):
            return 0

    metadata = tmp_path / "diagnostics" / "installation.json"
    metadata.parent.mkdir()
    metadata.write_text(
        json.dumps({"installed_files": [{"path": "server.exe", "sha256": file_digest(binary)}]})
    )
    cfg = cfg.model_copy(
        update={"runtime_manifest": metadata, "runtime_manifest_sha256": file_digest(metadata)}
    )
    process = Process()
    commands = []

    def spawn(command, **kwargs):
        commands.append((command, kwargs))
        return process

    monkeypatch.setattr(local.subprocess, "Popen", spawn)
    monkeypatch.setattr(OwnedLlamaServer, "request", lambda self, *args: {"status": "ok"})
    for unavailable in (None, 2**31 - 1):
        monkeypatch.setattr(local, "available_ram", lambda value=unavailable: value)
        with pytest.raises(local.MemoryFloorError), OwnedLlamaServer(cfg, Event()):
            pytest.fail("must not launch below the floor")
    assert not commands
    monkeypatch.setattr(local, "available_ram", lambda: 2**31)
    with OwnedLlamaServer(cfg, Event()):
        assert not process.stopped
    assert process.stopped
    command = commands[0][0]
    assert command[command.index("--host") + 1] == "127.0.0.1"
    assert command[command.index("--n-gpu-layers") + 1] == "0"
    assert commands[0][1]["stdin"] == local.subprocess.DEVNULL
    assert ("--cache-ram" in command) == ("cache_ram_mib" in options)
    assert ("--no-host" in command) == (options.get("host_buffer") is False)


def test_deadline_is_explicit():
    from time import monotonic

    server = OwnedLlamaServer(config(), Event())
    server.deadline = monotonic() - 1
    with pytest.raises(LocalInferenceError, match="deadline"):
        server.check()


def test_current_runtime_stop_type_limit_is_rejected():
    server = OwnedLlamaServer(config(), Event())
    server.request = lambda *args: {"stop_type": "limit", "content": "{}"}
    with pytest.raises(LocalInferenceError, match="limit reached"):
        server.complete("prompt")


def test_real_output_schema_binds_quotes_to_exact_source_regions():
    server = FakeServer()
    analyze(FakeProvider(config(), server), source(1))
    schema = server.output_schema
    assert schema["$defs"]["Claim"]["properties"]["evidence"]["minItems"] == 1
    assert schema["$defs"]["Claim"]["properties"]["support"]["enum"] == ["referenced"]
    assert "responsible_person" in schema["$defs"]["Action"]["required"]
    assert schema["$defs"]["Evidence"]["oneOf"][0]["properties"]["region_id"]["const"] == "0"
    assert schema["$defs"]["Evidence"]["oneOf"][0]["properties"]["quote"]["enum"] == [
        "تصویب شد متن 0"
    ]


def test_literal_source_controls_do_not_promote_budget_fact_to_decision():
    src = source(1).model_copy(
        update={"regions": (AnalysisRegion(id="0", text="بودجه ده میلیون تومان است."),)}
    )
    result = analyze(FakeProvider(config(), FakeServer()), src)
    assert result.decisions == ()
    assert any("حذف" in w for w in result.warnings)


def test_literal_owner_recovery_is_limited_to_positive_verbatim_tasks():
    from persianasr.meeting import Action, Evidence

    for text, expected in [
        ("سارا گفت من برنامه را می‌نویسم؛ موعد مشخص نیست.", "سارا"),
        ("سارا گفت من برنامه را نمی‌نویسم.", None),
    ]:
        src = source(1).model_copy(update={"regions": (AnalysisRegion(id="0", text=text),)})
        content = AnalysisContent(
            executive_summary="",
            action_items=(
                Action(
                    text=text, support="referenced", evidence=(Evidence(region_id="0", quote=text),)
                ),
            ),
        )
        server = FakeServer(content.model_dump_json())
        result = analyze(FakeProvider(config(), server), src)
        assert result.action_items[0].responsible_person == expected


def test_reduce_merges_only_identical_claims_and_keeps_all_evidence():
    class Repeated(FakeServer):
        def complete(self, prompt):
            data = json.loads(prompt)["regions"][0]
            return json.dumps(
                {
                    "executive_summary": "تکرار",
                    "decisions": [
                        {
                            "text": "تصمیم یکسان",
                            "support": "referenced",
                            "evidence": [{"region_id": data["id"], "quote": data["text"]}],
                        }
                    ],
                }
            )

    result = analyze(FakeProvider(config(), Repeated()), source(2))
    assert len(result.decisions) == 1
    assert [e.region_id for e in result.decisions[0].evidence] == ["0", "1"]


def test_reduce_never_merges_conflicting_action_owners():
    src = source(2).model_copy(
        update={
            "regions": tuple(
                AnalysisRegion(id=str(i), text=name + " گزارش را آماده می‌کند.")
                for i, name in enumerate(["علی", "سارا"])
            )
        }
    )

    class Assigned(FakeServer):
        def complete(self, prompt):
            data = json.loads(prompt)["regions"][0]
            return json.dumps(
                {
                    "executive_summary": "",
                    "action_items": [
                        {
                            "text": "آماده کردن گزارش",
                            "support": "referenced",
                            "responsible_person": data["text"].split()[0],
                            "due_date": None,
                            "evidence": [{"region_id": data["id"], "quote": data["text"]}],
                        }
                    ],
                }
            )

    result = analyze(FakeProvider(config(), Assigned()), src)
    assert [a.responsible_person for a in result.action_items] == ["علی", "سارا"]


def test_summary_assertion_guard_distinguishes_negative_metalinguistic_mentions():
    from persianasr.meeting_local import positive_decision_claim

    assert positive_decision_claim("در جلسه تصمیم گرفته شد کار شروع شود.")
    assert not positive_decision_claim("هیچ تصمیم قطعی یا عبارت «تصمیم گرفته شد» نیست.")
    assert not positive_decision_claim("هیچ تصمیمی گرفته نشد؛ فقط گزینه‌ها بررسی شدند.")
