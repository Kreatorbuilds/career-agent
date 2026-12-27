"""The build refuses to run while the private data volume is mounted.

A temporary folder stands in for the volume. These tests never touch the real location.
"""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from career_agent.safety import build_guard

REPO = Path(__file__).resolve().parents[2]


class BuildGuardTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.volume = self.root / "SyntheticVolume"
        self.marker = self.root / "build-ran"

    def run_build(self, *locations, option="--data-location"):
        """Run a stand-in build command that creates a marker file."""
        options = [part for item in locations for part in (option, str(item))]
        build = [sys.executable, "-c", f"open({str(self.marker)!r}, 'w').close()"]
        return subprocess.run(
            [sys.executable, "-m", "career_agent.safety.build_guard", *options, "--", *build],
            cwd=REPO,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )

    def assert_refused(self, result, reason):
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(reason, result.stderr.lower())
        self.assertFalse(self.marker.exists(), "the build command ran")

    def test_build_is_refused_while_the_volume_is_mounted(self):
        self.volume.mkdir()
        self.assert_refused(self.run_build(self.volume), "eject")

    def test_build_is_refused_when_macos_adds_a_number_to_the_name(self):
        (self.root / "SyntheticVolume 1").mkdir()
        result = self.run_build(f"{self.volume}*", option="--data-pattern")
        self.assert_refused(result, "eject")

    def test_brackets_in_a_folder_name_are_taken_literally(self):
        folder = self.root / "Private[1]"
        folder.mkdir()
        self.assert_refused(self.run_build(folder), "eject")

    def test_a_link_that_leads_nowhere_still_counts(self):
        self.volume.symlink_to(self.root / "absent")
        self.assert_refused(self.run_build(self.volume), "eject")

    def test_a_blocked_folder_is_found_by_name(self):
        """The sandbox blocks the folder itself, so the guard looks for its name."""
        self.volume.mkdir()
        for folder, expected in ((self.volume, True), (self.root / "absent", False)):
            with mock.patch.object(build_guard.os, "lstat", side_effect=PermissionError):
                self.assertEqual(build_guard.location_exists(str(folder)), expected)

    def test_build_is_refused_when_a_location_cannot_be_checked(self):
        with (
            mock.patch.object(build_guard.os, "lstat", side_effect=PermissionError),
            mock.patch.object(build_guard.os, "listdir", side_effect=PermissionError),
        ):
            self.assertIsNotNone(build_guard.refusal_reason([str(self.volume)], []))
            self.assertIsNotNone(build_guard.refusal_reason([], [f"{self.volume}*"]))

    @unittest.skipUnless(Path("/usr/bin/python3").exists(), "no system Python")
    def test_guard_starts_with_the_system_python(self):
        """The guard runs before the project's own Python is installed."""
        result = subprocess.run(
            ["/usr/bin/python3", "-m", "career_agent.safety.build_guard", "--help"],
            cwd=REPO, env={**os.environ, "PYTHONPATH": "src", "PYTHONDONTWRITEBYTECODE": "1"},
            capture_output=True, text=True, timeout=30, check=False,
        )  # fmt: skip
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_build_is_refused_when_any_location_exists(self):
        self.volume.mkdir()
        self.assert_refused(self.run_build(self.root / "absent", self.volume), "eject")

    def test_build_is_refused_when_no_location_is_configured(self):
        self.assert_refused(self.run_build(), "no data location")

    def test_build_runs_when_the_volume_is_ejected(self):
        result = self.run_build(self.volume)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.marker.exists())

    def test_a_failing_build_command_reports_its_own_failure(self):
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "career_agent.safety.build_guard",
                "--data-location",
                str(self.volume),
                "--",
                sys.executable,
                "-c",
                "raise SystemExit(7)",
            ],
            cwd=REPO,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(result.returncode, 7, result.stderr)


if __name__ == "__main__":
    unittest.main()
