"""The general question groups and the check-ins."""

import json
from unittest import mock

import pytest

from career_agent.db.database import Database
from career_agent.interview.check_ins import run_check_in
from career_agent.interview.topics import TOPICS, run_interview, run_topic

ALL_QUESTIONS = [q for topic in TOPICS if topic.questions for q in topic.questions]
VALID = {"number": "150k", "list": "One; Two", "choice": "1", "several": "1", "text": "Synthetic"}


@pytest.fixture
def database():
    opened = Database(":memory:")
    yield opened
    opened.close()


class Owner:
    def __init__(self, database):
        self.database, self.prompts, self.written = database, [], []

    def run(self, program, *arguments, answers):
        remaining = iter(answers)

        def read(prompt):
            self.prompts.append(prompt)
            return next(remaining, "stop")

        program(self.database, *arguments, read, self.written.append)
        return "\n".join(self.written)


@pytest.fixture
def owner(database):
    return Owner(database)


def topic(name):
    return next(item for item in TOPICS if item.name == name)


def test_groups_match_the_approved_order():
    assert [item.name for item in TOPICS] == [
        "direction", "pay", "strengths", "leadership", "agents", "deal-breakers", "boundaries",
    ]  # fmt: skip
    keys = [question.key for question in ALL_QUESTIONS]
    assert len(keys) == len(set(keys))


@pytest.mark.parametrize("name", [item.name for item in TOPICS if item.questions])
def test_each_group_resumes_midway(owner, database, name):
    questions = topic(name).questions
    owner.run(run_topic, name, answers=[VALID[questions[0].kind.value], "stop"])
    assert list(database.topic_answers()) == [questions[0].key]
    owner.prompts.clear()
    owner.run(run_topic, name, answers=["skip"])
    assert questions[1].prompt in owner.prompts[0]


def test_answers_are_reflected_and_saved_as_statements(owner, database):
    output = owner.run(run_topic, "pay", answers=["$150,000", "180k"])
    assert "Saved: 150000" in output
    assert database.topic_answers()["pay_floor"] == "150000"
    statements = database._rows("SELECT statement FROM owner_statements")
    assert {"statement": "150000"} in statements


def test_back_skip_and_invalid_answers(owner, database):
    output = owner.run(run_topic, "pay", answers=["lots", "100k", "back", "120k", "skip"])
    assert "one whole number" in output
    answers = database.topic_answers()
    assert answers["pay_floor"] == "120000"
    assert answers["pay_target"] is None


def test_choice_accepts_an_owner_written_answer(owner, database):
    owner.run(run_topic, "deal-breakers", answers=["banking, space mining"])
    assert json.loads(database.topic_answers()["avoid_industries"]) == ["banking", "space mining"]


def test_boundary_names_become_confidential_terms(owner, database):
    owner.run(run_topic, "boundaries", answers=["Audits", "Project Bluebird; Heron", "CoreSys"])
    assert {(row["term"], row["kind"]) for row in database.terms()} == {
        ("Project Bluebird", "project"), ("Heron", "project"), ("CoreSys", "system"),
    }  # fmt: skip


def test_whole_interview_continues_through_every_group(owner):
    owner.run(run_interview, answers=["skip"] * 200)
    text = "\n".join(owner.prompts)
    assert all(question.prompt in text for question in ALL_QUESTIONS)
    assert "Which AI agents have you built" in text
    assert owner.database.agents() == []


def test_weekly_check_in_can_become_an_achievement(owner, database):
    answers = ["Shipped a synthetic guide", "yes", "", "Reviews fell by 3", "no"]
    owner.run(run_check_in, "weekly", answers=answers)
    (record,) = database.achievements()
    assert (record["statement"], record["claim_label"]) == ("Shipped a synthetic guide", "STATED")
    (saved,) = database.check_ins()
    assert saved["kind"] == "weekly"
    assert [answer for _, answer in json.loads(saved["transcript"])] == [
        "Shipped a synthetic guide", "yes", "", "Reviews fell by 3", "no",
    ]  # fmt: skip


def test_check_in_resumes_on_the_same_day(owner, database):
    owner.run(run_check_in, "weekly", answers=["Shipped a guide", "no", "stop"])
    owner.prompts.clear()
    owner.run(run_check_in, "weekly", answers=["Taught a class", "no", ""])
    assert "led or taught this week" in owner.prompts[0]
    assert len(database.check_ins()) == 1


def test_monthly_check_in_records_a_training(owner, database):
    answers = ["", "yes", "Risk Basics", "1", "New analysts", "6", "skip", "2030-01", "2030-02",
               "no", ""]  # fmt: skip
    owner.run(run_check_in, "monthly", answers=answers)
    (record,) = database.records("trainings_delivered")
    assert (record["format"], record["episodes"]) == ("YouTube series", 6)
    assert record["claim_label"] == "STATED"


def test_quarterly_check_in_keeps_or_changes_answers(owner, database):
    owner.run(run_topic, "pay", answers=["100k", "120k", "1", "skip", "1"])
    size = len(topic("direction").questions)
    owner.run(run_check_in, "quarterly", answers=["skip"] * size + ["", "130k", "", "", "", "stop"])
    assert database.topic_answers()["pay_floor"] == "100000"
    assert database.topic_answers()["pay_target"] == "130000"
    history = database._rows("SELECT answer FROM answer_history WHERE question = 'pay_target'")
    assert history == [{"answer": "120000"}]


def test_document_pilot_needs_confirmation_before_live(owner, database):
    from career_agent.db.career import Line, NewDocument

    agent_id = database.add_agent("Helper")
    document = NewDocument("a.txt", "a.txt", "resume", True, "c" * 64)
    span = database.spans(database.add_document(document, [Line("A pilot", "line 1")]))[0]
    database.link_agent_to_quote(agent_id, span["id"])
    start = ["personal", "p", "w", "t", "built"]
    owner.run(run_topic, "agents", answers=[*start, "live", "no", "live", "yes"])
    assert any("calls this agent a pilot" in prompt for prompt in owner.prompts)
    assert database.agent(agent_id)["stage"] == "live"


def test_stopping_before_saving_an_achievement_asks_again(owner, database):
    owner.run(run_check_in, "weekly", answers=["Shipped a synthetic guide", "stop"])
    assert database.achievements() == []
    owner.prompts.clear()
    output = owner.run(run_check_in, "weekly", answers=["yes"])
    assert "Save this as an achievement?" in owner.prompts[0]
    assert "Shipped a synthetic guide" in output
    assert [row["statement"] for row in database.achievements()] == ["Shipped a synthetic guide"]
    owner.prompts.clear()
    owner.run(run_check_in, "weekly", answers=[])
    assert "led or taught this week" in owner.prompts[0]


def test_internal_employer_question_promises_only_what_is_built():
    (question,) = [q for q in ALL_QUESTIONS if q.key == "internal_employers"]
    assert "never applies" not in question.prompt


def test_one_invalid_name_saves_nothing_and_asks_again(owner, database):
    output = owner.run(run_topic, "boundaries", answers=["Audits", "!!!; Project Bluebird"])
    assert "letter or number" in output
    assert "project_names" not in database.topic_answers()
    assert database.terms() == []
    owner.run(run_topic, "boundaries", answers=["Project Bluebird"])
    assert [row["term"] for row in database.terms()] == ["Project Bluebird"]


def test_crash_while_protecting_names_does_not_count_as_answered(owner, database, monkeypatch):
    with monkeypatch.context() as patch:
        patch.setattr(database, "add_term", mock.Mock(side_effect=KeyboardInterrupt))
        with pytest.raises(KeyboardInterrupt):
            owner.run(run_topic, "boundaries", answers=["Audits", "Project Bluebird"])
    assert "project_names" not in database.topic_answers()
