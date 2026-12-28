"""A claim is verified only when a quote says the same thing."""

import pytest

from career_agent.safety.claims import amount_supported, supported_by

QUOTE = "• Helped cut late reviews from 1,800 to 600 a quarter, in about 2 years"


@pytest.mark.parametrize(
    "statement",
    [
        "Helped cut late reviews from 1,800 to 600 a quarter, in about 2 years",
        "helped cut late reviews from 1800 to 600 a quarter in about 2 years.",
    ],
)
def test_same_words_and_numbers_are_supported(statement):
    assert supported_by(statement, QUOTE)


@pytest.mark.parametrize(
    "statement",
    [
        "Cut late reviews from 1,800 to 600 a quarter",
        "Helped cut late reviews from 1,800 to 500 a quarter",
        "Helped cut late reviews from 600 to 1,800 a quarter",
        "Helped cut late reviews from 1,800 to 600 a quarter, in 2 years",
        "Helped cut all late reviews",
        "",
        "...",
    ],
)
def test_changed_meaning_is_not_supported(statement):
    assert not supported_by(statement, QUOTE)


@pytest.mark.parametrize(
    ("statement", "quote"),
    [
        ("Reduced cost by 5%", "Reduced cost by 5"),
        ("Grew sales by 12", "Grew sales by 1.2"),
        ("Saved $3", "Saved $3M"),
        ("Saved 3", "Saved 3 million"),
        ("Led teams of 4", "Led teams of 4 and 9"),
        ("Cut late reviews from 18 to 6", "Cut late reviews from 18 to 6 a quarter"),
        ("Margin moved 5% in a year", "Margin moved -5% in a year"),
        ("Cut costs by 5% overall", "Cut costs by 5% overall if approved"),
        ("Won the contract", "Failed: Won the contract"),
        ("Led the rollout", "Did not lead: Led the rollout"),
        ("Managed the budget", "Managed the budget (planned)"),
    ],
)
def test_units_decimals_and_qualifiers_matter(statement, quote):
    assert not supported_by(statement, quote)


def test_part_of_a_plain_quote_is_supported():
    assert supported_by("Led a team of 4", "Led a team of 4 and ran weekly reviews")


@pytest.mark.parametrize(
    ("amount", "quote"),
    [
        (6, "Hosted Safety Talks, 6 episodes"),
        (6, "Hosted 6 sessions, 2024"),
        (6, "Episodes: 6"),
        (1200, "Hosted 1,200 sessions"),
    ],
)
def test_amount_with_its_unit_is_supported(amount, quote):
    assert amount_supported("episodes", amount, quote)


@pytest.mark.parametrize(
    ("amount", "quote"),
    [
        (12, "AI Course, 12 hours"),
        (12.0, "AI Course - 12 hours, 2024"),
        (1.5, "AI Course (1.5 hrs)"),
        (12, "AI Course, 12-hour program"),
    ],
)
def test_hours_with_their_unit_are_supported(amount, quote):
    assert amount_supported("hours", amount, quote)


@pytest.mark.parametrize(
    ("amount", "quote"),
    [
        (12, "AI Course 12"),
        (12, "AI Course, 13 hours"),
        (2, "AI Course, 1.2 hours"),
        (12, "AI Course, 12 weeks"),
        (12, "AI Course, 12 hours per week"),
        (12, "AI Course, 12 hours/week"),
        (12, "AI Course, 12 hours a week"),
        (12, "AI Course, 6 to 12 hours"),
        (12, "AI Course, 6-12 hours"),
        (2, "AI Course, 2 hours, 30 minutes"),
        (2, "AI Course, 2 hours 30"),
        (12, "AI Course, about 12 hours"),
        (12, "AI Course, 12 hours planned"),
        (200, "AI Course, 1,200 hours"),
    ],
)
def test_other_amounts_are_not_supported(amount, quote):
    assert not amount_supported("hours", amount, quote)
