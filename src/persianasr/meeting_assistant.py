"""Local retrieval and closed-form Persian answers over a single meeting snapshot."""

import math
import re
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass

from persianasr.meeting import verify_quote
from persianasr.meeting_intelligence import Reference, Snapshot
from persianasr.meeting_reviewed_summary import AUTHOR, KIND, STATE

TOP_K = 8
MAX_EXCERPTS = 4
NORMAL = str.maketrans(
    "يىكۀةؤإأٱ۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩\u200c\u200dـ", "ییکههوااا01234567890123456789   "
)
ALIASES = {
    "ضربالاجل": "مهلت",
    "موعد": "مهلت",
    "ددلاین": "مهلت",
    "مسوول": "مسئول",
    "ریلیز": "انتشار",
    "دیپلوی": "استقرار",
    "بکاپ": "پشتیبان",
    "بک‌آپ": "پشتیبان",
    "گیتوی": "درگاه",
    "gateway": "درگاه",
    "rollback": "بازگشت",
    "رولبک": "بازگشت",
}
STOP = set(
    "از با در را و به که این آن هم یک برای شد می ها های است بود چه کدام کی چرا چطور چگونه "
    "چی چیزی گفته گفت ثبت کردند همین لطفا لطفاً بگو بیار متن شاهد بخش جمله چند آیا آیا "
    "جلسه درباره مورد نشد هست شده اند کنید من شما داریم بودیم ما تا یا روی بلاخره".split()
)
INTENT = {
    "history": r"(?<!\w)(قبلی|قبلا|پیشین|پیشتر|ابتدا|تاریخچه|لغو|جایگزین|تغییر|رد شده|رد شد)(?!\w)",
    "unreviewed": r"(?<!\w)(بازبینی نشده|تایید نشده|پیشنهاد ماشینی)(?!\w)",
    "reason": r"(?<!\w)(چرا|دلیلش?|علت|انگیزه)(?!\w)",
    "condition": r"(?<!\w)(شرطش?|مشروط|به شرط|منوط)(?!\w)",
    "owner": r"(?<!\w)(مسئولش?|مسوول|عهده|مالک|چه کسی|کی)(?!\w)",
    "deadline": r"(?<!\w)(مهلتش?|موعد|ددلاین|ضرب الاجل|ضربالاجل|چه زمانی|چه تاریخی|تا کی)(?!\w)",
    "action": r"(?<!\w)(تعهد|تعهدات|اقدام|وظیفه|کارهای پیگیری)(?!\w)",
    "open": r"(?<!\w)((?:پرسش|سوال|سؤال)(?: ها(?:یی?)?)? باز|بی پاسخ|حل نشده|بلاتکلیف)(?!\w)",
    "decision": r"(?<!\w)(تصمیم|تصمیمات|مصوبه|مصوبات|تصویب|قطعی)(?!\w)",
    "quote": r"(?<!\w)(نقل قول|عین|رونوشت|بخش متن|دقیقا چه گفت)(?!\w)",
    "topics": r"(?<!\w)(موضوع|موضوعات|محور|بحث|گفت وگو|گفتگو|جمع بندی|خلاصه|مرور)(?!\w)",
}
FILLER = STOP | set(
    "مسئول مسئولش مسئولیت مالک عهده کسی مهلت مهلتش شرطش دلیلش اقدام اقدامات تعهد تعهدات "
    "وظیفه هایش کارهای پیگیری "
    "پرسش سوال باز بی پاسخ حل بلاتکلیف تصمیم تصمیمات مصوبه مصوبات تصویب قطعی شرط مشروط "
    "منوط دلیل علت انگیزه زمانی تاریخی تایید نهایی قبول پذیرفته رد شده نشده پیشین پیشتر قبلی "
    "قبلا ابتدا تاریخچه لغو جایگزین تغییر فعلی جاری تاریخ موعد کِی کدوم همون همان اون اونجا "
    "دقیقا نقل قول بخش دقیقه ثانیه گوینده گزارش مورد بحث رونوشت محور موضوع موضوعات جمع بندی "
    "خلاصه مرور پیشنهاد ماشینی بازبینی گفتند بودند چیست وضعیت کدامند مانده ماندهاند آخر "
    "هستن".split()
)
FOLLOW = re.compile(r"^(و\s|پس\s)|\b(همان|همون|اون|آن|مهلتش|مسئولش|شرطش|دلیلش)\b")
TIME = re.compile(r"(?<!\d)(?:(\d{1,2}):)?(\d{1,3}):([0-5]\d)(?!\d)")
DECISIONS = {
    "confirmed_decision",
    "conditional_decision",
    "revised_decision",
    "cancelled_decision",
    "disputed_decision",
}
CURRENT = {"active", "pending_condition", "committed", "conditional", "open"}
HISTORICAL = {"superseded", "cancelled", "withdrawn", "resolved"}
BLOCKED = "اطلاعات کافی در منابع مجاز این جلسه پیدا نشد."
CLARIFY = "لطفاً موضوع، نام گوینده یا بازهٔ زمانی مورد نظرتان را مشخص کنید."


def normalize(text):
    normalized = unicodedata.normalize("NFKC", text).casefold().translate(NORMAL)
    return " ".join("".join(c for c in normalized if unicodedata.category(c) != "Mn").split())


def tokenize(text, *, query=False):
    raw = re.findall(r"[^\W_]+(?:[./-][a-z0-9]+)*", normalize(text))
    result = []
    for word in raw:
        word = ALIASES.get(word, word)
        if word in (FILLER if query else STOP):
            continue
        if len(word) > 5 and word.endswith(("های", "ها")):
            word = word.removesuffix("های").removesuffix("ها")
        if len(word) > 1:
            result.append(word)
    return result


def grams(word):
    return {word[i : i + 3] for i in range(len(word) - 2)}


class LexicalIndex:
    def __init__(self, rows):
        self.postings = defaultdict(dict)
        self.length = {}
        self.vocab = defaultdict(set)
        for key, text in rows:
            counts = Counter(tokenize(text))
            self.length[key] = sum(counts.values())
            for term, freq in counts.items():
                self.postings[term][key] = freq
        for term in self.postings:
            if len(term) >= 5:
                for gram in grams(term):
                    self.vocab[gram].add(term)
        self.average = max(1, sum(self.length.values()) / max(1, len(self.length)))

    def rank(self, terms, allowed=None):
        scores = defaultdict(float)
        for term in dict.fromkeys(terms):
            variants = [(term, 1.0)]
            if term not in self.postings and len(term) >= 5:
                needed = grams(term)
                hits = Counter(t for g in needed for t in self.vocab.get(g, ()))
                variants = [
                    (t, 0.52)
                    for t, count in sorted(hits.items())
                    if count / len(needed | grams(t)) >= 0.55
                ][:12]
            best = {}
            for token, weight in variants:
                docs = self.postings.get(token, {})
                idf = math.log1p((len(self.length) - len(docs) + 0.5) / (len(docs) + 0.5))
                for key, freq in docs.items():
                    if allowed is not None and key not in allowed:
                        continue
                    score = (
                        weight
                        * idf
                        * freq
                        * 2.2
                        / (freq + 1.2 * (0.25 + 0.75 * self.length[key] / self.average))
                    )
                    best[key] = max(score, best.get(key, 0))
            for key, score in best.items():
                scores[key] += score
        return sorted(scores, key=lambda key: -scores[key])


@dataclass(frozen=True)
class Meeting:
    snapshot: Snapshot
    binding: dict
    ledger: dict
    speakers: dict
    attribution: dict


@dataclass(frozen=True)
class Plan:
    kind: str
    note: str
    groups: tuple = ()
    candidates: tuple = ()
    retrieved: tuple = ()
    anchors: tuple = ()
    use_model: bool = False


def suggestions(meeting):
    values = []
    accepted = {
        entry.fact.kind for entry in meeting.ledger.values() if entry.disposition == "accepted"
    }
    if accepted & DECISIONS:
        values.append("تصمیم‌های بازبینی‌شده چه بودند؟")
    if "action_commitment" in accepted:
        values.append("مسئول و مهلت اقدام‌ها چیست؟")
    if "open_question" in accepted:
        values.append("چه پرسش‌هایی باز مانده‌اند؟")
    if meeting.speakers:
        values.append(f"گویندهٔ {next(iter(meeting.speakers.values()))['ordinal']} چه گفت؟")
    if meeting.snapshot.regions:
        values.append("نمونه‌ای از گفت‌وگوی جلسه را نشان بده.")
    return values[:4]


def identify_speaker(text, tracks):
    ordinal = re.search(r"(?<!\w)گوینده\s*([0-9]{1,3})(?![0-9])", text)
    if ordinal:
        return tuple(key for key, t in tracks.items() if t["ordinal"] == int(ordinal[1])), True
    explicit = re.search(r"گوینده\s*[«\"]([^»\"]+)", text)
    lookup = explicit[1] if explicit else text
    names = {
        key: normalize(t["label"])
        for key, t in tracks.items()
        if t.get("label") and normalize(t["label"])
    }
    matches = tuple(
        key
        for key, name in names.items()
        if re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", lookup)
    )
    return matches, bool(explicit or "گوینده" in text or matches)


def citation(meeting, region, text, *, report=None, role=None):
    verify_quote(
        Reference(region_id=region.id, quote=text, role=role or "support"), {region.id: region.text}
    )
    row = meeting.attribution.get(region.id, {})
    return {
        "region_id": region.id,
        "quote": text,
        "start": region.start,
        "end": region.end,
        "report_revision": report,
        "role": role,
        "speaker_state": row.get("state", "unknown"),
        "speaker_origin": row.get("origin"),
        "speakers": [
            {
                "id": key,
                "label": meeting.speakers[key]["label"],
                "ordinal": meeting.speakers[key]["ordinal"],
            }
            for key in row.get("speakers", [])
            if key in meeting.speakers
        ],
    }


def quote_window(text, terms):
    if len(text) <= 460:
        return text
    sentences = re.finditer(r"[^.!؟!\n]+[.!؟!\n]*", text)
    _, match = max(
        ((len(set(tokenize(part[0])) & set(terms)), part.start()) for part in sentences),
        default=(0, 0),
        key=lambda hit: hit[0],
    )
    return text[match : match + 460].strip() or text[:460]


def fact_group(meeting, entry, regions):
    fact = entry.fact
    title = KIND[fact.kind]
    if entry.disposition == "accepted":
        title += " · بازبینی‌شده · " + AUTHOR[entry.authorship]
    else:
        title += (
            " · "
            + {
                "pending": "بازبینی‌نشده",
                "rejected": "ردشده",
                "replaced": "جایگزین‌شده",
            }[entry.disposition]
        )
    fields = [("وضعیت", STATE[fact.state])] if fact.state else []
    if fact.condition:
        fields.append(("شرط", fact.condition.text))
    if fact.kind == "action_commitment":
        fields.extend(
            [
                ("مسئول", fact.owner.text if fact.owner else "ثبت نشده"),
                ("مهلت", fact.deadline.text if fact.deadline else "ثبت نشده"),
            ]
        )
    supporting = dict.fromkeys(
        ref
        for field in (fact.condition, fact.owner, fact.deadline)
        if field
        for ref in field.evidence
    )
    # Keep every attached qualifier and all explicit conflicting references.
    supporting.update(dict.fromkeys(fact.evidence))
    cites = [
        citation(
            meeting,
            regions[ref.region_id],
            ref.quote,
            report=meeting.binding["report_revision"],
            role=ref.role,
        )
        for ref in supporting
    ]
    return {
        "label": title,
        "text": fact.text,
        "fields": fields,
        "citations": cites,
        "fact_id": fact.id,
        "disposition": entry.disposition,
    }


def prepare_question(meeting, question, previous=None, index=None):
    text = normalize(question)
    intents = {kind for kind, pattern in INTENT.items() if re.search(pattern, text)}
    by_id = {r.id: r for r in meeting.snapshot.regions}
    regions = tuple(by_id.values())
    position = {r.id: i for i, r in enumerate(regions)}
    speakers, speaker_requested = identify_speaker(text, meeting.speakers)
    timestamps = [int(h or 0) * 3600 + int(m) * 60 + int(s) for h, m, s in TIME.findall(text)]
    terms = tokenize(TIME.sub(" ", text), query=True)
    if timestamps:
        terms = [
            t
            for t in terms
            if t
            not in {
                "زمان",
                "بازه",
                "ساعت",
                "بیاور",
                "بده",
                "نشان",
                "بخوان",
                "ثانیه",
                "بین",
                "عین",
                "بگو",
                "بشنوم",
                "حوالی",
                "لحظه",
                "اطراف",
                "قسمت",
                "مقطع",
            }
        ]
    if "quote" in intents:
        terms = [t for t in terms if t not in {"عین", "بیاور", "بخوان", "بده"}]
    if "open" in intents:
        terms = [t for t in terms if t not in {"هایی", "ها", "سؤال", "ماندند", "هنوز"}]
    if len(speakers) > 1 or (speaker_requested and not speakers):
        return Plan("clarify", "گوینده مشخص نیست. نام ثبت‌شده یا شمارهٔ یک گوینده را وارد کنید.")
    if len(timestamps) > 2 or (len(timestamps) == 2 and timestamps[1] <= timestamps[0]):
        return Plan("clarify", "یک زمان یا بازهٔ زمانی صعودی وارد کنید.")
    if speakers:
        label = meeting.speakers[speakers[0]].get("label")
        if label:
            terms = [t for t in terms if t not in tokenize(label)]
        terms = [t for t in terms if not t.isdigit()]
    follow = previous and FOLLOW.search(text)
    if follow and not terms and not speakers and not timestamps:
        if len(previous["anchors"]) != 1:
            return Plan("clarify", "مشخص کنید پرسش پیگیری به کدام مورد اشاره دارد.")
    else:
        follow = None
    start = timestamps[0] if timestamps else None
    end = timestamps[1] if len(timestamps) == 2 else start
    allowed = {
        r.id
        for r in regions
        if (start is None or (r.start is not None and r.end > start and r.start <= end))
        and (
            not speakers
            or (
                (row := meeting.attribution.get(r.id, {})).get("state") == "single"
                and speakers[0] in row["speakers"]
            )
        )
    }
    history = "history" in intents
    unreviewed = "unreviewed" in intents
    kind = (
        "action"
        if intents & {"owner", "deadline", "action"}
        else "question"
        if "open" in intents
        else "decision"
        if intents & {"decision", "condition", "history", "unreviewed"}
        else None
    )
    if follow and not kind:
        anchor = meeting.ledger.get(previous["anchors"][0])
        if anchor and "reason" not in intents:
            kind = (
                "action"
                if anchor.fact.kind == "action_commitment"
                else ("question" if anchor.fact.kind == "open_question" else "decision")
            )
        elif anchor:
            terms = tokenize(anchor.fact.text, query=True)
    if kind and not intents & {"reason", "quote"}:
        types = {
            "action": {"action_commitment"},
            "question": {"open_question"},
            "decision": DECISIONS
            | ({"proposal", "suggested_action"} if history or unreviewed else set()),
        }
        entries = {
            key: row
            for key, row in meeting.ledger.items()
            if row.fact.kind in types[kind]
            and (
                (
                    history
                    and (
                        row.disposition in {"rejected", "replaced"}
                        or (row.disposition == "accepted" and row.fact.state in HISTORICAL)
                    )
                )
                or (unreviewed and row.disposition == "pending")
                or (
                    not history
                    and not unreviewed
                    and row.disposition == "accepted"
                    and row.fact.state in CURRENT
                )
            )
            and ("condition" not in intents or row.fact.condition)
            and (not follow or key == previous["anchors"][0])
            and any(ref.region_id in allowed and ref.role == "support" for ref in row.fact.evidence)
            and all(
                ref.region_id in by_id and ref.quote in by_id[ref.region_id].text
                for ref in row.fact.evidence
            )
        }
        if terms and not follow:
            search = LexicalIndex(
                (
                    key,
                    " ".join(
                        (
                            row.fact.text,
                            *(
                                f.text
                                for f in (
                                    row.fact.owner,
                                    row.fact.deadline,
                                    row.fact.condition,
                                )
                                if f
                            ),
                            *(ref.quote for ref in row.fact.evidence if ref.role == "support"),
                        )
                    ),
                )
                for key, row in entries.items()
            )
            keys = search.rank(terms)[:TOP_K]
            # A broad lexical hit is not a verified answer to a specific premise.
            required = 1 if len(set(terms)) <= 2 else 2
            keys = [
                key
                for key in keys
                if sum(bool(search.rank((term,), {key})) for term in set(terms)) >= required
            ]
        else:
            keys = list(entries)[:TOP_K]
        if keys:
            groups = tuple(fact_group(meeting, entries[key], by_id) for key in keys[:MAX_EXCERPTS])
            return Plan(
                "reviewed" if not history and not unreviewed else "finding_history",
                "یافته‌های منطبق این جلسه"
                if len(keys) <= MAX_EXCERPTS
                else "نمونه‌ای از یافته‌های منطبق این جلسه",
                groups,
                retrieved=tuple(keys),
                anchors=tuple(keys[:MAX_EXCERPTS]),
            )
        if not terms:
            return Plan("insufficient", "یافته‌ای با این وضعیت در نسخهٔ جاری در دسترس نیست.")
    if not terms and not (speakers or timestamps or "topics" in intents or "quote" in intents):
        return Plan("clarify", CLARIFY)
    index = index or LexicalIndex((r.id, r.text) for r in regions)
    keys = (
        index.rank(terms, allowed)[:TOP_K]
        if terms
        else [r.id for r in regions if r.id in allowed][:TOP_K]
    )
    if len(set(terms)) >= 3:
        # A single shared word is weak evidence for a multi-term request.
        eligible = set(keys)
        coverage = Counter(key for term in set(terms) for key in index.rank([term], eligible))
        keys = [key for key in keys if coverage[key] >= 2]
    if not keys:
        return Plan("insufficient", BLOCKED)
    # Related context may explain a strong hit without repeating the entire question.
    # Never use a partial hit to establish a match or bypass time/speaker filters.
    if intents & {"topics", "reason"} and len(set(terms)) >= 3:
        anchor = keys[0]
        center = position[anchor]
        words = set(tokenize(by_id[anchor].text))
        adjacent = []
        for i in (center - 1, center + 1):
            if 0 <= i < len(regions) and regions[i].id in allowed:
                row = regions[i]
                shared = words.intersection(tokenize(row.text))
                if len(shared) >= 2 and any(
                    len(term) >= 3 and not term.isdigit() for term in shared.intersection(terms)
                ):
                    adjacent.append((len(shared), row.id))
        if adjacent:
            related = max(adjacent, key=lambda pair: pair[0])[1]
            keys = list(dict.fromkeys([anchor, related, *keys[1:]]))[:TOP_K]
    context_keys = list(keys[:6])
    for root in keys[:2]:
        i = position[root]
        for j in (i - 1, i + 1):
            if (
                0 <= j < len(regions)
                and (neighbor := regions[j].id) in allowed
                and neighbor not in context_keys
            ):
                context_keys.append(neighbor)
                break
    candidates = tuple(
        citation(meeting, by_id[k], quote_window(by_id[k].text, terms)) for k in context_keys
    )
    note = (
        "این گزیده‌ها سرنخ گفت‌وگو هستند. پیوند علّی یا نتیجهٔ قطعی از آن‌ها تأیید نشده است."
        if "reason" in intents
        else "گزیدهٔ رونوشت جلسه. وضعیت تصمیم، تعهد یا مسئولیت از این گزیده‌ها تأیید نمی‌شود."
    )
    return Plan(
        "transcript",
        note,
        candidates=candidates,
        retrieved=tuple(keys),
        use_model=bool(terms and len(candidates) > 1 and intents & {"reason", "topics"}),
    )


def answer(plan, selection=()):
    if not plan.candidates:
        return {
            "kind": plan.kind,
            "note": plan.note,
            "groups": list(plan.groups),
            "anchors": list(plan.anchors),
        }
    indices = dict.fromkeys((0, *selection)) if selection else range(min(len(plan.retrieved), 2))
    groups = [
        {
            "label": "گزیدهٔ رونوشت",
            "text": None,
            "fields": [],
            "citations": [plan.candidates[i]],
            "fact_id": None,
            "disposition": None,
        }
        for i in list(indices)[:MAX_EXCERPTS]
    ]
    return {"kind": plan.kind, "note": plan.note, "groups": groups, "anchors": []}
