"""Find suggestions that repeat a saved achievement."""

from career_agent.safety.claims import words

SIMILAR = 0.6


def _numbers(text: str) -> list[str]:
    return sorted(word for word in words(text) if any(letter.isdigit() for letter in word))


def same_words(first: str, second: str) -> bool:
    return words(first) == words(second)


def similar(first: str, second: str) -> bool:
    """Compare the words without their numbers, so a changed number is still noticed."""
    left = {word for word in words(first) if not any(c.isdigit() for c in word)}
    right = {word for word in words(second) if not any(c.isdigit() for c in word)}
    return bool(left and right) and len(left & right) / len(left | right) >= SIMILAR


def numbers_differ(first: str, second: str) -> bool:
    return _numbers(first) != _numbers(second)
