"""Build the weekly shortlist. Bands are never padded or mixed."""

from collections.abc import Iterable
from dataclasses import dataclass

from career_agent.match.bands import Band, classify
from career_agent.models import Role

TOP_N_PER_BAND = 3


@dataclass(frozen=True)
class Weights:
    goal_alignment: float
    fit_score: float
    pay_fit: float
    freshness: float


# Starting values. Tune them against the owner's blind ratings.
WEIGHTS = {
    Band.FIT: Weights(goal_alignment=0.30, fit_score=0.50, pay_fit=0.10, freshness=0.10),
    Band.STRETCH: Weights(goal_alignment=0.55, fit_score=0.25, pay_fit=0.10, freshness=0.10),
}


@dataclass(frozen=True)
class Shortlist:
    fit: tuple[Role, ...]
    stretch: tuple[Role, ...]
    internal: tuple[Role, ...]


def _rank_score(role: Role, weights: Weights) -> float:
    return (
        weights.goal_alignment * role.goal_alignment
        + weights.fit_score * role.fit_score
        + weights.pay_fit * role.pay_fit
        + weights.freshness * role.freshness
    )


def _top_roles(roles: Iterable[Role], band: Band) -> tuple[Role, ...]:
    eligible = (
        role
        for role in roles
        if classify(role.fit_score, hard_requirement_failed=role.hard_requirement_failed) is band
    )
    ranked = sorted(
        eligible,
        key=lambda role: (-_rank_score(role, WEIGHTS[band]), -role.goal_alignment, role.role_id),
    )
    return tuple(ranked[:TOP_N_PER_BAND])


def build_shortlist(roles: Iterable[Role]) -> Shortlist:
    all_roles = tuple(roles)
    external = tuple(role for role in all_roles if not role.is_internal)
    return Shortlist(
        fit=_top_roles(external, Band.FIT),
        stretch=_top_roles(external, Band.STRETCH),
        internal=tuple(
            role for role in all_roles if role.is_internal and not role.hard_requirement_failed
        ),
    )
