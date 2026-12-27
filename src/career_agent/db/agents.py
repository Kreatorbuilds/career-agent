"""The private agents database."""

import json
import os
import sqlite3
import stat
from collections.abc import Iterable
from datetime import date
from pathlib import Path
from typing import Any

from career_agent.interview.questions import AGENT_FIELDS

OVERALL_KEY = "beyond_building"
GENERALIZE_BY_DEFAULT = ("employer", "client")

_SCHEMA = f"""
CREATE TABLE IF NOT EXISTS agents (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    {
    ", ".join(
        f"{field} {'INTEGER' if field == 'estimate_approved' else 'TEXT'}" for field in AGENT_FIELDS
    )
}
);
CREATE TABLE IF NOT EXISTS progress (
    agent_id INTEGER NOT NULL REFERENCES agents(id),
    field TEXT NOT NULL,
    PRIMARY KEY (agent_id, field)
);
CREATE TABLE IF NOT EXISTS agent_history (
    id INTEGER PRIMARY KEY,
    agent_id INTEGER NOT NULL REFERENCES agents(id),
    saved_on TEXT NOT NULL,
    record TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS overall_answers (question TEXT PRIMARY KEY, answer TEXT);
CREATE TABLE IF NOT EXISTS check_ins (id INTEGER PRIMARY KEY, date TEXT NOT NULL, note TEXT);
"""


Record = dict[str, Any]


class DuplicateAgent(Exception):
    """An agent with this name already exists."""


class UnsafeDatabaseFile(OSError):
    """The database file could lead outside the private folder."""


def _secure_file(path: Path | str) -> None:
    """Create or check the file. Refuse links, and let only the owner read it."""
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


def _require_known(fields: Iterable[str]) -> None:
    """Only names on this fixed list may appear in SQL text."""
    unknown = set(fields) - set(AGENT_FIELDS)
    if unknown:
        raise ValueError(f"Unknown agent field: {', '.join(sorted(unknown))}")


class Database:
    """Every answer is saved at once, so the interview can stop at any point."""

    def __init__(self, path: Path | str):
        if str(path) != ":memory:":
            if Path(path).is_symlink():
                raise UnsafeDatabaseFile(f"{path} is a link, so answers could be saved elsewhere.")
            _secure_file(path)
        self._connection = sqlite3.connect(path)
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA foreign_keys = ON")
        self._connection.executescript(_SCHEMA)

    def close(self) -> None:
        self._connection.close()

    def _rows(self, query: str, values: tuple[object, ...] = ()) -> list[Record]:
        return [dict(row) for row in self._connection.execute(query, values)]

    def add_agent(self, name: str) -> int:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("An agent needs a name.")
        try:
            with self._connection as connection:
                cursor = connection.execute("INSERT INTO agents (name) VALUES (?)", (clean_name,))
        except sqlite3.IntegrityError as error:
            raise DuplicateAgent(f"{clean_name} is already recorded.") from error
        return int(cursor.lastrowid or 0)

    def agents(self) -> list[Record]:
        return self._rows("SELECT * FROM agents ORDER BY id")

    def agent(self, agent_id: int) -> Record:
        rows = self._rows("SELECT * FROM agents WHERE id = ?", (agent_id,))
        if not rows:
            raise KeyError(f"No agent with ID {agent_id}")
        return rows[0]

    def completed(self, agent_id: int) -> set[str]:
        rows = self._rows("SELECT field FROM progress WHERE agent_id = ?", (agent_id,))
        return {row["field"] for row in rows}

    def save_answer(self, agent_id: int, field: str, value: str | int | None) -> None:
        """Save an answer. None records that the owner skipped the question."""
        _require_known((field,))
        with self._connection as connection:
            statement = f"UPDATE agents SET {field} = ? WHERE id = ?"  # noqa: S608  # nosec B608
            connection.execute(statement, (value, agent_id))
            connection.execute(
                "INSERT OR IGNORE INTO progress (agent_id, field) VALUES (?, ?)", (agent_id, field)
            )
            connection.execute(
                "UPDATE agents SET confidentiality = 'generalize' WHERE id = ? "
                "AND confidentiality IS NULL AND context IN (?, ?)",
                (agent_id, *GENERALIZE_BY_DEFAULT),
            )

    def clear_answer(self, agent_id: int, field: str) -> None:
        _require_known((field,))
        with self._connection as connection:
            statement = f"UPDATE agents SET {field} = NULL WHERE id = ?"  # noqa: S608  # nosec B608
            connection.execute(statement, (agent_id,))
            connection.execute(
                "DELETE FROM progress WHERE agent_id = ? AND field = ?", (agent_id, field)
            )

    def reopen(self, agent_id: int, fields: tuple[str, ...]) -> None:
        """Ask these fields again. Old evidence must not carry over to a new result."""
        _require_known(fields)
        record = json.dumps(self.agent(agent_id))
        cleared = ", ".join(f"{field} = NULL" for field in fields)
        with self._connection as connection:
            connection.execute(
                "INSERT INTO agent_history (agent_id, saved_on, record) VALUES (?, ?, ?)",
                (agent_id, date.today().isoformat(), record),
            )
            statement = f"UPDATE agents SET {cleared} WHERE id = ?"  # noqa: S608  # nosec B608
            connection.execute(statement, (agent_id,))
            connection.executemany(
                "DELETE FROM progress WHERE agent_id = ? AND field = ?",
                [(agent_id, field) for field in fields],
            )

    def history(self, agent_id: int) -> list[Record]:
        rows = self._rows(
            "SELECT record FROM agent_history WHERE agent_id = ? ORDER BY id", (agent_id,)
        )
        return [json.loads(row["record"]) for row in rows]

    def overall_answer(self) -> str | None:
        rows = self._rows("SELECT answer FROM overall_answers WHERE question = ?", (OVERALL_KEY,))
        return rows[0]["answer"] if rows else None

    def save_overall_answer(self, answer: str) -> None:
        with self._connection as connection:
            connection.execute(
                "INSERT OR REPLACE INTO overall_answers (question, answer) VALUES (?, ?)",
                (OVERALL_KEY, answer),
            )

    def add_check_in(self, note: str) -> None:
        with self._connection as connection:
            connection.execute(
                "INSERT INTO check_ins (date, note) VALUES (?, ?)", (date.today().isoformat(), note)
            )

    def check_ins(self) -> list[Record]:
        return self._rows("SELECT date, note FROM check_ins ORDER BY id")
