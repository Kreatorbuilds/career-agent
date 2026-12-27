# Dependencies

Exact versions and file hashes are pinned in `uv.lock`. The program itself has no third-party
packages yet. Pydantic, Typer, RenderCV, and Playwright from the handoff will be added in the phase
that first needs each one, with a reason recorded here.

| Development tool | Why |
|---|---|
| pytest, pytest-cov | Run tests and measure coverage |
| ruff | Check style and common mistakes |
| mypy | Check types |
| bandit | Find risky code patterns |
| pip-audit | Find dependencies with known vulnerabilities |
| pre-commit | Run checks before each commit |
| gitleaks (installed separately) | Find secrets |
| uv_build | Build the package. The version is fixed in `pyproject.toml`, because `uv.lock` does not cover it |

GitHub Actions are pinned to exact commits. The gitleaks download is checked against its published
hash.
