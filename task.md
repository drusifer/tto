# Sprint 6 Task Board: tto against the real validator image

*   **Goal**: tto is tested against the published `tag-validator-service` image from Forgejo, not a copy, and a compose file runs the two together locally. This replaces the bundled validator removed under ADR-0008.
*   **Tier**: Tier 2 (stories and architecture: `docs/sprints/SPRINT6_STORIES_ARCH.md`)
*   **Branch**: `sprint/6-forge-validator` (from `main`)
*   **Status**: Complete (2026-11-17), awaiting the owner's merge and push. Gates: 326 unit tests, 5 forge tests against the published image, compose smoke 6/6, lint, security scan; Smith accepted.
*   **Image**: `forge.pi-patch.lan/pi-patch/tag-validator-service@sha256:05ffcea4fd6ae5427a997dc57c18493597d9200779599d6e5115dec196620114` (`tag-validator-v0.2.1`, published this sprint at the owner's request; v0.2.0 lacked `/healthz` features)

## Stage 0: SDLC Gate
- [x] **Task 0.1:** `docs/SDLC.md` exists. (*Owner: Mouse*)

## Phases

### Phase 0: Land the ADR-0008 removal
- [x] **Task 0.2:** Removed `src/tto_validator/`, its tests, `run-validator`, `cryptography` (runtime); docs and ADR-0008; SDLC section 9 line fixed. Commit `9ae8891`. (*Owner: Neo/Oracle | L1*)

### Phase 1: Test against the real image (S6.1)
- [x] **Task 1.0:** `make validator-image-local` (no push). (*Owner: Tank | L1*)
- [x] **Task 1.1:** `tests/forge/` container fixture, skip with a reason, `forge` marker excluded from the default run. (*Owner: Neo | L2*)
- [x] **Task 1.2:** Five tests: ready, genuine-once with replay/earlier/later, forged does not burn, unknown tag, stopped is 503. (*Owner: Neo | L3*)
- [x] **Task 1.3:** `make test-forge`, `VALIDATOR_IMAGE` pin; passes against v0.2.1. (*Owner: Tank | L2*)
- [x] **Task 1.4:** Security review: no blocking findings. Commit `98c599c`. (*Owner: Switch | L1*)
- [x] **Task 1.5 (added):** Bump `GlobalHeadsOrTails/tag_validator_service` to 0.2.1 (commit `c0d6323`, local tag `tag-validator-v0.2.1`) and publish the validator image to Forgejo (owner's request; game-server not touched). (*Owner: Tank | L2*)

### Phase 2: Local deployment (S6.2)
- [x] **Task 2.1:** `compose.yaml`, `scripts/compose.sh`, `scripts/compose_tap.py`, `make compose-*`, README section. (*Owner: Tank | L2*)
- [x] **Task 2.2:** Smoke through compose: 6/6. (*Owner: Trin | L2*)
- [x] **Task 2.3:** SDLC (pin, targets, how to move the pin), ADR-0008 consequences, lessons. (*Owner: Tank/Oracle | L1*)
- [x] **Task 2.4:** Security review of compose and the key-import route exposure: no blocking findings. (*Owner: Switch | L1*)

### Close
- [x] Tank SDLC check, Oracle groom, Smith acceptance, retro, Cypher launch.

## Not done (owner)
- Merge `sprint/6-forge-validator` and push; push the `GlobalHeadsOrTails` commit `c0d6323` and tag `tag-validator-v0.2.1`.
- Decide the timeout-burn behavior (`docs/BACKLOG.md`).
- Kubernetes manifests for tto; roll out to the cluster (the validator image must be rolled out first).
- Try it with a real NTAG 424 tag and the real provisioner CSV; NXP's published SDM test vector.
- Not re-run this sprint: `make test-e2e`, `make image-check`.
