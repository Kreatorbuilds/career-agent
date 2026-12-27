"""Decide whether a role may be queued. Nothing here submits an application."""

from dataclasses import dataclass, replace

from career_agent.models import Role

HARD_WEEKLY_CAP = 5


class InternalRoleRefused(Exception):
    """Internal roles are always handled by the owner."""


class WeeklyCapReached(Exception):
    """The weekly limit on external applications has been reached."""


@dataclass(frozen=True)
class SubmissionPolicy:
    """Values from the settings file. They can tighten the rules but never loosen them."""

    max_external_applications: int = HARD_WEEKLY_CAP
    allow_internal_submission: bool = False  # accepted from settings, deliberately ignored

    @property
    def weekly_cap(self) -> int:
        return min(HARD_WEEKLY_CAP, self.max_external_applications)


@dataclass(frozen=True)
class WeeklyEntry:
    role: Role
    week: str


@dataclass(frozen=True)
class SubmissionQueue:
    """Each change returns a new queue."""

    policy: SubmissionPolicy = SubmissionPolicy()
    entries: tuple[WeeklyEntry, ...] = ()
    internal_applied: tuple[WeeklyEntry, ...] = ()

    @property
    def items(self) -> tuple[Role, ...]:
        return tuple(entry.role for entry in self.entries)

    def external_count(self, week: str) -> int:
        return sum(entry.week == week for entry in self.entries)

    def add(self, role: Role, *, week: str) -> "SubmissionQueue":
        if role.is_internal:
            raise InternalRoleRefused(f"{role.role_id} is internal. The owner applies directly.")
        if self.external_count(week) >= self.policy.weekly_cap:
            raise WeeklyCapReached(f"{week} already has {self.policy.weekly_cap} applications.")
        return replace(self, entries=(*self.entries, WeeklyEntry(role, week)))

    def mark_internal_applied(self, role: Role, *, week: str) -> "SubmissionQueue":
        """Record that the owner applied, so follow-ups can be tracked."""
        if not role.is_internal:
            raise ValueError(f"{role.role_id} is external and must go through the queue.")
        return replace(self, internal_applied=(*self.internal_applied, WeeklyEntry(role, week)))
