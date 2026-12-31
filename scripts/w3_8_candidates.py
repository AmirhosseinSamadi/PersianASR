"""Experimental candidate coverage for the frozen W3.7 C classifier."""

import re
from functools import partial
from unittest.mock import patch

import w3_7_experimental as architecture

from persianasr import meeting_values
from persianasr.meeting_intelligence import Reference

ORIGINAL_DETECT = architecture.detect
ORIGINAL_CLASSIFY = architecture.classify
ORIGINAL_ASSEMBLE = architecture.assemble
ORIGINAL_VALUES = meeting_values.build
BATCH_TARGETS = 18

ASSENT = re.compile(
    r"(?:همه|همگی|جمع|اعضا|ما)\b[^.!؟؛]{0,80}"
    r"(?:موافقیم|موافقند|موافقت (?:کردیم|کردند)|قبول (?:داریم|کردیم|کردند)|"
    r"توافق (?:کردیم|کردند)|پذیرفتند)"
)
ENACTMENT = re.compile(r"از این پس|اجرا می[‌ ]?کنیم|انجام می[‌ ]?دهیم|مبنای کار|نهایی است")
DEFERRED = re.compile(
    r"هنوز (?:نهایی|تصویب|تأیید)|(?:هنوز|فعلاً)\s+[^.!؟؛]{0,35}"
    r"(?:قطعی نیست|باز است|تصمیمی نگرفتیم)|موافقت (?:نشده|نکردند)|توافق اولیه"
)
ANAPHOR = re.compile(r"همین (?:گزینه|طرح|پیشنهاد|روش)|همان (?:گزینه|طرح|پیشنهاد|روش)")
PROPOSAL = re.compile(r"پیشنهاد(?: داد| شد| کرد| این بود)|(?:یکی|یکی از اعضا) گفت")
NAME_WORD = r"[^\W\d_]+"
MODIFIER = r"(?:آشکارا|صریحاً|صریحا|شخصاً|شخصا|رسماً|رسما|در جلسه)"
ACCEPTED_TASK = re.compile(
    rf"^\s*(?P<owner>{NAME_WORD}(?: +(?!(?:{MODIFIER})\b){NAME_WORD})?)"
    rf"(?: +{MODIFIER})? +(?>پذیرفت که|متعهد شد(?: که)?|قول داد(?: که)?)\s+"
    r"(?P<body>[^.!؟؛\n]+)"
)
INDEFINITE = {"او", "ایشان", "وی", "کسی", "هیچ‌کس", "یکی", "همه", "گروه", "اعضا", "جمع"}
ASSIGNED_OR_FORECAST = re.compile(
    r"احتمالاً|احتمالا|شاید|موظف شد|واگذار شد|محول شد|"
    r"مسئول(?:یت)?[^.!؟؛]{0,42}(?:تعیین شد|سپرده شد)"
)
INELIGIBLE = re.compile(r"^[«“].*[»”][.؟!]*$")


def assent_support(unit, units):
    """Return a literal previous proposal for explicit, uniquely scoped assent."""
    if "«" in unit.text or not ASSENT.search(unit.text) or DEFERRED.search(unit.text):
        return None
    if not ENACTMENT.search(unit.text) or not ANAPHOR.search(unit.text):
        return None
    preceding = [
        prior
        for prior in units.values()
        if 0 < unit.number - prior.number <= 3
        and 0 <= unit.slot - prior.slot <= 2
        and PROPOSAL.search(prior.text)
        and not DEFERRED.search(prior.text)
        and "«" not in prior.text
    ]
    return preceding[0] if len(preceding) == 1 else None


def context_detect(units, regions):
    detected = ORIGINAL_DETECT(units, regions)
    for number, unit in units.items():
        text = unit.text
        if "«" in text or INELIGIBLE.fullmatch(text):
            continue
        options = list(detected.get(number, ()))
        # An operational assent or a referenced proposal becomes eligible for native review.
        if (
            ASSENT.search(text)
            and ENACTMENT.search(text)
            and not DEFERRED.search(text)
            and (not ANAPHOR.search(text) or assent_support(unit, units) is not None)
            and not any(architecture.GROUP[k] == "decision" for k in options)
        ):
            options.append(
                "conditional" if architecture.condition_options(unit, units) else "decision"
            )
        if (ACCEPTED_TASK.search(text) or ASSIGNED_OR_FORECAST.search(text)) and not any(
            architecture.GROUP[k] == "action" for k in options
        ):
            options.append(
                "conditional_action" if architecture.condition_options(unit, units) else "action"
            )
        if options:
            detected[number] = options
    return dict(sorted(detected.items()))


def bounded_detect(units, regions):
    base = ORIGINAL_DETECT(units, regions)
    result = {}
    for number, unit in units.items():
        options = list(base.get(number, ()))
        if not INELIGIBLE.fullmatch(unit.text):
            if not any(architecture.GROUP[k] == "decision" for k in options):
                options.append(
                    "conditional" if architecture.condition_options(unit, units) else "decision"
                )
            if not any(architecture.GROUP[k] == "action" for k in options):
                options.append(
                    "conditional_action"
                    if architecture.condition_options(unit, units)
                    else "action"
                )
            if "question" not in options:
                options.append("question")
        if options:
            result[number] = options
    return result


def batched_classify(provider, server, diagnostics, context, detected, mode):
    labels = {}
    uncertain = set()
    targets = list(detected.items())
    for start in range(0, len(targets), BATCH_TARGETS):
        block = dict(targets[start : start + BATCH_TARGETS])
        selected, deferred = ORIGINAL_CLASSIFY(provider, server, diagnostics, context, block, mode)
        labels.update(selected)
        uncertain.update(deferred)
    return labels, uncertain


def extended_values(authorized, owned):
    inventory = ORIGINAL_VALUES(authorized, owned)
    for slot in sorted(owned):
        source = authorized[slot].text
        for segment in architecture.SEGMENTS.finditer(source):
            undertaking = ACCEPTED_TASK.match(segment.group())
            if not undertaking:
                continue
            owner = undertaking.group("owner")
            locations = []
            if owner not in INDEFINITE and not any(word in INDEFINITE for word in owner.split()):
                locations.append(("o", undertaking.span("owner")))
            deadlines = list(meeting_values._DEADLINE.finditer(undertaking.group("body")))
            if len(deadlines) == 1:
                start = undertaking.start("body")
                locations.append(("d", (start + deadlines[0].start(), start + deadlines[0].end())))
            for role, (start, end) in locations:
                value = meeting_values.ValueSpan(
                    slot, role, segment.start() + start, segment.start() + end
                )
                if value not in inventory.values():
                    inventory[len(inventory) + 1] = value
    return inventory


def with_context_evidence(regions, units, labels, uncertain, selected, options, *, guard=False):
    if guard:
        labels, uncertain = require_commitment_witness(regions, units, labels, uncertain)
    rows = ORIGINAL_ASSEMBLE(regions, units, labels, uncertain, selected, options)
    witnesses = {
        (unit.slot, unit.text): prior
        for number, unit in units.items()
        if {"decision", "conditional"} & set(labels.get(number, ()))
        if (prior := assent_support(unit, units)) is not None
    }
    if not witnesses:
        return rows
    return tuple(
        row.model_copy(
            update={
                "facts": tuple(
                    add_witness(fact, witnesses.get((slot, fact.text)), regions)
                    if fact.kind in {"confirmed_decision", "conditional_decision"}
                    else fact
                    for fact in row.facts
                )
            }
        )
        for slot, row in zip(regions, rows, strict=True)
    )


def require_commitment_witness(regions, units, labels, uncertain):
    """Keep new positive action labels only with literal acceptance in the selected turn."""
    baseline = ORIGINAL_DETECT(units, regions)
    filtered = {}
    withheld = set(uncertain)
    for number, kinds in labels.items():
        accepted = []
        for kind in kinds:
            if (
                architecture.GROUP[kind] == "action"
                and kind not in baseline.get(number, ())
                and ACCEPTED_TASK.match(units[number].text) is None
            ):
                withheld.add(number)
            else:
                accepted.append(kind)
        if accepted:
            filtered[number] = accepted
    return filtered, withheld


def add_witness(fact, witness, regions):
    if witness is None:
        return fact
    proof = Reference(region_id=regions[witness.slot].id, quote=witness.text, role="support")
    return fact.model_copy(update={"evidence": tuple(dict.fromkeys((*fact.evidence, proof)))})


def oracle_detect(units, regions, *, targets):
    detected = ORIGINAL_DETECT(units, regions)
    for item in targets:
        matches = [
            unit
            for unit in units.values()
            if unit.slot == item["slot"] and unit.text == item["unit_quote"]
        ]
        if len(matches) != 1:
            raise ValueError(f"Oracle target must identify one literal source unit: {item['id']}")
        options = detected.setdefault(matches[0].number, [])
        if item["label"] not in options:
            options.append(item["label"])
    return dict(sorted(detected.items()))


def extract(provider, snapshot, binding, diagnostics, *, mode, targets, cycle):
    if mode == "c0":
        return architecture.extract(provider, snapshot, binding, diagnostics, mode="c", cycle=2)
    if mode == "oracle":
        with patch.object(architecture, "detect", partial(oracle_detect, targets=targets)):
            return architecture.extract(provider, snapshot, binding, diagnostics, mode="c", cycle=2)
    detector = context_detect if mode == "c1" else bounded_detect
    classifier = batched_classify if mode == "c2" else ORIGINAL_CLASSIFY
    assembly = partial(with_context_evidence, guard=mode == "c1" and cycle == 2)
    with (
        patch.object(architecture, "detect", detector),
        patch.object(architecture, "classify", classifier),
        patch.object(architecture, "assemble", assembly),
        patch.object(meeting_values, "build", extended_values),
    ):
        return architecture.extract(provider, snapshot, binding, diagnostics, mode="c", cycle=2)
