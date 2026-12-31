"""Frozen retrieval check on the P4 corpus. No inference or P4 artifact writes."""

import hashlib
import json
from pathlib import Path

from p4_evaluate import FIXTURE, answer, assessment, build, prepare_question

out = Path(__file__).resolve().parents[1] / "docs/product/p5-product"
fresh = (out / "fresh.json").read_bytes()
assert (
    hashlib.sha256(fresh).hexdigest()
    == "acc0f6f073632edb0cc403ba47b1050133fd959088d95b310225c1f267fdd1ae"
)
data = json.loads(FIXTURE.read_bytes())
meeting, keys, originals = build(data)
cases = [q for q in data["questions"] if q["id"] in {"15", "31", "33", "34"}]
rows = []
for case in cases + json.loads(fresh):
    plan = prepare_question(meeting, case["q"])
    reply = answer(plan, None)
    check = assessment(case, reply, plan, meeting, keys, originals)
    cites = [c for g in reply["groups"] for c in g["citations"]]
    ok = (
        reply["kind"] == case["kind"]
        and {keys[k] for k in case["refs"]} == {c["region_id"] for c in cites}
        and {g["fact_id"] for g in reply["groups"] if g["fact_id"]} == set(case.get("facts", []))
        and all(c["quote"] in originals[c["region_id"]] for c in cites)
        and not check["critical_errors"]
    )
    print(case.get("id", "fresh"), ok, reply["kind"])
    rows.append(dict(case=case, passed=ok, answer=reply, assessment=check))
(out / "questions.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), "utf8")
