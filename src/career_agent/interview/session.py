"""Run the interview one question at a time.

Reading and printing are passed in, so tests can use scripted synthetic answers.
"""

import json
import re
from collections.abc import Callable

from career_agent.db.agents import Database, DuplicateAgent, Record
from career_agent.interview.questions import (
    AGENT_STEPS,
    CHECK_IN_GROUPS,
    CHECK_IN_QUESTION,
    QUESTIONS,
    AnswerKind,
    Step,
)
from career_agent.safety.evidence import result_problems

Read = Callable[[str], str]
Write = Callable[[str], None]

HELP = "Type skip to leave a gap, back to redo the last answer, or stop to finish later."
YES, NO = ("yes", "y"), ("no", "n")


class Stopped(Exception):
    """The owner chose to stop. Everything answered so far is saved."""


def _ask(read: Read, prompt: str) -> str:
    try:
        answer = read(f"\n{prompt}\n> ").strip()
    except EOFError:
        raise Stopped from None
    if answer.lower() == "stop":
        raise Stopped
    return answer


def _pick(text: str, choices: tuple[str, ...]) -> str:
    cleaned = text.strip().lower()
    if cleaned.isdecimal() and 1 <= int(cleaned) <= len(choices):
        return choices[int(cleaned) - 1]
    if cleaned in choices:
        return cleaned
    raise ValueError(f"Please choose from: {', '.join(choices)}.")


def _yes_or_no(text: str) -> int:
    if text.lower() in YES:
        return 1
    if text.lower() in NO:
        return 0
    raise ValueError("Please answer yes or no.")


def parse_answer(step: Step, text: str) -> str | int:
    if not text:
        raise ValueError("Please enter an answer, or type skip.")
    if step.kind is AnswerKind.CHOICE:
        return _pick(text, step.choices)
    if step.kind is AnswerKind.SEVERAL:
        picked = {_pick(part, step.choices) for part in text.split(",")}
        return json.dumps([choice for choice in step.choices if choice in picked])
    if step.kind is AnswerKind.YES_NO:
        return _yes_or_no(text)
    if step.kind is AnswerKind.DATE and not re.fullmatch(r"\d{4}(-(0[1-9]|1[0-2]))?", text):
        raise ValueError("Please use a year or a year and month, such as 2025 or 2025-03.")
    return text


def _full_prompt(step: Step) -> str:
    if not step.choices:
        return step.prompt
    options = "  ".join(f"{number}. {name}" for number, name in enumerate(step.choices, 1))
    several = " (separate more than one with commas)" if step.kind is AnswerKind.SEVERAL else ""
    return f"{step.prompt}\n{options}{several}"


def _steps_for(database: Database, agent_id: int) -> tuple[list[Step], list[Step]]:
    """Return the answered steps and the steps still to ask, in order."""
    agent, done = database.agent(agent_id), database.completed(agent_id)
    applicable = [step for step in AGENT_STEPS if step.applies(agent)]
    answered = [step for step in applicable if step.field in done]
    return answered, [step for step in applicable if step.field not in done]


def _previous_step(step: Step, answered: list[Step]) -> Step | None:
    earlier = [item for item in answered if AGENT_STEPS.index(item) < AGENT_STEPS.index(step)]
    return earlier[-1] if earlier else None


def _interview_agent(database: Database, agent_id: int, read: Read, write: Write) -> None:
    answered, remaining = _steps_for(database, agent_id)
    if remaining:
        write(f"\n--- {database.agent(agent_id)['name']} ---")
    while remaining:
        step = remaining[0]
        text = _ask(read, _full_prompt(step))
        if text.lower() == "back":
            previous = _previous_step(step, answered)
            if previous is None:
                write("This is the first question for this agent.")
            else:
                database.clear_answer(agent_id, previous.field)
        elif text.lower() == "skip":
            database.save_answer(agent_id, step.field, None)
        else:
            try:
                database.save_answer(agent_id, step.field, parse_answer(step, text))
            except ValueError as error:
                write(str(error))
        answered, remaining = _steps_for(database, agent_id)


def _collect_names(database: Database, read: Read, write: Write, prompt: str) -> None:
    question = f"{prompt}\nEnter one name at a time. Press Return on an empty line when done."
    while name := _ask(read, question):
        try:
            database.add_agent(name)
        except DuplicateAgent as error:
            write(str(error))
        question = "Next agent name, or Return if done."


def _report_gaps(database: Database, write: Write) -> None:
    for agent in database.agents():
        if agent["result_claim"] and (problems := result_problems(agent)):
            fixes = "; ".join(problems)
            write(f"{agent['name']}: this result cannot be used yet. To fix: {fixes}.")


def _interview_all(database: Database, read: Read, write: Write) -> None:
    for agent in database.agents():
        _interview_agent(database, agent["id"], read, write)
    if database.agents() and database.overall_answer() is None:
        answer = _ask(read, QUESTIONS[13])
        if answer and answer.lower() not in ("skip", "back"):
            database.save_overall_answer(answer)
    _report_gaps(database, write)
    write("\nThat is everything for now.")


def _run(conversation: Callable[[], None], write: Write) -> None:
    write(HELP)
    try:
        conversation()
    except Stopped:
        write("\nStopped. Run the interview again to continue where you left off.")


def run_interview(database: Database, read: Read, write: Write) -> None:
    def conversation() -> None:
        if not database.agents():
            _collect_names(database, read, write, QUESTIONS[1])
        _interview_all(database, read, write)

    _run(conversation, write)


def _ask_yes_or_no(read: Read, write: Write, prompt: str) -> bool:
    while True:
        try:
            return bool(_yes_or_no(_ask(read, f"{prompt} yes or no")))
        except ValueError as error:
            write(str(error))


def _check_in_agent(database: Database, agent: Record, read: Read, write: Write) -> None:
    for prompt, fields in CHECK_IN_GROUPS:
        if _ask_yes_or_no(read, write, f"{agent['name']}: {prompt}"):
            database.reopen(agent["id"], fields)
            _interview_agent(database, agent["id"], read, write)


def run_check_in(database: Database, read: Read, write: Write) -> None:
    def conversation() -> None:
        existing = database.agents()
        note = _ask(read, CHECK_IN_QUESTION)
        if note and note.lower() != "skip":
            database.add_check_in(note)
        _collect_names(database, read, write, "Names of any new agents?")
        for agent in existing:
            _check_in_agent(database, agent, read, write)
        _interview_all(database, read, write)

    _run(conversation, write)
