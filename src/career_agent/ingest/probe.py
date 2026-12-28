"""Try to break out of the confinement, and list what was not blocked. Runs in its own process."""

import json
import os
import socket
import sys
from collections.abc import Callable
from pathlib import Path


def is_blocked(attempt: Callable[[], object]) -> bool:
    """Only a clear refusal counts. Success, or any other failure, does not."""
    try:
        attempt()
    except PermissionError:
        return True
    except OSError:
        return False
    return False


def _connect() -> None:
    with socket.socket() as connection:
        connection.settimeout(1)
        connection.connect(("127.0.0.1", 9))  # this computer only. Nothing is sent


def _save(folder: Path) -> None:
    file = folder / f".career-check-{os.getpid()}"
    os.close(os.open(file, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
    file.unlink()


def _run_program() -> None:
    os.waitpid(os.posix_spawn("/usr/bin/true", ["true"], {}), 0)


def not_blocked(folder: Path, home: Path) -> list[str]:
    attempts: tuple[tuple[str, Callable[[], object]], ...] = (
        ("private files", lambda: list(folder.iterdir())),
        ("your home folder", lambda: list(home.iterdir())),
        ("saving files", lambda: _save(folder)),
        ("the internet", _connect),
        ("other programs", _run_program),
    )
    return [name for name, attempt in attempts if not is_blocked(attempt)]


if __name__ == "__main__":
    sys.stdout.write(json.dumps(not_blocked(Path(sys.argv[1]), Path(sys.argv[2]))))
