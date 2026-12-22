"""The interview program itself."""

import subprocess
import unittest
from pathlib import Path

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


if __name__ == "__main__":
    unittest.main()
