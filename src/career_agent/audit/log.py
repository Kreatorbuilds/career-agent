"""An activity log in which each row includes a hash of the row before it.

Editing or removing a row breaks the chain. Removing the newest rows does not, so compare the row
count with an earlier report. Record IDs and outcomes only, never career text or pay details.
"""

import hashlib
import json
import sqlite3
from datetime import UTC, datetime

START = "0" * 64

_SCHEMA = """
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    target TEXT NOT NULL,
    result TEXT NOT NULL,
    previous_hash TEXT NOT NULL,
    hash TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS audit_log_no_update BEFORE UPDATE ON audit_log
BEGIN SELECT RAISE(ABORT, 'The audit log cannot be edited'); END;
CREATE TRIGGER IF NOT EXISTS audit_log_no_delete BEFORE DELETE ON audit_log
BEGIN SELECT RAISE(ABORT, 'The audit log cannot be deleted'); END;
"""


def _digest(previous_hash: str, *values: str) -> str:
    return hashlib.sha256(json.dumps([previous_hash, *values]).encode()).hexdigest()


class AuditLog:
    def __init__(self, connection: sqlite3.Connection):
        self._connection = connection
        self._connection.executescript(_SCHEMA)

    def append(
        self, *, actor: str, action: str, target: str, result: str, at: str | None = None
    ) -> str:
        """Add a row and return its hash."""
        moment = at or datetime.now(UTC).isoformat()
        with self._connection as connection:
            connection.execute("BEGIN IMMEDIATE")
            last = connection.execute(
                "SELECT hash FROM audit_log ORDER BY id DESC LIMIT 1"
            ).fetchone()
            previous_hash = str(last[0]) if last else START
            row_hash = _digest(previous_hash, moment, actor, action, target, result)
            connection.execute(
                "INSERT INTO audit_log (at, actor, action, target, result, previous_hash, hash) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (moment, actor, action, target, result, previous_hash, row_hash),
            )
        return row_hash

    def count(self) -> int:
        return int(self._connection.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0])

    def first_invalid_row(self) -> int | None:
        """Return the ID of the first row that breaks the chain, or None if the log is intact."""
        expected = START
        rows = self._connection.execute(
            "SELECT id, at, actor, action, target, result, previous_hash, hash "
            "FROM audit_log ORDER BY id"
        )
        for row_id, at, actor, action, target, result, previous_hash, row_hash in rows:
            if previous_hash != expected or row_hash != _digest(
                previous_hash, at, actor, action, target, result
            ):
                return int(row_id)
            expected = row_hash
        return None
