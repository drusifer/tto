# Sprint 3 Task Board: The validator counts used taps

*   **Goal**: A tap works once, and the component that proves the tap is genuine (the tag-validator) is also the one that remembers it was used. tto keeps no replay store.
*   **Tier**: Tier 2 (focused, one decision, two repos)
*   **Branches**: tto `sprint/3-validator-counting`; GlobalHeadsOrTails `sprint/validator-consume` (local, one commit).
*   **Status**: Complete (2026-11-16). Awaiting the owner's merge of both branches. Final gates: 319 unit tests, 30 browser tests, lint, security scan (tto); 49 tests and lint (validator).
*   **Owner decisions (2026-11-16)**: (1) Scope is validator-side counting only. (2) Design: opt-in `consume:true` on `POST /api/v1/validate`, counters in Kubernetes (per-tag Secret, compare-and-set), coin game untouched.

## Stories

1. As the owner, a tap used once never opens a gate again, however many tto replicas run.
2. As the owner, the coin game keeps working exactly as before (no flag, no state).
3. As the owner, a forged tap cannot burn a real counter, and a validator I forgot to upgrade cannot silently turn replay protection off.

## Phases

### Phase 1: Validator (GlobalHeadsOrTails)
- [x] **Task 1.1:** Tests first (`tests/test_consume.py`), then `consume_counter` on the store protocol, memory store and k3s store (own `tag-ctr-<uid>` Secret, resourceVersion compare-and-set, 5 attempts, `CounterStoreError`), and `consume:true` handling on POST validate (CMAC first, `reason:replayed`, `consumed`, 503 on store failure); README section 2a. (*Owner: Neo | Level: L3 — shared service, concurrency | Verification: validator `make test` (49) and `make lint`*)
- [x] **Task 1.2:** Security review: a forged CMAC never records a counter; a non-boolean `consume` is ignored; GET never consumes; key Secrets are never rewritten by counting; two replicas cannot both accept one counter (fake Kubernetes API with stale-replace 409 tests). (*Owner: Switch | Level: L2*)

### Phase 2: tto client and removal of the replay store
- [x] **Task 2.1:** Tests first, then `TagValidatorClient` sends `consume:true` and opens only on `consumed:true`; `replayed` verdict; `DevValidator` records counters; delete `replay.py`, `Replay`, `Settings.replay_db`; `TTO_REPLAY_DB` is a startup error; test and e2e fixtures model the consuming validator. (*Owner: Neo | Level: L2 | Verification: `make test`, `make test-e2e`, `make lint`*)
- [x] **Task 2.2:** One-off live check of tto's client against the real validator WSGI app: fresh valid, replay and older counter replayed, forged invalid without burning, next counter valid. (*Owner: Trin | Level: L1*)

### Phase 3: Docs and close
- [x] **Task 3.1:** ADR-0006, ARCH.md flow and deployment, BACKLOG (merge and deploy the validator first; prune counter Secrets). (*Owner: Oracle | Level: L1*)
- [x] **Task 3.2:** Tank `sdlc-check`: install, test, e2e, lint, security scan. (*Owner: Tank | Level: L1*)

## Not done (owner)
- Merge `sprint/3-validator-counting` (tto) and `sprint/validator-consume` (GlobalHeadsOrTails); push the validator branch; build and deploy the validator before tto.
- Not exercised: a real Kubernetes API. The k3s adapter is tested against a fake that models resourceVersion conflicts; run it once in the cluster before relying on it.
