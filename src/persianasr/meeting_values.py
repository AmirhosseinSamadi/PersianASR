"""Resolve compact value references against the owned, immutable source region."""

import re
from dataclasses import dataclass

from persianasr.meeting_adapter import AdaptationError

_NAME = r"[^\W\d_]+(?:[ ‌-][^\W\d_]+){0,3}"
_SELF = re.compile(rf"(?:^|[.؛!?؟\n])\s*من[،,]\s*(?P<value>{_NAME})[،,]")
_SPEAKER = re.compile(rf"^\s*گوینده\s*:\s*(?P<value>{_NAME})\s*\|")
_FIRST_PERSON = re.compile(
    r"می[‌ ]?(?:فرستم|دهم|کنم|برم|آورم|گیرم|نویسم|سازم|گذارم|خوانم|بررسی کنم)|"
    r"متعهد می[‌ ]?شوم|قول می[‌ ]?دهم"
)
_DEADLINE = re.compile(
    r"\bتا\s+(?:(?:پایان|ظهر|عصر)\s+)?(?:"
    r"شنبه|یک[‌ ]?شنبه|دو[‌ ]?شنبه|سه[‌ ]?شنبه|چهار[‌ ]?شنبه|پنج[‌ ]?شنبه|جمعه|"
    r"فردا|امشب|امروز|آخر هفته|پایان هفته|پایان ماه|"
    r"(?:ساعت\s+)?[\d۰-۹٠-٩]+(?:[/:][\d۰-۹٠-٩]+){0,2}"
    r"(?:\s+(?:ظهر|عصر|صبح|شب))?)(?![\w‌])"
)
_BREAK = re.compile(r"[.؛!?؟\n]")


@dataclass(frozen=True)
class ValueSpan:
    slot: int
    role: str
    start: int
    end: int

    def text(self, authorized):
        return authorized[self.slot].text[self.start : self.end]


def build(authorized, owned):
    values = {}
    for slot in sorted(owned):
        text = authorized[slot].text
        owners = [
            match.span("value")
            for pattern in (_SELF, _SPEAKER)
            for match in pattern.finditer(text)
            if _FIRST_PERSON.search(_BREAK.split(text[match.end() :], maxsplit=1)[0])
        ]
        deadlines = []
        for match in _DEADLINE.finditer(text):
            before = _BREAK.split(text[: match.start()])[-1]
            after = _BREAK.split(text[match.end() :], maxsplit=1)[0]
            if _FIRST_PERSON.search(before + after):
                deadlines.append(match.span())
        for role, spans in (("o", owners), ("d", deadlines)):
            for start, end in spans:
                values[len(values) + 1] = ValueSpan(slot, role, start, end)
    return values


def display(values, authorized):
    return [
        [reference, span.slot, span.role, span.text(authorized)]
        for reference, span in values.items()
    ]


def resolve(value, role, slot, quote, authorized, values, *, allow_implicit=False):
    """A selected primary quote must contain exactly one eligible literal value."""
    source = authorized[slot].text
    start = source.find(quote)
    unique = start >= 0 and source.find(quote, start + 1) == -1
    eligible = {
        ref: span.text(authorized)
        for ref, span in values.items()
        if unique
        and span.slot == slot
        and span.role == role
        and start <= span.start < span.end <= start + len(quote)
    }
    if value is not None:
        if len(eligible) != 1 or value not in eligible:
            raise AdaptationError(
                "invalid_evidence", "Value span is out of scope, unsupported, or ambiguous"
            )
        return eligible[value]
    if allow_implicit and len(eligible) == 1:
        return next(iter(eligible.values()))
    return None
