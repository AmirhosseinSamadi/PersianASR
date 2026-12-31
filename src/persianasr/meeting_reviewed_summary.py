"""Evidence-composed W3.6 documents, derived from one immutable approved revision."""

import re
from bisect import bisect_left
from dataclasses import dataclass

from persianasr.meeting_finding_review import Report11, finding_ledger
from persianasr.meeting_intelligence_history import IntelligenceRecord
from persianasr.meeting_synthesis import norm

MAX_CONTEXT = 96
CONTEXT_PER_TOPIC = 2
EXCERPT_LIMIT = 400
EXECUTIVE_LIMIT = 6
OTHER = "other"

KIND = {
    "discussion": "گفت‌وگو",
    "proposal": "پیشنهاد",
    "agreement": "توافق",
    "confirmed_decision": "تصمیم",
    "conditional_decision": "تصمیم مشروط",
    "revised_decision": "تصمیم اصلاح‌شده",
    "cancelled_decision": "لغو تصمیم",
    "disputed_decision": "تصمیم حل‌نشده",
    "action_commitment": "تعهد اقدام",
    "suggested_action": "اقدام پیشنهادی",
    "open_question": "پرسش",
    "risk": "ریسک",
    "blocker": "مانع",
}
STATE = {
    "active": "جاری",
    "pending_condition": "در انتظار تحقق شرط",
    "superseded": "جایگزین‌شده",
    "cancelled": "لغوشده",
    "disputed": "دارای تعارض حل‌نشده",
    "committed": "متعهدشده",
    "conditional": "مشروط",
    "withdrawn": "پس‌گرفته‌شده",
    "open": "بی‌پاسخ",
    "resolved": "پاسخ‌داده‌شده",
}
RELATION = {
    "supersedes": "جایگزین این تصمیم شد",
    "cancels": "این تصمیم را لغو کرد",
    "conflicts_with": "با این تصمیم تعارض دارد",
    "answers": "به این پرسش پاسخ می‌دهد",
}
LIMITATION = {
    "insufficient_evidence": "شاهد ناکافی",
    "ambiguous_reference": "ارجاع مبهم",
    "conflicting_source": "شواهد ناسازگار",
    "unreadable_source": "منبع ناخوانا",
    "incomplete_coverage": "پوشش ناقص",
}
AUTHOR = {
    "human": "ثبت انسانی",
    "machine": "پیشنهاد ماشینی بازبینی‌شده",
    "legacy_unknown": "منشأ نامشخص",
}
HEADINGS = (
    ("executive", "خلاصهٔ مدیریتی"),
    ("details", "گزارش تفصیلی جلسه"),
    ("topics", "یادداشت‌های موضوعی"),
    ("decisions", "مرور تصمیم‌ها"),
    ("actions", "مرور اقدام‌ها"),
    ("questions", "پرسش‌های باز"),
)
FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


@dataclass(frozen=True)
class Context:
    region_id: str
    quote: str
    topic: str


@dataclass(frozen=True)
class Plan:
    record: IntelligenceRecord
    findings: dict
    topics: dict
    candidates: tuple[Context, ...]


def build_plan(records, revision):
    record = records[revision - 1]
    report = record.report
    if not isinstance(report, Report11) or report.quality.review.status != "reviewed":
        raise ValueError("An approved W1.1 report is required")
    ledger = finding_ledger(records[:revision])
    findings = {fact.id: ledger[fact.id] for fact in report.facts}
    if any(entry.disposition != "accepted" for entry in findings.values()):
        raise ValueError("Every active finding must be individually accepted")
    topics = {
        f"topic:{topic.id}": (topic.title, topic.fact_ids) for topic in report.presentation.topics
    }
    assigned = {key for _, ids in topics.values() for key in ids}
    remaining = tuple(key for key in findings if key not in assigned)
    if remaining or not topics:
        topics[OTHER] = ("سایر موضوعات جلسه" if assigned else "زمینه و گفت‌وگوی جلسه", remaining)
    return Plan(record, findings, topics, _context(record, findings, topics, ledger))


def _context(record, findings, topics, ledger):
    if not findings:
        return ()
    retired = [
        entry.fact for entry in ledger.values() if entry.disposition in {"rejected", "replaced"}
    ]
    restricted = {
        ref.region_id
        for fact in (
            *retired,
            *(entry.fact for entry in findings.values() if entry.fact.state is not None),
        )
        for ref in fact.evidence
    }
    restricted.update(
        region for item in record.report.quality.abstentions for region in item.region_ids
    )
    blocked_text = {text for fact in retired if (text := norm(fact.text))}
    regions = record.source_snapshot.regions
    positions = {region.id: index for index, region in enumerate(regions)}
    anchors = {}
    for topic, (_, ids) in topics.items():
        for key in ids:
            for ref in findings[key].fact.evidence:
                if ref.role == "support":
                    anchors.setdefault(positions[ref.region_id], topic)
    ordered_anchors = sorted(anchors)
    choices = []
    for pos, region in enumerate(regions):
        if region.id in restricted:
            continue
        quote = region.text.strip()
        if len(quote) > EXCERPT_LIMIT:
            # Keep one complete source sentence. Skip passages with no early sentence boundary.
            stop = re.search(r"[.!؟…](?=\s|$)", quote[:EXCERPT_LIMIT])
            quote = quote[: stop.end()] if stop else ""
        normalized = norm(quote)
        if (
            not quote
            or "؟" in quote
            or "?" in quote
            or any(text in normalized for text in blocked_text)
        ):
            continue
        location = bisect_left(ordered_anchors, pos)
        neighbors = ordered_anchors[max(0, location - 1) : location + 1]
        topic = (
            anchors[min(neighbors, key=lambda anchor: abs(anchor - pos))] if neighbors else OTHER
        )
        choices.append(Context(region.id, quote, topic))
    # Round-robin across authored topic windows so an early long topic cannot consume the budget.
    by_topic = [[item for item in choices if item.topic == topic] for topic in topics]
    balanced = []
    for index in range(max(map(len, by_topic), default=0)):
        balanced.extend(group[index] for group in by_topic if index < len(group))
        if len(balanced) >= MAX_CONTEXT:
            break
    offered = {item.region_id for item in balanced[:MAX_CONTEXT]}
    return tuple(choice for choice in choices if choice.region_id in offered)


def default_context(plan):
    return tuple(
        item.region_id
        for topic in plan.topics
        for item in [candidate for candidate in plan.candidates if candidate.topic == topic][
            :CONTEXT_PER_TOPIC
        ]
    )


def _executive(findings):
    eligible = [
        entry.fact
        for entry in findings.values()
        if entry.fact.state not in {"superseded", "withdrawn", "resolved"}
    ]
    groups = (
        [fact for fact in eligible if fact.kind.endswith("_decision") and fact.state == "active"],
        [
            fact
            for fact in eligible
            if fact.state in {"pending_condition", "conditional", "disputed", "cancelled"}
        ],
        [fact for fact in eligible if fact.kind == "action_commitment"],
        [fact for fact in eligible if fact.state == "open"],
        [fact for fact in eligible if fact.kind in {"risk", "blocker", "agreement", "discussion"}],
    )
    representatives = [group[0] for group in groups if group]
    ordered = dict.fromkeys(fact.id for fact in (*representatives, *eligible))
    return tuple(ordered)[:EXECUTIVE_LIMIT]


def _line(entry, findings):
    fact = entry.fact
    title = KIND[fact.kind]
    if fact.state is not None:
        title += " «" + STATE[fact.state] + "»"
    body = title + " — " + fact.text.strip()
    if fact.condition:
        body += " | شرط اجرا: " + fact.condition.text
    if fact.kind == "action_commitment":
        body += " | مسئول: " + (fact.owner.text if fact.owner else "نامشخص")
        body += " | موعد: " + (fact.deadline.text if fact.deadline else "نامشخص")
    related = tuple(findings[relation.target_id].fact for relation in fact.relations)
    for relation, target in zip(fact.relations, related, strict=True):
        body += " | " + RELATION[relation.type] + " «" + target.text + "»"
    refs = tuple(dict.fromkeys(ref for member in (fact, *related) for ref in member.evidence))
    return {
        "text": body,
        "kind": fact.kind,
        "state": fact.state,
        "authorship": entry.authorship,
        "original_fact_id": entry.original_fact_id,
        "provenance": "اصلاح انسانی" if entry.original_fact_id else AUTHOR[entry.authorship],
        "evidence": [ref.model_dump(mode="json") for ref in refs],
    }


def compose(plan, selected):
    permitted = {item.region_id: item for item in plan.candidates}
    if len(set(selected)) != len(selected) or not set(selected) <= permitted.keys():
        raise ValueError("Context selection contains unauthorized or repeated regions")
    aliases = set(selected)
    by_topic = {topic: [] for topic in plan.topics}
    for item in plan.candidates:
        if item.region_id in aliases:
            by_topic[item.topic].append(
                {"region_id": item.region_id, "quote": item.quote, "role": "context"}
            )
    facts = plan.findings
    return {
        "findings": {key: _line(entry, facts) for key, entry in facts.items()},
        "executive": _executive(facts),
        "details": tuple(facts),
        "topics": [
            {
                "title": title,
                "fact_ids": ids,
                "context": by_topic[topic],
            }
            for topic, (title, ids) in plan.topics.items()
            if ids or by_topic[topic]
        ],
        "decisions": tuple(key for key, e in facts.items() if e.fact.kind.endswith("_decision")),
        "actions": tuple(key for key, e in facts.items() if e.fact.kind == "action_commitment"),
        "questions": tuple(
            key
            for key, e in facts.items()
            if e.fact.kind == "open_question" and e.fact.state == "open"
        ),
        "limitations": [
            {"label": LIMITATION[item.code], "region_ids": item.region_ids}
            for item in plan.record.report.quality.abstentions
        ],
    }


def markdown(report, version, document, *, historical):
    def plain(text):
        cleaned = " ".join(text.split())
        return re.sub(r"([\\`*_{}\[\]<>#!|])", r"\\\1", cleaned)

    def number(value):
        return str(value).translate(FA_DIGITS)

    seen = {}

    def citation(ref):
        key = (ref["region_id"], ref["quote"])
        if key not in seen:
            seen[key] = len(seen) + 1
        return "〔ش " + number(seen[key]) + "〕"

    def lines(ids):
        if not ids:
            return ["مورد تأییدشده‌ای در این بخش ثبت نشده است."]
        return [
            "- "
            + plain(item["text"])
            + " ("
            + item["provenance"]
            + ") "
            + " ".join(map(citation, item["evidence"]))
            for key in ids
            if (item := document["findings"][key])
        ]

    source = report.source
    output = [
        "# " + plain(report.overview.title or "گزارش جلسه"),
        "",
        "نسخهٔ گزارش "
        + number(report.revision)
        + " · نسخهٔ متن "
        + number(source.draft_revision)
        + " · نسخهٔ ترکیب "
        + number(version.revision)
        + " · بازبینی‌شده"
        + (" · تاریخی" if historical else ""),
    ]
    if report.overview.meeting_date:
        date = report.overview.meeting_date
        output.append(
            "تاریخ جلسه: "
            + date.date.translate(FA_DIGITS)
            + (" هجری شمسی" if date.calendar == "persian" else " میلادی")
        )
    for key, label in HEADINGS:
        output.extend(("", "## " + label, ""))
        if key != "topics":
            output.extend(lines(document[key]))
            continue
        if not document["topics"]:
            output.extend(lines(()))
        for topic in document["topics"]:
            output.extend(("### " + plain(topic["title"]), "", *lines(topic["fact_ids"]), ""))
            for ref in topic["context"]:
                output.append("> گزیدهٔ متن جلسه: " + plain(ref["quote"]) + " " + citation(ref))
    if document["limitations"]:
        output.extend(("", "## محدودیت‌های باقی‌مانده", ""))
        output.extend(
            "- " + item["label"] + " · " + number(len(item["region_ids"])) + " بخش"
            for item in document["limitations"]
        )
    if seen:
        output.extend(("", "## نمایهٔ شواهد", ""))
        for (region, quote), index in seen.items():
            fence = "~" * max(3, 1 + max(map(len, re.findall(r"~+", quote)), default=0))
            output.extend(
                ("〔ش " + number(index) + "〕 " + region, "", fence + "text", quote, fence, "")
            )
    return "\n".join(output) + "\n"
