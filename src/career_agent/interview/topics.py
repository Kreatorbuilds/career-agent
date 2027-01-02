"""The seven question groups. Each answer is saved at once, so any group can stop and resume."""

import json
from dataclasses import dataclass

from career_agent.db.database import Database
from career_agent.interview.ask import (
    Read,
    Write,
    ask,
    full_prompt,
    parse_answer,
    run_until_stopped,
    shown,
)
from career_agent.interview.questions import AnswerKind
from career_agent.interview.session import HELP, interview_agents

INDUSTRIES = (
    "banking", "insurance", "health care", "technology", "government", "consulting",
)  # fmt: skip


@dataclass(frozen=True)
class TopicQuestion:
    key: str
    prompt: str
    kind: AnswerKind = AnswerKind.TEXT
    choices: tuple[str, ...] = ()
    other: bool = True
    term_kind: str | None = None  # the answers are confidential names of this kind


@dataclass(frozen=True)
class Topic:
    name: str
    title: str
    questions: tuple[TopicQuestion, ...] = ()  # empty for agents, which has its own interview


Q = TopicQuestion
TOPICS = (
    Topic("direction", "Direction", (
        Q("role_in_3_years", "What role do you want in 3 years?"),
        Q("energizing_industries", "Which industries energize you?", AnswerKind.SEVERAL,
          INDUSTRIES),
        Q("draining_industries", "Which industries drain you?", AnswerKind.SEVERAL, INDUSTRIES),
        Q("strongest_frameworks", "Which regulators and frameworks do you know best?",
          AnswerKind.LIST),
    )),
    Topic("pay", "Pay and logistics", (
        Q("pay_floor", "What is the lowest base salary you would accept?", AnswerKind.NUMBER),
        Q("pay_target", "What total yearly pay are you aiming for?", AnswerKind.NUMBER),
        Q("work_location", "Where are you willing to work?", AnswerKind.CHOICE,
          ("remote only", "remote or hybrid", "anywhere")),
        Q("hybrid_limits", "If hybrid, which area, and how many office days a week at most?"),
        Q("travel_limit", "How much travel is acceptable?", AnswerKind.CHOICE,
          ("none", "up to 10%", "up to 25%", "up to 50%", "any amount")),
    )),
    Topic("strengths", "Undervalued strengths", (
        Q("relied_on_1", "What do colleagues rely on you for that your resume misses?"),
        Q("relied_on_2", "What is a second thing they rely on you for?"),
        Q("relied_on_3", "What is a third?"),
        Q("largest_scope", "What is the largest scope you have led? Consider people, budget, "
          "regions, and systems."),
        Q("trainings", "Which trainings have you delivered, including video series?",
          AnswerKind.LIST),
        Q("informal_automation", "What AI or automation have you designed outside a formal role?"),
    )),
    Topic("leadership", "Leadership and voice", (
        Q("leadership_style", "How would your team describe your leadership style?"),
        Q("writing_sample", "Which writing sounds most like you? Paste one paragraph, or name a "
          "file in your documents folder."),
        Q("words_to_avoid", "Which words or phrases should never appear in your drafts?",
          AnswerKind.LIST),
        Q("hard_story", "Tell a story from a hard audit or incident. What happened, what did you "
          "do, and how did it end?"),
    )),
    Topic("agents", "AI agents"),
    Topic("deal-breakers", "Deal breakers", (
        Q("avoid_industries", "Which industries would you turn down?", AnswerKind.SEVERAL,
          INDUSTRIES),
        Q("avoid_stages", "Which kinds of company would you turn down?", AnswerKind.SEVERAL,
          ("early startup", "growing startup", "large public company", "government", "none")),
        Q("travel_breaker", "What kind of travel would rule a role out?"),
        Q("reporting_lines", "Which reporting lines would you turn down?"),
        Q("minimum_level", "What is the lowest level you would accept?", AnswerKind.CHOICE,
          ("manager", "senior manager", "director", "senior director", "vice president")),
    )),
    Topic("boundaries", "Boundaries", (
        Q("generalize_topics", "Which topics must stay general in anything public?",
          AnswerKind.LIST),
        Q("project_names", "Which project names are confidential?", AnswerKind.LIST,
          term_kind="project"),
        Q("system_names", "Which system names are confidential?", AnswerKind.LIST,
          term_kind="system"),
        Q("client_names", "Which client names are confidential?", AnswerKind.LIST,
          term_kind="client"),
        Q("internal_employers", "Which employers count as internal? You apply to these yourself.",
          AnswerKind.LIST),
        Q("never_contact", "Who must never be contacted?", AnswerKind.LIST),
    )),
)  # fmt: skip


def find_topic(name: str) -> Topic:
    for topic in TOPICS:
        if topic.name == name:
            return topic
    raise ValueError(f"Choose from: {', '.join(topic.name for topic in TOPICS)}.")


def _save(database: Database, topic: Topic, question: TopicQuestion, text: str) -> str:
    answer = parse_answer(question, text)
    with database.saving():  # an answer never counts unless every name in it is protected
        database.save_topic_answer(question.key, topic.title, answer)
        if question.term_kind:
            for name in json.loads(str(answer)):
                database.add_term(name, question.term_kind)
    return shown(answer)


def _ask_topic(database: Database, topic: Topic, read: Read, write: Write) -> None:
    if not topic.questions:
        interview_agents(database, read, write)
        return
    announced = False
    while True:
        answered = database.topic_answers()
        remaining = [question for question in topic.questions if question.key not in answered]
        if not remaining:
            return
        if not announced:
            write(f"\n--- {topic.title} ---")
            announced = True
        question = remaining[0]
        text = ask(read, full_prompt(question))
        if text.lower() == "back":
            earlier = topic.questions[: topic.questions.index(question)]
            if earlier:
                database.clear_topic_answer(earlier[-1].key)
            else:
                write("This is the first question in this group.")
        elif text.lower() == "skip":
            database.save_topic_answer(question.key, topic.title, None)
        else:
            try:
                write(f"Saved: {_save(database, topic, question, text)}")
            except ValueError as error:
                write(str(error))


def review_topic(database: Database, topic: Topic, read: Read, write: Write) -> None:
    """Show each saved answer, so the owner can keep it or change it."""
    write(f"\n--- {topic.title} ---")
    for question in topic.questions:
        current = database.topic_answers().get(question.key)
        prompt = full_prompt(question)
        if current is not None:
            prompt += f"\nSaved answer: {shown(current)}. Press Return to keep it."
        while True:
            text = ask(read, prompt)
            if text.lower() == "skip" or (not text and current is not None):
                break
            try:
                write(f"Saved: {_save(database, topic, question, text)}")
                break
            except ValueError as error:
                write(str(error))


def run_topic(database: Database, name: str, read: Read, write: Write) -> None:
    topic = find_topic(name)
    write(HELP)
    run_until_stopped(lambda: _ask_topic(database, topic, read, write), write)


def run_interview(database: Database, read: Read, write: Write) -> None:
    def conversation() -> None:
        for topic in TOPICS:
            _ask_topic(database, topic, read, write)
        write("\nThe interview is complete.")

    write(HELP)
    run_until_stopped(conversation, write)
