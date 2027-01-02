"""The career command itself."""

import subprocess
from pathlib import Path
from unittest import mock

import pytest

from career_agent import cli
from career_agent.interview.topics import TOPICS

REPO = Path(__file__).resolve().parents[2]
COMMANDS = (
    ["interview"], ["import"], ["add"], ["edit"], ["check-in", "weekly"], ["status"],
)  # fmt: skip


@pytest.mark.parametrize(
    ("command", "typed", "expected"),
    [
        (["interview"], "Synthetic goal\nstop\n", "Saved: Synthetic goal"),
        (["interview", "--topic", "agents"], "Synthetic Agent\n\npersonal\nstop\n", "Synthetic"),
        (["check-in", "weekly"], "Synthetic work\nyes\n", "Saved as STATED"),
        (["import"], "2\nyes\nyes\n1\nyes\nno\nyes\nstop\n", "Saved as VERIFIED"),
        (["add"], "achievement\nLed a synthetic audit\n2\nno\n", "Saved as STATED"),
        (["edit"], "achievement\n1\nremove\nyes\nstop\n", "Removed"),
        (["status"], "", "achievements: none"),
    ],
    ids=lambda value: " ".join(value) if isinstance(value, list) else "",
)
def test_practice_mode_runs_and_discards_answers(command, typed, expected):
    result = subprocess.run(
        [REPO / "scripts" / "career", *command, "--practice"],
        input=typed, capture_output=True, text=True, timeout=60, check=False,
    )  # fmt: skip
    assert result.returncode == 0, result.stderr
    assert "PRACTICE MODE" in result.stdout
    assert expected in result.stdout
    assert "Practice answers discarded" in result.stdout


def test_program_uses_the_project_python():
    script = (REPO / "scripts" / "career").read_text(encoding="utf-8")
    assert ".venv/bin/python" in script
    assert "exec python3" not in script
    assert "career" in (REPO / "scripts" / "interview").read_text(encoding="utf-8")


def run_real(command, *, terminal, environment):
    """The data folder is replaced, so a test can never reach the real one."""
    stream = mock.Mock(isatty=lambda: terminal)
    with (
        mock.patch.object(cli.sys, "stdin", stream),
        mock.patch.object(cli.sys, "stdout", stream),
        mock.patch.dict(cli.os.environ, environment, clear=True),
        mock.patch.object(cli, "data_dir", side_effect=cli.VolumeNotMounted("stub")) as folder,
    ):
        return cli.main(command), folder.called


@pytest.mark.parametrize("command", COMMANDS, ids=" ".join)
class TestRealLocation:
    """Real records may be used only in the owner's own Terminal window."""

    def test_refused_outside_a_terminal(self, command):
        assert run_real(command, terminal=False, environment={}) == (1, False)

    @pytest.mark.parametrize("name", ["CLAUDECODE", "CI"])
    def test_refused_inside_an_agent_or_automated_job(self, command, name):
        assert run_real(command, terminal=True, environment={name: "1"}) == (1, False)

    def test_continues_in_a_terminal(self, command):
        assert run_real(command, terminal=True, environment={}) == (1, True)


def test_unencrypted_volume_is_refused_and_nothing_is_created(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "_in_owner_terminal", lambda: True)
    monkeypatch.setattr(cli, "data_dir", lambda: tmp_path)
    monkeypatch.setattr(
        cli, "private_database_path", mock.Mock(side_effect=cli.VolumeNotEncrypted("not encrypted"))
    )
    assert cli.main(["status"]) == 1
    assert "not encrypted" in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == []


def test_real_database_is_saved_beside_the_documents_folder(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "_in_owner_terminal", lambda: True)
    monkeypatch.setattr(cli, "data_dir", lambda: tmp_path)
    monkeypatch.setattr(cli, "private_database_path", lambda folder: folder / "synthetic.db")
    assert cli.main(["status"]) == 0
    assert (tmp_path / "documents").stat().st_mode & 0o777 == 0o700
    assert (tmp_path / "synthetic.db").exists()
    assert "Saved on the private volume" in capsys.readouterr().out


def test_every_question_group_can_be_run_alone():
    assert [name.value for name in cli.TopicName] == [topic.name for topic in TOPICS]


@pytest.mark.parametrize("command", [c for c in COMMANDS if c != ["status"]], ids=" ".join)
def test_line_editor_never_receives_a_prompt_with_several_lines(command, monkeypatch, capsys):
    """The macOS line editor scrambles one. The question is printed separately instead."""
    prompts = []

    def stop(prompt):
        prompts.append(prompt)
        return "stop"

    monkeypatch.setattr("builtins.input", stop)
    assert cli.main([*command, "--practice"]) == 0
    assert prompts == ["> "]
    assert "?\n" in capsys.readouterr().out


def test_each_choice_is_on_its_own_line(monkeypatch, capsys):
    monkeypatch.setattr("builtins.input", lambda _prompt: "stop")
    cli.main(["import", "--practice"])
    shown = capsys.readouterr().out
    assert "What is this document?\n1. resume\n2. cover letter\n3. certificate\n" in shown


def test_documents_folder_that_is_a_link_is_refused(tmp_path, monkeypatch, capsys):
    volume, elsewhere = tmp_path / "volume", tmp_path / "elsewhere"
    volume.mkdir()
    elsewhere.mkdir()
    (volume / "documents").symlink_to(elsewhere)
    monkeypatch.setattr(cli, "_in_owner_terminal", lambda: True)
    monkeypatch.setattr(cli, "data_dir", lambda: volume)
    monkeypatch.setattr(cli, "private_database_path", lambda folder: folder / "synthetic.db")
    assert cli.main(["status"]) == 1
    assert "link" in capsys.readouterr().err
    assert not (volume / "synthetic.db").exists()
