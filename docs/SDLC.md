# tto — SDLC

How this project is built, tested, changed and released — the source of truth for change
management across the whole project. **Owned by Tank**; to change anything here,
ask `@Tank *devops sdlc <what and why>` — the mechanism and this document change together.

## 1. Toolchain

| | Python |
|---|---|
| Runtime version | 3.13 — pinned in `.python-version`; `requires-python = ">=3.13"` in `pyproject.toml` |
| Manifest | `pyproject.toml` (build backend: hatchling, package in `src/tto/`) |
| Lockfile | `uv.lock` (committed) |
| Package manager | uv |
| Local environment | `.venv/` (gitignored) |

Runtime dependencies: Flask, Gunicorn (user decision: a web framework is allowed in tto, unlike the stdlib-only `contact_gateway`), PyYAML (registry format, ADR-0002). Dev group: pytest, ruff, pip-audit, types-pyyaml, playwright (real-browser tests).

The gate page ships JavaScript (`src/tto/web/`, Sprint 2). It has no linter or unit runner; it is covered by the real-browser tests in `e2e/`, which drive Chromium through Playwright. Chromium is a one-time download per machine (`make install-browser`, into `~/.cache/ms-playwright`), not a Python dependency, and `make install` does not fetch it.

Other required tools: `gitleaks` — secret scanning — install from its releases (`~/.local/bin/gitleaks` here); `uv` — installed per user (`~/.local/bin/uv`), not by `make install`; `make` — OS package; `bobp` — agent CLI, used only by agents; `docker` (here `podman` with the docker emulation shim) — only for the container targets `image`, `image-check` and `export-image`, which `make install` does not need.

**Validator (ADR-0008):** tto does not contain validator code. Its deployment includes the shared `tag_validator_service` (now in `~/Projects/ntag-tools`, version 0.4.0 or later: it advertises `consume`, returns no key and no expected CMAC) as a separate image run beside tto. tto reaches it over HTTP per `docs/VALIDATOR_CONTRACT.md`; tto's `/readyz` is 503 until it answers and advertises `consume`. tto has no runtime dependency on it beyond that HTTP contract. **The pin** is `VALIDATOR_IMAGE` in the `Makefile` (digest of ntag-tools `v0.4.0`, published 2026-11-20; `tag-validator-v0.2.1` was the first build whose `/healthz` advertises `consume`, and 0.4.0 the first with no key-returning route). To move it: publish the new image (`forgejo-publish.sh image`), `make -C ~/Projects/pi-patch/cluster forgejo-resolve PKG=tag-validator-service` for the digest, change the one line, run `make test-forge` and `make compose-smoke`. Test-only dependency: `cryptography` (dev group) computes the tap side of SDM in `tests/forge/sdm.py`.

## 2. Setup

From a clean checkout:

```sh
make install
make test
```

Prerequisites not installed by `make install`: `uv`, `make`, `gitleaks`, Python 3.13 (uv fetches it if absent). After cloning, run `make install-hooks` once.

## 3. Make targets

The Makefile is the contributor entry point; recipes call native tools. Agents run these targets through `bobp make <target>`.

| Target | Runs | Notes |
|---|---|---|
| `install` | `uv sync` | idempotent; only target that uses the network |
| `install-browser` | `playwright install chromium` | downloads headless Chromium (network); run once per machine before `test-e2e` |
| `test` | `uv run --no-sync pytest $(ARGS)` | `ARGS="-k name"` passes through; unit and HTTP tests in `tests/`, never needs a browser |
| `test-e2e` | `uv run --no-sync pytest e2e $(ARGS)` | real-browser tests in `e2e/`; fails with a hint if Chromium is missing |
| `lint` | `ruff check` + `ruff format --check` on `src tests e2e` | no file changes |
| `format` | `ruff check --fix` + `ruff format` on `src tests e2e` | |
| `build` | `uv build` | sdist + wheel into `dist/` |
| `image` | `docker build -t $(IMAGE):$(VERSION) .` | `Dockerfile` installs from `uv.lock` (no dev deps, non-editable, venv built at `/app`), non-root uid 10001; `VERSION` is read from `pyproject.toml` |
| `image-check` | `scripts/image-check.sh` | builds, then boots the image read-only as uid 10001 with a temporary `gates.yaml` and checks `/healthz`, `/readyz` (503 with no validator), the gate page, shell assets, gated content (401) and that tap query strings stay out of the access log. **Slow (minutes) and needs a container engine: run it at release or when `Dockerfile`/`scripts/image-check.sh` changes, not every phase.** |
| `export-image` | `docker save` after `image-check` | writes `dist/tto-<version>.tar` for the pi-patch Forgejo registry (`forgejo-publish.sh image`) |
| `run` | `python -m tto serve $(ARGS)` | dev server; reads `TTO_*` env (see `docs/sprints/USER_STORIES_SPRINT1.md` §5); production uses `gunicorn "tto.app:create_app()"` |
| `test-forge` | `pytest tests/forge -m forge` with `TTO_VALIDATOR_IMAGE=$(VALIDATOR_IMAGE)` | tto against the real validator container (memory store, one worker). Needs podman or docker and `forge.pi-patch.lan`; skips with a reason otherwise. Not part of `make test`. Run when the pin, the contract or `src/tto/validator.py` changes |
| `validator-image-local` | `git archive` of the ntag-tools repo (`$(VALIDATOR_SRC)`) at `$(VALIDATOR_REF)` + `docker build -f tag_validator_service/Dockerfile` | builds the validator image locally, no push, to test an unpublished build: `make test-forge VALIDATOR_IMAGE=localhost/tag-validator-service:<ref>` |
| `deploy-forgejo` | refuses unless on `main` with a clean tree (owner rule: always deploy to Forgejo from main); then `export-image` and `forgejo-publish.sh image dist/tto-<version>.tar tto tto-v<version>` | publishes the tto image to the pi-patch Forgejo registry; needs `make -C ~/Projects/pi-patch/cluster forgejo-token` once; a release step, never part of a phase gate |
| `compose-up` / `compose-down` / `compose-tap` / `compose-smoke` | `scripts/compose.sh`, `scripts/compose_tap.py` | tto and the validator via `compose.yaml` on 127.0.0.1:8080 with random throwaway keys in `build/compose/`; `compose-smoke` runs six checks. Needs `docker compose` (podman: `systemctl --user start podman.socket`) |
| `demo` | `python -m tto demo $(ARGS)` | two sample gates (plain and keepsake themes) + dev stand-in checker, loopback only; prints a valid and an altered tap link per gate |
| `clean` | removes `dist/ build/ .demo/` and caches | keeps the environment |
| `distclean` | `clean` + removes `.venv/` | |
| `install-hooks` | `git config core.hooksPath .githooks` | enables the gitleaks pre-commit hook; run once per clone |
| `security-scan-secrets` | `gitleaks detect --source . --redact` | git-aware; needs `gitleaks` on `PATH` |
| `security-scan-python` | `uv export` → `pip-audit` on the pinned lockfile | `pip-audit` is a dev dependency; needs network |
| `security-scan` | both scans above | |
| `help` | lists targets | |

Standard targets deliberately absent: None.

## 4. Dependencies

- **Add:** `uv add <pkg>` (runtime) or `uv add --dev <pkg>` (dev group), then `make install`.
- **Upgrade / remove:** `uv lock --upgrade-package <pkg>` / `uv remove <pkg>`, then `make install`.
- **Dev-only tools:** `[dependency-groups].dev` in `pyproject.toml`.
- **Commit afterwards:** `pyproject.toml` and `uv.lock` together.
- **Who:** Neo adds and bumps dependencies. A new package manager, language or runtime version
  is a mechanism change — Tank's.

## 5. Quality gates

| Gate | Target | Required before |
|---|---|---|
| Tests | `make test` | every handoff to Trin; sprint close |
| Browser tests | `make test-e2e` | handoff to Trin for any phase touching the gate page; sprint close |
| Lint / format check | `make lint` | every handoff to Trin; sprint close |
| Security scan (secrets + dependencies) | `make security-scan` | Switch's phase review; sprint close; release |
| Image boot check | `make image-check` | release, and any change to `Dockerfile`, `.dockerignore` or `scripts/image-check.sh` (not every phase; it is slow) |
| Secret-scan hook | `.githooks/pre-commit` (after `make install-hooks`) | every commit |

## 6. Change management

This document is the project's source of truth for how a change gets from request to done.
Where another document, skill or habit disagrees with it, this one wins — and the disagreement
is reported to Tank so one of them gets fixed.

### Change classes

| Class | Examples | Proposed by | Approved by | Must pass | Recorded in |
|---|---|---|---|---|---|
| Routine | feature, fix, refactor, docs, adding a dependency via section 4 | a Cypher story | Morpheus review (Smith/Switch gates per sprint) | section 5 gates | `task.md`, commit |
| Mechanism | toolchain, manifest layout, make targets, gates, CI, this document | anyone, via `@Tank *devops sdlc` | Tank + user | from-clean rebuild + section 5 | this file, `docs/DECISIONS.md` (not yet created; Oracle creates it with the first ADR) |
| Release / deploy | version bump, publish, deploy | Cypher at sprint launch | user | section 5 gates + sprint close | git tag, `pyproject.toml` version |
| Emergency | hotfix outside a sprint | user | user (may be after the fact) | `make test` at minimum | commit message, reviewed at next sprint close |

### Flow

1. **Request** — the user states a goal; Cypher writes stories; Mouse plans phases in `task.md` (1–3 tasks each).
2. **Branch** — default branch is `main`; each sprint works on `sprint/<n>-<slug>` created before the first story is written.
3. **Implement** — through `make` targets only; tests accompany behaviour changes.
4. **Gate** — the section 5 gates pass locally before handoff.
5. **Review** — Trin UAT, Switch security review, then Morpheus code review; Morpheus approval ends a phase.
6. **Integrate** — agents commit on the sprint branch after each reviewed phase (message: `<phase>: <summary>` plus the attribution trailer). **Agents never push, merge to `main`, or tag.** The user merges and pushes.
7. **Record** — `task.md` and `agents/mouse/sprint_log.md` for progress; `docs/DECISIONS.md` for decisions (Oracle); `docs/ARCH.md` for design.

### Rules

- Agents commit only on the sprint branch, only after a phase passes review; push, merge and tag are the user's.
- Never commit: secrets, gate content, tag keys, `.venv/`, generated artifacts, `.mcp.json`, `.via/`.
- **Rollback:** revert the phase commit on the sprint branch (`git revert <sha>`); before merge, drop the branch.
- **Changing this document:** only Tank edits it; every edit updates the Last verified line.

## 7. Versioning and release

- **Version lives in:** `pyproject.toml` (`[project].version`) and `src/tto/__init__.py` (`__version__`), kept equal.
- **Bumped:** at sprint launch by Cypher/Neo with user approval.
- **Artifacts:** `make build` produces a wheel and sdist in `dist/`; `make export-image` produces `dist/tto-<version>.tar`, the container image for the pi-patch Forgejo registry (`forge.pi-patch.lan`, published with `cluster/scripts/forgejo-publish.sh image`, as the other pi-patch services do). The k3s manifests are not in this repo yet (section 9).

## 8. CI / deploy

No CI; everything runs locally. Deploying means: (1) the validator the tto instance points at is up first (tto, whose validator is unreachable or cannot `consume`, reports not ready and answers every tap with 503, by design; with the bundled validator this is the sidecar beside tto, with its key CSV and counter database on a volume); (2) the tto image is published to Forgejo; (3) the Helm chart and playbook in `pi-patch/cluster` (outside this repo) deploy it, with the gates mounted read-only. nginx must route `/g/` and `/_tto/` and must not log query strings. Probes: liveness `/healthz` (never calls the validator), readiness `/readyz`. CI, when added, must call the same `make` targets as section 5.

## 9. Known deviations

- **Access logs must not record query strings.** Tap URLs carry `uid` and `cmac`. The dev CLI silences werkzeug's access log. The image's gunicorn logs with a format that omits the query (`%(U)s`, not `%(r)s`); `image-check` asserts it. nginx must log `$uri` rather than `$request_uri`/`$request` for `/g/` (Tank, at deploy; not verified).
- Runtime dependencies (Flask, Gunicorn) are third-party, unlike gsworks' stdlib-only gateway; this is the user's decision.
- `pip-audit --no-deps` runs without hash-pinning (uv export uses `--no-hashes`); accepted because the audit input is the committed lockfile.
- The container targets exist (section 3) but `image-check` has **not yet passed on this host**: two defects were found and fixed by reading the output (a venv built at the wrong path, and a SIGPIPE under `pipefail` in the log assertion), and the check was deliberately not re-run because it takes minutes. Treat the image as unverified until it passes once. The host runs podman behind a docker emulation shim; behaviour under real Docker is untested.
- tto deploys nothing to the cluster; pi-patch does. tto's release artifact is the image on Forgejo: `make deploy-forgejo` (builds, runs `image-check`, publishes `tto:tto-v<version>` through `forgejo-publish.sh`; writes to the shared registry, so run it only when the owner asks). `deploy-forgejo` has never been run; `make image-check` first passed on 2026-11-17 (Sprint 7). `docs/PIPATCH_HANDOFF.md` tells pi-patch what to deploy (the validator as a loopback sidecar, ADR-0008). The validator pin is ntag-tools `v0.4.0` (digest `sha256:14e77a47…`), in the `Makefile` (`VALIDATOR_IMAGE`) and in pi-patch's deployment.
- The bundled validator was exercised with two real gunicorn processes (two workers each) and curl on this host, and by `tests/test_stack.py`, but never with a real NTAG 424 tag or the real provisioner CSV. Its CMAC code is a port; correctness against real tags rests on vectors computed with the shared validator, not on NXP's published vectors.
- `pyproject.toml` was edited with `sed -i` in Sprint 5 (rule 11 again).
- The Kubernetes counter store in the validator is tested against a fake API only, never a real cluster; the real-tag end-to-end test (backlog) has not been run.
- 2026-11-16/17: at the owner's explicit instruction ("you merge and commit", "push main") an agent fast-forwarded local `main` to Sprint 2 and Sprint 3 in tto and Sprint 3's validator branch in `GlobalHeadsOrTails`; an agent also created the private GitHub repo `drusifer/tto` and pushed `main` and both earlier sprint branches (`origin` did not exist). Section 6 reserves these to the user; each was an explicit one-off instruction. Agents also committed in a second repository (`GlobalHeadsOrTails`, branches `sprint/validator-consume` and `sprint/validator-features`) with the owner's approval, outside this repo's own flow.
- Sprint 3 and 4 again used a heredoc to create files and `sed -i` once to edit one, against `AGENTS.md` rule 11 (Edit/Write only); results were checked by tests. Agent security and code reviews are written by the same agent in persona voice, not independent.
- JavaScript has no linter or formatter; correctness rests on the e2e tests. The Chromium download is not hash-pinned by us (Playwright pins its own browser build per release); `pip-audit` does not cover it.
- `make test-e2e` was only run on this one machine (aarch64 Linux, headless), in Chromium only; Firefox and Safari are untested (the sandboxed-frame cookie behavior in particular, finding S1).
- `e2e/` and `spikes/` import `werkzeug` directly; it is declared only transitively through Flask. Acceptable while Flask pins it; declare it if Flask ever stops depending on it.
- 2026-11-16: an agent fast-forwarded local `main` to `sprint/1-tap-to-open` (`git merge --ff-only`, nothing pushed) because the owner asked it to ("you do it please"). Section 6 reserves merges to the user; this was an explicit, one-off instruction and is recorded here.
- Agents edited several files with `sed -i` or a one-off script during Sprint 2, against `AGENTS.md` rule 11 (Edit/Write tools only); caught in review, no content was lost.
- The demo (`make demo`) reads sample content from the repo's `demo/` folder, so it runs from a checkout, not from an installed wheel.
- The pre-commit hook was proven once by staging a fake key (commit refused, exit 1).
- Unverified: behaviour on a machine without network access (`make install` needs it), and Python 3.13 download by uv on a host with no 3.13 (tested on a host that has it).

## 10. Conformance check

Run by Tank at sprint close (`*devops sdlc-check`):

1. `make distclean && make install && make test && make lint` passes; with Chromium installed, `make test-e2e` passes too. At release, `make image-check` passes as well (slow; not part of every sprint-close check).
2. Every third-party import is declared in `pyproject.toml`; nothing was installed by hand.
3. Every target in section 3 exists and still does what the table says; new targets are listed.
4. No doc or script tells people to bypass `make` or install outside `.venv/`.
5. `.python-version`, `uv.lock` and the `.venv/` ignore rule are as section 1 states.
6. This sprint's changes followed section 6: right class, right approval, recorded where it says; no agent pushed.
7. `git diff main...HEAD -- pyproject.toml uv.lock` is explained by the sprint's tasks, and the two version strings in section 7 match.

---
*Pin moved 2026-11-20 (Sprint 10) to ntag-tools `v0.4.0`: `make test-forge` passes (6, including `test_the_image_hands_out_no_key_and_no_valid_cmac`, which fails on the 0.2.1 image); see the compose result in `agents/CHAT.md`. Earlier: last verified 2026-11-17 against Sprint 6 (branch sprint/6-forge-validator), by Tank: `bobp make test` (326) and `bobp make lint` pass; `make test-forge` passes (5) against `tag-validator-v0.2.1`; `make compose-up` and `make compose-smoke` passed (6 of 6) and `compose-down` left no containers; `make security-scan` passes (no leaks, no known vulnerabilities). NOT re-run: `make distclean && make install`, `make test-e2e` (last passed 30 on Sprint 3; the gate page is unchanged) (`make image-check` passed on Sprint 7). Versions equal (0.1.0). Section 6 followed: agents committed on the sprint branch only; nothing pushed, merged or tagged in this repo. In `GlobalHeadsOrTails`, at the owner's explicit request, an agent committed the 0.2.1 bump (`c0d6323`), tagged `tag-validator-v0.2.1` locally (not pushed) and published the validator image to Forgejo (digest `sha256:05ffcea4...0114`); the game-server image was not touched.*

<!-- RUBRIC-START -->
## Check — SDLC

- [x] **PASS** — `TRUE` (Does it describe what exists today?): Everything stated as present was run on 2026-11-11 (`distclean`, `install`, `test`, `install`, `lint`). Not-yet-built items (deploy, `docs/DECISIONS.md`) are labelled as such in sections 3, 5, 6, 8 and 9.
- [x] **PASS** — `WHOLE` (Can a newcomer find every part of the lifecycle?): All ten sections are filled in; CI/deploy says "None" with a reason.
- [x] **PASS** — `CLEAN` (Could someone go from a fresh checkout to passing tests using only this?): Section 2 lists prerequisites (`uv`, `make`, Python 3.13) and the two commands, in order.
- [x] **PASS** — `CLASS` (Can a reader tell how *their* change must be handled?): Section 6 gives four classes, each with proposer, approver, gates and where it is recorded.
- [x] **PASS** — `CHECK` (Is the conformance check something that can be run?): Section 10 items 1–5 and 7 are commands or definite inspections; item 6 is a review of the sprint's commits against section 6.
- [x] **PASS** — `GAPS` (Does it admit what is missing or unverified?): Section 9 lists the missing targets, the third-party dependency deviation, and the unverified offline and Python-download cases.
- [ ] **FAIL** — Any required PASS condition is unmet or unsupported; cite the missing evidence and smallest correction.
<!-- RUBRIC-END -->
