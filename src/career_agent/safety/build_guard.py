"""Run a command only while the private data volume is not mounted.

The guard checks whether each location exists. It never opens or lists the data. A location that
cannot be checked counts as present. This file must also run on older versions of Python, because
it starts before the project's own Python is installed.
"""

from __future__ import annotations

import argparse
import fnmatch
import os
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

REFUSED = 3
COMMAND_NOT_STARTED = 127


def pattern_exists(pattern: str) -> bool:
    """Match the last part of the path, such as CareerAgentData*, against its parent folder."""
    path = Path(pattern).expanduser()
    try:
        names = os.listdir(path.parent)  # noqa: PTH208
    except FileNotFoundError:
        return False
    return any(fnmatch.fnmatchcase(name.lower(), path.name.lower()) for name in names)


def location_exists(location: str) -> bool:
    path = Path(location).expanduser()
    try:
        os.lstat(path)
    except (FileNotFoundError, NotADirectoryError):
        return False
    except PermissionError:  # The sandbox blocks the folder itself, so look for its name.
        return path.name.lower() in {name.lower() for name in os.listdir(path.parent)}  # noqa: PTH208
    return True


def refusal_reason(locations: Sequence[str], patterns: Sequence[str]) -> str | None:
    if not locations and not patterns:
        return "No data location is configured, so the check cannot run."
    try:
        present = any(map(location_exists, locations)) or any(map(pattern_exists, patterns))
    except OSError as error:
        return f"A private data location could not be checked: {error.strerror}."
    if present:
        return "The private data volume or folder is present. Eject it, then try again."
    return None


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-location", action="append", default=[])
    parser.add_argument("--data-pattern", action="append", default=[])
    parser.add_argument("command", nargs="+")
    options = parser.parse_args(arguments)

    reason = refusal_reason(options.data_location, options.data_pattern)
    if reason:
        print(f"Build refused. {reason}", file=sys.stderr)
        return REFUSED
    try:
        # The command comes from the person or script that started the guard.
        return subprocess.run(options.command, check=False).returncode  # noqa: S603
    except OSError as error:
        print(f"Could not start the command: {error}", file=sys.stderr)
        return COMMAND_NOT_STARTED


if __name__ == "__main__":
    sys.exit(main())
