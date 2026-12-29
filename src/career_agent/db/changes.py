"""Corrections the owner makes after a record or document is saved."""

import json

from career_agent.db.career import FIELDS, Values, check_known, in_words
from career_agent.db.connection import Record
from career_agent.db.suggestions import SuggestionRecords

# In this order, because each row must go before the one it points to.
_FORGET = (
    "UPDATE candidates SET repeat_of = NULL WHERE repeat_of IN (SELECT c.id FROM candidates AS c "
    "JOIN evidence_spans AS s ON s.id = c.span_id WHERE s.document_id = ?)",
    "DELETE FROM candidates WHERE span_id IN (SELECT id FROM evidence_spans WHERE document_id = ?)",
    "DELETE FROM claim_evidence WHERE span_id IN "
    "(SELECT id FROM evidence_spans WHERE document_id = ?)",
    "DELETE FROM evidence_spans WHERE document_id = ?",
    "DELETE FROM source_documents WHERE id = ?",
)


class ChangeRecords(SuggestionRecords):
    def mark_checked(self, document_id: int, *, checked: bool = True) -> None:
        """Say whether the owner has checked this document, and label its records again."""
        with self.saving() as connection:
            connection.execute(
                "UPDATE source_documents SET checked = ? WHERE id = ?", (checked, document_id)
            )
            self._relabel_all(self._records_quoting(document_id))

    def forget_document(self, document_id: int) -> None:
        """Remove a document with its quotes and suggestions, so it can be imported again.

        Saved records stay. Those that no other document proves become the owner's own words.
        """
        with self.saving() as connection:
            records = self._records_quoting(document_id)
            for statement in _FORGET:
                connection.execute(statement, (document_id,))
            self._relabel_all(records)

    def _records_quoting(self, document_id: int) -> list[Record]:
        return self._rows(
            "SELECT DISTINCT e.record_table, e.record_id FROM claim_evidence AS e "
            "JOIN evidence_spans AS s ON s.id = e.span_id WHERE s.document_id = ?",
            (document_id,),
        )

    def _relabel_all(self, records: list[Record]) -> None:
        for row in records:
            if row["record_table"] in FIELDS:
                self._relabel(row["record_table"], row["record_id"])

    def update_record(self, table: str, record_id: int, values: Values) -> None:
        """Save new values as the owner's words, then compare them with the documents again."""
        check_known(table, values)
        changes = ", ".join(f"{field} = ?" for field in values)
        query = f"UPDATE {table} SET claim_label = 'STATED', {changes} WHERE id = ?"  # noqa: S608  # nosec B608
        earlier = self.record(table, record_id)
        with self.saving() as connection:
            connection.execute(
                "INSERT INTO record_history (record_table, record_id, record) VALUES (?, ?, ?)",
                (table, record_id, json.dumps(earlier, ensure_ascii=False)),
            )
            if any(earlier[field] != value for field, value in values.items()):
                self._mark_outdated(table, record_id)
            connection.execute(query, (*values.values(), record_id))
            self._add_words(table, record_id, in_words(values))
            self._relabel(table, record_id)

    def remove_record(self, table: str, record_id: int) -> None:
        """Remove a record for good. The document it came from is kept."""
        if table != "agents":
            check_known(table)
        with self.saving():
            self._delete_record(table, record_id)
