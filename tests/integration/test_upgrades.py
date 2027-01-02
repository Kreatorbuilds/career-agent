"""Database upgrades keep every record and make a backup first."""

import sqlite3

import pytest

from career_agent.db import migrations
from career_agent.db.database import Database


@pytest.fixture
def path(tmp_path):
    return tmp_path / "synthetic.db"


def make_first_version(path):
    """A database as the first release left it."""
    connection = sqlite3.connect(path)
    connection.executescript(migrations.MIGRATIONS[0])
    connection.execute("INSERT INTO agents (name, stage) VALUES ('Synthetic Agent', 'pilot')")
    connection.execute("INSERT INTO check_ins (date, note) VALUES ('2030-01-02', 'A note')")
    connection.commit()
    connection.close()


def version(path):
    connection = sqlite3.connect(path)
    try:
        return connection.execute("PRAGMA user_version").fetchone()[0]
    finally:
        connection.close()


def backups(path):
    return sorted(path.parent.glob("synthetic.db.backup-*"))


def test_new_database_has_the_latest_version_and_no_backup(path):
    Database(path).close()
    assert version(path) == len(migrations.MIGRATIONS)
    assert backups(path) == []


def test_upgrade_keeps_records_and_makes_a_private_backup(path):
    make_first_version(path)
    database = Database(path)
    try:
        agent = database.agents()[0]
        assert (agent["name"], agent["stage"]) == ("Synthetic Agent", "pilot")
        assert agent["created_at"]
        assert database.check_ins()[0]["kind"] == "monthly"
    finally:
        database.close()
    (backup,) = backups(path)
    assert backup.stat().st_mode & 0o777 == 0o600
    copy = sqlite3.connect(backup)
    assert copy.execute("SELECT name FROM agents").fetchall() == [("Synthetic Agent",)]
    copy.close()


def test_opening_again_changes_nothing(path):
    make_first_version(path)
    Database(path).close()
    Database(path).close()
    assert len(backups(path)) == 1


def test_failed_upgrade_leaves_the_database_as_it_was(path, monkeypatch):
    make_first_version(path)
    broken = (*migrations.MIGRATIONS, "CREATE TABLE half (id INTEGER); SELECT * FROM missing;")
    monkeypatch.setattr(migrations, "MIGRATIONS", broken)
    with pytest.raises(sqlite3.Error):
        Database(path)
    connection = sqlite3.connect(path)
    tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master")}
    connection.close()
    assert "half" not in tables
    assert len(backups(path)) == 1


def test_database_from_a_newer_release_is_refused(path):
    connection = sqlite3.connect(path)
    connection.execute("PRAGMA user_version = 999")
    connection.close()
    with pytest.raises(migrations.NewerDatabase):
        Database(path)
