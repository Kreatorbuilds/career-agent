"""Suggestions found in documents, waiting for the owner's decision."""

import json
from collections.abc import Iterable

from career_agent.db.career import CareerRecords
from career_agent.db.connection import Record
from career_agent.safety.claims import words

# Table, record ID, and whether this suggestion created the record. A removed record has no ID.
Saved = tuple[str, int, bool]

_SELECT = (
    "SELECT c.*, s.quote, s.location, s.document_id, d.name AS document, d.checked "
    "FROM candidates AS c JOIN evidence_spans AS s ON s.id = c.span_id "
    "JOIN source_documents AS d ON d.id = s.document_id "
)


class SuggestionRecords(CareerRecords):
    def waiting(self) -> list[Record]:
        return self._rows(f"{_SELECT} WHERE c.status = 'waiting' ORDER BY c.span_id, c.id")

    def close_candidate(
        self, candidate_id: int, saved: Iterable[Saved], *, repeat_of: int | None = None
    ) -> None:
        """Mark a suggestion as accepted, or as skipped when nothing was saved."""
        records = list(saved)
        with self.saving() as connection:
            connection.execute(
                "UPDATE candidates SET status = ?, records = ?, repeat_of = ? WHERE id = ?",
                (
                    "accepted" if records else "skipped",
                    json.dumps(records),
                    repeat_of,
                    candidate_id,
                ),
            )

    def role_for(self, candidate: Record) -> int | None:
        """Return the closest accepted role above this line in the same document."""
        rows = self._rows(
            f"{_SELECT} WHERE c.kind = 'role' AND s.document_id = ? AND c.span_id < ? "
            "ORDER BY c.span_id DESC LIMIT 1",
            (candidate["document_id"], candidate["span_id"]),
        )
        saved = json.loads(rows[0]["records"]) if rows else []
        return int(saved[0][1]) if saved and self._exists("roles", saved[0][1]) else None

    def _exists(self, table: str, record_id: int | None) -> bool:
        if table != "agents":
            return any(row["id"] == record_id for row in self.records(table))
        return bool(self._rows("SELECT 1 FROM agents WHERE id = ?", (record_id,)))

    def repeat_earlier_decision(self, candidate: Record) -> bool:
        """Apply the owner's decision on the same words in the same job. False means ask.

        A decision no longer counts if the owner has edited the record since.
        """
        role_id = self.role_for(candidate)
        for earlier in self._rows(
            f"{_SELECT} WHERE c.kind = ? AND c.status != 'waiting' "
            "AND NOT c.outdated ORDER BY c.id",
            (candidate["kind"],),
        ):
            if words(earlier["text"]) != words(candidate["text"]):
                continue
            if candidate["kind"] == "achievement" and self.role_for(earlier) != role_id:
                continue
            saved = [(table, record_id) for table, record_id, _ in json.loads(earlier["records"])]
            if not all(self._exists(table, record_id) for table, record_id in saved):
                continue  # the owner removed it later, so ask again
            with self.saving():
                for table, record_id in saved:
                    self._repeat(table, record_id, candidate["span_id"])
                self.close_candidate(
                    candidate["id"],
                    [(table, record_id, False) for table, record_id in saved],
                    repeat_of=earlier["id"],
                )
            return True
        return False

    def _repeat(self, table: str, record_id: int, span_id: int) -> None:
        if table == "agents":
            self.link_agent_to_quote(record_id, span_id)
        else:
            self.add_evidence(table, record_id, span_id)

    def reopen_candidate(self, candidate_id: int) -> None:
        """Undo a decision, what it added, and every decision that relied on it."""
        (row,) = self._rows("SELECT * FROM candidates WHERE id = ?", (candidate_id,))
        with self.saving():
            self._set_waiting(candidate_id)
            for copy in self._rows("SELECT id FROM candidates WHERE repeat_of = ?", (row["id"],)):
                self.reopen_candidate(copy["id"])
            for table, record_id, created in json.loads(row["records"]):
                if record_id is None:
                    continue
                if created:
                    for other in self._candidates_with(table, record_id):
                        self.reopen_candidate(other)
                    self._delete_record(table, record_id)
                else:
                    self._unlink(table, record_id, row["span_id"])

    def _set_waiting(self, candidate_id: int) -> None:
        self._connection.execute(
            "UPDATE candidates SET status = 'waiting', records = '[]', repeat_of = NULL, "
            "outdated = 0 WHERE id = ?",
            (candidate_id,),
        )

    def _candidates_with(self, table: str, record_id: int) -> list[int]:
        return [
            row["id"]
            for row in self._rows("SELECT id, records FROM candidates WHERE status = 'accepted'")
            if any(saved[:2] == [table, record_id] for saved in json.loads(row["records"]))
        ]

    def _mark_outdated(self, table: str, record_id: int) -> None:
        for candidate_id in self._candidates_with(table, record_id):
            self._connection.execute(
                "UPDATE candidates SET outdated = 1 WHERE id = ?", (candidate_id,)
            )

    def _unlink(self, table: str, record_id: int, span_id: int) -> None:
        self._connection.execute(
            "DELETE FROM claim_evidence WHERE record_table = ? AND record_id = ? AND span_id = ?",
            (table, record_id, span_id),
        )
        if table != "agents":
            self._relabel(table, record_id)

    def _forget(self, table: str, record_id: int) -> None:
        """SQLite can give a removed record's ID to a new one, so no suggestion may keep it."""
        for row in self._rows("SELECT id, records FROM candidates WHERE records != '[]'"):
            saved = json.loads(row["records"])
            kept = [
                [name, None if (name, number) == (table, record_id) else number, created]
                for name, number, created in saved
            ]
            if kept != saved:
                self._connection.execute(
                    "UPDATE candidates SET records = ? WHERE id = ?", (json.dumps(kept), row["id"])
                )

    def _delete_record(self, table: str, record_id: int) -> None:
        """Remove a record, its earlier versions, and the owner's words behind it."""
        run = self._connection.execute
        place = (table, record_id)
        self._forget(table, record_id)
        statements = self._rows(
            "SELECT statement_id FROM claim_evidence "
            "WHERE record_table = ? AND record_id = ? AND statement_id IS NOT NULL",
            place,
        )
        run("DELETE FROM claim_evidence WHERE record_table = ? AND record_id = ?", place)
        run("DELETE FROM record_history WHERE record_table = ? AND record_id = ?", place)
        for row in statements:
            run("DELETE FROM owner_statements WHERE id = ?", (row["statement_id"],))
        if table == "agents":
            run("DELETE FROM progress WHERE agent_id = ?", (record_id,))
            run("DELETE FROM agent_history WHERE agent_id = ?", (record_id,))
        if table == "roles":
            run("UPDATE achievements SET role_id = NULL WHERE role_id = ?", (record_id,))
        run(f"DELETE FROM {table} WHERE id = ?", (record_id,))  # noqa: S608  # nosec B608
