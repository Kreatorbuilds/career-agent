"""A claim is verified only when a quote says the same thing."""

import pytest

from career_agent.safety.claims import supported_by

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
