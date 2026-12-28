"""Documents, quotes, and career records. A record cannot be saved without evidence."""

from collections.abc import Iterable, Mapping
from dataclasses import astuple, dataclass

from career_agent.dates import dates_fit
from career_agent.db.connection import Connection, Record
from career_agent.safety.claims import (
    STATED,
    UNITS,
    VERIFIED,
    MissingEvidence,
    amount_supported,
    stage_in,
    supported_by,
)

DATE_FIELDS = frozenset(
    {"start_date", "end_date", "issued", "expires", "completed_on", "last_used"}
)
FIELDS = {
    "roles": ("employer", "title", "start_date", "end_date", "scope", "reporting_line"),
    "achievements": ("role_id", "statement", "metric"),
    "skills": ("name", "category", "level", "last_used"),
    "education": ("name", "issuer", "start_date", "end_date", "link"),
    "certifications": ("name", "issuer", "issued", "expires", "link"),
    "trainings_delivered": (
        "title", "format", "audience", "episodes", "link", "start_date", "end_date",
    ),
    "learning": ("course", "provider", "hours", "completed_on", "link"),
}  # fmt: skip
# Chosen or linked by the owner, so a quote is not expected to contain them.
NOT_CLAIMS = frozenset({"role_id", "category", "level", "format"})

Values = Mapping[str, object]


@dataclass(frozen=True)
class NewDocument:
    name: str
    path: str
    kind: str
    checked: bool  # the owner says that everything in it is true
    sha256: str


@dataclass(frozen=True)
class Line:
    quote: str
    location: str


def check_known(table: str, fields: Iterable[str] = ()) -> None:
    """Only names on the fixed list above may appear in SQL text."""
    if table not in FIELDS or set(fields) - set(FIELDS[table]):
        raise ValueError(f"Unknown table or field for {table}")


def _shows(quote: str, field: str, value: object) -> bool:
    if field in UNITS and isinstance(value, int | float):
        return amount_supported(field, value, quote)
    return supported_by(str(value), quote)


def _proves(table: str, quote: str, values: Values) -> bool:
    return dates_fit(table, values, quote) and all(
        _shows(quote, field, value)
        for field, value in values.items()
        if value is not None and field not in NOT_CLAIMS | DATE_FIELDS
    )


def in_words(values: Values) -> str:
    return "; ".join(str(value) for value in values.values() if value is not None)


class CareerRecords(Connection):
    def add_document(
        self,
        document: NewDocument,
        lines: Iterable[Line],
        suggestions: Iterable[tuple[int, str, str]] = (),
    ) -> int:
        """Save the document, its lines, and its suggestions in one step.

        Each suggestion is a line's position, a kind, and text. The same file is saved only once.
        """
        with self.saving() as connection:
            known = connection.execute(
                "SELECT id FROM source_documents WHERE sha256 = ?", (document.sha256,)
            ).fetchone()
            if known:
                return int(known[0])
            document_id = int(
                connection.execute(
                    "INSERT INTO source_documents (name, path, kind, checked, sha256) "
                    "VALUES (?, ?, ?, ?, ?)",
                    astuple(document),
                ).lastrowid
                or 0
            )
            span_ids = [
                connection.execute(
                    "INSERT INTO evidence_spans (document_id, location, quote) VALUES (?, ?, ?)",
                    (document_id, line.location, line.quote),
                ).lastrowid
                for line in lines
            ]
            connection.executemany(
                "INSERT OR IGNORE INTO candidates (span_id, kind, text) VALUES (?, ?, ?)",
                [(span_ids[line], kind, text) for line, kind, text in suggestions],
            )
        return document_id

    def documents(self) -> list[Record]:
        return self._rows("SELECT * FROM source_documents ORDER BY id")

    def spans(self, document_id: int) -> list[Record]:
        return self._rows(
            "SELECT * FROM evidence_spans WHERE document_id = ? ORDER BY id", (document_id,)
        )

    def span(self, span_id: int) -> Record:
        rows = self._rows(
            "SELECT s.*, d.name AS document, d.checked FROM evidence_spans AS s "
            "JOIN source_documents AS d ON d.id = s.document_id WHERE s.id = ?",
            (span_id,),
        )
        if not rows:
            raise KeyError(f"No quote with ID {span_id}")
        return rows[0]

    def add_record(
        self, table: str, values: Values, *, span_id: int | None = None, said: str | None = None
    ) -> int:
        """Save a record with its evidence. Code decides the label, never the caller."""
        check_known(table, values)
        if span_id is None and not (said or "").strip():
            raise MissingEvidence("Give a document quote or the owner's own words.")
        names = ", ".join(values)
        marks = ", ".join("?" for _ in values)
        statement = f"INSERT INTO {table} ({names}) VALUES ({marks})"  # noqa: S608  # nosec B608
        with self.saving() as connection:
            record_id = int(connection.execute(statement, tuple(values.values())).lastrowid or 0)
            self._attach(table, record_id, values, span_id, said)
        return record_id

    def add_evidence(self, table: str, record_id: int, span_id: int) -> None:
        """Attach another quote. It may raise the label from STATED to VERIFIED."""
        record = self.record(table, record_id)
        values = {field: record[field] for field in FIELDS[table]}
        with self.saving():
            self._attach(table, record_id, values, span_id, None)

    def _attach(
        self, table: str, record_id: int, values: Values, span_id: int | None, said: str | None
    ) -> None:
        if span_id is not None:
            self._link(table, record_id, "suggested", span_id=span_id)
        self._relabel(table, record_id)
        stated = self.record(table, record_id)["claim_label"] == STATED
        if said or (stated and not self._has_words(table, record_id)):
            self._add_words(table, record_id, said or in_words(values))

    def _relabel(self, table: str, record_id: int) -> None:
        """Compare the record with each of its quotes again, and set the label to match."""
        record = self.record(table, record_id)
        values = {field: record[field] for field in FIELDS[table]}
        run = self._connection.execute
        set_label = f"UPDATE {table} SET claim_label = ? WHERE id = ?"  # noqa: S608  # nosec B608
        run(set_label, (STATED, record_id))
        verified = False
        for row in self._rows(
            "SELECT id, span_id FROM claim_evidence "
            "WHERE record_table = ? AND record_id = ? AND span_id IS NOT NULL",
            (table, record_id),
        ):
            span = self.span(row["span_id"])
            proven = bool(span["checked"]) and _proves(table, span["quote"], values)
            relation = "supports" if proven else "suggested"
            run("UPDATE claim_evidence SET relation = ? WHERE id = ?", (relation, row["id"]))
            verified = verified or proven
        if verified:
            run(set_label, (VERIFIED, record_id))

    def _has_words(self, table: str, record_id: int) -> bool:
        return any(row["statement"] for row in self.evidence(table, record_id))

    def _add_words(self, table: str, record_id: int, text: str) -> None:
        statement_id = self._add_statement(f"{table} review", text)
        self._link(table, record_id, "supports", statement_id=statement_id)

    def _add_statement(self, context: str, text: str) -> int:
        cursor = self._connection.execute(
            "INSERT INTO owner_statements (context, statement) VALUES (?, ?)", (context, text)
        )
        return int(cursor.lastrowid or 0)

    def _link(
        self, table: str, record_id: int, relation: str,
        *, span_id: int | None = None, statement_id: int | None = None,
    ) -> None:  # fmt: skip
        self._connection.execute(
            "INSERT INTO claim_evidence (record_table, record_id, relation, span_id, statement_id) "
            "VALUES (?, ?, ?, ?, ?)",
            (table, record_id, relation, span_id, statement_id),
        )

    def record(self, table: str, record_id: int) -> Record:
        check_known(table)
        rows = self._rows(f"SELECT * FROM {table} WHERE id = ?", (record_id,))  # noqa: S608  # nosec B608
        if not rows:
            raise KeyError(f"No record with ID {record_id} in {table}")
        return rows[0]

    def records(self, table: str) -> list[Record]:
        check_known(table)
        return self._rows(f"SELECT * FROM {table} ORDER BY id")  # noqa: S608  # nosec B608

    def evidence(self, table: str, record_id: int) -> list[Record]:
        return self._rows(
            "SELECT e.relation, s.quote, s.location, d.name AS document, o.statement "
            "FROM claim_evidence AS e "
            "LEFT JOIN evidence_spans AS s ON s.id = e.span_id "
            "LEFT JOIN source_documents AS d ON d.id = s.document_id "
            "LEFT JOIN owner_statements AS o ON o.id = e.statement_id "
            "WHERE e.record_table = ? AND e.record_id = ? ORDER BY e.id",
            (table, record_id),
        )

    def add_achievement(
        self, statement: str, *, role_id: int | None = None, metric: str | None = None,
        span_id: int | None = None, said: str | None = None,
    ) -> int:  # fmt: skip
        values = {"statement": statement, "role_id": role_id, "metric": metric}
        return self.add_record("achievements", values, span_id=span_id, said=said)

    def achievements(self) -> list[Record]:
        return self.records("achievements")

    def achievement(self, record_id: int) -> Record:
        return self.record("achievements", record_id)

    def link_agent_to_quote(self, agent_id: int, span_id: int) -> None:
        """Attach a quote to an agent, and keep any early stage that the quote gives.

        An agent already saved as live goes back to the document's stage until the owner confirms.
        """
        stage = stage_in(self.span(span_id)["quote"])
        with self.saving() as connection:
            self._link("agents", agent_id, "suggested", span_id=span_id)
            if stage:
                connection.execute(
                    "UPDATE agents SET document_stage = ?, stage = CASE WHEN stage IS NULL "
                    "OR (stage = 'live' AND NOT stage_confirmed) THEN ? ELSE stage END "
                    "WHERE id = ?",
                    (stage, stage, agent_id),
                )

    def set_document_stage(self, agent_id: int) -> None:
        """The owner says the agent did not go live, so any earlier confirmation ends."""
        with self.saving() as connection:
            connection.execute(
                "UPDATE agents SET stage_confirmed = 0, stage = document_stage WHERE id = ?",
                (agent_id,),
            )
