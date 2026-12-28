"""The synthetic persona stays complete and works with the real database."""

import json
from collections import Counter
from pathlib import Path

import pytest

from career_agent.db.database import Database
from career_agent.interview.questions import AGENT_FIELDS
from career_agent.safety.evidence import supported_result

PERSONA = Path(__file__).parents[1] / "fixtures" / "synthetic" / "alex_example.json"


@pytest.fixture(scope="module")
def persona():
    return json.loads(PERSONA.read_text(encoding="utf-8"))


def test_persona_has_the_agreed_contents(persona):
    assert len(persona["roles"]) == 3
    assert len(persona["achievements"]) == 12
    assert len(persona["certifications"]) == 2
    assert [t["format"] for t in persona["trainings_delivered"]] == ["YouTube series"]
    assert Counter(a["stage"] for a in persona["agents"]) == {"live": 1, "pilot": 1, "retired": 1}


def test_achievements_belong_to_real_roles_and_label_their_support(persona):
    role_ids = {role["id"] for role in persona["roles"]}
    for achievement in persona["achievements"]:
        assert achievement["role_id"] in role_ids
        assert (achievement["claim_label"] == "VERIFIED") == bool(achievement["evidence"])


def test_agents_keep_their_stage_in_the_database(persona):
    database = Database(":memory:")
    try:
        for record in persona["agents"]:
            assert set(record) == {"name", *AGENT_FIELDS}
            agent_id = database.add_agent(record["name"])
            for field in AGENT_FIELDS:
                value = record[field]
                database.save_answer(
                    agent_id, field, json.dumps(value) if isinstance(value, list) else value
                )
            stored = database.agent(agent_id)
            assert stored["stage"] == record["stage"]
            assert supported_result(stored) == record["result_claim"]
    finally:
        database.close()
