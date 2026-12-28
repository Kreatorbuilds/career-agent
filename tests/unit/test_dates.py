"""A date is proved only when the quote gives it the same meaning."""

import pytest

from career_agent.dates import dates_fit, ranges_in

CLOSED = "Manager, Example Co, 2015 - 2018"
OPEN = "Manager, Example Co, March 2015 to present"


def role(start, end):
    return {"start_date": start, "end_date": end}


@pytest.mark.parametrize(
    ("table", "values", "quote"),
    [
        ("roles", role("2015", "2018"), CLOSED),
        ("roles", role("2015-03", None), OPEN),
        ("roles", role(None, None), "Manager, Example Co"),
        ("roles", role("2018", "2020"), "Example Co, 2015 - 2018, then 2018 - 2020"),
        ("education", role(None, "2015"), "BSc, Example School, 2015"),
        ("trainings_delivered", role("2024-03", None), "Risk Basics webinar, March 2024"),
        ("certifications", {"issued": "2020", "expires": "2023"}, "Cert, 2020, expires 2023"),
        ("certifications", {"issued": "2020", "expires": "2023"}, "Cert, 2020 - 2023"),
        ("learning", {"completed_on": "2024"}, "AI Course, 2024"),
        ("skills", {"last_used": None}, "SQL"),
    ],
)
def test_dates_with_the_same_meaning_fit(table, values, quote):
    assert dates_fit(table, values, quote)


@pytest.mark.parametrize(
    ("table", "values", "quote"),
    [
        ("roles", role("2018", "2015"), CLOSED),
        ("roles", role("2015", None), CLOSED),
        ("roles", role(None, None), CLOSED),
        ("roles", role("2015-03", "2015-03"), OPEN),
        ("roles", role("2015", None), "Manager, Example Co, 2015"),
        ("roles", role("2015", "2020"), "Example Co, 2015 - 2018, then 2018 - 2020"),
        ("education", role(None, "2015"), "BSc, Example School, 2015 - 2018"),
        ("education", role("2015", None), "BSc, Example School, 2015"),
        ("certifications", {"issued": "2023", "expires": "2020"}, "Cert, 2020, expires 2023"),
        ("certifications", {"issued": "2023"}, "Cert, expires 2023"),
        ("certifications", {"expires": "2023"}, "Cert, 2023"),
        ("learning", {"completed_on": "2015"}, "AI Course, 2015 - 2018"),
        ("learning", {"completed_on": "2025"}, "AI Course, 2024"),
    ],
)
def test_dates_with_another_meaning_do_not_fit(table, values, quote):
    assert not dates_fit(table, values, quote)


def test_every_range_is_found():
    assert ranges_in("2015 - 2018, then Jan 2019 to now") == [("2015", "2018"), ("2019-01", None)]
