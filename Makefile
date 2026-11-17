.PHONY: run-validator image image-check export-image install install-browser test test-e2e lint format build run demo clean distclean help install-hooks security-scan security-scan-secrets security-scan-python
UV ?= uv

install: ## Create .venv and install runtime + dev dependencies (idempotent)
	$(UV) sync

test: ## Run the test suite (ARGS="-k name" passes through)
	@test -d .venv || { echo "no .venv: run 'make install'"; exit 1; }
	$(UV) run --no-sync pytest $(ARGS)

install-browser: ## Download Chromium for the e2e tests (network; once per machine)
	@test -d .venv || { echo "no .venv: run 'make install'"; exit 1; }
	$(UV) run --no-sync playwright install chromium

test-e2e: ## Run the real-browser tests (needs 'make install-browser'); ARGS="-k name"
	@test -d .venv || { echo "no .venv: run 'make install'"; exit 1; }
	$(UV) run --no-sync pytest e2e $(ARGS)

lint: ## Static checks, no file changes
	@test -d .venv || { echo "no .venv: run 'make install'"; exit 1; }
	$(UV) run --no-sync ruff check src tests e2e
	$(UV) run --no-sync ruff format --check src tests e2e

format: ## Rewrite files to project style
	@test -d .venv || { echo "no .venv: run 'make install'"; exit 1; }
	$(UV) run --no-sync ruff check --fix src tests e2e
	$(UV) run --no-sync ruff format src tests e2e

build: ## Build sdist and wheel into dist/
	$(UV) build

IMAGE ?= localhost/tto
VERSION ?= $(shell $(UV) run --no-sync python -c "import tomllib;print(tomllib.load(open('pyproject.toml','rb'))['project']['version'])")
IMAGE_TAR ?= dist/tto-$(VERSION).tar

image: ## Build the container image (docker or podman-docker)
	docker build -t $(IMAGE):$(VERSION) .

image-check: image ## Boot-check the image the way the cluster runs it: non-root, read-only, no network
	bash scripts/image-check.sh $(IMAGE):$(VERSION)

export-image: image-check ## Export the image tarball for the pi-patch registry -> dist/tto-<version>.tar
	@mkdir -p dist && rm -f $(IMAGE_TAR)
	docker save $(IMAGE):$(VERSION) -o $(IMAGE_TAR)
	@echo "Artifact ready for pi-patch -> $(IMAGE_TAR)"

install-hooks: ## Point git at .githooks (secret-scan pre-commit)
	git config core.hooksPath .githooks

security-scan-secrets: ## Scan git history and tree for committed secrets (gitleaks)
	gitleaks detect --source . --redact

security-scan-python: ## Audit lockfile-pinned Python dependencies (pip-audit)
	@test -d .venv || { echo "no .venv: run 'make install'"; exit 1; }
	$(UV) export --frozen --no-hashes --no-emit-project -o .pip-audit-requirements.txt >/dev/null
	$(UV) run --no-sync pip-audit --no-deps --disable-pip -r .pip-audit-requirements.txt; rc=$$?; rm -f .pip-audit-requirements.txt; exit $$rc

security-scan: security-scan-secrets security-scan-python ## Run all security scans

run: ## Dev server from TTO_* environment variables; ARGS="--port 8081"
	@test -d .venv || { echo "no .venv: run 'make install'"; exit 1; }
	$(UV) run --no-sync python -m tto serve $(ARGS)

run-validator: ## tto's own validator on 127.0.0.1:8082 from TTO_VALIDATOR_KEYS (CSV) and TTO_VALIDATOR_DB
	@test -d .venv || { echo "no .venv: run 'make install'"; exit 1; }
	$(UV) run --no-sync python -m tto_validator serve $(ARGS)

demo: ## Local demo: sample album + stand-in checker on 127.0.0.1 (NOT FOR PRODUCTION)
	@test -d .venv || { echo "no .venv: run 'make install'"; exit 1; }
	$(UV) run --no-sync python -m tto demo $(ARGS)

clean: ## Remove build outputs and caches (keeps .venv)
	rm -rf dist build .pytest_cache .ruff_cache .demo
	find . -name __pycache__ -not -path "./.venv/*" -prune -exec rm -rf {} +

distclean: clean ## clean plus remove .venv
	rm -rf .venv

help: ## List targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-10s %s\n", $$1, $$2}'
