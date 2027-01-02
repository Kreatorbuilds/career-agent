"""Answers to the general interview questions, and the confidential names list."""

import json
import re
import unicodedata
from collections.abc import Iterator

from career_agent.db.connection import Connection, Record

TERM_KINDS = ("project", "system", "client")
# Every place that can hold text about the owner's work.
PLACES = (
    "source_documents", "evidence_spans", "owner_statements", "roles", "achievements", "skills",
    "education", "certifications", "trainings_delivered", "learning", "agents", "overall_answers",
    "answers", "check_ins", "candidates", "record_history", "answer_history", "agent_history",
)  # fmt: skip


def _pattern(term: str) -> re.Pattern[str]:
    """Match the whole name in any letter case, with any spacing or hyphens between words."""
    words = [re.escape(word) for word in re.split(r"[\s_-]+", term) if word]
    return re.compile(rf"(?<!\w){r'[\s_-]+'.join(words)}(?!\w)", re.IGNORECASE)


def _plain(text: str) -> str:
    return unicodedata.normalize("NFKC", text)


def _texts(value: object) -> Iterator[str]:
    """Read saved lists and earlier versions as text, because JSON hides quotes and line breaks."""
    if isinstance(value, str):
        yield _plain(value)
    for item in value.values() if isinstance(value, dict) else ():
        yield from _texts(item)
    for item in value if isinstance(value, list) else ():
        yield from _texts(item)


def _decoded(value: str) -> object:
    if not value.startswith(("[", "{")):
        return value
    try:
        return json.loads(value)
    except ValueError:
        return value


class TopicRecords(Connection):
    def topic_answers(self) -> dict[str, str | None]:
        """Return each answered question. None means the owner skipped it."""
        return {
            row["question"]: row["answer"]
            for row in self._rows("SELECT question, answer FROM answers")
        }

    def save_topic_answer(
        self, question: str, topic: str, answer: str | int | float | None
    ) -> None:
        """Save the answer as the owner's statement. Earlier answers are kept in the history."""
        text = None if answer is None else str(answer)
        with self.saving() as connection:
            connection.execute(
                "INSERT INTO answer_history (question, answer) "
                "SELECT question, answer FROM answers WHERE question = ?",
                (question,),
            )
            statement_id = None
            if text is not None:
                statement_id = connection.execute(
                    "INSERT INTO owner_statements (context, statement) VALUES (?, ?)",
                    (f"interview: {question}", text),
                ).lastrowid
            connection.execute(
                "INSERT INTO answers (question, topic, answer, statement_id) VALUES (?, ?, ?, ?) "
                "ON CONFLICT (question) DO UPDATE SET topic = excluded.topic, "
                "answer = excluded.answer, statement_id = excluded.statement_id",
                (question, topic, text, statement_id),
            )

    def clear_topic_answer(self, question: str) -> None:
        with self.saving() as connection:
            connection.execute("DELETE FROM answers WHERE question = ?", (question,))

    def add_term(self, term: str, kind: str, replacement: str | None = None) -> None:
        name = _plain(term).strip()
        if not re.search(r"\w", name):
            raise ValueError("Each name needs a letter or number. Nothing was saved, so try again.")
        with self.saving() as connection:
            connection.execute(
                "INSERT INTO confidential_terms (term, kind, replacement) VALUES (?, ?, ?) "
                "ON CONFLICT (term) DO UPDATE SET kind = excluded.kind, "
                "replacement = COALESCE(excluded.replacement, replacement)",
                (name, kind, replacement),
            )

    def terms(self) -> list[Record]:
        return self._rows("SELECT * FROM confidential_terms ORDER BY id")

    def confidential_mentions(self) -> list[Record]:
        """Find every mention now, so a new name or record can never be missed by an old scan."""
        patterns = [(row["term"], _pattern(row["term"])) for row in self.terms()]
        if not patterns:
            return []
        return [
            {"term": term, "place": place, "id": row.get("id"), "field": field}
            for place in PLACES
            for row in self._rows(f"SELECT * FROM {place}")  # noqa: S608  # nosec B608
            for field, value in row.items()
            if isinstance(value, str)
            for term, pattern in patterns
            if any(pattern.search(text) for text in _texts(_decoded(value)))
        ]
