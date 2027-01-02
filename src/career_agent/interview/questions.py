"""Interview questions and the agent field that each answer fills.

The wording of the 13 questions comes from docs/interview.md. Follow-ups collect the fields that
the 13 questions do not ask for directly.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import Enum

QUESTIONS = {
    1: "Which AI agents have you built, deployed, or managed at work, for clients, or for your own "
    "businesses? Include small ones and ones that were retired.",
    2: "What problem did it solve, and who felt that problem?",
    3: "What does the agent do, from the input it receives to the output it produces?",
    4: "What was your part? Built it, deployed it, manage it, led the team, or a mix?",
    5: "What stage is it in: prototype, pilot, live, or retired? Since when?",
    6: "What changed because of it? Consider time, errors, cost, coverage, risk, and speed.",
    7: "What was the situation before, and how do you know the number is right?",
    8: "How do you review its output, and what do you look for first?",
    9: "Describe a time it was wrong, or gave you several drafts. How did you know which was "
    "correct?",
    10: "How did the output get used in the business? What decision or process did it change?",
    11: "How do you measure success, and how do you explain it to leaders?",
    12: "What can be said publicly, and what must be generalized or left out?",
    13: "Across all your agents, what do you do that someone who only builds them would miss?",
}
CHECK_IN_QUESTION = "Any new agents, stage changes, new results, or notable mistakes caught?"


class AnswerKind(Enum):
    TEXT = "text"
    CHOICE = "choice"
    SEVERAL = "several"
    YES_NO = "yes_no"
    DATE = "date"
    NUMBER = "number"  # a whole number
    HOURS = "hours"
    LIST = "list"


Agent = Mapping[str, object]


def _always(_agent: Agent) -> bool:
    return True


def _has_result(agent: Agent) -> bool:
    return bool(agent["result_claim"])


def _has_number(agent: Agent) -> bool:
    return _has_result(agent) and agent["result_kind"] != "change"


def _is_estimate(agent: Agent) -> bool:
    return _has_result(agent) and agent["result_kind"] == "estimate"


@dataclass(frozen=True)
class Step:
    field: str
    prompt: str
    kind: AnswerKind = AnswerKind.TEXT
    choices: tuple[str, ...] = ()
    applies: Callable[[Agent], bool] = _always
    other: bool = False


AGENT_STEPS = (
    Step(
        "context",
        "Where did you use this agent?",
        AnswerKind.CHOICE,
        ("employer", "client", "own business", "personal"),
    ),
    Step("problem", QUESTIONS[2]),
    Step("what_it_does", QUESTIONS[3]),
    Step("platform", "Which tools and models does it use?"),
    Step(
        "owner_role",
        QUESTIONS[4],
        AnswerKind.SEVERAL,
        ("built", "deployed", "managed", "led the team"),
    ),
    Step("stage", QUESTIONS[5], AnswerKind.CHOICE, ("prototype", "pilot", "live", "retired")),
    Step(
        "stage_since",
        "Since when? Enter a year or a year and month, such as 2025-03.",
        AnswerKind.DATE,
    ),
    Step("result_claim", QUESTIONS[6] + " Give the one main result, or type skip if none yet."),
    Step(
        "result_kind",
        "Is that a measured number, an estimate, or a change with no number?",
        AnswerKind.CHOICE,
        ("measured", "estimate", "change"),
        _has_result,
    ),
    Step(
        "result_baseline",
        QUESTIONS[7] + " First, what was the situation before?",
        applies=_has_number,
    ),
    Step("result_method", "How was the number measured or worked out?", applies=_has_number),
    Step("result_evidence", "What proves it? Give a file name or link.", applies=_has_result),
    Step(
        "estimate_approved",
        "Do you approve using this, labeled as an estimate?",
        AnswerKind.YES_NO,
        applies=_is_estimate,
    ),
    Step("oversight_review", QUESTIONS[8]),
    Step("oversight_escalation", "When does the work go to a person?"),
    Step("oversight_mistake", QUESTIONS[9]),
    Step("business_use", QUESTIONS[10]),
    Step("success_reporting", QUESTIONS[11]),
    Step(
        "confidentiality",
        QUESTIONS[12],
        AnswerKind.CHOICE,
        ("public", "generalize", "confidential"),
    ),
    Step("confidentiality_notes", "What exactly must be generalized or left out?"),
    Step("public_name", "What name is safe to publish for this agent?"),
)

AGENT_FIELDS = tuple(step.field for step in AGENT_STEPS)

# Parts of an agent record that can be changed. Linked fields are always asked again together.
_LINKED = {
    "stage": ("stage", "stage_since"),
    "result": tuple(name for name in AGENT_FIELDS if name.startswith("result_"))
    + ("estimate_approved",),
}
AGENT_PARTS = {
    **{
        name.replace("_", " "): (name,)
        for name in AGENT_FIELDS
        if not any(name in fields for fields in _LINKED.values())
    },
    **_LINKED,
}

# Monthly check-in: a yes reopens only the fields listed beside the question.
CHECK_IN_GROUPS = (
    ("Has the stage changed?", ("stage", "stage_since")),
    (
        "Is there a new or corrected result?",
        (
            "result_claim",
            "result_kind",
            "result_baseline",
            "result_method",
            "result_evidence",
            "estimate_approved",
        ),
    ),
    ("Did you catch a notable mistake?", ("oversight_mistake",)),
)
