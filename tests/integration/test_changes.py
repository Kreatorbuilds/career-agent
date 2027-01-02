"""Add, correct, and remove records at any time."""

import pytest

from career_agent.db.career import Line, NewDocument
from career_agent.db.database import Database
from career_agent.interview.changes import run_add, run_edit


@pytest.fixture
def database():
    opened = Database(":memory:")
    yield opened
    opened.close()


@pytest.fixture
def run(database):
    def start(program, *answers):
        remaining, written = iter(answers), []

        def read(prompt):
            written.append(prompt)
            return next(remaining, "stop")

        program(database, read, written.append)
        return "\n".join(written)

    return start


@pytest.fixture
def quoted(database):
    document = NewDocument("a.txt", "a.txt", "resume", True, "a" * 64)
    lines = [Line("Cut late reviews by 30%", "line 1")]
    return database.spans(database.add_document(document, lines))[0]["id"]


def test_add_an_achievement_to_a_job(run, database):
    role_id = database.add_record("roles", {"title": "Lead", "employer": "Example"}, said="Lead")
    output = run(run_add, "achievement", "Led a synthetic project", "1", "no")
    (record,) = database.achievements()
    assert (record["role_id"], record["claim_label"]) == (role_id, "STATED")
    assert "Saved as STATED" in output


def test_add_a_training_and_a_skill(run, database):
    run(run_add, "training", "Risk Basics", "webinar", "skip", "skip", "skip", "2030-01", "present",
        "yes", "skill", "Policy writing", "yes", "skill", "policy WRITING", "no")  # fmt: skip
    assert database.records("trainings_delivered")[0]["title"] == "Risk Basics"
    assert [row["name"] for row in database.records("skills")] == ["Policy writing"]


def test_add_warns_about_a_similar_achievement(run, database):
    database.add_achievement("Cut costs by 5% across two teams", said="x")
    run(run_add, "achievement", "Cut costs by 9% across two teams", "same", "no")
    assert len(database.achievements()) == 1


def test_editing_beyond_the_document_removes_verified(run, database, quoted):
    record_id = database.add_achievement("Cut late reviews by 30%", span_id=quoted)
    run(run_edit, "achievement", "1", "change", "Cut late reviews by 50%", "")
    record = database.achievement(record_id)
    assert (record["statement"], record["claim_label"]) == ("Cut late reviews by 50%", "STATED")
    run(run_edit, "achievement", "1", "change", "Cut late reviews by 30%", "")
    assert database.achievement(record_id)["claim_label"] == "VERIFIED"


def test_optional_details_can_be_cleared(run, database):
    values = {"title": "Lead", "employer": "Example", "start_date": "2030-01", "end_date": None}
    database.add_record("roles", values, said="Lead")
    run(run_edit, "job", "1", "change", "", "", "skip", "")
    assert database.records("roles")[0]["start_date"] is None


def test_removed_record_leaves_nothing_behind_except_the_document(run, database, quoted):
    role_id = database.add_record("roles", {"title": "Lead", "employer": "Example"}, said="Lead")
    record_id = database.add_achievement("Led a team", role_id=role_id, said="Led a team")
    output = run(run_edit, "job", "1", "remove", "yes")
    assert "1 achievement" in output
    assert database.records("roles") == []
    assert database.achievement(record_id)["role_id"] is None
    assert database.evidence("roles", role_id) == []
    assert [r["statement"] for r in database._rows("SELECT * FROM owner_statements")] == [
        "Led a team"
    ]
    assert database.span(quoted)


def test_removal_needs_a_yes(run, database):
    database.add_achievement("Led a team", said="x")
    run(run_edit, "achievement", "1", "remove", "no")
    assert len(database.achievements()) == 1


def test_change_an_interview_answer(run, database):
    database.save_topic_answer("pay_floor", "Pay and logistics", 100000)
    run(run_edit, "interview answer", "pay", "120k")
    assert database.topic_answers()["pay_floor"] == "120000"


def test_change_and_remove_an_agent(run, database):
    agent_id = database.add_agent("Helper")
    database.save_answer(agent_id, "platform", "Old platform")
    run(run_edit, "AI agent", "1", "change", "platform", "New platform")
    assert database.agent(agent_id)["platform"] == "New platform"
    run(run_edit, "AI agent", "1", "remove", "yes")
    assert database.agents() == []


def test_changing_an_agent_result_clears_its_old_proof(run, database):
    agent_id = database.add_agent("Helper")
    database.save_answer(agent_id, "result_claim", "Saved 5 hours")
    database.save_answer(agent_id, "result_evidence", "log.csv")
    run(run_edit, "AI agent", "1", "change", "result", "stop")
    assert database.agent(agent_id)["result_evidence"] is None


def test_nothing_to_edit_is_explained(run):
    assert "Nothing is saved" in run(run_edit, "skill")


def test_mistaken_check_can_be_taken_back(run, database, quoted):
    record_id = database.add_achievement("Cut late reviews by 30%", span_id=quoted)
    assert database.achievement(record_id)["claim_label"] == "VERIFIED"
    output = run(run_edit, "imported document", "1", "not checked")
    assert "STATED" in output
    assert database.documents()[0]["checked"] == 0
    assert database.achievement(record_id)["claim_label"] == "STATED"
    assert any(row["statement"] for row in database.evidence("achievements", record_id))
    run(run_edit, "imported document", "1", "checked")
    assert database.achievement(record_id)["claim_label"] == "VERIFIED"


def test_document_with_the_wrong_type_can_be_forgotten(run, database, quoted):
    record_id = database.add_achievement("Cut late reviews by 30%", span_id=quoted)
    agent_id = database.add_agent("Helper")
    database.link_agent_to_quote(agent_id, quoted)
    run(run_edit, "imported document", "1", "forget", "no")
    assert len(database.documents()) == 1
    output = run(run_edit, "imported document", "1", "forget", "yes")
    assert "import" in output
    assert database.documents() == []
    record = database.achievement(record_id)
    assert (record["statement"], record["claim_label"]) == ("Cut late reviews by 30%", "STATED")
    assert [row["quote"] for row in database.evidence("achievements", record_id)] == [None]
    assert database.evidence("agents", agent_id) == []


def test_no_documents_is_explained(run):
    assert "Nothing is saved" in run(run_edit, "imported document")
