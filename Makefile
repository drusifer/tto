.PHONY: deploy-forgejo compose-up compose-down compose-tap compose-smoke validator-image-local test-forge image image-check export-image install install-browser test test-e2e lint format build run demo clean distclean help install-hooks security-scan security-scan-secrets security-scan-python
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

# The shared tag validator tto is deployed with (ADR-0008). Pinned by digest; move the pin in this one place.
# ntag-tools v0.4.0 (image tag v0.4.0) is the first build with no key-returning route and no expected-CMAC echo
# (SEC-002, SEC-003); it advertises `features: ["consume"]`. To test an unpublished build: make
# validator-image-local, then VALIDATOR_IMAGE=localhost/tag-validator-service:<ref>.
VALIDATOR_IMAGE ?= forge.pi-patch.lan/pi-patch/tag-validator-service@sha256:14e77a4765042ea83058d25b4a5373eb4e2dda0f5b860f1076c03a0605a6a949
VALIDATOR_SRC ?= $(HOME)/Projects/ntag-tools
VALIDATOR_REF ?= v0.4.0
VALIDATOR_LOCAL ?= localhost/tag-validator-service:$(VALIDATOR_REF)

validator-image-local: ## Build the shared validator image from VALIDATOR_SRC at VALIDATOR_REF (no push)
	@d=$$(mktemp -d) && trap 'rm -rf "$$d"' EXIT && \
	git -C "$(VALIDATOR_SRC)" archive $(VALIDATOR_REF) | tar -x -C "$$d" && \
	docker build -f "$$d/tag_validator_service/Dockerfile" -t $(VALIDATOR_LOCAL) "$$d" && \
	echo "built $(VALIDATOR_LOCAL); use: make test-forge VALIDATOR_IMAGE=$(VALIDATOR_LOCAL)"

compose-up: image ## Start tto and the validator (VALIDATOR_IMAGE) on 127.0.0.1:8080 with throwaway keys
	VALIDATOR_IMAGE=$(VALIDATOR_IMAGE) TTO_IMAGE=$(IMAGE):$(VERSION) bash scripts/compose.sh up

compose-down: ## Stop and remove the compose stack
	bash scripts/compose.sh down

compose-tap: ## Print a valid tap link for the running stack
	$(UV) run --no-sync python scripts/compose_tap.py link

compose-smoke: ## Check the running stack: forged, genuine, replay, earlier and later counters
	$(UV) run --no-sync python scripts/compose_tap.py smoke

test-forge: ## Run tto against the real validator image (VALIDATOR_IMAGE); skips if no container engine or image
	@test -d .venv || { echo "no .venv: run 'make install'"; exit 1; }
	TTO_VALIDATOR_IMAGE=$(VALIDATOR_IMAGE) $(UV) run --no-sync pytest tests/forge -m forge -rs $(ARGS)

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

# Publish to the pi-patch Forgejo registry; pi-patch deploys from there (docs/PIPATCH_HANDOFF.md).
# Credentials: make -C $(PI_PATCH)/cluster forgejo-token
PI_PATCH ?= $(HOME)/Projects/pi-patch
FORGEJO_PUBLISH ?= $(PI_PATCH)/cluster/scripts/forgejo-publish.sh
FORGEJO_VERSION ?= tto-v$(VERSION)

deploy-forgejo: ## Publish the tto image to Forgejo as tto:$(FORGEJO_VERSION); main branch, clean tree only (writes to the shared registry)
	@[ "$$(git rev-parse --abbrev-ref HEAD)" = main ] || { echo "deploy-forgejo: only from the main branch (now on $$(git rev-parse --abbrev-ref HEAD))"; exit 1; }
	@[ -z "$$(git status --porcelain)" ] || { echo "deploy-forgejo: the working tree is not clean"; exit 1; }
	$(MAKE) export-image
	$(FORGEJO_PUBLISH) image $(IMAGE_TAR) tto $(FORGEJO_VERSION)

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
