"""The document reader cannot reach other files, the internet, or other programs."""

import json
import os
import subprocess
import sys
from pathlib import Path
from unittest import mock

import pytest

from career_agent.cli import PRACTICE_DOCUMENTS
from career_agent.db.database import Database
from career_agent.ingest import documents, probe, reader
from career_agent.ingest.documents import DocumentRefused, protection_problem, read_document
from career_agent.ingest.review import run_import
from career_agent.safety import confinement
from scripts import reader_check
from scripts.reader_check import _log_result
from tests.documents import pdf_file, simple_word_file, word_file

REPO = Path(__file__).resolve().parents[2]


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
    file = tmp_path / "a.txt"
    file.write_text("Private")
    assert protection_problem(tmp_path, [file]) is None


@needs_confinement
@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("a.pdf", pdf_file(["Led a team"])),
        ("a.docx", word_file("Led a team")),
        ("a.docx", simple_word_file("Led a team")),
        ("a.txt", b"Led a team"),
    ],
)
def test_confined_reader_still_reads_documents(tmp_path, name, content):
    (tmp_path / name).write_bytes(content)
    assert [line.quote for line in read_document(tmp_path / name).lines] == ["Led a team"]


def test_check_notices_a_reader_that_is_not_confined(letter):
    reached = json.loads(reader.run_reader(
        ["career_agent.ingest.probe", str(letter), str(letter.parent), str(letter.parent)],
        b"", confined=False,
    ))  # fmt: skip
    assert {"private folders", "private files", "saving files", "other programs"} <= set(reached)
    assert list(letter.parent.iterdir()) == [letter]


def test_check_notices_a_file_that_opens_in_a_folder_that_cannot_be_listed(letter):
    letter.parent.chmod(0o300)
    try:
        reached = probe.not_blocked(letter, letter.parent, letter.parent)
    finally:
        letter.parent.chmod(0o700)
    assert "private folders" not in reached
    assert "private files" in reached


def test_check_needs_a_file_that_it_could_open(tmp_path, monkeypatch):
    monkeypatch.setattr(documents, "run_reader", lambda *_a, **_k: b"[]")
    link = tmp_path / "link.txt"
    link.symlink_to(tmp_path / "missing.txt")
    assert protection_problem(tmp_path, [link])
    (tmp_path / "a.txt").write_text("Private")
    assert protection_problem(tmp_path, [link, tmp_path / "a.txt"]) is None


def test_only_a_clear_refusal_counts_as_blocked(tmp_path):
    def missing():
        raise FileNotFoundError

    def refused():
        raise PermissionError

    assert not probe.is_blocked(missing)
    assert not probe.is_blocked(lambda: None)
    assert probe.is_blocked(refused)


@pytest.mark.parametrize(
    "reply", [b'["internet"]', b"", b"broken", b'["\\u001b[2J"]', b"{}", b"null"]
)
def test_any_doubt_counts_as_unprotected(letter, monkeypatch, reply):
    monkeypatch.setattr(documents, "run_reader", lambda *_a, **_k: reply)
    problem = protection_problem(letter.parent, [letter])
    assert problem
    assert "\x1b" not in problem


@pytest.fixture
def no_tool(tmp_path, monkeypatch):
    monkeypatch.setattr(confinement, "TOOL", tmp_path / "missing")


@pytest.mark.usefixtures("no_tool")
def test_document_is_refused_when_macos_cannot_confine_the_reader(letter):
    with pytest.raises(DocumentRefused, match="protection"):
        read_document(letter)
    assert protection_problem(letter.parent, [letter])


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


@pytest.fixture
def pretend_confined(monkeypatch, tmp_path):
    """Run the rest of the confined path where nothing can be confined, as on Linux."""
    monkeypatch.setattr(confinement, "TOOL", tmp_path / "missing")
    monkeypatch.setattr(confinement, "confined", lambda command: command)


@pytest.mark.usefixtures("pretend_confined")
def test_private_document_is_refused_when_memory_cannot_be_measured(letter, monkeypatch):
    monkeypatch.setattr(reader, "_memory_in_use", lambda _pid: None)
    with pytest.raises(DocumentRefused, match="memory use cannot be measured"):
        read_document(letter)


@pytest.mark.usefixtures("pretend_confined")
def test_reader_is_stopped_when_measuring_fails_partway(letter, monkeypatch):
    monkeypatch.setattr(reader, "_memory_in_use", lambda pid: 1 if pid == os.getpid() else None)
    monkeypatch.setattr(reader, "_FINISHING", 0)
    with pytest.raises(DocumentRefused, match="memory use cannot be measured"):
        read_document(letter)


@pytest.mark.skipif(sys.platform != "darwin", reason="memory is measured on macOS only")
@pytest.mark.usefixtures("pretend_confined")
def test_measured_document_is_still_read(letter):
    assert reader._memory_in_use(os.getpid()) > 1_000_000
    assert read_document(letter).lines


def test_measuring_failure_is_not_zero(monkeypatch):
    failing = mock.Mock()
    failing.proc_pid_rusage.return_value = -1
    monkeypatch.setattr(reader.sys, "platform", "darwin")
    monkeypatch.setattr(reader.ctypes, "CDLL", lambda _path: failing)
    assert reader._memory_in_use(1) is None


def test_every_blocked_attempt_stays_out_of_the_system_log():
    rules = [line for line in confinement._RULES.splitlines() if line.startswith("(deny")]
    assert len(rules) == 4
    assert all("(with no-log)" in rule for rule in rules)


def test_checker_keeps_the_reading_packages_inside_the_protection():
    """The owner runs it with the private volume open. It fails here, where nothing is confined."""
    result = subprocess.run(
        [REPO / "scripts" / "check_document_reader"],
        capture_output=True, text=True, timeout=60, check=False,
    )  # fmt: skip
    assert "Reading packages kept inside the protection: True" in result.stdout, result.stderr


def test_practice_documents_never_need_the_reading_packages():
    names = {path.suffix for path in PRACTICE_DOCUMENTS.rglob("*") if path.is_file()}
    assert names <= {".md", ".txt"}


@pytest.mark.parametrize(
    ("log", "result"),
    [("written", "True"), ("written hidden", "False"), ("hidden", "False"),
     ("", "could not be checked")],
)  # fmt: skip
def test_empty_log_never_counts_as_a_pass(log, result):
    assert _log_result("written", "hidden", log) == result


def test_simple_word_file_opens(tmp_path):
    (tmp_path / "a.docx").write_bytes(simple_word_file("Led a team"))
    (line,) = read_document(tmp_path / "a.docx", confined=False).lines
    assert line.quote == "Led a team"


@pytest.mark.usefixtures("pretend_confined")
@pytest.mark.parametrize(
    ("in_log", "result"), [("test message", "True"), ("nothing", "could not be checked")]
)
def test_log_check_tries_files_that_exist_and_leaves_none(tmp_path, monkeypatch, in_log, result):
    """A missing file is refused before macOS logs anything, so it would prove nothing."""
    texts = []

    def run(command, text=""):
        if text:
            assert Path(text).is_file()
        texts.append(text or command[-1])
        return mock.Mock(stdout="2\n")

    def log_during(steps):
        steps()
        assert len(texts) == 3
        return texts[0] if in_log == "test message" else ""

    monkeypatch.setattr(reader_check, "_run", run)
    monkeypatch.setattr(reader_check, "_log_during", log_during)
    assert reader_check._stays_out_of_the_log(tmp_path) == result
    assert list(tmp_path.iterdir()) == []


@pytest.mark.usefixtures("pretend_confined")
def test_log_check_gives_no_answer_when_an_attempt_is_not_blocked(tmp_path, monkeypatch):
    monkeypatch.setattr(reader_check, "_log_during", lambda steps: steps())
    assert reader_check._stays_out_of_the_log(tmp_path) == "could not be checked"
    assert list(tmp_path.iterdir()) == []


def test_log_check_attempts_both_reading_and_saving(tmp_path):
    file = tmp_path / "a"
    file.touch(mode=0o000)
    tmp_path.chmod(0o500)
    try:
        result = reader_check._run([sys.executable, "-I", "-c", reader_check._ATTEMPT], str(file))
    finally:
        tmp_path.chmod(0o700)
    assert result.stdout.strip() == "2"
