"""Find the private database. It may live only on the mounted volume."""

import os
from collections.abc import Callable
from pathlib import Path

DEFAULT_VOLUME = Path("/Volumes/CareerAgentData")
DATABASE_NAME = "career.db"


class VolumeNotMounted(Exception):
    """The private data volume is not available."""


def private_database_path(
    volume: Path = DEFAULT_VOLUME, *, is_mounted: Callable[[Path], bool] = os.path.ismount
) -> Path:
    """Refuse a plain folder, because files saved there would not be encrypted."""
    if not is_mounted(volume):
        raise VolumeNotMounted(f"{volume} is not mounted. Open the encrypted volume first.")
    return volume / DATABASE_NAME
