import json
from pathlib import Path

import pytest

from persianasr.meeting_finding_review import FindingWrite, History11, Read11, Report11

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize(
    ("name", "model"),
    [("", Report11), ("-read", Read11), ("-history", History11), ("-findings-write", FindingWrite)],
)
def test_published_w11_schemas(name, model):
    schema = ROOT / f"docs/meeting-intelligence-v1.1{name}.schema.json"
    assert model.model_json_schema() == json.loads(schema.read_text(encoding="utf-8"))
