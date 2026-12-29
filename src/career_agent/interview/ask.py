"""Ask one question and check the answer."""

import json
import re
from collections.abc import Callable
from decimal import Decimal
from typing import Protocol

from career_agent.interview.questions import AnswerKind

Read = Callable[[str], str]
Write = Callable[[str], None]
YES, NO = ("yes", "y"), ("no", "n")
_NUMBER = re.compile(r"[$\u20ac\u00a3]?\s*(\d+(?:\.\d+)?)\s*(k|m)?", re.IGNORECASE)
_HOURS = re.compile(r"(\d+(?:\.\d+)?)\s*(?:hours?|hrs?)?", re.IGNORECASE)
_THOUSANDS = re.compile(r"(?<=\d),(?=\d{3}(?!\d))")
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
    found = _NUMBER.fullmatch(_THOUSANDS.sub("", text))
    number = Decimal(found[1]) * _SCALE.get((found[2] or "").lower(), 1) if found else None
    if number is None or number % 1:
        raise ValueError("Please enter one whole number, such as 6, 150000, or 150k.")
    return int(number)


def _hours(text: str) -> int | float:
    found = _HOURS.fullmatch(_THOUSANDS.sub("", text))
    if not found:
        raise ValueError("Please enter one number, such as 12 or 1.5.")
    return whole_or_part(found[1])


def whole_or_part(number: str) -> int | float:
    value = Decimal(number)
    return float(value) if value % 1 else int(value)


def parse_answer(question: Question, text: str) -> str | int | float:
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
        case AnswerKind.HOURS:
            return _hours(text)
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


def shown(answer: str | int | float) -> str:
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


def choose_number(records: list[str], read: Read, write: Write, prompt: str) -> int:
    """Return the position chosen. Numbers are used, because two records can look alike."""
    listed = "\n".join(f"{number}. {name}" for number, name in enumerate(records, 1))
    numbers = tuple(str(number) for number in range(1, len(records) + 1))
    while True:
        text = ask(read, f"{prompt}\n{listed}")
        if text in numbers:
            return int(text) - 1
        write("Please enter a number from the list.")


def run_until_stopped(conversation: Callable[[], None], write: Write) -> None:
    try:
        conversation()
    except Stopped:
        write("\nStopped. Run this again to continue where you left off.")
