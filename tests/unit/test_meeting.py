"""C1.1 isolated foundation acceptance; no real summarization quality claims."""

import io
import json
from uuid import uuid4

import pytest
from pydantic import ValidationError

from persianasr.backends.mock import MockBackend
from persianasr.config import AppConfig
from persianasr.meeting import (
    Action,
    AnalysisContent,
    AnalysisInput,
    AnalysisRegion,
    Claim,
    Evidence,
    MeetingReport,
    MockAnalysisProvider,
    ReportHistory,
    ReportWrite,
    analyze,
    chunks,
    verify,
)
from persianasr.registry import ModelRegistry
from persianasr.studio import StudioState
from persianasr.studio_meeting import generate, history, prepare, read_report, update_report
from persianasr.studio_storage import StudioRequestError
from persianasr.studio_transcript import save_region_draft
from persianasr.transcript import RegionDraftWrite


@pytest.fixture
def source():
    return AnalysisInput(
        job_id=uuid4(),
        transcript_id=uuid4(),
        draft_revision=0,
        original_fingerprint="a" * 64,
        regions=(
            AnalysisRegion(id="r1", text="علی تا فردا گزارش را آماده کند."),
            AnalysisRegion(id="r2", text="موضوع بعدی بودجه است."),
        ),
    )


@pytest.fixture
def completed(tmp_path, wav_factory):
    registry = ModelRegistry()
    registry.register("mock", MockBackend)
    state = StudioState(tmp_path / "isolated", AppConfig(), registry)
    data = wav_factory().read_bytes()
    identifier = state.submit(io.BytesIO(data), len(data), "mock", "short")
    state.pool.submit(lambda: None).result(timeout=10)
    assert state.get(identifier)["status"] == "done"
    try:
        yield state, identifier
    finally:
        state.close()


def write_value(report, **changes):
    fields = set(ReportWrite.model_fields)
    data = {k: v for k, v in report.items() if k in fields}
    data.update(changes)
    return ReportWrite.model_validate_json(json.dumps(data))


def test_summary_edit_invalidates_sentence_links_and_preserves_history(completed):
    state, identifier = completed

    class Draft(MockAnalysisProvider):
        def infer(self, source, source_chunks):
            ref = Evidence(region_id=source.regions[0].id, quote=source.regions[0].text)
            return AnalysisContent(
                executive_summary="پیش‌نویس",
                synthesis_status="draft",
                summary_evidence=(Claim(text="پیش‌نویس", evidence=(ref,), support="referenced"),),
            ).model_dump_json()

    report = generate(state, identifier, provider=Draft())
    saved = update_report(state, identifier, write_value(report, executive_summary="ویرایش مستقل"))
    assert saved["synthesis_status"] == "edited_needs_review" and not saved["summary_evidence"]
    assert history(state, identifier).versions[0].report.summary_evidence
    assert read_report(state, identifier)["report"] == saved


def test_schema_nullable_and_evidence(source):
    action = Action(text="آماده کردن گزارش")
    assert action.responsible_person is action.due_date is None
    content = AnalysisContent(executive_summary="خلاصه", action_items=(action,))
    assert verify(content, source) == content
    with pytest.raises(ValidationError):
        Claim(text="bad", support="referenced")
    for evidence in [
        Evidence(region_id="foreign", quote="علی"),
        Evidence(region_id="r1", quote="invented"),
    ]:
        with pytest.raises(ValueError):
            verify(
                AnalysisContent(
                    executive_summary="",
                    decisions=(Claim(text="decision", support="referenced", evidence=(evidence,)),),
                ),
                source,
            )
    evidence = Evidence(region_id="r1", quote=source.regions[0].text)
    action = Action(
        text="گزارش",
        support="referenced",
        evidence=(evidence,),
        responsible_person="علی",
        due_date="فردا",
    )
    verify(AnalysisContent(executive_summary="", action_items=(action,)), source)
    with pytest.raises(ValueError):
        verify(
            AnalysisContent(
                executive_summary="",
                action_items=(Action(text="گزارش", responsible_person="مریم"),),
            ),
            source,
        )


def test_long_chunking(source):
    source = source.model_copy(
        update={"regions": tuple(AnalysisRegion(id=str(i), text="جلسه " * 30) for i in range(300))}
    )
    result = chunks(source, 1000)
    assert len(result) > 1 and tuple(r for c in result for r in c) == source.regions
    assert result == chunks(source, 1000)
    for chunk in result:
        assert (
            sum(len(json.dumps(r.model_dump(mode="json"), ensure_ascii=False)) + 2 for r in chunk)
            <= 1000
        )
    with pytest.raises(ValueError, match="cannot split"):
        chunks(source, 20)
    with pytest.raises(ValueError):
        chunks(source, 0)


def test_foundation_flow_reload_review_and_immutable_asr(completed):
    state, identifier = completed
    originals = {p.name: p.read_bytes() for p in (state.root / identifier).iterdir() if p.is_file()}
    assert read_report(state, identifier)["report"] is None
    report = generate(state, identifier, provider=MockAnalysisProvider())
    source = prepare(state, identifier)
    ref = Evidence(region_id=source.regions[0].id, quote=source.regions[0].text)
    report = update_report(
        state,
        identifier,
        write_value(
            report,
            decisions=[
                Claim(
                    text="Foundation evidence link", support="referenced", evidence=(ref,)
                ).model_dump(mode="json")
            ],
            review_status="reviewed",
        ),
    )
    assert report["revision"] == 2 and report["provider"]["simulated"]
    assert MeetingReport.model_validate_json(json.dumps(report))
    assert read_report(state, identifier)["report"] == report
    assert len(history(state, identifier).versions) == 2
    for name, data in originals.items():
        assert state.store.path(identifier, name).read_bytes() == data
    # A second store owner reopens the full history and evidence, no in-memory cache.
    root, config = state.root, state.config
    state.close()
    reopened = StudioState(root, config)
    try:
        assert read_report(reopened, identifier)["report"] == report
        assert history(reopened, identifier).versions[-1].report.decisions[0].evidence == (ref,)
    finally:
        reopened.close()


def test_conflicts_changed_transcript_and_regeneration_preserves_edits(completed):
    state, identifier = completed
    report = generate(state, identifier, provider=MockAnalysisProvider())
    update_report(
        state, identifier, write_value(report, executive_summary="manual", review_status="edited")
    )
    with pytest.raises(StudioRequestError) as error:
        update_report(state, identifier, write_value(report))
    assert error.value.status == 409
    source = prepare(state, identifier)
    edits = {r.id: r.text + " edited" for r in source.regions}
    save_region_draft(
        state,
        identifier,
        RegionDraftWrite(text="".join(edits.values()), revision=0, region_texts=edits),
    )
    assert read_report(state, identifier)["source_changed"]
    with pytest.raises(StudioRequestError):
        update_report(state, identifier, write_value(read_report(state, identifier)["report"]))
    generate(state, identifier, provider=MockAnalysisProvider())
    saved = history(state, identifier)
    assert saved.versions[1].report.executive_summary == "manual"
    assert saved.versions[-1].source.draft_revision == 1
    assert saved.versions[-1].report.source_fingerprint != report["source_fingerprint"]


@pytest.mark.parametrize(
    "output",
    [
        "not JSON",
        "{}",
        '{"executive_summary":"a","invented":1}',
        '{"executive_summary":"a","executive_summary":"b"}',
    ],
)
def test_invalid_model_output_preserves_report(completed, output):
    state, identifier = completed
    generate(state, identifier, provider=MockAnalysisProvider())
    path = state.store.path(identifier, "meeting-report.v1.json")
    before = path.read_bytes()

    class Invalid(MockAnalysisProvider):
        def infer(self, *args):
            return output

    with pytest.raises(StudioRequestError) as error:
        generate(state, identifier, provider=Invalid())
    assert error.value.status == 502 and path.read_bytes() == before


def test_provider_failure_and_absent_provider(completed):
    state, identifier = completed

    class Failed(MockAnalysisProvider):
        def infer(self, *args):
            raise RuntimeError("failure")

    for provider, code in [(None, 503), (Failed(), 502)]:
        with pytest.raises(StudioRequestError) as error:
            generate(state, identifier, provider=provider)
        assert error.value.status == code
    assert not state.store.path(identifier, "meeting-report.v1.json").exists()


def test_atomic_failure_and_reload_validation(completed, monkeypatch):
    from pathlib import Path

    state, identifier = completed
    report = generate(state, identifier, provider=MockAnalysisProvider())
    path = state.store.path(identifier, "meeting-report.v1.json")
    before = path.read_bytes()
    replace = Path.replace

    def fail(self, target):
        if target == path:
            raise OSError("injected replace failure")
        return replace(self, target)

    with monkeypatch.context() as m:
        m.setattr(Path, "replace", fail)
        with pytest.raises(OSError):
            update_report(state, identifier, write_value(report, executive_summary="lost"))
    assert path.read_bytes() == before and read_report(state, identifier)["report"] == report
    data = json.loads(before)
    data["versions"][0]["source"]["regions"][0]["text"] = "tampered"
    state.store.write(path, data)
    with pytest.raises(StudioRequestError, match="unreadable"):
        history(state, identifier)


def test_source_changes_during_provider_call(completed):
    state, identifier = completed

    class Racing(MockAnalysisProvider):
        def infer(self, source, source_chunks):
            edits = {r.id: r.text + " changed" for r in source.regions}
            save_region_draft(
                state,
                identifier,
                RegionDraftWrite(revision=0, text="".join(edits.values()), region_texts=edits),
            )
            return super().infer(source, source_chunks)

    with pytest.raises(StudioRequestError) as error:
        generate(state, identifier, provider=Racing())
    assert error.value.status == 409 and not history(state, identifier).versions


def test_historical_job_no_rewrite_and_whole_text_blocker(completed):
    from persianasr.studio_storage import DraftWrite

    state, identifier = completed
    state.store.path(identifier, "transcript.v1.json").unlink()
    before = state.store.path(identifier, "status.json").read_bytes()
    generate(state, identifier, provider=MockAnalysisProvider())
    assert state.store.path(identifier, "status.json").read_bytes() == before
    assert not state.store.path(identifier, "transcript.v1.json").exists()
    state.save_draft(identifier, DraftWrite(revision=0, text="unmapped edit"))
    with pytest.raises(StudioRequestError, match="lacks canonical"):
        prepare(state, identifier)


def test_parser(source):
    assert analyze(MockAnalysisProvider(), source).executive_summary.startswith("SIMULATED")
    assert ReportHistory.model_validate_json('{"versions":[]}').versions == ()


def test_reviewed_report_is_protected_from_generation(completed):
    state, identifier = completed
    report = generate(state, identifier, provider=MockAnalysisProvider())
    update_report(state, identifier, write_value(report, review_status="reviewed"))
    path = state.store.path(identifier, "meeting-report.v1.json")
    before = path.read_bytes()
    with pytest.raises(StudioRequestError, match="Reviewed report"):
        generate(state, identifier, provider=MockAnalysisProvider())
    assert path.read_bytes() == before


def test_report_quota_failure_preserves_history(completed, monkeypatch):
    state, identifier = completed
    report = generate(state, identifier, provider=MockAnalysisProvider())
    path = state.store.path(identifier, "meeting-report.v1.json")
    before = path.read_bytes()

    def full(extra):
        raise StudioRequestError(507, "injected storage quota")

    monkeypatch.setattr(state.store, "ensure_capacity", full)
    with pytest.raises(StudioRequestError) as error:
        update_report(state, identifier, write_value(report, executive_summary="manual"))
    assert error.value.status == 507 and path.read_bytes() == before


def test_generated_evidence_and_unsupported_claims_survive_reload(completed):
    state, identifier = completed

    class Fixture(MockAnalysisProvider):
        def infer(self, source, source_chunks):
            region = source.regions[0]
            return AnalysisContent(
                executive_summary="SIMULATED foundation fixture",
                decisions=(
                    Claim(
                        text="SIMULATED decision fixture",
                        support="referenced",
                        evidence=(Evidence(region_id=region.id, quote=region.text),),
                    ),
                ),
                action_items=(Action(text="SIMULATED unsupported action"),),
            ).model_dump_json()

    generated = generate(state, identifier, provider=Fixture())
    assert (
        generated["decisions"][0]["evidence"][0]["region_id"]
        == prepare(state, identifier).regions[0].id
    )
    saved = history(state, identifier).versions[-1].report
    assert saved.action_items[0].support == "unsupported"
    assert saved.action_items[0].responsible_person is saved.action_items[0].due_date is None
    assert read_report(state, identifier)["report"] == generated


def test_c12_real_contract_requires_unloaded_asr_and_marks_review(completed):
    from persianasr.meeting import ProviderIdentity

    state, identifier = completed

    class ContractOnly(MockAnalysisProvider):
        identity = ProviderIdentity(
            provider="contract-fixture-only",
            model="not-a-real-model",
            revision="test",
            simulated=False,
        )

    with pytest.raises(StudioRequestError) as error:
        generate(state, identifier, provider=ContractOnly())
    assert error.value.status == 409
    # Respect native backend ownership by using the existing ASR worker.
    state.pool.submit(state.registry.unload, "mock").result(timeout=5)
    report = generate(state, identifier, provider=ContractOnly())
    assert report["review_status"] == "needs_review"
    assert read_report(state, identifier)["report"] == report
