"""Suggestions come from fixed rules, and always point to the line they came from."""

from pathlib import Path

import pytest

from career_agent.ingest.candidates import find_candidates
from career_agent.ingest.documents import read_document
from career_agent.ingest.extract import Extracted

SAMPLES = Path(__file__).resolve().parents[1] / "fixtures" / "synthetic" / "documents"


def found(name, kind):
    lines = read_document(SAMPLES / name, confined=False).lines
    return [(item.kind, item.text) for item in find_candidates(kind, lines)]


def test_resume_suggestions():
    items = found("resume.md", "resume")
    assert [text for kind, text in items if kind == "role"] == [
        "Director, AI Governance, Placeholder Health, 2022-04 to present",
        "Risk Manager, Sample Financial, 2018-07 to 2022-03",
        "Risk Analyst, Example Mutual, 2015-02 to 2018-06",
    ]
    assert ("achievement", "Cut late reviews from 18 to 6 a quarter") in items
    assert ("agent", "Built a policy search pilot, an AI agent that finds policy sections") in items
    assert ("certification", "Example Risk Certificate, Example Institute, 2017-05") in items
    assert ("skills", "Control testing, Policy writing, AI governance") in items
    assert [text for kind, text in items if kind == "training"] == [
        "Risk Basics in Plain Language, a YouTube series, 6 episodes, 2021-01 to 2021-06"
    ]
    assert not any("Synthetic resume" in text for _, text in items)


def test_cover_letter_suggests_sentences_and_treats_instructions_as_text():
    assert found("cover_letter.txt", "cover letter") == [
        ("achievement", "I led a team of 7 at Placeholder Health."),
        ("achievement", "My reviews covered 120 tools."),
    ]


@pytest.mark.parametrize(
    ("kind", "quote", "expected"),
    [
        ("certificate", "Certificate of Completion: Risk Basics", ["certification"]),
        ("training record", "Risk Basics workshop, 2024-05", ["training"]),
        ("project notes", "- Wrote a policy guide", ["achievement"]),
        ("project notes", "A plain sentence", []),
        ("resume", "- Led a move from 2019 to 2021", ["achievement"]),
    ],
)
def test_other_documents(kind, quote, expected):
    line = Extracted(quote, "line 1", quote.startswith("-"))
    assert [item.kind for item in find_candidates(kind, [line])] == expected
