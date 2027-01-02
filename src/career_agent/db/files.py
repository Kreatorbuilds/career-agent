"""Keep private files private."""

import os
import stat
from pathlib import Path


class UnsafeDatabaseFile(OSError):
    """A private file or folder could lead outside the private volume."""


def _details(path: Path) -> os.stat_result:
    return path.stat()


def secure_folder(path: Path) -> None:
    """Create or check a folder. Refuse links and other disks, and let only the owner open it."""
    if path.is_symlink():
        raise UnsafeDatabaseFile(f"{path} is a link, so files could be saved elsewhere.")
    path.mkdir(mode=0o700, exist_ok=True)
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        if os.fstat(descriptor).st_dev != _details(path.parent).st_dev:
            raise UnsafeDatabaseFile(f"{path} is on another disk.")
        os.fchmod(descriptor, 0o700)
        if stat.S_IMODE(os.fstat(descriptor).st_mode) != 0o700:
            raise UnsafeDatabaseFile(f"{path} could not be made private.")
    finally:
        os.close(descriptor)


def secure_file(path: Path) -> None:
    """Create or check the file. Refuse links, and let only the owner read it."""
    if path.is_symlink():
        raise UnsafeDatabaseFile(f"{path} is a link, so answers could be saved elsewhere.")
    descriptor = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        details = os.fstat(descriptor)
        if not stat.S_ISREG(details.st_mode) or details.st_nlink != 1:
            raise UnsafeDatabaseFile(f"{path} must be an ordinary file with one name.")
        os.fchmod(descriptor, 0o600)
        if stat.S_IMODE(os.fstat(descriptor).st_mode) != 0o600:
            raise UnsafeDatabaseFile(f"{path} could not be made private.")
    finally:
        os.close(descriptor)
