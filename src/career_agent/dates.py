"""Read years and months from resume text."""

import re
from collections.abc import Mapping, Set

_MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
_MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"
_YEAR = r"(?:19|20)\d\d"
DATE = rf"(?:{_MONTH},?\s+{_YEAR}|(?:0?[1-9]|1[0-2])/{_YEAR}|{_YEAR}(?:-(?:0[1-9]|1[0-2])(?!\d))?)"
RANGE = re.compile(
    rf"(?<![\w$])({DATE})\s*(?:-|\u2013|\u2014|to|until)\s*({DATE}|present|current|now)(?!\w)",
    re.IGNORECASE,
)
PRESENT = "present"
_EXPIRY = re.compile(
    rf"\b(?:expir(?:es?|y|ed|ation)|until|through|valid to)\W+(?:(?:in|on|date)\W+)?({DATE})(?!\w)",
    re.IGNORECASE,
)


def as_iso(text: str) -> str:
    """Return a year, or a year and month, such as 2024 or 2024-03."""
    year = re.search(r"(?:19|20)\d\d", text)
    if not year:
        raise ValueError("no year found")
    if named := re.match(_MONTH, text, re.IGNORECASE):
        return f"{year[0]}-{_MONTHS.index(named[0][:3].lower()) + 1:02}"
    if number := re.match(r"(\d{1,2})/", text):
        return f"{year[0]}-{int(number[1]):02}"
    return text.strip()


def date_range(text: str) -> tuple[str, str | None] | None:
    """Return the first start and end date. An end of None means it is current."""
    return next(iter(ranges_in(text)), None)


def ranges_in(text: str) -> list[tuple[str, str | None]]:
    return [
        (as_iso(start), None if end.lower() in (PRESENT, "current", "now") else as_iso(end))
        for start, end in RANGE.findall(text)
    ]


def dates_in(text: str) -> set[str]:
    return {as_iso(item) for item in re.findall(rf"(?<![\w$]){DATE}(?!\w)", text, re.IGNORECASE)}


def _period_fits(table: str, start: object, end: object, quote: str) -> bool:
    """An end of None means it has not ended, so the quote must not give an end."""
    ranges = ranges_in(quote)
    single = dates_in(quote) - {day for pair in ranges for day in pair}
    if start is None and end is None:
        return all(last is None for _, last in ranges)
    if start is None:
        return end in {last for _, last in ranges} | single
    if (start, end) in ranges:
        return True
    # A training can happen on a single date. For a job or degree, one date could be either end.
    return end is None and table == "trainings_delivered" and start in single


def dates_fit(table: str, values: Mapping[str, object], quote: str) -> bool:
    """True when the quote gives every date the same meaning as the record."""
    ranges = ranges_in(quote)
    starts, ends = {first for first, _ in ranges}, {last for _, last in ranges}
    single = dates_in(quote) - starts - ends
    expiring = {as_iso(day) for day in _EXPIRY.findall(quote)}
    allowed: dict[str, Set[str | None]] = {
        "issued": (single | (starts - ends)) - expiring,
        "expires": expiring | ends,
        "completed_on": (single | ends) - expiring,
        "last_used": (single | ends) - expiring,
    }
    has_period = "start_date" in values or "end_date" in values
    return all(
        values.get(field) is None or values[field] in days for field, days in allowed.items()
    ) and (
        not has_period
        or _period_fits(table, values.get("start_date"), values.get("end_date"), quote)
    )
