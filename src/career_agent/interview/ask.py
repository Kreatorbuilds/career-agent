"""Ask one question and check the answer."""

import json
import re
from collections.abc import Callable
from typing import Protocol

from career_agent.interview.questions import AnswerKind

Read = Callable[[str], str]
Write = Callable[[str], None]
YES, NO = ("yes", "y"), ("no", "n")
_NUMBER = re.compile(r"[$\u20ac\u00a3]?\s*(\d+(?:\.\d+)?)\s*(k|m)?", re.IGNORECASE)
_SCALE = {"k": 1_000, "m": 1_000_000}


class Stopped(Exception):
    """The owner chose to stop. Everything answered so far is saved."""


class Question(Protocol):
    @property
    def prompt(self) -> str: ...
    @property
    def kind(self) -> AnswerKind: ...
    @property
    def choices(self) -> tuple[str, ...]: ...
    @property
    def other(self) -> bool: ...


def ask(read: Read, prompt: str) -> str:
    try:
        answer = read(f"\n{prompt}\n> ").strip()
    except EOFError:
        raise Stopped from None
    if answer.lower() == "stop":
        raise Stopped
    return answer


def pick(text: str, choices: tuple[str, ...], *, other: bool = False) -> str:
    cleaned = text.strip()
    if cleaned.isdecimal() and 1 <= int(cleaned) <= len(choices):
        return choices[int(cleaned) - 1]
    for choice in choices:
        if cleaned.lower() == choice.lower():
            return choice
    if other and cleaned and not cleaned.isdecimal():
        return cleaned
    raise ValueError(f"Please choose from: {', '.join(choices)}.")


def _yes_or_no(text: str) -> int:
    if text.lower() in YES:
        return 1
    if text.lower() in NO:
        return 0
    raise ValueError("Please answer yes or no.")


def _several(question: Question, text: str) -> str:
    picked = {pick(part, question.choices, other=question.other): None for part in text.split(",")}
    known = [choice for choice in question.choices if choice in picked]
    added = [choice for choice in picked if choice not in known]
    return json.dumps([*known, *added], ensure_ascii=False)


def _number(text: str) -> int:
    found = _NUMBER.fullmatch(text.replace(",", ""))
    if not found:
        raise ValueError("Please enter one number, such as 150000 or 150k.")
    return round(float(found[1]) * _SCALE.get((found[2] or "").lower(), 1))


def parse_answer(question: Question, text: str) -> str | int:
    if not text:
        raise ValueError("Please enter an answer, or type skip.")
    match question.kind:
        case AnswerKind.CHOICE:
            return pick(text, question.choices, other=question.other)
        case AnswerKind.SEVERAL:
            return _several(question, text)
        case AnswerKind.YES_NO:
            return _yes_or_no(text)
        case AnswerKind.NUMBER:
            return _number(text)
        case AnswerKind.LIST:
            items = [part.strip() for part in text.split(";") if part.strip()]
            if not items:
                raise ValueError("Please enter an answer, or type skip.")
            return json.dumps(items, ensure_ascii=False)
        case AnswerKind.DATE if not re.fullmatch(r"\d{4}(-(0[1-9]|1[0-2]))?", text):
            raise ValueError("Please use a year or a year and month, such as 2025 or 2025-03.")
        case _:
            return text


def full_prompt(question: Question) -> str:
    hints = []
    if question.choices:
        names = (*question.choices, "or type your own") if question.other else question.choices
        options = "\n".join(
            name if name == "or type your own" else f"{number}. {name}"
            for number, name in enumerate(names, 1)
        )
        hints.append(f"\n{options}")
    if question.kind is AnswerKind.SEVERAL:
        hints.append(" (separate more than one with commas)")
    if question.kind is AnswerKind.LIST:
        hints.append(" (separate more than one with semicolons)")
    return question.prompt + "".join(hints)


def shown(answer: str | int) -> str:
    """Show a saved list as plain text."""
    if isinstance(answer, str) and answer.startswith("["):
        try:
            return ", ".join(str(item) for item in json.loads(answer))
        except ValueError:
            return answer
    return str(answer)


def ask_yes_or_no(read: Read, write: Write, prompt: str) -> bool:
    while True:
        try:
            return bool(_yes_or_no(ask(read, f"{prompt} yes or no")))
        except ValueError as error:
            write(str(error))


def ask_choice(read: Read, write: Write, prompt: str, choices: tuple[str, ...]) -> str:
    options = "\n".join(f"{number}. {name}" for number, name in enumerate(choices, 1))
    while True:
        try:
            return pick(ask(read, f"{prompt}\n{options}"), choices)
        except ValueError as error:
            write(str(error))


def run_until_stopped(conversation: Callable[[], None], write: Write) -> None:
    try:
        conversation()
    except Stopped:
        write("\nStopped. Run this again to continue where you left off.")
