"""Database versions, oldest first. Never edit a released version. Add a new one instead."""

import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from career_agent.db.files import secure_file

NOW = "strftime('%Y-%m-%dT%H:%M:%SZ', 'now')"

_FIRST = """
CREATE TABLE IF NOT EXISTS agents (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    context TEXT, problem TEXT, what_it_does TEXT, platform TEXT, owner_role TEXT, stage TEXT,
    stage_since TEXT, result_claim TEXT, result_kind TEXT, result_baseline TEXT,
    result_method TEXT, result_evidence TEXT, estimate_approved INTEGER, oversight_review TEXT,
    oversight_escalation TEXT, oversight_mistake TEXT, business_use TEXT, success_reporting TEXT,
    confidentiality TEXT, confidentiality_notes TEXT, public_name TEXT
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

# Tables whose rows are claims about the owner. Each row needs evidence and a label.
_CLAIM_TABLES = {
    "roles": "employer TEXT NOT NULL, title TEXT NOT NULL, start_date TEXT, end_date TEXT, "
    "scope TEXT, reporting_line TEXT",
    "achievements": "role_id INTEGER REFERENCES roles(id), statement TEXT NOT NULL, metric TEXT, "
    "approved_phrasings TEXT NOT NULL DEFAULT '[]'",
    "skills": "name TEXT NOT NULL UNIQUE COLLATE NOCASE, category TEXT, level TEXT, last_used TEXT",
    "education": "name TEXT NOT NULL, issuer TEXT, start_date TEXT, end_date TEXT, link TEXT",
    "certifications": "name TEXT NOT NULL, issuer TEXT, issued TEXT, expires TEXT, link TEXT",
    "trainings_delivered": "title TEXT NOT NULL, format TEXT, audience TEXT, episodes INTEGER, "
    "link TEXT, start_date TEXT, end_date TEXT",
    "learning": "course TEXT NOT NULL, provider TEXT, hours REAL, completed_on TEXT, link TEXT",
}
# Columns the owner chooses, so a quote is not expected to contain them.
_CHOSEN = ("role_id", "approved_phrasings", "category", "level", "format")
_OTHER_TABLES = {
    "source_documents": "name TEXT NOT NULL, path TEXT NOT NULL, kind TEXT NOT NULL, "
    "checked INTEGER NOT NULL CHECK (checked IN (0, 1)), sha256 TEXT NOT NULL UNIQUE, "
    "document_date TEXT, from_employer INTEGER NOT NULL DEFAULT 0, "
    "confidentiality TEXT NOT NULL DEFAULT 'confidential'",
    "evidence_spans": "document_id INTEGER NOT NULL REFERENCES source_documents(id), "
    "location TEXT NOT NULL, quote TEXT NOT NULL",
    "owner_statements": "context TEXT NOT NULL, statement TEXT NOT NULL",
    "candidates": "span_id INTEGER NOT NULL REFERENCES evidence_spans(id), kind TEXT NOT NULL, "
    "text TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'waiting' "
    "CHECK (status IN ('waiting', 'accepted', 'skipped')), "
    "records TEXT NOT NULL DEFAULT '[]', "
    "UNIQUE (span_id, kind, text)",
    "answers": "question TEXT NOT NULL UNIQUE, topic TEXT NOT NULL, answer TEXT, "
    "statement_id INTEGER REFERENCES owner_statements(id)",
    "record_history": "record_table TEXT NOT NULL, record_id INTEGER NOT NULL, "
    "record TEXT NOT NULL",
    "answer_history": "question TEXT NOT NULL, answer TEXT",
    "confidential_terms": "term TEXT NOT NULL UNIQUE COLLATE NOCASE, kind TEXT NOT NULL, "
    "replacement TEXT",
}


def _table(name: str, columns: str) -> str:
    return f"""
CREATE TABLE {name} (
    id INTEGER PRIMARY KEY,
    created_at TEXT NOT NULL DEFAULT ({NOW}),
    updated_at TEXT NOT NULL DEFAULT ({NOW}),
    {columns}
);
{_updated_trigger(name)}"""


def _updated_trigger(name: str) -> str:
    return f"""
CREATE TRIGGER {name}_updated AFTER UPDATE ON {name}
BEGIN UPDATE {name} SET updated_at = {NOW} WHERE id = NEW.id; END;
"""  # noqa: S608  # nosec B608


def _claim_table(name: str, columns: str) -> str:
    """A row starts as STATED. It needs a quote from a checked document to become VERIFIED."""
    labels = """claim_label TEXT NOT NULL DEFAULT 'STATED'
        CHECK (claim_label IN ('VERIFIED', 'STATED', 'BOLD', 'GENERALIZED')),
    confidentiality TEXT NOT NULL DEFAULT 'generalize'
        CHECK (confidentiality IN ('public', 'generalize', 'confidential'))"""
    created = _table(name, f"{columns}, {labels}")
    facts = [column.split()[0] for column in columns.split(", ")]
    changed = " OR ".join(f"NEW.{fact} IS NOT OLD.{fact}" for fact in facts if fact not in _CHOSEN)
    return f"""{created}
CREATE TRIGGER {name}_new_label BEFORE INSERT ON {name} WHEN NEW.claim_label = 'VERIFIED'
BEGIN SELECT RAISE(ABORT, 'VERIFIED needs a document quote'); END;
CREATE TRIGGER {name}_label BEFORE UPDATE ON {name}
WHEN NEW.claim_label = 'VERIFIED' AND NOT EXISTS (
    SELECT 1 FROM claim_evidence AS e
    JOIN evidence_spans AS s ON s.id = e.span_id
    JOIN source_documents AS d ON d.id = s.document_id
    WHERE e.record_table = '{name}' AND e.record_id = NEW.id
      AND e.relation = 'supports' AND d.checked
)
BEGIN SELECT RAISE(ABORT, 'VERIFIED needs a document quote'); END;
CREATE TRIGGER {name}_facts BEFORE UPDATE ON {name}
WHEN NEW.claim_label = 'VERIFIED' AND ({changed})
BEGIN SELECT RAISE(ABORT, 'A changed record must be checked again'); END;
"""  # noqa: S608  # nosec B608


_QUOTES_FIXED = """
CREATE TRIGGER evidence_spans_fixed BEFORE UPDATE OF quote, document_id ON evidence_spans
BEGIN SELECT RAISE(ABORT, 'A saved quote cannot change'); END;
"""
_AGENT_CHANGES = f"""
ALTER TABLE agents ADD COLUMN created_at TEXT;
ALTER TABLE agents ADD COLUMN updated_at TEXT;
ALTER TABLE agents ADD COLUMN document_stage TEXT;
ALTER TABLE agents ADD COLUMN stage_confirmed INTEGER NOT NULL DEFAULT 0;
UPDATE agents SET created_at = {NOW}, updated_at = {NOW};
CREATE TRIGGER agents_created AFTER INSERT ON agents
BEGIN UPDATE agents SET created_at = {NOW}, updated_at = {NOW} WHERE id = NEW.id; END;
{_updated_trigger("agents")}
CREATE TRIGGER agents_pilot BEFORE UPDATE OF stage ON agents
WHEN NEW.stage = 'live' AND NEW.document_stage IN ('prototype', 'pilot')
    AND NOT NEW.stage_confirmed
BEGIN SELECT RAISE(ABORT, 'A document calls this agent a pilot or prototype'); END;
ALTER TABLE check_ins ADD COLUMN kind TEXT NOT NULL DEFAULT 'monthly';
ALTER TABLE check_ins ADD COLUMN transcript TEXT NOT NULL DEFAULT '[]';
"""  # noqa: S608  # nosec B608

_SECOND = "".join(
    (
        *(_table(name, columns) for name, columns in _OTHER_TABLES.items()),
        _table(
            "claim_evidence",
            "record_table TEXT NOT NULL, record_id INTEGER NOT NULL, "
            "span_id INTEGER REFERENCES evidence_spans(id), "
            "statement_id INTEGER REFERENCES owner_statements(id), "
            "relation TEXT NOT NULL CHECK (relation IN ('supports', 'suggested')), "
            "CHECK ((span_id IS NULL) != (statement_id IS NULL))",
        ),
        *(_claim_table(name, columns) for name, columns in _CLAIM_TABLES.items()),
        _QUOTES_FIXED,
        _AGENT_CHANGES,
    )
)

# repeat_of: the suggestion whose decision was copied. outdated: a record it saved was edited later.
_THIRD = """
ALTER TABLE candidates ADD COLUMN repeat_of INTEGER REFERENCES candidates(id);
ALTER TABLE candidates ADD COLUMN outdated INTEGER NOT NULL DEFAULT 0;
"""

MIGRATIONS: tuple[str, ...] = (_FIRST, _SECOND, _THIRD)


class NewerDatabase(sqlite3.Error):
    """A later release created this database."""


def _back_up(connection: sqlite3.Connection, path: Path, version: int) -> None:
    moment = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
    backup = path.with_name(f"{path.name}.backup-v{version}-{moment}")
    secure_file(backup)
    copy = sqlite3.connect(backup)
    try:
        connection.backup(copy)
    finally:
        copy.close()


def upgrade(connection: sqlite3.Connection, path: Path | None) -> None:
    """Apply each missing version in one step. An existing database is copied first."""
    version = int(connection.execute("PRAGMA user_version").fetchone()[0])
    if version > len(MIGRATIONS):
        raise NewerDatabase("This database needs a newer version of career-agent.")
    if version == len(MIGRATIONS):
        return
    if path and connection.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone():
        _back_up(connection, path, version)
    scripts = "\n".join(MIGRATIONS[version:])
    try:
        connection.executescript(
            f"BEGIN IMMEDIATE;\n{scripts}\nPRAGMA user_version = {len(MIGRATIONS)};\nCOMMIT;"
        )
    except sqlite3.Error:
        connection.rollback()
        raise
