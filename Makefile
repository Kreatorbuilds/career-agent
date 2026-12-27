# Every target runs through the build guard, which refuses while the private volume is mounted.
SHELL := /bin/sh
export UV_CACHE_DIR := $(CURDIR)/.uv-cache
export UV_PYTHON_INSTALL_DIR := $(CURDIR)/.uv-python
export PRE_COMMIT_HOME := $(CURDIR)/.uv-cache/pre-commit
RUN := scripts/guarded uv run --locked
PHASE ?=

.PHONY: setup test lint security leakcheck phase-gate

setup:
	scripts/guarded uv sync --locked
	$(RUN) pre-commit install

test:
	$(RUN) pytest --cov

lint:
	$(RUN) ruff check .
	$(RUN) ruff format --check .
	$(RUN) mypy

security:
	$(RUN) bandit -q -c pyproject.toml -r src scripts
	$(RUN) pip-audit --cache-dir .uv-cache/pip-audit --progress-spinner off --skip-editable

leakcheck:
	$(RUN) python -m scripts.leakcheck
	$(RUN) python -m scripts.leakcheck --history
	scripts/guarded gitleaks dir . --no-banner --redact
	scripts/guarded gitleaks git . --log-opts=HEAD --no-banner --redact

phase-gate:
	scripts/guarded test -n "$(PHASE)"
	scripts/guarded uv sync --locked
	$(RUN) python -m scripts.outside_review --phase "$(PHASE)" --require-clean
	scripts/guarded $(MAKE) -j4 test lint security leakcheck
	$(RUN) python -m scripts.outside_review --phase "$(PHASE)"
