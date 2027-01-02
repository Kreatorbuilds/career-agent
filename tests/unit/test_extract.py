"""The file reader, called directly. Its separate process is tested in tests/security."""

import io
import json
from types import SimpleNamespace

import docx
import pytest

from career_agent.ingest import extract
from tests.documents import pdf_file, word_file

LONG = "Led a program that reviewed every synthetic tool used by the teams"


def quotes(content, suffix):
    return [line.quote for line in extract.extract(content, suffix)]


def test_pdf_and_word_text():
    assert quotes(pdf_file(["Led a team"], ["Page two"]), ".pdf") == ["Led a team", "Page two"]
    content = word_file("Summary", items=["Led a team"], table=["Skill", "Risk"])
    assert quotes(content, ".docx") == ["Summary", "Led a team", "Skill", "Risk"]


def test_merged_cells_are_read_once():
    document = docx.Document()
    cells = document.add_table(rows=1, cols=2).rows[0].cells
    cells[0].merge(cells[1]).text = "Risk"
    output = io.BytesIO()
    document.save(output)
    assert quotes(output.getvalue(), ".docx") == ["Risk"]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (f"- {LONG}\nExample Mutual", 1),
        (f"- {LONG}.\nExample Mutual", 2),
        (f"{LONG}\nin one year", 1),
        (f"{LONG}\nExample Mutual", 2),
        ("Alex Example\nalex@example.com", 2),
        (f"{LONG}\n- Led a team", 2),
    ],
)
def test_wrapped_lines(text, expected):
    assert len(quotes(text.encode(), ".txt")) == expected


@pytest.mark.parametrize(
    ("limit", "content", "suffix"),
    [
        ("MAX_PAGES", pdf_file(["a"], ["b"]), ".pdf"),
        ("MAX_PARTS", word_file("a"), ".docx"),
        ("MAX_CHARACTERS", b"Too long", ".txt"),
    ],
)
def test_limits(monkeypatch, limit, content, suffix):
    monkeypatch.setattr(extract, limit, 1)
    with pytest.raises(extract.Refused):
        extract.extract(content, suffix)


@pytest.mark.parametrize(
    ("content", "suffix", "key"),
    [(b"Led a team", ".txt", "lines"), (b"", ".txt", "refused"), (b"broken", ".pdf", "refused")],
)
def test_reply_is_always_json(monkeypatch, content, suffix, key):
    output = io.StringIO()
    monkeypatch.setattr(extract.sys, "argv", ["extract", suffix])
    monkeypatch.setattr(extract.sys, "stdin", SimpleNamespace(buffer=io.BytesIO(content)))
    monkeypatch.setattr(extract.sys, "stdout", output)
    assert extract.main() == 0
    assert list(json.loads(output.getvalue())) == [key]
