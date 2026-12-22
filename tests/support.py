"""Synthetic data for tests. Every name and number here is invented."""

import importlib

WEEK = "2030-W02"
NEXT_WEEK = "2030-W03"


def load(module_name):
    """Import inside each test so one missing module does not hide other results."""
    return importlib.import_module(f"career_agent.{module_name}")


def make_role(role_id, **overrides):
    defaults = {
        "role_id": role_id,
        "employer": "Example Employer",
        "fit_score": 85.0,
        "goal_alignment": 50.0,
        "pay_fit": 50.0,
        "freshness": 50.0,
        "is_internal": False,
        "hard_requirement_failed": False,
    }
    return load("models").Role(**{**defaults, **overrides})


def role_ids(roles):
    return [role.role_id for role in roles]
