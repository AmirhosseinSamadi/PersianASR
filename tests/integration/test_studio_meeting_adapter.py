"""An adapted fixture is consumed by the unchanged production W1/W2 read paths."""

import json
from uuid import UUID

from test_studio import request, submit
from test_studio_intelligence import get, put, running

from persianasr.meeting import MockAnalysisProvider
from persianasr.meeting_adapter import EvidenceExtraction, assemble_report
from persianasr.meeting_intelligence import Overview
from persianasr.meeting_intelligence_history import IntelligenceHistory
from persianasr.studio_intelligence import FILENAME, HISTORY
from persianasr.studio_meeting import prepare


def test_adapted_report_reopens_and_resolves_original_evidence(
    tmp_path, wav_factory, meeting_examples, adapter_case, bind_adapter_regions
):
    example = meeting_examples[0]["source_snapshot"]["regions"]
    regions = [
        dict(region, start=region["start"] / 4, end=region["end"] / 4)
        if region["start"] is not None
        else region
        for region in example
    ]
    with running(tmp_path / "studio", regions) as studio:
        job = submit(studio, wav_factory(frames=240000))
        assert job["status"] == "done"
        job_id = job["id"]
        source = prepare(studio[1], job_id)
        _, payload, overview, expected, aliases = adapter_case(0, source)
        record = assemble_report(
            source,
            EvidenceExtraction.from_json(json.dumps(bind_adapter_regions(payload, aliases))),
            overview=Overview.model_validate_json(
                json.dumps(dict(overview, duration_seconds=15.0))
            ),
            provider=MockAnalysisProvider.identity,
            report_id=UUID(expected["report_id"]),
            revision=1,
            created_at=expected["created_at"],
        )
        # Seed the fixture with the existing atomic store. Production has no generated write path.
        history = IntelligenceHistory(schema_version=HISTORY, versions=(record,))
        store = studio[1].store
        path = store.path(job_id, FILENAME)
        assert not path.exists()
        store.write(path, history.model_dump(mode="json"))
        committed = path.read_bytes()

    with running(tmp_path / "studio") as studio:
        base = f"/api/jobs/{job_id}"
        route = base + "/meeting-intelligence"
        view = get(studio, route)
        assert view["source_state"] == "current"
        assert view["report"] == record.report.model_dump(mode="json")
        assert view["views"]["decisions"]["current"] == ["a-f5"]
        assert view["views"]["open_questions"] == ["a-f8"]
        target = aliases["a5"]
        historical = route + f"-region?revision=1&region={target}"
        saved = get(studio, historical)
        assert saved["source"]["fingerprint"] == source.fingerprint
        assert saved["region"] == {"id": target, "text": example[4]["text"]}
        assert any(e["region_id"] == target and e["start"] == 6.0 for e in view["evidence_index"])
        untimed = aliases["a9"]
        assert any(e["region_id"] == untimed and e["start"] is None for e in view["evidence_index"])

        edits = {r.id: r.text for r in source.regions}
        edits[target] = "متن بازبینی‌شدهٔ بعدی"
        assert (
            put(
                studio,
                base + "/region-draft",
                {"revision": 0, "text": "".join(edits.values()), "region_texts": edits},
            )[0]
            == 200
        )
        assert get(studio, route + "?revision=1")["source_state"] == "stale"
        assert get(studio, historical) == saved
        assert path.read_bytes() == committed
        assert request(studio, "POST", base + "/meeting-report")[0] == 503
