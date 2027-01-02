"""A number is saved exactly as the owner gave it, or refused."""

import pytest

from career_agent.ingest.guess import guess
from career_agent.interview.ask import parse_answer
from career_agent.interview.forms import FORMS, Field
from career_agent.interview.questions import AnswerKind

HOURS = next(field for field in FORMS["learning"] if field.name == "hours")
EPISODES = next(field for field in FORMS["trainings_delivered"] if field.name == "episodes")
PAY = Field("pay", "Pay?", AnswerKind.NUMBER)


@pytest.mark.parametrize(
    ("field", "typed", "saved"),
    [
        (HOURS, "1.5", 1.5), (HOURS, "2.5 hours", 2.5), (HOURS, "12", 12), (HOURS, "1,200", 1200),
        (EPISODES, "6", 6), (PAY, "150k", 150_000), (PAY, "$150,500", 150_500),
        (PAY, "1.5m", 1_500_000),
    ],
)  # fmt: skip
def test_number_is_kept_exactly(field, typed, saved):
    assert parse_answer(field, typed) == saved


@pytest.mark.parametrize(
    ("field", "typed"),
    [(EPISODES, "2.5"), (PAY, "1.5"), (HOURS, "1,5"), (HOURS, "-2"), (HOURS, "12k"), (PAY, "1,5")],
)
def test_number_that_would_change_is_refused(field, typed):
    with pytest.raises(ValueError, match="number"):
        parse_answer(field, typed)


@pytest.mark.parametrize(
    ("text", "hours", "provider"),
    [
        ("AI Course, Example Org, 1.5 hours", 1.5, "Example Org"),
        ("AI Course, Example Org, 12 hours", 12, "Example Org"),
        ("AI Course, Example Org, 1,200 hours", 1200, "Example Org"),
    ],
)
def test_whole_amount_of_hours_is_suggested(text, hours, provider):
    values = guess("learning", text)
    assert (values["hours"], values["provider"]) == (hours, provider)


@pytest.mark.parametrize("text", ["Course, 6-12 hours", "Course, 1/2 hours", "Course, <2 hours"])
def test_unclear_hours_are_not_suggested(text):
    assert "hours" not in guess("learning", text)


def test_part_of_a_count_is_not_suggested():
    assert "episodes" not in guess("trainings_delivered", "Safety Talks, 2.5 sessions")
    assert guess("trainings_delivered", "Safety Talks, 6 sessions")["episodes"] == 6
