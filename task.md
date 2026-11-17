# Sprint 8 Task Board: a timeout means tap again

*   **Goal**: when the tag check times out or is down, the visitor taps again for a fresh counter; tto never resends a tap the validator may already have recorded (owner decision, closes the Sprint 6 backlog item).
*   **Tier**: Tier 2
*   **Branch**: `sprint/8-timeout-retap` (from `main`)
*   **Status**: Complete (2026-11-17), awaiting the owner's merge. 326 unit tests, 30 browser tests, lint pass.

## Phase 1
- [x] **Task 1.1:** `gate.js`: on `unavailable`, drop the tap from the address bar and say "Tap it again." (*Owner: Neo | L2*)
- [x] **Task 1.2:** e2e test rewritten: the old tap is not in the URL after an outage, and a new tap then opens the gate. (*Owner: Trin | L2*)
- [x] **Task 1.3:** `docs/VALIDATOR_CONTRACT.md`, `docs/THEMES.md`, backlog updated. (*Owner: Oracle | L1*)
- [x] **Task 1.4:** Security review: no blocking findings. Morpheus review: accepted. (*Owner: Switch/Morpheus | L1*)

## Not done (owner)
- Merge `sprint/8-timeout-retap` and push (SDLC section 6).
- Run `make deploy-forgejo` from `main` to publish the tto image; this change is in that image once merged.
- Real NTAG 424 tag test; NXP's test vector; pi-patch deployment from `docs/PIPATCH_HANDOFF.md`.
