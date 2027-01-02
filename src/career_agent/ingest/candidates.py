"""Suggest career records from document lines. Uses fixed rules, not a model."""

import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from typing import Protocol

from career_agent.dates import RANGE
from career_agent.ingest.extract import MARKER

DOCUMENT_KINDS = (
    "resume", "cover letter", "certificate", "training record", "project notes", "review", "other",
)  # fmt: skip
_SECTIONS = (
    ("role", r"(?:(?:professional|work|career|relevant|other) )?(?:experience|history)|employment"
     r"(?: history)?"),
    ("education", r"education(?: and .+)?|academic background"),
    ("certification", r"(?:professional )?(?:certifications?|licen[cs]es?)(?: (?:and|&) .+)?"),
    ("skills", r"(?:(?:core|key|technical|professional) )?(?:skills|competencies|"
     r"technologies|tools)(?: (?:and|&) .+)?"),
    ("training", r"(?:training|trainings|teaching|speaking|workshops)(?: .+)?"),
    ("learning", r"(?:courses|coursework|professional development|continuing education)"),
    ("project", r"(?:(?:key|selected) )?(?:projects|achievements|accomplishments)|"
     r"ai agents(?: .+)?"),
    ("none", r"(?:professional |executive |career )?(?:summary|profile|objective)|about(?: me)?"
     r"|contact|references|interests"),
)  # fmt: skip
_AGENT = re.compile(r"\b(?:AI|virtual) (?:agents?|assistants?)\b|\bagentic\b|\bchatbots?\b", re.I)
_CERTIFICATE = re.compile(r"\bcertifi(?:cate|cation|ed)\b", re.I)
_SENTENCE = re.compile(r"[^.!?]+(?:[.!?](?!\s|$)[^.!?]*)*[.!?]?")
_CLAIM_SENTENCE = re.compile(r"^(?:I|we)\s+[a-z]+(?:ed|t|de|ew|n)\b", re.I)
_MIN_WORDS = 6
_MAX_HEADING_WORDS = 5


class SourceLine(Protocol):
    @property
    def quote(self) -> str: ...
    @property
    def item(self) -> bool: ...


@dataclass(frozen=True)
class Candidate:
    line: int  # position in the document's list of lines
    kind: str
    text: str


def plain(quote: str) -> str:
    """Remove list markers, heading marks, and line breaks. The exact quote is kept elsewhere."""
    text = MARKER.sub("", re.sub(r"^\s*#+\s*", "", quote))
    return re.sub(r"\s+", " ", text.replace("**", "")).strip()


def _section(text: str) -> str | None:
    heading = text.rstrip(":").strip()
    if len(heading.split()) > _MAX_HEADING_WORDS:
        return None
    for name, pattern in _SECTIONS:
        if re.fullmatch(pattern, heading, re.IGNORECASE):
            return name
    return None


def _letter(index: int, text: str) -> Iterator[Candidate]:
    for found in _SENTENCE.finditer(text):
        sentence = found[0].strip()
        if re.search(r"\d", sentence) or _CLAIM_SENTENCE.match(sentence):
            yield Candidate(index, "achievement", sentence)


def _in_section(section: str | None, line: SourceLine, text: str) -> str | None:
    if section in ("certification", "education", "training", "learning", "skills"):
        return section
    if not line.item and RANGE.search(text):
        return "role"
    long_enough = len(text.split()) >= _MIN_WORDS
    if line.item or (section in ("role", "project") and long_enough):
        return "achievement"
    return None


def _kind(document: str, section: str | None, line: SourceLine, text: str) -> str | None:
    if section == "none":
        return None
    if document == "certificate":
        return "certification" if _CERTIFICATE.search(text) else None
    if document == "training record":
        return "training" if line.item or re.search(r"\d", text) else None
    return _in_section(section, line, text)


def find_candidates(document: str, lines: Sequence[SourceLine]) -> list[Candidate]:
    found: list[Candidate] = []
    section: str | None = None
    for index, line in enumerate(lines):
        text = plain(line.quote)
        if not line.item and (heading := _section(text)):
            section = heading
            continue
        if document == "cover letter":
            found.extend(_letter(index, text))
        elif text and (kind := _kind(document, section, line, text)):
            found.append(Candidate(index, kind, text))
        if document != "cover letter" and section != "none" and _AGENT.search(text):
            found.append(Candidate(index, "agent", text))
    return found
