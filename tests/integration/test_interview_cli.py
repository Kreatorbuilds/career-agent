"""The interview program itself."""

import subprocess
import unittest
from pathlib import Path
from unittest import mock

from career_agent.interview import cli

REPO = Path(__file__).resolve().parents[2]


class InterviewProgramTests(unittest.TestCase):
    def test_practice_mode_runs_and_discards_answers(self):
        result = subprocess.run(
            [REPO / "scripts" / "interview", "--practice"],
            input="Synthetic Agent\n\npersonal\nstop\n",
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("PRACTICE MODE", result.stdout)
        self.assertIn("Practice answers discarded", result.stdout)

    def test_program_uses_the_project_python(self):
        script = (REPO / "scripts" / "interview").read_text(encoding="utf-8")
        self.assertIn(".venv/bin/python", script)
        self.assertNotIn("exec python3", script)


class RealInterviewLocationTests(unittest.TestCase):
    """Real answers may be typed only into the owner's own Terminal window."""

    def run_real(self, *, terminal, environment):
        """The data folder is replaced, so a test can never reach the real one."""
        stream = mock.Mock(isatty=lambda: terminal)
        with (
            mock.patch.object(cli.sys, "stdin", stream),
            mock.patch.object(cli.sys, "stdout", stream),
            mock.patch.dict(cli.os.environ, environment, clear=True),
            mock.patch.object(cli, "data_dir", side_effect=cli.VolumeNotMounted("stub")) as folder,
        ):
            return cli.main([]), folder.called

    def test_real_interview_is_refused_outside_a_terminal(self):
        self.assertEqual(self.run_real(terminal=False, environment={}), (1, False))

    def test_real_interview_is_refused_inside_an_agent_or_automated_job(self):
        for name in ("CLAUDECODE", "CI"):
            with self.subTest(name=name):
                result = self.run_real(terminal=True, environment={name: "1"})
                self.assertEqual(result, (1, False))

    def test_real_interview_continues_in_a_terminal(self):
        self.assertEqual(self.run_real(terminal=True, environment={}), (1, True))


if __name__ == "__main__":
    unittest.main()
