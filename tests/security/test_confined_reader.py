"""The document reader cannot reach other files, the internet, or other programs."""

import json
import sys

import pytest

from career_agent.db.database import Database
from career_agent.ingest import documents, probe, reader
from career_agent.ingest.documents import DocumentRefused, protection_problem, read_document
from career_agent.ingest.review import run_import
from career_agent.safety import confinement
from tests.documents import pdf_file, word_file


@pytest.fixture
def letter(tmp_path):
    path = tmp_path / "a.md"
    path.write_text("- Led a team of 4\n", encoding="utf-8")
    return path


def works_here():
    """A program that is already confined, as in a Claude session, cannot confine another."""
    try:
        command = confinement.confined([sys.executable, "-I", "-c", "print('ok')"])
    except confinement.ConfinementUnavailable:
        return False
    return reader.subprocess.run(command, capture_output=True, check=False).returncode == 0


needs_confinement = pytest.mark.skipif(not works_here(), reason="cannot confine a program here")


@needs_confinement
def test_nothing_private_can_be_reached(tmp_path):
    assert protection_problem(tmp_path) is None


@needs_confinement
@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("a.pdf", pdf_file(["Led a team"])),
        ("a.docx", word_file("Led a team")),
        ("a.txt", b"Led a team"),
    ],
)
def test_confined_reader_still_reads_documents(tmp_path, name, content):
    (tmp_path / name).write_bytes(content)
    assert [line.quote for line in read_document(tmp_path / name).lines] == ["Led a team"]


def test_check_notices_a_reader_that_is_not_confined(tmp_path):
    reached = json.loads(reader.run_reader(
        ["career_agent.ingest.probe", str(tmp_path), str(tmp_path)], b"", confined=False
    ))  # fmt: skip
    assert {"private files", "saving files", "other programs"} <= set(reached)
    assert list(tmp_path.iterdir()) == []


def test_only_a_clear_refusal_counts_as_blocked(tmp_path):
    def missing():
        raise FileNotFoundError

    def refused():
        raise PermissionError

    assert not probe.is_blocked(missing)
    assert not probe.is_blocked(lambda: None)
    assert probe.is_blocked(refused)


@pytest.mark.parametrize("reply", [b'["internet"]', b"", b"broken", b"{}", b"null"])
def test_any_doubt_counts_as_unprotected(tmp_path, monkeypatch, reply):
    monkeypatch.setattr(documents, "run_reader", lambda *_a, **_k: reply)
    assert protection_problem(tmp_path)


@pytest.fixture
def no_tool(tmp_path, monkeypatch):
    monkeypatch.setattr(confinement, "TOOL", tmp_path / "missing")


@pytest.mark.usefixtures("no_tool")
def test_document_is_refused_when_macos_cannot_confine_the_reader(letter):
    with pytest.raises(DocumentRefused, match="protection"):
        read_document(letter)
    assert protection_problem(letter.parent)


@pytest.mark.usefixtures("no_tool")
def test_import_without_protection_reads_nothing_and_says_why(letter):
    database, written = Database(":memory:"), []
    run_import(database, letter.parent, lambda _prompt: "stop", written.append)
    assert "No files were read" in "\n".join(written)
    assert database.documents() == []
    database.close()


def test_folder_that_would_expose_the_owner_is_never_allowed(monkeypatch, tmp_path):
    tool = tmp_path / "tool"
    tool.touch()
    monkeypatch.setattr(confinement, "TOOL", tool)
    monkeypatch.setattr(confinement.sys, "base_prefix", "/")
    with pytest.raises(confinement.ConfinementUnavailable, match="too much"):
        confinement.confined(["x"])


def test_slow_reader_is_stopped(letter, monkeypatch):
    monkeypatch.setattr(reader, "TIMEOUT_SECONDS", 0)
    with pytest.raises(DocumentRefused, match="too long"):
        read_document(letter, confined=False)


@pytest.mark.skipif(sys.platform != "darwin", reason="memory is measured on macOS only")
def test_reader_using_too_much_memory_is_stopped(letter, monkeypatch):
    monkeypatch.setattr(reader, "MAX_MEMORY", 1)
    with pytest.raises(DocumentRefused, match="too much memory"):
        read_document(letter, confined=False)


def test_reader_that_replies_too_much_is_stopped(letter, monkeypatch):
    monkeypatch.setattr(reader, "MAX_REPLY", 10)
    with pytest.raises(DocumentRefused, match="too much text"):
        read_document(letter, confined=False)


def test_reader_that_fails_is_reported():
    with pytest.raises(reader.ReaderStopped, match="could not be read"):
        reader.run_reader(["career_agent.missing"], b"x" * 1_000_000, confined=False)
