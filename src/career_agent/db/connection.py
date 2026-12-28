"""Open the private database."""

import sqlite3
from pathlib import Path
from typing import Any

from career_agent.db.files import UnsafeDatabaseFile, secure_file
from career_agent.db.migrations import upgrade

__all__ = ["Connection", "Record", "UnsafeDatabaseFile"]

Record = dict[str, Any]


class Connection:
    def __init__(self, path: Path | str):
        file = None if str(path) == ":memory:" else Path(path)
        if file:
            secure_file(file)
        self._connection = sqlite3.connect(path)
        try:
            self._connection.row_factory = sqlite3.Row
            self._connection.execute("PRAGMA foreign_keys = ON")
            upgrade(self._connection, file)
        except BaseException:
            self._connection.close()
            raise

    def close(self) -> None:
        self._connection.close()

    def _rows(self, query: str, values: tuple[object, ...] = ()) -> list[Record]:
        return [dict(row) for row in self._connection.execute(query, values)]
