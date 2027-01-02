"""Form values guessed from one line. The owner confirms every one."""

import pytest

from career_agent.dates import as_iso, date_range, dates_in
from career_agent.ingest.guess import guess


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Jan 2020 - Present", ("2020-01", None)),
        ("March 2019 \u2013 Sept. 2021", ("2019-03", "2021-09")),
        ("03/2019 to 11/2021", ("2019-03", "2021-11")),
        ("2015-02 to 2018-06", ("2015-02", "2018-06")),
        ("2015-2018", ("2015", "2018")),
        ("Reviewed 2015 files", None),
    ],
)
def test_date_ranges(text, expected):
    assert date_range(text) == expected


def test_single_dates():
    assert dates_in("Issued May 2017, renewed 2020-05") == {"2017-05", "2020-05"}
    with pytest.raises(ValueError, match="year"):
        as_iso("soon")


@pytest.mark.parametrize(
    ("table", "text", "expected"),
    [
        ("roles", "Risk Lead | Example Mutual | 2015 - 2018",
         {"title": "Risk Lead", "employer": "Example Mutual",
          "start_date": "2015", "end_date": "2018"}),
        ("roles", "Risk Lead at Sample Financial (2015 to present)",
         {"title": "Risk Lead", "employer": "Sample Financial",
          "start_date": "2015", "end_date": None}),
        ("roles", "2015 - 2018", {"start_date": "2015", "end_date": "2018"}),
        ("certifications", "Example Certificate, Example Institute, 2017-05, https://example.com/1",
         {"name": "Example Certificate", "issuer": "Example Institute", "issued": "2017-05",
          "link": "https://example.com/1"}),
        ("learning", "Synthetic Course, Example School, 12 hours",
         {"course": "Synthetic Course", "provider": "Example School", "hours": 12}),
        ("trainings_delivered", "Risk Basics webinar", {"title": "Risk Basics webinar",
                                                        "format": "webinar"}),
    ],
)  # fmt: skip
def test_form_guesses(table, text, expected):
    assert guess(table, text) == expected
