"""Run a Python program that can reach nothing except its own program files.

Uses the confinement tool built into macOS. Apple calls it deprecated, so callers must refuse to
continue when it is missing or does not work.
"""

import sys
from pathlib import Path

TOOL = Path("/usr/bin/sandbox-exec")
# Later rules win. The base rules from macOS let a program start, and the last lines close the gaps
# they leave: system services, the system log, and crash files, which could hold document text.
# macOS logs each blocked attempt with its file name, which could also hold text, so that is off.
_RULES = """(version 1)
(deny default (with no-log))
(import "system.sb")
(allow file-read-metadata)
(allow process-exec* (literal (param "PYTHON")))
(allow file-read* file-map-executable
    (subpath (param "BASE")) (subpath (param "PACKAGES")) (subpath (param "CODE")))
(deny network* (with no-log))
(deny mach-lookup (with no-log))
(deny file-write* (require-not (literal "/dev/null")) (with no-log))
"""


class ConfinementUnavailable(Exception):
    """The program cannot be confined, so it must not run."""


def _allowed_folders() -> dict[str, Path]:
    folders = {
        "BASE": Path(sys.base_prefix),
        "PACKAGES": Path(sys.prefix),
        "CODE": Path(__file__).parents[2],
    }
    return {name: folder.resolve() for name, folder in folders.items()}


def confined(command: list[str]) -> list[str]:
    """Return the command that runs a Python program confined."""
    if not TOOL.is_file():
        raise ConfinementUnavailable("the macOS confinement tool is missing")
    folders = _allowed_folders()
    home = Path.home().resolve()
    if any(folder in (home, *home.parents) for folder in folders.values()):
        raise ConfinementUnavailable("Python is installed where it would expose too much")
    settings = {"PYTHON": Path(sys.executable).resolve(), **folders}
    options = [text for name, path in settings.items() for text in ("-D", f"{name}={path}")]
    return [str(TOOL), *options, "-p", _RULES, *command]
