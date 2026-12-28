"""AI agents and the answers about them."""

import json
import sqlite3
from collections.abc import Iterable
from datetime import date

from career_agent.db.connection import Connection, Record
from career_agent.interview.questions import AGENT_FIELDS

OVERALL_KEY = "beyond_building"
GENERALIZE_BY_DEFAULT = ("employer", "client")


class DuplicateAgent(Exception):
    """An agent with this name already exists."""


def _require_known(fields: Iterable[str]) -> None:
    """Only names on this fixed list may appear in SQL text."""
    unknown = set(fields) - set(AGENT_FIELDS)
    if unknown:
        raise ValueError(f"Unknown agent field: {', '.join(sorted(unknown))}")


class AgentRecords(Connection):
    """Every answer is saved at once, so the interview can stop at any point."""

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

    def start_check_in(self, kind: str) -> int:
        """Continue today's check-in of this kind, or start one."""
        today = date.today().isoformat()
        rows = self._rows("SELECT id FROM check_ins WHERE date = ? AND kind = ?", (today, kind))
        if rows:
            return int(rows[-1]["id"])
        with self._connection as connection:
            cursor = connection.execute(
                "INSERT INTO check_ins (date, kind) VALUES (?, ?)", (today, kind)
            )
        return int(cursor.lastrowid or 0)

    def check_in_transcript(self, check_in_id: int) -> list[tuple[str, str]]:
        (row,) = self._rows("SELECT transcript FROM check_ins WHERE id = ?", (check_in_id,))
        return [(prompt, answer) for prompt, answer in json.loads(row["transcript"])]

    def add_check_in_answer(self, check_in_id: int, prompt: str, answer: str) -> None:
        transcript = [*self.check_in_transcript(check_in_id), (prompt, answer)]
        with self._connection as connection:
            connection.execute(
                "UPDATE check_ins SET transcript = ? WHERE id = ?",
                (json.dumps(transcript, ensure_ascii=False), check_in_id),
            )

    def check_ins(self) -> list[Record]:
        return self._rows("SELECT date, note, kind, transcript FROM check_ins ORDER BY id")

    def confirm_agent_moved_on(self, agent_id: int) -> None:
        """The owner says the agent went live after the document was written."""
        with self._connection as connection:
            connection.execute("UPDATE agents SET stage_confirmed = 1 WHERE id = ?", (agent_id,))
