# Dependencies

Exact versions and file hashes are pinned in `uv.lock`. RenderCV and Playwright from the handoff will
be added in the phase that first needs each one, with a reason recorded here.

| Program package | Why |
|---|---|
| pydantic | Checks the reply from the separate process that reads documents |
| typer | Provides the `career` command |
| pypdf | Reads text from PDF files. Written in Python, with no outside programs |
| python-docx | Reads text from Word files. Uses lxml, with outside XML entities turned off |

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
