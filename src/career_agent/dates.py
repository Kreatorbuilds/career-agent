"""Read years and months from resume text."""

import re

_MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
_MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"
_YEAR = r"(?:19|20)\d\d"
DATE = rf"(?:{_MONTH},?\s+{_YEAR}|(?:0?[1-9]|1[0-2])/{_YEAR}|{_YEAR}(?:-(?:0[1-9]|1[0-2])(?!\d))?)"
RANGE = re.compile(
    rf"(?<![\w$])({DATE})\s*(?:-|\u2013|\u2014|to|until)\s*({DATE}|present|current|now)(?!\w)",
    re.IGNORECASE,
)
PRESENT = "present"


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
    found = RANGE.search(text)
    if not found:
        return None
    end = found[2].lower()
    return as_iso(found[1]), None if end in (PRESENT, "current", "now") else as_iso(found[2])


def dates_in(text: str) -> set[str]:
    return {as_iso(item) for item in re.findall(rf"(?<![\w$]){DATE}(?!\w)", text, re.IGNORECASE)}
