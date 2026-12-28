"""Private files and temporary data stay on the encrypted volume."""

from types import SimpleNamespace

import pytest

from career_agent.db import files
from career_agent.db.database import Database


def test_new_folder_is_private(tmp_path):
    files.secure_folder(tmp_path / "documents")
    assert (tmp_path / "documents").stat().st_mode & 0o777 == 0o700


def test_existing_folder_becomes_private(tmp_path):
    folder = tmp_path / "documents"
    folder.mkdir()
    folder.chmod(0o755)
    files.secure_folder(folder)
    assert folder.stat().st_mode & 0o777 == 0o700


@pytest.mark.parametrize("exists", [True, False])
def test_link_is_refused(tmp_path, exists):
    target = tmp_path / "elsewhere"
    if exists:
        target.mkdir()
    (tmp_path / "documents").symlink_to(target)
    with pytest.raises(files.UnsafeDatabaseFile, match="link"):
        files.secure_folder(tmp_path / "documents")
    assert target.exists() == exists


def test_file_in_place_of_the_folder_is_refused(tmp_path):
    (tmp_path / "documents").touch()
    with pytest.raises(OSError):  # noqa: PT011
        files.secure_folder(tmp_path / "documents")


def test_folder_on_another_disk_is_refused(tmp_path, monkeypatch):
    other = SimpleNamespace(st_dev=tmp_path.stat().st_dev + 1)
    monkeypatch.setattr(files, "_details", lambda _path: other)
    with pytest.raises(files.UnsafeDatabaseFile, match="another disk"):
        files.secure_folder(tmp_path / "documents")


def test_database_keeps_temporary_data_in_memory(tmp_path):
    database = Database(tmp_path / "synthetic.db")
    assert database._rows("PRAGMA temp_store") == [{"temp_store": 2}]
    database.close()
