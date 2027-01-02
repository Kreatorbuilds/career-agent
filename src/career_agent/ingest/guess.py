"""Guess form values from one line. The owner confirms each value."""

import re

from career_agent.dates import DATE, RANGE, as_iso, date_range
from career_agent.interview.ask import whole_or_part
from career_agent.interview.forms import TRAINING_FORMATS, Values

_LINK = re.compile(r"https?://[^\s)>\]]+")
# Not partway through a number, a fraction, or a range.
_START = r"(?<![\w.,/$<>~+\u2044\u2212\u2013\u2014-])"
_EPISODES = re.compile(
    rf"{_START}(\d{{1,4}}) (?:episodes?|sessions?|videos?|parts?)\b", re.IGNORECASE
)
_HOURS = re.compile(
    rf"{_START}(\d{{1,3}}(?:,\d{{3}})+|\d{{1,4}}(?:\.\d+)?) (?:hours?|hrs?)\b", re.IGNORECASE
)
_SEPARATORS = (r"\s*[|\u2022\u00b7\t]\s*", r"\s+[\u2013\u2014-]\s+", r"\s+at\s+", r"\s*,\s+")
_PATTERNS = {
    "roles": ("title", "employer"), "education": ("name", "issuer"),
    "certifications": ("name", "issuer"), "trainings_delivered": ("title", None),
    "learning": ("course", "provider"),
}  # fmt: skip


def _parts(text: str) -> list[str]:
    for separator in _SEPARATORS:
        parts = [part for part in re.split(separator, text) if part]
        if len(parts) > 1:
            return parts
    return [text] if text else []


def _names(table: str, text: str) -> Values:
    first, second = _PATTERNS[table]
    parts = _parts(text)
    if not parts:
        return {}
    if second is None or len(parts) == 1:
        return {first: parts[0]}
    # "Director, AI Governance, Example Co": the last part is usually the organization.
    whole = text[: text.rindex(parts[-1])].rstrip(" ,|\u2013\u2014-\u2022\u00b7\t")
    title = re.sub(r"\s+at$", "", whole)
    return {first: title, second: parts[-1]}


def _dates(table: str, text: str) -> Values:
    if table in ("roles", "education", "trainings_delivered"):
        found = date_range(text)
        return {"start_date": found[0], "end_date": found[1]} if found else {}
    single = re.search(rf"(?<![\w$]){DATE}(?!\w)", text, re.IGNORECASE)
    field = "issued" if table == "certifications" else "completed_on"
    return {field: as_iso(single[0])} if single else {}


def guess(table: str, text: str) -> Values:
    remaining = RANGE.sub("", _LINK.sub("", text))
    remaining = re.sub(rf"(?<![\w$]){DATE}(?!\w)", "", remaining, flags=re.IGNORECASE)
    if table == "learning":
        remaining = _HOURS.sub("", remaining)
    remaining = re.sub(r"\(\s*\)", "", remaining).strip(" ,|\u2013\u2014-\u2022\u00b7\t:;")
    values = {**_names(table, remaining), **_dates(table, text)}
    if link := _LINK.search(text):
        values = {**values, "link": link[0]}
    if table == "learning" and (hours := _HOURS.search(text)):
        values = {**values, "hours": whole_or_part(hours[1].replace(",", ""))}
    if table == "trainings_delivered":
        known = [name for name in TRAINING_FORMATS if name.lower() in text.lower()]
        episodes = _EPISODES.search(text)
        values = {
            **values,
            **({"format": known[0]} if known else {}),
            **({"episodes": int(episodes[1])} if episodes else {}),
        }
    return values
