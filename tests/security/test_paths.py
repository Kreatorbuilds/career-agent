"""Private data may live only on a mounted volume, never in a code folder."""

from pathlib import Path

import pytest

from career_agent import paths

REPO = Path(__file__).resolve().parents[2]


def test_default_is_the_encrypted_volume():
    assert paths.data_dir({}) == Path("/Volumes/CareerAgentData")


def test_numbered_volume_is_accepted():
    folder = "/Volumes/CareerAgentData 1"
    assert paths.data_dir({"CAREER_DATA_DIR": folder}) == Path(folder)


@pytest.mark.parametrize(
    "folder",
    [
        "/Volumes/Backup",
        "/Volumes/CareerAgentData-old",
        "/Volumes/CareerAgentData/inner",
        "/Volumes/Backup/CareerAgentData",
        "~/CareerAgentData",
    ],
)
def test_location_without_sandbox_protection_is_refused(folder):
    with pytest.raises(paths.UnsafeDataLocation, match="CareerAgentData"):
        paths.data_dir({"CAREER_DATA_DIR": folder})


@pytest.mark.parametrize("inside", [REPO, REPO / "data", REPO / "tests" / ".." / "private"])
def test_folder_inside_the_repo_is_refused(inside):
    with pytest.raises(paths.UnsafeDataLocation, match="Git"):
        paths.data_dir({"CAREER_DATA_DIR": str(inside)})


def test_link_into_the_repo_is_refused(tmp_path):
    link = tmp_path / "looks-safe"
    link.symlink_to(REPO / "docs")
    with pytest.raises(paths.UnsafeDataLocation):
        paths.data_dir({"CAREER_DATA_DIR": str(link)})


def test_folder_inside_any_other_git_repo_is_refused(tmp_path):
    (tmp_path / ".git").mkdir()
    with pytest.raises(paths.UnsafeDataLocation):
        paths.data_dir({"CAREER_DATA_DIR": str(tmp_path / "data")})


def test_relative_path_is_refused():
    with pytest.raises(paths.UnsafeDataLocation, match="full path"):
        paths.data_dir({"CAREER_DATA_DIR": "data"})


def test_plain_or_missing_folder_is_refused(tmp_path):
    for folder in (tmp_path, tmp_path / "missing"):
        with pytest.raises(paths.VolumeNotMounted):
            paths.private_database_path(folder)
    assert not (tmp_path / "missing").exists()


def test_mounted_volume_is_accepted(tmp_path):
    path = paths.private_database_path(
        tmp_path, is_mounted=lambda _: True, is_encrypted=lambda _: True
    )
    assert path == tmp_path / "career.db"
