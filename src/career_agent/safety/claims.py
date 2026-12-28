"""Decide whether a quote proves a statement. Uses fixed rules, not a model."""

import re
import unicodedata

VERIFIED, STATED = "VERIFIED", "STATED"

# If the quote has one of these and the statement drops it, the meaning may have changed.
QUALIFIERS = frozenset(
    "not no never without nearly almost about approximately around roughly estimated expected "
    "projected planned proposed potential help helped helping assist assisted assisting support "
    "supported supporting contribute contributed contributing participate participated part "
    "attempted tried pilot prototype draft target goal should could would may might former "
    "co-led under over up less more least most if unless until only "
    "failed lost intended plan plans "
    "aim aimed hope hoped".split()
)
_STAGES = (
    ("prototype", r"prototypes?|proof[ -]of[ -]concept|poc"),
    ("pilot", r"pilot(?:s|ed|ing)?|beta|trial(?:s|ed|ing)?"),
)
# The words that must come with each amount.
UNITS = {
    "episodes": r"(?:episodes?|sessions?|videos?|parts?)",
    "hours": r"(?:hours?|hrs?)",
}
_RANGE_BEFORE = re.compile(r"\d\s*(?:[-\u2013\u2014]|to|or|and)\s*$", re.IGNORECASE)
_MORE_AFTER = re.compile(
    r"\s*(?:and\s+)?\d|\W*(?:and\s+)?\d+\s*(?:m|mins?|minutes?)\b"
    r"|\s*/|\W*(?:a|an|per|each|every|daily|weekly|monthly)\b",
    re.IGNORECASE,
)
_WORD = re.compile(
    r"(?:(?<!\S)[-\u2212])?[$\u20ac\u00a3]?\d+(?:\.\d+)*[%\w]*|[^\W\d_]+(?:['+#&-][^\W\d_]*)*"
)


class MissingEvidence(Exception):
    """A record needs a document quote or the owner's own words."""


def words(text: str) -> list[str]:
    plain = unicodedata.normalize("NFKC", text).replace("\u2019", "'").lower()
    return _WORD.findall(re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", plain))


def _has_digit(word: str) -> bool:
    return any(letter.isdigit() for letter in word)


def _cuts_off_unit(last: str, after: list[str]) -> bool:
    """A statement may stop at a number only where the quote clearly starts a new thought."""
    if not after or not _has_digit(last):
        return False
    new_thought = after[0] in ("and", "while") and not any(map(_has_digit, after[1:2]))
    return not new_thought


def supported_by(statement: str, quote: str) -> bool:
    """True when the statement's words appear in the quote, in order, with nothing vital dropped."""
    wanted, given = words(statement), words(quote)
    if not wanted:
        return False
    for start in range(len(given) - len(wanted) + 1):
        if given[start : start + len(wanted)] == wanted:
            after = given[start + len(wanted) :]
            if _cuts_off_unit(wanted[-1], after):
                return False  # the next words may be a unit, such as "million" or "a quarter"
            dropped = given[:start] + after
            return not QUALIFIERS.intersection(dropped)
    return False


def amount_supported(field: str, amount: float, quote: str) -> bool:
    """True when the quote gives this exact amount with its unit, such as 12 hours."""
    text = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", unicodedata.normalize("NFKC", quote))
    number, unit = re.escape(f"{amount:.15g}"), UNITS[field]
    pattern = rf"(?<![\w.$]){number}[ -]?{unit}\b|\b{unit}\s*:\s*{number}(?![\w%]|\.\d)"
    exact = any(
        not _RANGE_BEFORE.search(text[: found.start()]) and not _MORE_AFTER.match(text, found.end())
        for found in re.finditer(pattern, text, re.IGNORECASE)
    )
    return exact and not QUALIFIERS.intersection(words(quote))


def stage_in(text: str) -> str | None:
    """Return the early stage that a document gives an agent, if any."""
    for stage, pattern in _STAGES:
        if re.search(rf"\b(?:{pattern})\b", text, re.IGNORECASE):
            return stage
    return None
