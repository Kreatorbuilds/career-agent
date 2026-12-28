"""Open the private database."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from career_agent.db.files import UnsafeDatabaseFile, secure_file
from career_agent.db.migrations import upgrade

__all__ = ["Connection", "Record", "UnsafeDatabaseFile"]

Record = dict[str, Any]


def _keep_temporary_data_in_memory(connection: sqlite3.Connection) -> None:
    """Otherwise a large sort could write private text to a folder outside the volume."""
    connection.execute("PRAGMA temp_store = MEMORY")
    options = {row[0] for row in connection.execute("PRAGMA compile_options")}
    if connection.execute("PRAGMA temp_store").fetchone()[0] != 2 or "TEMP_STORE=0" in options:
        raise sqlite3.NotSupportedError("This SQLite cannot keep temporary data in memory.")


class Connection:
    def __init__(self, path: Path | str):
        file = None if str(path) == ":memory:" else Path(path)
        if file:
            secure_file(file)
        self._is_saving = False
        self._connection = sqlite3.connect(path)
        try:
            self._connection.row_factory = sqlite3.Row
            self._connection.execute("PRAGMA foreign_keys = ON")
            _keep_temporary_data_in_memory(self._connection)
            upgrade(self._connection, file)
        except BaseException:
            self._connection.close()
            raise

    def close(self) -> None:
        self._connection.close()

    @contextmanager
    def saving(self) -> Iterator[sqlite3.Connection]:
        """Save every step inside together, or none of them. One block may contain another."""
        if self._is_saving:
            yield self._connection
            return
        self._is_saving = True
        try:
            with self._connection as connection:
                yield connection
        finally:
            self._is_saving = False

    def _rows(self, query: str, values: tuple[object, ...] = ()) -> list[Record]:
        return [dict(row) for row in self._connection.execute(query, values)]
