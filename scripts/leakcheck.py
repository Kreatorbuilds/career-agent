"""Look for secrets and personal details in files that Git tracks or could add.

Reports the file, line, and type of each finding. It never prints the value itself.
"""

import re
import subprocess
import sys
from collections.abc import Iterable
from pathlib import Path

PATTERNS = {
    "canary": re.compile(r"CANARY-[A-Z0-9]{12}"),
    "email address": re.compile(
        r"\w[\w.+-]*@(?!example\.com\b)(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}", re.ASCII
    ),
    "phone number": re.compile(
        r"(?<![\w.-])(?:\+?1[ .-])?(?:\(\d{3}\) ?|\d{3}[ .-])\d{3}[ .-]\d{4}(?![\w-])"
    ),
    "key or token": re.compile(
        r"\b(?:sk-[\w-]{20,}|gh[pousr]_\w{30,}|github_pat_\w{30,}|AKIA[A-Z0-9]{16}|xox[abpr]-[\w-]{10,})"
    ),
    "private key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
}
PRIVATE_FILE_TYPES = {".pdf", ".doc", ".docx", ".db", ".sqlite", ".sqlite3", ".pem", ".key"}


def find_leaks(text: str) -> list[tuple[int, str]]:
    """Return the line number and type of each finding."""
    return [
        (number, name)
        for number, line in enumerate(text.splitlines(), 1)
        for name, pattern in PATTERNS.items()
        if pattern.search(line)
    ]


def scan_files(files: Iterable[Path]) -> list[str]:
    findings: list[str] = []
    for path in files:
        if path.suffix.lower() in PRIVATE_FILE_TYPES or path.name.startswith(".env"):
            findings.append(f"{path}: this type of file may hold private data")
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            findings.append(f"{path}: could not be read")
            continue
        findings.extend(f"{path}:{line}: {name}" for line, name in find_leaks(text))
    return findings


def repo_files() -> list[Path]:
    listing = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],  # noqa: S607
        capture_output=True, text=True, check=True,
    ).stdout  # fmt: skip
    return [path for name in listing.split("\0") if name and (path := Path(name)).exists()]


def main(arguments: list[str]) -> int:
    findings = scan_files([Path(item) for item in arguments] or repo_files())
    for finding in findings:
        print(finding)
    print(f"Leak check: {len(findings)} finding(s).")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
