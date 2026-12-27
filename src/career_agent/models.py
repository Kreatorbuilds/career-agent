"""Shared data types."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Role:
    """One job posting. All scores use a 0 to 100 scale."""

    role_id: str
    employer: str
    fit_score: float
    goal_alignment: float
    pay_fit: float
    freshness: float
    is_internal: bool
    hard_requirement_failed: bool = False
