"""Assign a band from the unrounded fit score. See docs/rubric.md."""

from enum import Enum

FIT_MIN = 80
STRETCH_MIN = 60
SENIORITY_NOTE_MIN = 96
MAX_SCORE = 100


class Band(Enum):
    FIT = "fit"
    STRETCH = "stretch"
    HIDDEN = "hidden"
    EXCLUDED = "excluded"


def _require_valid(score: float) -> None:
    if not 0 <= score <= MAX_SCORE:  # also rejects NaN
        raise ValueError(f"Fit score must be between 0 and {MAX_SCORE}, got {score}")


def classify(score: float, *, hard_requirement_failed: bool = False) -> Band:
    _require_valid(score)
    if hard_requirement_failed:
        return Band.EXCLUDED
    if score >= FIT_MIN:
        return Band.FIT
    if score >= STRETCH_MIN:
        return Band.STRETCH
    return Band.HIDDEN


def needs_seniority_note(score: float) -> bool:
    """True when the owner should check seniority and pay."""
    _require_valid(score)
    return score >= SENIORITY_NOTE_MIN
