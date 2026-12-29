"""Documents are untrusted. Reading one never runs, follows, or trusts anything inside it."""

import io
import json
import zipfile

import pypdf
import pytest

from career_agent.ingest import documents
from career_agent.ingest.documents import DocumentRefused
from tests.documents import pdf_file, word_file


def read_document(path):
    return documents.read_document(path, confined=False)


@pytest.fixture
def save(tmp_path):
    def write(name, content):
        path = tmp_path / name
        path.write_bytes(content if isinstance(content, bytes) else content.encode())
        return path

    return write


def quotes(path):
    return [(line.quote, line.location) for line in read_document(path).lines]


def test_pdf_lines_keep_page_and_line(save):
    path = save("a.pdf", pdf_file(["Led a team of 4", "Cut late reviews by 30%"], ["Page two"]))
    assert quotes(path) == [
        ("Led a team of 4", "page 1, line 1"),
        ("Cut late reviews by 30%", "page 1, line 2"),
        ("Page two", "page 2, line 1"),
    ]


def test_wrapped_bullet_stays_one_quote(save):
    path = save("a.txt", "- Cut late reviews by 30%\n  (planned)\n- Led a team\n\nNext part")
    assert quotes(path) == [
        ("- Cut late reviews by 30%\n(planned)", "lines 1-2"),
        ("- Led a team", "line 3"),
        ("Next part", "line 5"),
    ]


def test_word_paragraphs_lists_and_tables_are_read(save):
    path = save("a.docx", word_file("Summary", items=["Led a team of 4"], table=["Skill", "Risk"]))
    lines = read_document(path).lines
    assert [(line.quote, line.item) for line in lines] == [
        ("Summary", False), ("Led a team of 4", True), ("Skill", False), ("Risk", False),
    ]  # fmt: skip
    assert lines[-1].location == "table 1, row 1, cell 2"


def locked_pdf():
    writer = pypdf.PdfWriter(io.BytesIO(pdf_file(["Secret"])))
    writer.encrypt("synthetic", algorithm="RC4-128")
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


def zip_bomb():
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", b"0" * (documents.MAX_UNPACKED_BYTES + 1))
    return output.getvalue()


@pytest.mark.parametrize(
    ("name", "content", "reason"),
    [
        ("a.pdf", b"%PDF-1.4 broken", "damaged"),
        ("a.pdf", b"not a pdf", "does not match"),
        ("a.pdf", locked_pdf(), "password"),
        ("a.pdf", pdf_file([]), "no selectable text"),
        ("a.pdf", pdf_file(*[["x"]] * (documents.MAX_PAGES + 1)), "pages"),
        ("a.docx", b"PK\x03\x04 broken", "damaged"),
        ("a.docx", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1", "password"),
        ("a.docx", zip_bomb(), "too large"),
        ("a.txt", b"", "no selectable text"),
        ("a.txt", b"\xff\xfe\x00bad", "plain text"),
        ("a.txt", b"x" * (documents.MAX_BYTES + 1), "too large"),
        ("a.pages", b"x", "type"),
    ],
    ids=lambda value: value if isinstance(value, str) else "file",
)
def test_unreadable_files_are_refused_with_a_reason(save, name, content, reason):
    with pytest.raises(DocumentRefused, match=reason):
        read_document(save(name, content))


def test_link_to_another_file_is_refused(save, tmp_path):
    link = tmp_path / "link.txt"
    link.symlink_to(save("a.txt", "Led a team"))
    with pytest.raises(DocumentRefused, match="link"):
        read_document(link)


@pytest.mark.parametrize("reply", [b"", b"[]", b'{"lines": [{"quote": 1}]}', b'{"lines": []}'])
def test_unexpected_reader_reply_is_refused(save, monkeypatch, reply):
    monkeypatch.setattr(documents, "run_reader", lambda *_a, **_k: reply)
    with pytest.raises(DocumentRefused):
        read_document(save("a.txt", "Led a team"))


def test_control_characters_cannot_reach_the_terminal(save):
    (line,) = read_document(save("a.txt", "Led\x1b[2J a \u202eteam")).lines
    assert line.quote == "Led[2J a team"


@pytest.mark.parametrize("bad", ["\x1b]0;x\x07", "\u202e", "\u061c"])
@pytest.mark.parametrize("place", ["quote", "location", "refused"])
def test_tampered_reader_cannot_send_terminal_codes(save, monkeypatch, bad, place):
    """The reader cleans its own text, but a tampered one would not."""
    line = {"quote": "Led a team", "location": "line 1", "item": False}
    if place == "refused":
        reply = {"refused": f"x{bad}"}
    else:
        reply = {"lines": [{**line, place: f"x{bad}"}]}
    monkeypatch.setattr(documents, "run_reader", lambda *_a, **_k: json.dumps(reply).encode())
    with pytest.raises(DocumentRefused) as error:
        read_document(save("a.txt", "Led a team"))
    assert str(error.value) == "it could not be read"
