"""Block any agent result that lacks support. Uses fixed rules, not a model."""

import re
from collections.abc import Mapping

PLACEHOLDERS = {"", "none", "n/a", "na", "tbd", "todo", "unknown", "-", "?"}


class UnsupportedClaim(Exception):
    """The result cannot be used until the listed problems are fixed."""


def _is_missing(value: object) -> bool:
    return value is None or str(value).strip().lower() in PLACEHOLDERS


def result_problems(agent: Mapping[str, object]) -> tuple[str, ...]:
    """List every reason that the agent's result cannot be used."""
    kind = agent.get("result_kind")
    has_number = bool(re.search(r"\d", str(agent.get("result_claim"))))
    numeric = kind in ("measured", "estimate")
    checks = (
        (kind not in ("measured", "estimate", "change"), "say what kind of result this is"),
        (_is_missing(agent.get("result_evidence")), "add evidence, such as a file or link"),
        (numeric and not has_number, "include the number, or record it as a change"),
        (kind == "change" and has_number, "a number must be recorded as measured or an estimate"),
        (numeric and _is_missing(agent.get("result_baseline")), "add the baseline"),
        (numeric and _is_missing(agent.get("result_method")), "explain how it was measured"),
        (kind == "estimate" and agent.get("estimate_approved") != 1, "approve the estimate"),
    )
    return tuple(problem for failed, problem in checks if failed)


def supported_result(agent: Mapping[str, object]) -> str | None:
    """Return the result text, or None if the agent has no result yet."""
    claim = agent.get("result_claim")
    if _is_missing(claim):
        return None
    problems = result_problems(agent)
    if problems:
        raise UnsupportedClaim("; ".join(problems))
    return f"{claim} (estimate)" if agent["result_kind"] == "estimate" else str(claim)
