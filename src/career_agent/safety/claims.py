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
# Numbers written as words, and words that can continue a number, such as "3 and a half million".
_NUMBER_WORDS = frozenset(
    "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
    "sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety "
    "hundred thousand million billion trillion dozen half third quarter fifth eighth tenth".split()
)
_CONTINUES = _NUMBER_WORDS | set(
    "halves thirds quarters fifths eighths tenths hundreds thousands millions billions "
    "change some counting percent".split()
)
_JOINERS = frozenset(("and", "to", "or", "a", "an"))
_COMPARED = "<>\u2264\u2265~\u2248\u00b1"
_RANGE_BEFORE = re.compile(
    rf"(?:\d[%+\w]*\s*(?:[-\u2013\u2014]|to|or|and)|[{_COMPARED}]=?)\s*$", re.IGNORECASE
)
_MORE_AFTER = re.compile(
    r"\s*(?:and\s+)?\d|\W*(?:and\s+)?\d+\s*(?:m|mins?|minutes?)\b"
    r"|\s*/|\W*(?:a|an|per|each|every|daily|weekly|monthly)\b"
    r"|\s*(?:[-\u2013\u2014]|to\b|or\b)\s*\d(?!\d{3}\b)"
    r"|\W*and\s+(?:an?\s+|one\s+)?(?:half|third|quarter|change|some)\b",
    re.IGNORECASE,
)
# A number keeps its sign, any comparison such as "<", and accounting brackets, as in (5%).
_FIGURE = r"[$\u20ac\u00a3]?\d+(?:\.\d+)*[%\w+]*"
_WORD = re.compile(
    rf"\({_FIGURE}\)|(?:[{_COMPARED}]=?\s*)?(?:(?<![\w%.)])[-+\u2212\u2013])?{_FIGURE}"
    r"|[^\W\d_]+(?:['+#&-][^\W\d_]*)*"
)


class MissingEvidence(Exception):
    """A record needs a document quote or the owner's own words."""


def words(text: str) -> list[str]:
    plain = unicodedata.normalize("NFKC", text).replace("\u2019", "'").lower()
    found = _WORD.findall(re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", plain))
    return [re.sub(r"\s", "", word) for word in found]


def _is_number(word: str) -> bool:
    return word in _NUMBER_WORDS or any(letter.isdigit() for letter in word)


def _cuts_off_unit(last: str, after: list[str]) -> bool:
    """A statement may stop at a number only where the quote clearly starts a new thought."""
    if not after or not _is_number(last):
        return False
    if after[0] not in ("and", "while") or len(after) == 1:
        return True
    next_words = after[2:3] if after[1] in ("a", "an") else after[1:2]
    return any(word in _CONTINUES or _is_number(word) for word in next_words)


def _cuts_off_start(first: str, before: list[str]) -> bool:
    """A statement may not start partway through a range or amount, such as 5 to 10%."""
    if not _is_number(first):
        return False
    remaining = list(before)
    while remaining and remaining[-1] in _JOINERS:
        remaining = remaining[:-1]
    return bool(remaining) and _is_number(remaining[-1])


def supported_by(statement: str, quote: str) -> bool:
    """True when the statement's words appear in the quote, in order, with nothing vital dropped."""
    wanted, given = words(statement), words(quote)
    if not wanted:
        return False
    for start in range(len(given) - len(wanted) + 1):
        if given[start : start + len(wanted)] == wanted:
            after = given[start + len(wanted) :]
            if _cuts_off_unit(wanted[-1], after) or _cuts_off_start(wanted[0], given[:start]):
                return False  # the other words may be a unit, such as "million" or "a quarter"
            dropped = given[:start] + after
            return not QUALIFIERS.intersection(dropped)
    return False


def amount_supported(field: str, amount: float, quote: str) -> bool:
    """True when the quote gives this exact amount with its unit, such as 12 hours."""
    text = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", unicodedata.normalize("NFKC", quote))
    number, unit = re.escape(f"{amount:.15g}"), UNITS[field]
    start = r"(?<![\w.$/\u2044+\u2212\u2013\u2014-])"
    pattern = rf"{start}{number}[ -]?{unit}\b|\b{unit}\s*:\s*{number}(?![\w%+]|\.\d)"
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
