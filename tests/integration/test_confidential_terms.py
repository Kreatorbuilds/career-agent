"""Every place a confidential name appears is marked."""

import pytest

from career_agent.db.career import Line, NewDocument
from career_agent.db.database import Database
from career_agent.db.topics import PLACES


@pytest.fixture
def database():
    opened = Database(":memory:")
    yield opened
    opened.close()


def test_planted_terms_are_marked_everywhere(database):
    document = NewDocument("notes.txt", "notes.txt", "project notes", True, "b" * 64)
    lines = [Line("Moved PROJECT\nBLUEBIRD to live", "line 1"), Line("Blue birds sing", "line 2")]
    span = database.spans(database.add_document(document, lines))[0]
    database.add_achievement("Led Project-Bluebird's launch", span_id=span["id"])
    agent_id = database.add_agent("Helper")
    database.save_answer(agent_id, "problem", "Project Bluebird was slow")
    database.add_check_in_answer(database.start_check_in("weekly"), "?", "Project bluebird")
    database.save_topic_answer("goal", "Direction", "Leave project bluebird")

    # Added last, so terms also apply to records that were saved earlier.
    database.add_term("Project Bluebird", "project")
    places = {(row["place"], row["field"]) for row in database.confidential_mentions()}
    assert places >= {
        ("evidence_spans", "quote"), ("achievements", "statement"), ("agents", "problem"),
        ("check_ins", "transcript"), ("answers", "answer"),
    }  # fmt: skip
    quotes = [r for r in database.confidential_mentions() if r["place"] == "evidence_spans"]
    assert len(quotes) == 1


@pytest.mark.parametrize("text", ["Classy", "SASSY", "as"])
def test_part_of_a_word_is_not_marked(database, text):
    database.add_term("SAS", "system")
    database.add_achievement(text, said=text)
    assert database.confidential_mentions() == []


def test_terms_with_symbols_are_marked(database):
    database.add_term("C++ Core (v2)", "system")
    database.add_achievement("Moved c++ core (v2) to live", said="x")
    assert len(database.confidential_mentions()) == 1


def test_same_term_is_saved_once(database):
    database.add_term("Bluebird", "project")
    database.add_term("BLUEBIRD ", "project")
    assert len(database.terms()) == 1


@pytest.mark.parametrize("term", ["", " ", "!!"])
def test_empty_term_is_refused(database, term):
    with pytest.raises(ValueError, match="name"):
        database.add_term(term, "project")


def test_earlier_versions_and_suggestions_are_searched(database):
    record_id = database.add_achievement("Built Bluebird", said="ok")
    database.update_record("achievements", record_id, {"statement": "Built a tool"})
    agent_id = database.add_agent("Helper")
    database.save_answer(agent_id, "problem", "Bluebird was slow")
    database.reopen(agent_id, ("problem",))
    database.save_topic_answer("goal", "Direction", "Leave Bluebird")
    database.save_topic_answer("goal", "Direction", "Lead a team")
    document = NewDocument("notes.txt", "notes.txt", "project notes", True, "b" * 64)
    database.add_document(document, [Line("Ran it", "line 1")], [(0, "achievement", "Bluebird")])
    database.add_term("Bluebird", "project")
    assert {row["place"] for row in database.confidential_mentions()} >= {
        "record_history", "agent_history", "answer_history", "candidates",
    }  # fmt: skip


def test_names_inside_saved_lists_are_read_as_text(database):
    check_in = database.start_check_in("weekly")
    database.add_check_in_answer(check_in, "?", 'Moved Red\tFox and the "Blue\nSky" tool')
    database.save_topic_answer("goal", "Direction", '["Red\\tFox"]')
    database.add_term("Red Fox", "project")
    database.add_term("Blue Sky", "project")
    found = {(row["term"], row["place"]) for row in database.confidential_mentions()}
    assert found >= {("Red Fox", "check_ins"), ("Blue Sky", "check_ins"), ("Red Fox", "answers")}


def test_every_table_is_searched_or_holds_no_text_of_its_own(database):
    tables = {row["name"] for row in database._rows(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
    )}  # fmt: skip
    assert tables - set(PLACES) == {"progress", "claim_evidence", "confidential_terms"}
