"""Career records: every claim keeps its proof."""

import sqlite3

import pytest

from career_agent.db.career import Line, NewDocument
from career_agent.db.database import Database
from career_agent.safety.claims import MissingEvidence


@pytest.fixture
def database():
    opened = Database(":memory:")
    yield opened
    opened.close()


def add_document(database, *quotes, checked=True, sha256="a" * 64):
    document = NewDocument("resume.txt", f"documents/{sha256}.txt", "resume", checked, sha256)
    lines = [Line(quote, f"line {number}") for number, quote in enumerate(quotes, 1)]
    return database.add_document(document, lines)


def test_documents_keep_exact_quotes_and_locations(database):
    document_id = add_document(database, "Cut  late reviews by 30%", "Led a team of 4")
    spans = database.spans(document_id)
    assert [(s["quote"], s["location"]) for s in spans] == [
        ("Cut  late reviews by 30%", "line 1"),
        ("Led a team of 4", "line 2"),
    ]


def test_same_file_is_imported_once(database):
    first = add_document(database, "Led a team of 4")
    assert add_document(database, "Led a team of 4") == first
    assert len(database.spans(first)) == 1


def test_achievement_backed_by_a_quote_is_verified(database):
    span = database.spans(add_document(database, "Cut late reviews by 30%"))[0]
    record = database.achievement(
        database.add_achievement("Cut late reviews by 30%", span_id=span["id"])
    )
    assert record["claim_label"] == "VERIFIED"
    assert database.evidence("achievements", record["id"])[0]["quote"] == span["quote"]


@pytest.mark.parametrize(
    "statement", ["Cut late reviews by 40%", "Led the work that cut late reviews by 30%"]
)
def test_edited_achievement_beyond_the_quote_is_only_stated(database, statement):
    span = database.spans(add_document(database, "Cut late reviews by 30%"))[0]
    record = database.achievement(database.add_achievement(statement, span_id=span["id"]))
    assert record["claim_label"] == "STATED"


def test_unchecked_document_never_verifies_a_claim(database):
    span = database.spans(add_document(database, "Cut late reviews by 30%", checked=False))[0]
    record_id = database.add_achievement("Cut late reviews by 30%", span_id=span["id"])
    assert database.achievement(record_id)["claim_label"] == "STATED"
    assert any(row["statement"] for row in database.evidence("achievements", record_id))


def test_achievement_without_evidence_is_refused(database):
    with pytest.raises(MissingEvidence):
        database.add_achievement("Cut late reviews by 30%")
    assert database.achievements() == []


def test_label_cannot_be_raised_by_hand(database):
    record_id = database.add_achievement("Led a team", said="Led a team")
    with pytest.raises(sqlite3.IntegrityError, match="document quote"):
        database._connection.execute(
            "UPDATE achievements SET claim_label = 'VERIFIED' WHERE id = ?", (record_id,)
        )


def test_records_track_when_they_changed(database):
    record_id = database.add_achievement("Led a team", said="Led a team")
    record = database.achievement(record_id)
    assert record["created_at"]
    assert record["updated_at"]


def test_agent_called_a_pilot_in_a_document_is_never_stored_as_live(database):
    span = database.spans(add_document(database, "Built a policy search pilot"))[0]
    agent_id = database.add_agent("Policy Finder")
    database.link_agent_to_quote(agent_id, span["id"])
    assert database.agent(agent_id)["stage"] == "pilot"
    with pytest.raises(sqlite3.IntegrityError, match="pilot"):
        database.save_answer(agent_id, "stage", "live")
    assert database.agent(agent_id)["stage"] == "pilot"

    database.confirm_agent_moved_on(agent_id)
    database.save_answer(agent_id, "stage", "live")
    assert database.agent(agent_id)["stage"] == "live"


def test_training_series_is_stored(database):
    database.add_record(
        "trainings_delivered", {"title": "Risk Basics", "format": "YouTube series", "episodes": 6},
        said="Risk Basics",
    )  # fmt: skip
    assert database.records("trainings_delivered")[0]["episodes"] == 6


def test_unknown_table_or_field_is_refused(database):
    for table, values in (("sqlite_master", {"name": "x"}), ("skills", {"name = 'x' --": "y"})):
        with pytest.raises(ValueError, match="Unknown"):
            database.add_record(table, values, said="x")


@pytest.mark.parametrize(
    ("start", "end", "label"),
    [("2015", "2018", "VERIFIED"), ("2018", "2015", "STATED"), ("2015", None, "STATED")],
)
def test_role_dates_must_mean_the_same_as_the_quote(database, start, end, label):
    span = database.spans(add_document(database, "Lead, Example Co, 2015 - 2018"))[0]
    values = {"title": "Lead", "employer": "Example Co", "start_date": start, "end_date": end}
    record_id = database.add_record("roles", values, span_id=span["id"])
    assert database.record("roles", record_id)["claim_label"] == label


def test_episodes_and_hours_can_be_verified(database):
    talks, course = database.spans(
        add_document(database, "Safety Talks, 6 episodes", "AI Course, 12 hours")
    )
    talk = {"title": "Safety Talks", "episodes": 6}
    saved = database.add_record("trainings_delivered", talk, span_id=talks["id"])
    assert database.record("trainings_delivered", saved)["claim_label"] == "VERIFIED"
    saved = database.add_record("learning", {"course": "AI Course", "hours": 12},
                                span_id=course["id"])  # fmt: skip
    assert database.record("learning", saved)["claim_label"] == "VERIFIED"
    database.update_record("learning", saved, {"hours": 13})
    assert database.record("learning", saved)["claim_label"] == "STATED"


def test_verified_facts_cannot_be_changed_without_a_new_check(database):
    span = database.spans(add_document(database, "Cut late reviews by 30%"))[0]
    record_id = database.add_achievement("Cut late reviews by 30%", span_id=span["id"])
    change = "UPDATE achievements SET statement = 'Cut late reviews by 90%' WHERE id = ?"
    with pytest.raises(sqlite3.IntegrityError, match="checked again"):
        database._connection.execute(change, (record_id,))
    with pytest.raises(sqlite3.IntegrityError, match="cannot change"):
        database._connection.execute("UPDATE evidence_spans SET quote = 'Cut by 90%'")
    assert database.achievement(record_id)["statement"] == "Cut late reviews by 30%"


def test_steps_saved_together_are_all_undone_after_a_failure(database):
    def save_two():
        with database.saving():
            database.add_achievement("Led a team", said="x")
            database.add_achievement("Wrote a guide", said="x")
            raise RuntimeError("synthetic failure")

    with pytest.raises(RuntimeError):
        save_two()
    assert database.achievements() == []
    database.add_achievement("Led a team", said="x")
    database._connection.rollback()  # has no effect, because the record is already saved
    assert len(database.achievements()) == 1
