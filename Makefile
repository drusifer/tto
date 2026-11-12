.PHONY: install test lint format build clean distclean help
UV ?= uv

install: ## Create .venv and install runtime + dev dependencies (idempotent)
	$(UV) sync

test: ## Run the test suite (ARGS="-k name" passes through)
	@test -d .venv || { echo "no .venv: run 'make install'"; exit 1; }
	$(UV) run --no-sync pytest $(ARGS)

lint: ## Static checks, no file changes
	@test -d .venv || { echo "no .venv: run 'make install'"; exit 1; }
	$(UV) run --no-sync ruff check src tests
	$(UV) run --no-sync ruff format --check src tests

format: ## Rewrite files to project style
	@test -d .venv || { echo "no .venv: run 'make install'"; exit 1; }
	$(UV) run --no-sync ruff check --fix src tests
	$(UV) run --no-sync ruff format src tests

build: ## Build sdist and wheel into dist/
	$(UV) build

clean: ## Remove build outputs and caches (keeps .venv)
	rm -rf dist build .pytest_cache .ruff_cache
	find . -name __pycache__ -not -path "./.venv/*" -prune -exec rm -rf {} +

distclean: clean ## clean plus remove .venv
	rm -rf .venv

help: ## List targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-10s %s\n", $$1, $$2}'
