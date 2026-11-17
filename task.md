# Sprint 5 Task Board: tto runs its own validator

*   **Goal**: tto works on its own. It ships a small tag validator (a separate process beside tto) that checks the CMAC with tag keys only it holds and remembers each counter once, so getting tto running no longer depends on changing and deploying the shared GlobalHeadsOrTails validator.
*   **Tier**: Tier 2
*   **Branch**: `sprint/5-bundled-validator` (from `sprint/4-packaging`, which holds `/readyz` and the contract doc).
*   **Status**: Complete (2026-11-17), awaiting the owner's merge. Gates: 390 unit tests, lint, security scan; a real two-process gunicorn smoke. Browser tests not re-run (gate page unchanged).
*   **Owner decisions**: (1) Sidecar service, not an in-process library (keeps key isolation). (2) Packaging beyond the app (Docker, Helm, cluster rebuild) is parked in `docs/BACKLOG.md`.

## Phases

### Phase 1: The validator service
- [x] **Task 1.1:** Tests first, then `tto_validator`: `cmac.py` (port; vectors computed with the shared validator), `keys.py` (provisioner CSV, strict, never echoes keys), `counters.py` (SQLite, strictly increasing, atomic), `app.py` (the contract; no key-management routes), `__main__.py`, `make run-validator`. (*Owner: Neo | Level: L3 — crypto port and a security-relevant service | Verification: `bobp make test`, `bobp make lint`*)
- [x] **Task 1.2:** `tests/test_validator_service.py` drives tto's real client against the service; `tests/test_stack.py` runs tto and the validator together over HTTP (genuine tap once, replay refused, forged tap does not burn the real one, validator down is 503). (*Owner: Trin | Level: L2*)
- [x] **Task 1.3:** Real-process smoke: two gunicorn processes with two workers each, a provisioner-style CSV, curl (forged 401, real 200, replay 401, `/readyz` 200). (*Owner: Trin | Level: L1*)

### Phase 2: Docs and close
- [x] **Task 2.1:** ADR-0007, README run instructions, contract doc, SDLC (dependency, target, deviations, last verified). (*Owner: Oracle/Tank | Level: L1*)
- [x] **Task 2.2:** `bobp make security-scan` after adding `cryptography`: no leaks, no known vulnerabilities. (*Owner: Switch | Level: L1*)

## Not done (owner)
- Merge `sprint/4-packaging` and `sprint/5-bundled-validator`; push.
- Try it with a real NTAG 424 tag and the real provisioner CSV (never done).
- Containerising or deploying the pair (parked; see backlog).
- The CMAC port rests on vectors from the shared validator, not NXP's published test vectors.
