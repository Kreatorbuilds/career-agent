"""Run the interview one question at a time.

Reading and printing are passed in, so tests can use scripted synthetic answers.
"""

from career_agent.db.agents import DuplicateAgent
from career_agent.db.connection import Record
from career_agent.db.database import Database
from career_agent.interview.ask import (
    Read,
    Write,
    ask,
    ask_yes_or_no,
    full_prompt,
    parse_answer,
)
from career_agent.interview.questions import (
    AGENT_STEPS,
    CHECK_IN_GROUPS,
    CHECK_IN_QUESTION,
    QUESTIONS,
    Step,
)
from career_agent.safety.evidence import result_problems

HELP = "Type skip to leave a gap, back to redo the last answer, or stop to finish later."


def _steps_for(
    database: Database, agent_id: int, only: tuple[str, ...] | None
) -> tuple[list[Step], list[Step]]:
    """Return the answered steps and the steps still to ask, in order."""
    agent, done = database.agent(agent_id), database.completed(agent_id)
    applicable = [
        step for step in AGENT_STEPS if step.applies(agent) and (not only or step.field in only)
    ]
    answered = [step for step in applicable if step.field in done]
    return answered, [step for step in applicable if step.field not in done]


def _previous_step(step: Step, answered: list[Step]) -> Step | None:
    earlier = [item for item in answered if AGENT_STEPS.index(item) < AGENT_STEPS.index(step)]
    return earlier[-1] if earlier else None


def _save_agent_answer(
    database: Database,
    agent_id: int,
    step: Step,
    answer: str | int | float,
    read: Read,
    write: Write,
) -> None:
    """Ask before a pilot named in a document is recorded as live."""
    agent = database.agent(agent_id)
    if step.field == "stage" and answer == "live" and agent["document_stage"]:
        prompt = f"A document calls this agent a {agent['document_stage']}. Did it go live later?"
        if not ask_yes_or_no(read, write, prompt):
            return
        database.confirm_agent_moved_on(agent_id)
    database.save_answer(agent_id, step.field, answer)


def _interview_agent(
    database: Database,
    agent_id: int,
    read: Read,
    write: Write,
    only: tuple[str, ...] | None = None,
) -> None:
    """Ask the questions still open, or only those for the given fields."""
    answered, remaining = _steps_for(database, agent_id, only)
    if remaining:
        write(f"\n--- {database.agent(agent_id)['name']} ---")
    while remaining:
        step = remaining[0]
        text = ask(read, full_prompt(step))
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
                answer = parse_answer(step, text)
                _save_agent_answer(database, agent_id, step, answer, read, write)
            except ValueError as error:
                write(str(error))
        answered, remaining = _steps_for(database, agent_id, only)


def _collect_names(database: Database, read: Read, write: Write, prompt: str) -> None:
    question = f"{prompt}\nEnter one name at a time. Press Return on an empty line when done."
    while (name := ask(read, question)) and name.lower() not in ("skip", "back"):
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
        answer = ask(read, QUESTIONS[13])
        if answer and answer.lower() not in ("skip", "back"):
            database.save_overall_answer(answer)
    _report_gaps(database, write)


def change_agent(
    database: Database, agent_id: int, fields: tuple[str, ...], read: Read, write: Write
) -> None:
    """Ask some questions again. The earlier answers are kept in the agent's history."""
    database.reopen(agent_id, fields)
    _interview_agent(database, agent_id, read, write, fields)


def interview_agents(database: Database, read: Read, write: Write) -> None:
    if not database.agents():
        _collect_names(database, read, write, QUESTIONS[1])
    _interview_all(database, read, write)


def _check_in_agent(database: Database, agent: Record, read: Read, write: Write) -> None:
    for prompt, fields in CHECK_IN_GROUPS:
        if ask_yes_or_no(read, write, f"{agent['name']}: {prompt}"):
            database.reopen(agent["id"], fields)
            _interview_agent(database, agent["id"], read, write)


def check_in_agents(database: Database, check_in_id: int, read: Read, write: Write) -> None:
    existing = database.agents()
    answered = {prompt for prompt, _ in database.check_in_transcript(check_in_id)}
    if CHECK_IN_QUESTION not in answered:
        database.add_check_in_answer(check_in_id, CHECK_IN_QUESTION, ask(read, CHECK_IN_QUESTION))
    _collect_names(database, read, write, "Names of any new agents?")
    for agent in existing:
        _check_in_agent(database, agent, read, write)
    _interview_all(database, read, write)
