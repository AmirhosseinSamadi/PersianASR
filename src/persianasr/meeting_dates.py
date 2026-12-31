"""Calendar validation for explicitly supplied meeting dates, without date conversion."""

import re
from bisect import bisect_right
from datetime import date
from typing import Literal

from pydantic import Field, model_validator

from persianasr.schemas import Contract

# Borkowski, The Persian calendar for 3000 years (1996), Tables II and III.
_BREAK_YEARS = (
    -61,
    9,
    38,
    199,
    426,
    686,
    756,
    818,
    1111,
    1181,
    1210,
    1635,
    2060,
    2097,
    2192,
    2262,
    2324,
    2394,
    2456,
    3178,
)
_MONTHS = (
    "فروردین",
    "اردیبهشت",
    "خرداد",
    "تیر",
    "مرداد",
    "شهریور",
    "مهر",
    "آبان",
    "آذر",
    "دی",
    "بهمن",
    "اسفند",
)
_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_CALENDAR_WORDS = {
    "persian": re.compile(r"(?<!\w)(?:شمسی|خورشیدی)(?!\w)"),
    "gregorian": re.compile(r"(?<!\w)میلادی(?!\w)"),
}


def _persian_leap(year: int) -> bool:
    boundary = bisect_right(_BREAK_YEARS, year)
    start, stop = _BREAK_YEARS[boundary - 1 : boundary + 1]
    offset = year - start
    if stop - year < 6:
        offset = year - stop + ((stop - start + 4) // 33) * 33
    return (offset + 1) % 33 in (1, 5, 9, 13, 17, 21, 25, 29)


class CalendarDate(Contract):
    calendar: Literal["persian", "gregorian"]
    date: str = Field(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")

    @model_validator(mode="after")
    def valid_date(self):
        if self.calendar == "gregorian":
            date.fromisoformat(self.date)
        else:
            year, month, day = map(int, self.date.split("-"))
            if not 1 <= year < _BREAK_YEARS[-1] or not 1 <= month <= 12:
                raise ValueError("Persian date outside the supported calendar range")
            days = 31 if month <= 6 else 30
            if month == 12 and not _persian_leap(year):
                days = 29
            if not 1 <= day <= days:
                raise ValueError("Invalid Persian calendar day")
        return self

    def matches_deadline(self, phrase: str) -> bool:
        """Conservatively check a normalized date against an explicit literal due phrase."""
        text = phrase.translate(_DIGITS)
        labels = {calendar for calendar, pattern in _CALENDAR_WORDS.items() if pattern.search(text)}
        if labels != {self.calendar}:
            return False
        dates = [
            (int(year), int(month), int(day))
            for year, separator, month, day in re.findall(
                r"(?<![0-9])([0-9]{4})([/\-])([0-9]{1,2})\2([0-9]{1,2})(?![0-9])", text
            )
        ]
        if self.calendar == "persian":
            months = "|".join(_MONTHS)
            dates.extend(
                (int(year), _MONTHS.index(month) + 1, int(day))
                for day, month, year in re.findall(
                    rf"(?<![0-9])([0-9]{{1,2}})\s+({months})\s+([0-9]{{4}})(?![0-9])", text
                )
            )
        return dates == [tuple(map(int, self.date.split("-")))]
