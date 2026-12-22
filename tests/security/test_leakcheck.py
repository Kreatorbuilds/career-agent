"""Planted secrets and personal details are caught. Samples are joined at run time."""

import subprocess
import sys
from pathlib import Path

import pytest

from scripts.leakcheck import find_leaks, scan_files

REPO = Path(__file__).resolve().parents[2]
PLANTED = {
    "canary": "CANARY-" + "A1B2C3D4E5F6",
    "email address": "alex.example" + "@gmail.com",
    "phone number": "(555) 555-" + "0100",
    "key or token": "sk-or-v1-" + "0123456789abcdef" * 4,
    "GitHub key": "ghp_" + "a1B2" * 9,
    "AWS key": "AKIA" + "ABCDEFGHIJKLMNOP",
    "private key": "-----BEGIN " + "OPENSSH PRIVATE KEY-----",
}


@pytest.mark.parametrize("name", PLANTED)
def test_planted_leak_is_found_without_repeating_it(tmp_path, name):
    (tmp_path / "notes.txt").write_text(f"first line\nvalue: {PLANTED[name]}\n")
    result = subprocess.run(
        [sys.executable, "-m", "scripts.leakcheck", str(tmp_path / "notes.txt")],
        cwd=REPO, capture_output=True, text=True, timeout=30, check=False,
    )  # fmt: skip
    assert result.returncode == 1
    assert "notes.txt:2" in result.stdout
    assert PLANTED[name] not in result.stdout + result.stderr


def test_safe_text_passes():
    safe = "alex@example.com 2024-03-15 version 1.2.3 sha256 " + "0123456789" * 6
    assert find_leaks(safe) == []


@pytest.mark.parametrize("name", ["resume.pdf", "letter.docx", "career.db", ".env"])
def test_private_file_types_are_refused(tmp_path, name):
    (tmp_path / name).write_bytes(b"synthetic")
    assert scan_files([tmp_path / name])


def test_unreadable_file_is_a_failure(tmp_path):
    assert scan_files([tmp_path / "missing.txt"])


def test_this_repo_is_clean():
    result = subprocess.run(
        [sys.executable, "-m", "scripts.leakcheck"],
        cwd=REPO, capture_output=True, text=True, timeout=60, check=False,
    )  # fmt: skip
    assert result.returncode == 0, result.stdout + result.stderr
