"""One-time creation, no scoring or model calls."""

import json
from pathlib import Path

from w61_fixture import sha

p = Path("docs/product/w611")
for name, shift in [("development", 0), ("evaluation", 37)]:
    rows = []

    def case(group, width, ref, hyp, state, active=None, offset=0, *, rows=rows, name=name):
        rows.append(
            dict(
                id=f"{name}-{len(rows) + 1}",
                group=group,
                width=width,
                ref=ref,
                hyp=hyp,
                state=state,
                active=active if active is not None else [[a, b] for _, a, b in ref],
                offset=offset,
            )
        )

    for i in range(10 if shift else 4):
        actor = "AB"[i % 2]
        n = 2000 + i * 580 + shift
        edge = n // (4 if i % 2 else 12) + shift
        ref = [[actor, edge, n - 110]]
        case(
            "single",
            n,
            ref,
            [[actor, edge + 45, n - 178]],
            "single",
            offset=3570000 if i >= 8 else 0,
        )
    n = 30000 + shift
    case("long", n, [["A", 0, n]], [["A", 0, 16000], ["A", 16500, n]], "single")
    case("offset", 4000, [["B", 0, 4000]], [["B", 550 + shift, 3740]], "single")
    for start in [400 + shift, 1800 + shift, 3620 + shift]:
        t = [["A", 0, start], ["B", start, 4000]]
        case("mixed", 4000, t, t, "ambiguous")
    t = [["AB"[i % 2], i * (175 + shift), (i + 1) * (175 + shift)] for i in range(10)]
    case("rapid", 10 * (175 + shift), t, t, "ambiguous")
    t = [["A", 0, 1800], ["B", 1100 + shift, 2300]]
    case("overlap", 2400, t, t, "overlap")
    t = [["B", 0, 600], ["A", 3100 + shift, 4000]]
    case("mixed-gap", 4000, t, t, "ambiguous")
    case("silence", 2500 + shift, [], [], "unknown")
    case("uncovered", 2000 + shift, [["A", 0, 1900]], [], "unknown")
    case("uncertain", 3000, [["B", 0, 3000]], [["B", 700 + shift, 2600]], "unknown")
    case(
        "interior-gap",
        4000,
        [["A", 0, 1000], ["A", 2400 + shift, 4000]],
        [["A", 0, 1000], ["A", 2400 + shift, 4000]],
        "unknown",
    )
    case("spurious", 3000, [], [["B", 550, 1240 + shift]], "unknown")
    case(
        "conflict", 3000, [["A", 0, 3000]], [["A", 0, 2250], ["B", 2250, 2600 + shift]], "ambiguous"
    )
    with (p / (name + ".json")).open("x") as f:
        json.dump(rows, f, indent=2)
with (p / "freeze.json").open("x") as f:
    json.dump(
        {k: sha(p / k) for k in ["development.json", "evaluation.json", "protocol.md"]}, f, indent=2
    )
