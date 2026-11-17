# Sprint 6 Task Board: tto against the real validator image

*   **Goal**: tto is tested against the published `tag-validator-service` image from Forgejo, not a copy, and a compose file runs the two together locally. This replaces the bundled validator removed under ADR-0008.
*   **Tier**: Tier 2 (stories and architecture: `docs/sprints/SPRINT6_STORIES_ARCH.md`)
*   **Branch**: `sprint/6-forge-validator` (from `main`)
*   **Status**: Planning done; awaiting Smith gate and Morpheus plan review, then Phase 1.
*   **Image**: `forge.pi-patch.lan/pi-patch/tag-validator-service@sha256:2a12f5653e8f88faa9db5a7150e6a4324d1b76acda8bc00e39e4694107bfdea2` (`tag-validator-v0.2.0`)

## Stage 0: SDLC Gate
- [x] **Task 0.1:** `docs/SDLC.md` exists. (*Owner: Mouse | Verification: `test -f docs/SDLC.md`*)

## Phases

### Phase 0: Land the ADR-0008 removal (already done, uncommitted on this branch)
- [ ] **Task 0.2:** Review and commit the removal of `src/tto_validator/`, its tests, `run-validator`, `cryptography`, and the doc updates (ADR-0008). Fix `docs/SDLC.md` section 9 line about the validator (it still says the `consume` change is not pushed or built). (*Owner: Neo/Oracle | Level: L1 | Verification: `bobp make test`, `bobp make lint`*)

### Phase 1: Test against the real image (S6.1)
- [ ] **Task 1.0:** `make validator-image-local`: build the validator image from the `GlobalHeadsOrTails` checkout at `070e6d0` (no push). Needed because the Forgejo v0.2.0 image lacks `/healthz` features (see the design-gate finding). (*Owner: Tank | Level: L1 | Verification: `podman run` the result and `curl /healthz` shows `features`*)
- [ ] **Task 1.1:** `tests/forge/`: container fixture (podman or docker, digest pin, memory store, one worker, key import), skip with a reason when unavailable; marker `forge` excluded from the default run. (*Owner: Neo | Level: L2 | Verification: `bobp make test` unchanged; `bobp make test-forge`*)
- [ ] **Task 1.2:** Tests for AC2-AC5: `/readyz`, genuine-once, replay, earlier and later counters, forged tap does not burn the real one, validator stopped gives 503. Independent CMAC helper in the test. (*Owner: Neo | Level: L3 — crypto and replay behavior | Verification: `bobp make test-forge`*)
- [ ] **Task 1.3:** `make test-forge` and `VALIDATOR_IMAGE` pin in the Makefile; a run against the real image on this machine. (*Owner: Tank | Level: L2 | Verification: `bobp make test-forge` passes, output recorded*)
- [ ] **Task 1.4:** `*sec` review of the phase. (*Owner: Switch | Level: L1*)

### Phase 2: Local deployment (S6.2)
- [ ] **Task 2.1:** `compose.yaml`, `make compose-up` / `compose-down`, key import step, README section. (*Owner: Tank | Level: L2 | Verification: `bobp make compose-up`, taps work, validator port not published*)
- [ ] **Task 2.2:** Smoke through compose with the same four checks as Phase 1. (*Owner: Trin | Level: L2*)
- [ ] **Task 2.3:** `docs/SDLC.md` (pin, targets, how to move the pin), backlog update, ADR-0008 consequences updated. (*Owner: Tank/Oracle | Level: L1*)
- [ ] **Task 2.4:** `*sec` review of compose and the key import route exposure. (*Owner: Switch | Level: L1*)

### Close
- [ ] Tank SDLC check, Oracle groom, Smith acceptance, retro. The owner merges and pushes (SDLC section 6).

## Not in this sprint
- Kubernetes manifests or Helm for tto; rollout to the pi-patch cluster.
- Real NTAG 424 tag test with the real provisioner keys; NXP test vector in the shared validator.
