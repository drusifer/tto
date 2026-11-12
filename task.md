# Sprint 1 Task Board: Tap Opens a Gate

*   **Goal**: A tag tap opens the content its owner attached to it, via a gate-scoped session, with bad taps refused uniformly. Runs locally with a sample gate and a stand-in tag checker.
*   **Tier**: Tier 1 (Major)
*   **Branch**: `sprint/1-tap-to-open`
*   **Stories / architecture**: `docs/sprints/USER_STORIES_SPRINT1.md` (STORY-TTO-1..6, Sprint 1 Architecture)
*   **Status**: Approved — Morpheus Step 3a (2026-11-11)

### Task complexity levels
L1 bounded · L2 multi-step in one area · L3 cross-boundary / consequential trade-off · L4 systemic (none this sprint). Definitions: `agents/templates/_template_task.md`.

---

## Stage 0: SDLC Gate (Blocker)

- [x] **Task 0.1:** Verify `docs/SDLC.md` exists and is current. (*Owner: Mouse | Trace: N/A — sprint gate | Verification: `test -f docs/SDLC.md`*)

---

## Sprint Execution Phases

### Phase 0: Build Environment — security scanning
*Phase goal: the security scan Switch's reviews depend on exists and passes.*
- [x] **Task 0.2:** Add `security-scan-secrets` (gitleaks, git-aware), `.githooks/pre-commit`, `install-hooks`, `security-scan-python` (pip-audit on the exported lockfile) and aggregate `security-scan`; update `docs/SDLC.md` sections 3, 5, 9 and Last verified. (*Owner: Tank | Level: L2 — several connected files in one area, established pattern | Trace: SDLC §9 gap, Switch design gate | Verification: `bobp make security-scan && bobp make test`*)

### Phase 1: Registry and settings (STORY-TTO-4)
*Phase goal: `gates.toml` and environment settings load and validate, failing fast with a clear message.*
- [x] **Task 1.1:** Tests first, then `tto.config`: parse TOML, validate gate names (`[a-z0-9-]{1,40}`), roots exist, tag uids (14 upper-hex), tag→gate references, duplicates, TTL parsing, secret ≥32 chars. (*Owner: Neo | Level: L2 — one module, clear acceptance | Trace: STORY-TTO-4 AC 1–4 | Verification: `bobp make test && bobp make lint`*)
- [x] **Task 1.2:** UAT of Phase 1 against STORY-TTO-4. (*Owner: Trin | Level: L1 | Trace: STORY-TTO-4 | Verification: UAT verdict in `agents/CHAT.md`*)
- [x] **Task 1.3:** Security review of the Phase 1 diff. (*Owner: Switch | Level: L1 | Trace: design-gate requirements (name regex, secret length) | Verification: `security gate (phase 1): ...` in `agents/CHAT.md`*)
- [x] **Task 1.4:** Code review. (*Owner: Morpheus | Level: L1 | Trace: ADR-0002 | Verification: result in `agents/CHAT.md`*)

### Phase 2: Tap verification and sessions (STORY-TTO-1, 2, 3 core)
*Phase goal: the pure building blocks for tap checking and cookies exist and are tested, without HTTP.*
- [ ] **Task 2.1:** Tests first, then `tto.tap` (parse), `tto.validator` (`TagValidatorClient`, `Validator` protocol), `tto.replay` (port with tests from gsworks `contact_gateway`), `tto.session` (sign/verify, expiry, gate scope, tamper cases). (*Owner: Neo | Level: L3 — security-critical, ported code plus new crypto-adjacent logic, consequential trade-offs recorded in ADR-0001 | Trace: STORY-TTO-2 AC 1–6, STORY-TTO-3 AC 2–4, ADR-0001 | Verification: `bobp make test && bobp make lint`*)
- [ ] **Task 2.2:** UAT of Phase 2 (unit-level evidence of each refusal case). (*Owner: Trin | Level: L2 | Trace: STORY-TTO-2, STORY-TTO-3 | Verification: UAT verdict in `agents/CHAT.md`*)
- [ ] **Task 2.3:** Security review: signature check, constant-time compare, replay ordering. (*Owner: Switch | Level: L2 | Trace: design-gate threat model | Verification: `security gate (phase 2): ...` in `agents/CHAT.md`*)
- [ ] **Task 2.4:** Code review. (*Owner: Morpheus | Level: L2 | Trace: ADR-0001 | Verification: result in `agents/CHAT.md`*)

### Phase 3: The HTTP app and content jail (STORY-TTO-1, 3, 5)
*Phase goal: `/g/<gate>` taps, sessions and file serving work end to end under Flask's test client.*
- [ ] **Task 3.1:** Tests first, then `tto.content` (jail, index, headers) and `tto.app` (factory, routes, uniform refusal/503 pages, cookie + 303). (*Owner: Neo | Level: L3 — integrates every component, external interface, failure matrix | Trace: STORY-TTO-1, 3, 5; ADR-0003 | Verification: `bobp make test && bobp make lint`*)
- [ ] **Task 3.2:** UAT of Phase 3 against STORY-TTO-1, 3, 5 end to end. (*Owner: Trin | Level: L2 | Trace: STORY-TTO-1, 3, 5 | Verification: UAT verdict in `agents/CHAT.md`*)
- [ ] **Task 3.3:** Security review: traversal (`..`, encoded, symlink), cookie flags, headers, redirect target, log masking. (*Owner: Switch | Level: L2 | Trace: design-gate threat model | Verification: `security gate (phase 3): ...` in `agents/CHAT.md`*)
- [ ] **Task 3.4:** Code review. (*Owner: Morpheus | Level: L2 | Trace: ADR-0001, 0003 | Verification: result in `agents/CHAT.md`*)

### Phase 4: Try it on a laptop (STORY-TTO-6)
*Phase goal: one command runs a demo gate with the stand-in checker.*
- [ ] **Task 4.1:** Tests first, then `tto.validator.DevValidator`, `python -m tto`, sample `demo/gates.toml` and sample album. (*Owner: Neo | Level: L2 | Trace: STORY-TTO-6 AC 1–3 | Verification: `bobp make test && bobp make lint`*)
- [ ] **Task 4.2:** Wire `run` and `demo` make targets; document them in `docs/SDLC.md` §3 and `README.md`. (*Owner: Tank | Level: L1 | Trace: STORY-TTO-6 AC 1 | Verification: `bobp make demo` serves a sample tap, checked with curl*)
- [ ] **Task 4.3:** UAT of the demo flow with real HTTP (curl): valid tap, replay, altered tap, reload with cookie. (*Owner: Trin | Level: L2 | Trace: STORY-TTO-6; STORY-TTO-1, 2 | Verification: UAT verdict in `agents/CHAT.md`*)
- [ ] **Task 4.4:** Security review: dev stand-in cannot be enabled by accident. (*Owner: Switch | Level: L1 | Trace: design-gate threat model | Verification: `security gate (phase 4): ...` in `agents/CHAT.md`*)
- [ ] **Task 4.5:** Code review. (*Owner: Morpheus | Level: L1 | Trace: STORY-TTO-6 | Verification: result in `agents/CHAT.md`*)

---

## Stage 3: Sprint Closeout

- [ ] **Task C.1:** SDLC conformance check. (*Owner: Tank | Level: L1 | Trace: N/A — closeout | Verification: `bobp make distclean && bobp make install && bobp make test && bobp make lint && bobp make security-scan`*)
- [ ] **Task C.2:** Document grooming, ADRs 0001–0003 into `docs/DECISIONS.md`, lessons, chat report. (*Owner: Oracle | Level: L2 | Trace: N/A — closeout | Verification: `bobp chat-report --moniker SPRINT_1 --summary "..."`*)
- [ ] **Task C.3:** Usability test of the demo flow and refusal copy. (*Owner: Smith | Level: L1 | Trace: STORY-TTO-1, 2 | Verification: Smith verdict in `agents/CHAT.md`*)
- [ ] **Task C.4:** Retrospective and backlog. (*Owner: Mouse | Level: L1 | Trace: N/A — closeout | Verification: retros posted in `agents/CHAT.md`*)
- [ ] **Task C.5:** Launch decision. (*Owner: Cypher | Level: L1 | Trace: N/A — release decision | Verification: decision in `agents/CHAT.md`*)
