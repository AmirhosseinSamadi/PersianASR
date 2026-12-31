"""Finding review through the real loopback service on synthetic meetings."""

import json
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

import pytest
from meeting_replay_fixture import ReplayProvider
from pydantic import ValidationError
from test_studio import request, submit
from test_studio_analysis_worker import edit_source, terminal
from test_studio_intelligence import get, put, running, write_body

from persianasr.meeting_finding_review import History11
from persianasr.meeting_intelligence import Fact, SourceIdentity
from persianasr.meeting_intelligence_history import IntelligenceHistory
from persianasr.studio_intelligence import FILENAME, _commit, _current, history
from persianasr.studio_storage import StudioRequestError

REGIONS = [
    "تصویب شد آزمون آنلاین انجام شود به شرط آماده بودن سامانه.",
    "پیشنهاد ارسال پرونده به محیط بیرونی رد شد.",
    "مهسا پذیرفت رسید را تا چهارشنبه بفرستد.",
    "گفتند دفتر کاغذی را کنار بگذاریم. همه موافق بودند و ثبت برخط را تصویب کردند.",
    "پیمانه آشکارا پذیرفت فهرست را تا شنبه آماده کند.",
    "آیا پیمانکار می‌تواند نسخهٔ قدیمی را بخواند؟ پاسخ روشن نشد.",
]


def fixture_regions():
    return [
        {"text": text, "start": i * 2.0, "end": i * 2.0 + 1.5} for i, text in enumerate(REGIONS)
    ]


def make_fact(region, kind, state, *, text=None, owner=None, deadline=None, condition=None):
    support = {"region_id": region.id, "quote": region.text, "role": "support"}

    def qualifier(value):
        return {"text": value, "evidence": [support]} if value else None

    return {
        "kind": kind,
        "state": state,
        "text": text or region.text,
        "evidence": [support],
        "owner": qualifier(owner),
        "deadline": (qualifier(deadline) | {"normalized": None}) if deadline else None,
        "condition": qualifier(condition),
        "relations": [],
    }


def seed(studio, wav, *, replay=True):
    job = submit(studio, wav)
    assert job["status"] == "done"
    identifier = job["id"]
    _, source = _current(studio[1], identifier)
    if replay:
        rows = [
            {
                "id": "ai-condition",
                **make_fact(
                    source.regions[0],
                    "conditional_decision",
                    "pending_condition",
                    condition="آماده بودن سامانه",
                ),
            },
            {
                "id": "ai-wrong",
                **make_fact(
                    source.regions[1], "confirmed_decision", "active", text="ارسال بیرونی تصویب شد."
                ),
            },
            {
                "id": "ai-action",
                **make_fact(
                    source.regions[2],
                    "action_commitment",
                    "committed",
                    text="رسید به‌زودی ارسال شود.",
                ),
            },
        ]
        frames = [
            {
                "body": {
                    "source": SourceIdentity.bind(source).model_dump(mode="json"),
                    "batch": 1,
                    "outcomes": [
                        {"region_id": region.id, "facts": rows[i : i + 1], "abstention": None}
                        for i, region in enumerate(source.regions)
                    ],
                }
            }
        ]
        provider = ReplayProvider(frames, max_regions_per_batch=len(REGIONS))
        studio[1].controlled_analysis.start_replay(identifier, provider)
        status = terminal(studio[1], identifier)
        assert status["status"] == "completed", status
    return identifier, source, f"/api/jobs/{identifier}/meeting-intelligence"


def mutation(studio, route, source, revision, operations, **fields):
    code, raw = put(
        studio,
        route + "-finding-review",
        {
            "expected_revision": revision,
            "expected_source_fingerprint": source.fingerprint,
            "operations": operations,
            **fields,
        },
    )
    return code, json.loads(raw)


def approval(studio, route, source, revision):
    return put(
        studio,
        route + "-review",
        {
            "expected_revision": revision,
            "expected_source_fingerprint": source.fingerprint,
            "acknowledge_uncertainty": True,
            "reviewer_label": "بازبین محلی",
        },
    )


def test_generated_finding_review_and_original_bytes(tmp_path, wav_factory):
    audio = wav_factory(frames=240000)
    root = tmp_path / "replay"
    with running(root, fixture_regions(), analysis_replay=True) as studio:
        identifier, source, route = seed(studio, audio)
        original = get(studio, route)["report"]
        disk = studio[1].store.path(identifier, FILENAME)
        before = disk.read_bytes()
        assert "finding_review" not in get(studio, route)
        old_client = write_body(original, source)
        old_client["expected_revision"] = 1
        old_client["facts"] = [fact for fact in old_client["facts"] if fact["id"] != "ai-wrong"]
        assert put(studio, route, old_client)[0] == 409
        unchanged_fact = next(f for f in original["facts"] if f["id"] == "ai-action").copy()
        del unchanged_fact["id"]
        assert (
            mutation(
                studio,
                route,
                source,
                1,
                [
                    {
                        "op": "replace",
                        "target_fact_id": "ai-action",
                        "fact": unchanged_fact,
                    }
                ],
            )[0]
            == 400
        )
        assert disk.read_bytes() == before
        assert request(studio, "PUT", route + "-finding-review", b"{}", token=False)[0] == 403
        code, committed = mutation(
            studio,
            route,
            source,
            1,
            [
                {"op": "accept", "target_fact_id": "ai-condition"},
                {"op": "reject", "target_fact_id": "ai-wrong", "reason": "پیشنهاد رد شده بود."},
                {
                    "op": "replace",
                    "target_fact_id": "ai-action",
                    "fact": make_fact(
                        source.regions[2],
                        "action_commitment",
                        "committed",
                        owner="مهسا",
                        deadline="تا چهارشنبه",
                    ),
                },
                {"op": "add", "fact": make_fact(source.regions[3], "confirmed_decision", "active")},
                {
                    "op": "add",
                    "fact": make_fact(
                        source.regions[4],
                        "action_commitment",
                        "committed",
                        owner="پیمانه",
                        deadline="تا شنبه",
                    ),
                },
                {"op": "add", "fact": make_fact(source.regions[5], "open_question", "open")},
            ],
            reviewer_label="بازبین محلی",
        )
        assert code == 200, committed
        assert committed["schema_version"].endswith("1.1") and committed["revision"] == 2
        assert committed["generation"] == original["generation"]
        backup = disk.with_name(
            f"meeting-intelligence.v1.original-{sha256(before).hexdigest()}.json"
        )
        assert backup.read_bytes() == before
        assert json.loads(before)["versions"][0] == json.loads(disk.read_bytes())["versions"][0]
        assert get(studio, route + "?revision=1")["report"] == original
        with pytest.raises(ValidationError):
            IntelligenceHistory.model_validate_json(disk.read_bytes())
        assert History11.model_validate_json(disk.read_bytes()).versions[-1].report.revision == 2
        view = get(studio, route)
        statuses = view["finding_review"]
        assert statuses["ai-condition"]["authorship"] == "machine"
        assert statuses["ai-condition"]["disposition"] == "accepted"
        assert view["views"]["decisions"]["conditional"] == ["ai-condition"]
        assert committed["facts"][0]["condition"]["text"] == "آماده بودن سامانه"
        assert statuses["ai-wrong"]["disposition"] == "rejected"
        assert "ai-wrong" not in {f["id"] for f in committed["facts"]}
        assert statuses["ai-action"]["disposition"] == "replaced"
        new_id = statuses["ai-action"]["replacement_id"]
        assert statuses[new_id]["authorship"] == "human"
        assert statuses[new_id]["original_fact_id"] == "ai-action"
        assert statuses[new_id]["disposition"] == "pending"
        assert statuses[new_id]["last_event"]["reviewer_label"] == "بازبین محلی"
        assert approval(studio, route, source, 2)[0] == 409
        assert request(studio, "POST", f"/api/jobs/{identifier}/meeting-report")[0] == 503
        unchanged = disk.read_bytes()
        assert (
            mutation(studio, route, source, 1, [{"op": "reject", "target_fact_id": new_id}])[0]
            == 409
        )
        assert (
            mutation(studio, route, source, 2, [{"op": "accept", "target_fact_id": "ai-wrong"}])[0]
            == 409
        )
        assert (
            mutation(
                studio, route, source, 2, [{"op": "accept", "target_fact_id": "ai-condition"}]
            )[0]
            == 409
        )
        assert disk.read_bytes() == unchanged
        data = json.loads(unchanged)
        data["versions"][-1]["report"]["finding_changes"][0]["target_fact_id"] = "missing"
        with pytest.raises(ValidationError, match="active fact"):
            History11.model_validate_json(json.dumps(data))
    with running(root) as restarted:
        assert get(restarted, route) == view
        original_region = source.regions[1]
        readback = get(restarted, route + f"-region?revision=1&region={original_region.id}")
        assert readback["region"]["text"] == original_region.text


def test_manual_finalization_and_competing_writes(tmp_path, wav_factory):
    root = tmp_path / "manual"
    with running(root, fixture_regions(), analysis_replay=True) as studio:
        identifier, source, route = seed(studio, wav_factory(frames=240000), replay=False)
        add = {"op": "add", "fact": make_fact(source.regions[3], "confirmed_decision", "active")}
        for replacement in [
            {"quote": "شاهد ساختگی"},
            {"region_id": "r-" + "0" * 32},
            {"region_id": source.regions[2].id},
        ]:
            bad = deepcopy(add)
            bad["fact"]["evidence"][0].update(replacement)
            assert mutation(studio, route, source, 0, [bad])[0] == 400
            assert get(studio, route)["report"] is None
        forged_actor = deepcopy(add)
        forged_actor["actor"] = "machine"
        assert mutation(studio, route, source, 0, [forged_actor])[0] == 400
        under = {"assessed_region_ids": [region.id for region in source.regions]}
        status, saved = mutation(studio, route, source, 0, [add], **under)
        assert status == 200, saved
        fact = saved["facts"][0]
        assert approval(studio, route, source, 1)[0] == 409
        accept = {"op": "accept", "target_fact_id": fact["id"]}
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(mutation, studio, route, source, 1, [accept]) for _ in range(2)]
            assert sorted(result.result()[0] for result in futures) == [200, 409]
        assert approval(studio, route, source, 2)[0] == 200
        final = get(studio, route)
        assert final["report"]["finding_changes"] == []
        assert final["report"]["quality"]["review"]["status"] == "reviewed"
        disk = studio[1].store.path(identifier, FILENAME)
        contents = disk.read_bytes()
        assert mutation(studio, route, source, 3, [add])[0] == 409
        body = write_body(final["report"], source)
        body["expected_revision"] = 3
        assert put(studio, route, body)[0] == 409
        with pytest.raises(StudioRequestError, match="Reviewed report"):
            studio[1].controlled_analysis.start_replay(identifier, ReplayProvider([]))
        assert disk.read_bytes() == contents
        assert (
            mutation(studio, route, source, 3, [add], create_revision_from_reviewed=True)[0] == 200
        )
        assert get(studio, route + "?revision=3") == final
        edit_source(studio, identifier, source, region=source.regions[3])
        assert (
            mutation(studio, route, source, 4, [{"op": "accept", "target_fact_id": fact["id"]}])[0]
            == 409
        )
    with running(root) as restarted:
        assert get(restarted, route + "?revision=3")["report"] == final["report"]
        assert get(restarted, route)["source_state"] == "stale"


def test_migration_retry_keeps_exact_original_on_replace_failure(
    tmp_path, wav_factory, monkeypatch
):
    with running(tmp_path / "replay", fixture_regions(), analysis_replay=True) as studio:
        identifier, source, route = seed(studio, wav_factory(frames=240000))
        target = studio[1].store.path(identifier, FILENAME)
        target.write_bytes(b" \n" + target.read_bytes() + b"\n")
        original = target.read_bytes()
        backup = target.with_name(
            f"meeting-intelligence.v1.original-{sha256(original).hexdigest()}.json"
        )
        replace = Path.replace

        def fail_canonical(path, destination):
            if destination == target:
                raise OSError("Injected failure after backup publication")
            return replace(path, destination)

        reject = {"op": "reject", "target_fact_id": "ai-wrong"}
        with monkeypatch.context() as override:
            override.setattr(Path, "replace", fail_canonical)
            assert mutation(studio, route, source, 1, [reject])[0] == 400
        assert target.read_bytes() == backup.read_bytes() == original
        assert get(studio, route)["report"]["revision"] == 1
        status, _ = mutation(studio, route, source, 1, [reject])
        assert status == 200 and backup.read_bytes() == original


def test_legacy_generated_edit_has_unknown_finding_authorship(tmp_path, wav_factory):
    with running(tmp_path / "replay", fixture_regions(), analysis_replay=True) as studio:
        identifier, source, route = seed(studio, wav_factory(frames=240000))
        with studio[1].lock:
            saved = history(studio[1], identifier)
            draft = saved.versions[-1].report
            legacy_edit = Fact.model_validate_json(
                json.dumps(
                    {
                        "id": "pre-w11-edit",
                        **make_fact(
                            source.regions[2], "action_commitment", "committed", owner="مهسا"
                        ),
                    }
                )
            )
            historical = draft.model_copy(
                update={
                    "revision": 2,
                    "facts": (*draft.facts[:2], legacy_edit),
                }
            )
            _commit(studio[1], identifier, saved, source, historical)
        code, result = mutation(
            studio, route, source, 2, [{"op": "accept", "target_fact_id": "pre-w11-edit"}]
        )
        assert code == 200, result
        attribution = get(studio, route)["finding_review"]
        assert attribution["ai-condition"]["authorship"] == "machine"
        assert attribution["pre-w11-edit"]["authorship"] == "legacy_unknown"
        assert attribution["pre-w11-edit"]["disposition"] == "accepted"
        assert len(get(studio, route + "?revision=1")["report"]["facts"]) == 3
