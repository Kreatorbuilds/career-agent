"""Find the private data folder. It may live only on a mounted volume, outside any Git repo."""

import os
import re
from collections.abc import Callable, Mapping
from pathlib import Path

SETTING = "CAREER_DATA_DIR"
DEFAULT_VOLUME = Path("/Volumes/CareerAgentData")
DATABASE_NAME = "career.db"
# macOS adds a number when the name is already in use. The sandbox and build guard cover both forms.
PROTECTED_VOLUME = re.compile(rf"{re.escape(str(DEFAULT_VOLUME))}(?: \d+)?")


class UnsafeDataLocation(Exception):
    """The chosen folder could expose private data."""


class VolumeNotMounted(Exception):
    """The private data volume is not available."""


def data_dir(environment: Mapping[str, str] = os.environ) -> Path:
    """Return the private data folder. Links are followed before the location is checked."""
    folder = Path(environment.get(SETTING) or DEFAULT_VOLUME).expanduser()
    if not folder.is_absolute():
        raise UnsafeDataLocation(f"{SETTING} must be a full path.")
    resolved = folder.resolve()
    for parent in (resolved, *resolved.parents):
        if (parent / ".git").exists():
            raise UnsafeDataLocation(f"{SETTING} is inside a Git repo: {parent}")
    if not PROTECTED_VOLUME.fullmatch(str(resolved)):
        raise UnsafeDataLocation(f"{SETTING} must be the volume {DEFAULT_VOLUME}, not {resolved}")
    return resolved


def private_database_path(
    volume: Path, *, is_mounted: Callable[[Path], bool] = os.path.ismount
) -> Path:
    """Refuse a plain folder, because files saved there would not be encrypted."""
    if not is_mounted(volume):
        raise VolumeNotMounted(f"{volume} is not mounted. Open the encrypted volume first.")
    return volume / DATABASE_NAME
