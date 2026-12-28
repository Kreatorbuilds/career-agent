"""Every place a confidential name appears is marked."""

import pytest

from career_agent.db.career import Line, NewDocument
from career_agent.db.database import Database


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
