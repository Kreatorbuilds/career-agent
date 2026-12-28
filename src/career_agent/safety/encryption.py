"""Ask macOS whether a mounted disk image is encrypted."""

import plistlib
import subprocess
from collections.abc import Callable
from pathlib import Path
from xml.parsers.expat import ExpatError

TOOL = "/usr/bin/hdiutil"
TIMEOUT_SECONDS = 20


def _mounted_images() -> bytes:
    return subprocess.run(  # noqa: S603
        [TOOL, "info", "-plist"], capture_output=True, check=True, timeout=TIMEOUT_SECONDS
    ).stdout


def is_encrypted(volume: Path, read: Callable[[], bytes] = _mounted_images) -> bool:
    """True only when macOS clearly says so. Any failure or doubt counts as not encrypted."""
    try:
        images = plistlib.loads(read())["images"]
        return any(
            image.get("image-encrypted") is True
            for image in images
            for part in image.get("system-entities", [])
            if part.get("mount-point") == str(volume)
        )
    except (
        OSError, subprocess.SubprocessError, plistlib.InvalidFileException, ExpatError,
        ValueError, KeyError, TypeError, AttributeError,
    ):  # fmt: skip
        return False
