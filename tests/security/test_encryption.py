"""Real data is saved only on a volume that macOS confirms is encrypted."""

import plistlib
import subprocess
from pathlib import Path

import pytest

from career_agent import paths
from career_agent.safety import encryption

VOLUME = Path("/Volumes/CareerAgentData")


def report(encrypted, mount_point=str(VOLUME)):
    image = {"system-entities": [{"dev-entry": "/dev/disk9"}, {"mount-point": mount_point}]}
    if encrypted is not None:
        image["image-encrypted"] = encrypted
    return lambda: plistlib.dumps({"images": [image]})


def test_encrypted_volume_is_accepted():
    assert encryption.is_encrypted(VOLUME, report(True))


@pytest.mark.parametrize(
    "read",
    [
        report(False),
        report(None),
        report("yes"),
        report(True, "/Volumes/CareerAgentData 1"),
        lambda: plistlib.dumps({"images": []}),
        lambda: plistlib.dumps([]),
        lambda: b"not a report",
    ],
)
def test_anything_unclear_counts_as_not_encrypted(read):
    assert not encryption.is_encrypted(VOLUME, read)


@pytest.mark.parametrize(
    "error", [FileNotFoundError(), subprocess.TimeoutExpired("hdiutil", 1),
              subprocess.CalledProcessError(1, "hdiutil")],
)  # fmt: skip
def test_failed_check_counts_as_not_encrypted(error):
    def read():
        raise error

    assert not encryption.is_encrypted(VOLUME, read)


def test_unencrypted_volume_is_refused_before_a_file_is_created(tmp_path):
    with pytest.raises(paths.VolumeNotEncrypted, match="encrypted"):
        paths.private_database_path(
            tmp_path, is_mounted=lambda _: True, is_encrypted=lambda _: False
        )
    assert list(tmp_path.iterdir()) == []
