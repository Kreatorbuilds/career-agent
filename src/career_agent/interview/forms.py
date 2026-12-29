"""Short forms for records that have several fields."""

from dataclasses import dataclass

from career_agent.dates import PRESENT
from career_agent.interview.ask import Read, Write, ask, full_prompt, parse_answer
from career_agent.interview.questions import AnswerKind
from career_agent.safety.claims import STATED, VERIFIED

TRAINING_FORMATS = ("YouTube series", "workshop", "webinar", "course", "talk")


@dataclass(frozen=True)
class Field:
    name: str
    prompt: str
    kind: AnswerKind = AnswerKind.TEXT
    choices: tuple[str, ...] = ()
    other: bool = False
    required: bool = False


_START = Field("start_date", "Start date, such as 2025-03?", AnswerKind.DATE)
_END = Field("end_date", "End date, or present if it has not ended?", AnswerKind.DATE)
_LINK = Field("link", "Link?")
FORMS = {
    "achievements": (
        Field("statement", "What did you do, and what was the result?", required=True),
    ),
    "skills": (Field("name", "Skill?", required=True),),
    "roles": (
        Field("title", "Job title?", required=True),
        Field("employer", "Employer?", required=True),
        _START,
        _END,
    ),
    "education": (
        Field("name", "Degree or program?", required=True),
        Field("issuer", "School?"),
        _START,
        _END,
    ),
    "certifications": (
        Field("name", "Certification name?", required=True),
        Field("issuer", "Who issued it?"),
        Field("issued", "Issue date, such as 2025-03?", AnswerKind.DATE),
        _LINK,
    ),
    "trainings_delivered": (
        Field("title", "Training title?", required=True),
        Field("format", "Format?", AnswerKind.CHOICE, TRAINING_FORMATS, other=True),
        Field("audience", "Who was it for?"),
        Field("episodes", "How many episodes or sessions?", AnswerKind.NUMBER),
        _LINK,
        _START,
        _END,
    ),
    "learning": (
        Field("course", "Course name?", required=True),
        Field("provider", "Provider?"),
        Field("hours", "How many hours?", AnswerKind.HOURS),
        Field("completed_on", "Completion date, such as 2025-03?", AnswerKind.DATE),
        _LINK,
    ),
}

Values = dict[str, str | int | float | None]
# What the owner calls each kind of record.
RECORD_NAMES = {
    "achievement": "achievements",
    "job": "roles",
    "skill": "skills",
    "training": "trainings_delivered",
    "certification": "certifications",
    "education": "education",
    "course": "learning",
}
MEANING = {
    VERIFIED: "VERIFIED (a document you checked says the same thing)",
    STATED: "STATED (your own words, not shown by a checked document)",
}


def _ask_field(
    read: Read, write: Write, field: Field, default: str | int | float | None
) -> str | int | float | None:
    prompt = full_prompt(field)
    if default is not None:
        prompt += f" [{default}] Press Return to accept."
    while True:
        text = ask(read, prompt)
        if field.name == _END.name and text.lower() == PRESENT:
            return None
        if not text and default is not None:
            return default
        if text.lower() == "skip" and not field.required:
            return None
        try:
            if text.lower() in ("skip", "back"):
                raise ValueError("This one is needed. Type stop to leave it for later.")
            return parse_answer(field, text)
        except ValueError as error:
            write(str(error))


def fill_form(read: Read, write: Write, table: str, defaults: Values) -> Values:
    values: Values = {}
    for field in FORMS[table]:
        default = defaults.get(field.name)
        if field.name == _END.name and field.name in defaults and default is None:
            default = PRESENT  # the document says that it has not ended
        answer = _ask_field(read, write, field, default)
        values[field.name] = None if answer == PRESENT and field.name == _END.name else answer
    return values
