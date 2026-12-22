"""Every make command goes through the build guard."""

import os
import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
TARGETS = ("setup", "test", "lint", "security", "leakcheck", "phase-gate")


def test_every_recipe_line_uses_the_guard():
    lines = (REPO / "Makefile").read_text().splitlines()
    recipes = [line.strip() for line in lines if line.startswith("\t")]
    assert recipes
    assert all(re.match(r"(scripts/guarded|\$\(RUN\)) ", line) for line in recipes)
    assert "RUN := scripts/guarded uv run --locked" in lines


@pytest.mark.parametrize("target", TARGETS)
def test_target_is_refused_while_the_volume_is_present(tmp_path, target):
    result = subprocess.run(
        ["make", target, "PHASE=0"],
        cwd=REPO, env={**os.environ, "CAREER_DATA_DIR": str(tmp_path)},
        capture_output=True, text=True, timeout=20, check=False,
    )  # fmt: skip
    assert result.returncode != 0
    assert "Eject it" in result.stderr
