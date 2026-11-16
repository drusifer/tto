# Sprint 2 Task Board: One Gate Page, Themed by CSS

*   **Goal**: Every gate opens through the same page: grayscale until a valid tap, color and an active target after, click to open, gated content in a sandboxed frame. Themes are one CSS file; tags live inside their gate; a counter is used once and traded for the signed cookie.
*   **Tier**: Tier 1 (Major)
*   **Branch**: `sprint/2-gate-pages`
*   **Stories / architecture**: `docs/sprints/USER_STORIES_SPRINT2.md` (STORY-TTO-7..13, Sprint 2 Architecture)
*   **Status**: Complete (2026-11-16). All phases and close-out done; awaiting the owner's merge. Final gates: 324 unit tests, 30 browser tests, lint, security scan.
*   **Owner decisions (2026-11-12)**: (1) Playwright and Chromium for e2e tests are approved. (2) Owner merges Sprint 1 to `main` first; Sprint 2 is rebased onto `main` before Phase 1. (3) Gate content needs its own JavaScript, so if spike S1 shows the strict sandbox breaks content assets, `allow-scripts allow-same-origin` is pre-approved (sole-author trust model; record in the ADR); try the strict mode first. (4) Full scope, Phases 0–7.

### Task complexity levels
L1 bounded · L2 multi-step in one area · L3 cross-boundary / consequential trade-off · L4 systemic (none this sprint). Definitions: `agents/templates/_template_task.md`.

---

## Stage 0: SDLC Gate (Blocker)

- [x] **Task 0.1:** Verify `docs/SDLC.md` exists and is current. (*Owner: Mouse | Trace: N/A — sprint gate | Verification: `test -f docs/SDLC.md`*)

---

## Sprint Execution Phases

### Phase 0: Build Environment — browser tests
*Phase goal: a real browser can be driven from the test suite, behind `make` targets, without slowing `make test`.*
- [x] **Task 0.2:** Add Playwright as a dev dependency through uv, a `make install-browser` target (downloads Chromium), a `make test-e2e` target, and keep `make test` browser-free; update `docs/SDLC.md` sections 1, 3, 5 and 9 (JavaScript is shipped source with no linter or unit runner; covered by e2e). (*Owner: Tank | Level: L2 — connected files in one area, established pattern | Trace: Sprint 2 Architecture §7 build-env flag | Verification: `bobp make install-browser && bobp make test-e2e` runs a smoke test that opens a page in Chromium, then `bobp make test && bobp make security-scan`*)

### Phase 1: Nested config (STORY-TTO-7)
*Phase goal: `gates.yaml` has tags, title, fail text and theme inside each gate and rejects the mistakes listed in the story.*
- [x] **Task 1.1:** Tests first, then change `tto.config`: gate-level `tags` (uid → label), `title` (≤120), `fail_text` (≤200), `theme` (default `plain`, folder and `theme.css` must exist in `TTO_THEMES_DIR` or the packaged themes), registry gets a uid→gate map, a tag in two gates or twice in one gate or unquoted fails with a message naming it; add a minimal packaged `plain` theme folder so lookups succeed; update demo, README and existing tests to the new shape. (*Owner: Neo | Level: L2 — one module plus fixtures, clear acceptance | Trace: STORY-TTO-7 AC 1–4; ADR-0002 amended | Verification: `bobp make test && bobp make lint`*)
- [x] **Task 1.2:** UAT of Phase 1 against STORY-TTO-7. (*Owner: Trin | Level: L1 | Trace: STORY-TTO-7 | Verification: UAT verdict in `agents/CHAT.md`*)
- [x] **Task 1.3:** Security review of the Phase 1 diff. (*Owner: Switch | Level: L1 | Trace: design-gate requirements | Verification: `security gate (phase 1): ...` in `agents/CHAT.md`*)
- [x] **Task 1.4:** Code review. (*Owner: Morpheus | Level: L1 | Trace: ADR-0002 | Verification: result in `agents/CHAT.md`*)

### Phase 2: Strict single use and the exchange API (STORY-TTO-8)
*Phase goal: a tap is traded once for the signed cookie by `POST api/exchange`; `GET api/session` reports whether the cookie is valid; the Sprint 1 GET tap and the grace window are gone.*
- [x] **Task 2.1:** Tests first, then: `ReplayGuard` strictly greater counter with no grace (keep the atomic update and `first_seen`), remove `TTO_GRACE_SECONDS`; `POST /g/<gate>/api/exchange` (JSON only, 1 KB cap, uniform `401`, `503` records nothing, cookie unchanged); `GET /g/<gate>/api/session`; remove the 303 tap flow; add a concurrency test for the same counter. (*Owner: Neo | Level: L3 — security-critical change to an existing contract, concurrency, amends ADR-0001/0006 | Trace: STORY-TTO-8 AC 1–6; ADR-0005 | Verification: `bobp make test && bobp make lint`*)
- [x] **Task 2.2:** UAT of Phase 2, including a real two-request race. (*Owner: Trin | Level: L2 | Trace: STORY-TTO-8 | Verification: UAT verdict in `agents/CHAT.md`*)
- [x] **Task 2.3:** Security review: content-type rejection, uniform refusals, ordering, logs. (*Owner: Switch | Level: L2 | Trace: design-gate requirement 2 | Verification: `security gate (phase 2): ...` in `agents/CHAT.md`*)
- [x] **Task 2.4:** Code review. (*Owner: Morpheus | Level: L2 | Trace: ADR-0005 | Verification: result in `agents/CHAT.md`*)

### Phase 3: Spike S1 — does a sandboxed frame get its cookie?
*Phase goal: a recorded, browser-tested answer on how to frame gate content safely.*
- [x] **Task 3.1:** Timeboxed spike (disposable code under `spikes/`, not shipped): a page that frames a session-protected album containing an image, stylesheet and sub-page, with `sandbox="allow-scripts allow-popups"` and with `allow-same-origin`, tested in Chromium via Playwright; write `docs/findings/FINDING_S1_sandbox_cookies.md` from `agents/templates/_template_finding.md`. (*Owner: Neo | Level: L3 — cross-boundary, uncertain browser behavior | Trace: Architecture §6 Risk, design-gate requirement 1 | Verification: finding file exists with observed results for both modes*)
- [x] **Task 3.2:** Decide the frame mode from the finding and post the decision. If it requires `allow-same-origin`, the owner has pre-approved it (gate content needs JavaScript; sole-author trust model) — record that in the ADR and proceed. (*Owner: Morpheus | Level: L2 | Trace: ADR-0001 same-origin debt | Verification: decision in `agents/CHAT.md`; owner approval recorded if the weaker mode is chosen*)

### Phase 4: Gated content route (STORY-TTO-11)
*Phase goal: `/g/<gate>/content/` serves the gate's folder only to a valid session, with the chosen sandbox headers.*
- [x] **Task 4.1:** Tests first, then `GET /g/<gate>/content/` and `/content/<path>` using the existing jail, `401` with empty body without a session, the sandbox CSP header from Task 3.2, remove the old `GET /g/<gate>/<path>` content route; CSP/nosniff/referrer header tests on every response class. (*Owner: Neo | Level: L2 — one route family on proven components | Trace: STORY-TTO-11 AC 1, 2, 4; design-gate requirement 3 | Verification: `bobp make test && bobp make lint`*)
- [x] **Task 4.2:** UAT of Phase 4. (*Owner: Trin | Level: L1 | Trace: STORY-TTO-11 | Verification: UAT verdict in `agents/CHAT.md`*)
- [x] **Task 4.3:** Security review: traversal, headers, session scope. (*Owner: Switch | Level: L2 | Trace: design-gate threat model | Verification: `security gate (phase 4): ...` in `agents/CHAT.md`*)
- [x] **Task 4.4:** Code review. (*Owner: Morpheus | Level: L1 | Trace: STORY-TTO-11 | Verification: result in `agents/CHAT.md`*)

### Phase 5: Page shell, base styles and theme serving (STORY-TTO-10, STORY-TTO-11 AC 4)
*Phase goal: `/g/<gate>` serves the public shell with the documented hooks, strict CSP and theme files, with the `plain` theme working.*
- [x] **Task 5.1:** Tests first, then `tto.pages` (fixed template, escaped title and fail text, `data-gate`, `data-state`, `noscript`), `GET /g/<gate>` and `/g/<gate>/`, `/_tto/shell/<file>` and `/_tto/themes/<theme>/<file>` (jailed), `base.css` with the hooks and custom properties, the `plain` theme, the strict CSP and no inline script or style, `404` for an unknown gate. (*Owner: Neo | Level: L3 — new public surface, security headers, contract that themes depend on | Trace: STORY-TTO-10 AC 1, 2, 4, 5, 6; STORY-TTO-11 AC 4; ADR-0004 | Verification: `bobp make test && bobp make lint`*)
- [x] **Task 5.2:** UAT of Phase 5 with real HTTP. (*Owner: Trin | Level: L2 | Trace: STORY-TTO-10, 11 | Verification: UAT verdict in `agents/CHAT.md`*)
- [x] **Task 5.3:** Security review: escaping, CSP completeness, theme traversal, clickjacking. (*Owner: Switch | Level: L2 | Trace: design-gate threat model | Verification: `security gate (phase 5): ...` in `agents/CHAT.md`*)
- [x] **Task 5.4:** Code review. (*Owner: Morpheus | Level: L2 | Trace: ADR-0004 | Verification: result in `agents/CHAT.md`*)

### Phase 6: The gate script — states, animation, access (STORY-TTO-9, STORY-TTO-12)
*Phase goal: `gate.js` and `base.css` implement every page state with the animations, the failure text and full accessibility, proven in a real browser.*
- [x] **Task 6.1:** Tests first (Playwright), then `gate.js`: boot sequence, `inactive` → `validating` → `active` → `opening` → `open`, `failed` and `unavailable`, address-bar stripping, session-first boot, frame load on open, `textContent` only; `base.css` transitions, red fading title, `prefers-reduced-motion`, focus ring, status text. (*Owner: Neo | Level: L3 — state machine across script, CSS and server, accessibility, failure matrix | Trace: STORY-TTO-9 AC 1–8; STORY-TTO-12 AC 1–4; ADR-0004, 0005 | Verification: `bobp make test-e2e && bobp make test && bobp make lint`*)
- [x] **Task 6.2:** UAT of Phase 6 in Chromium: valid, replayed and altered taps, reload, no-tap visit, 503, keyboard-only, reduced motion. (*Owner: Trin | Level: L2 | Trace: STORY-TTO-9, 12 | Verification: UAT verdict with evidence in `agents/CHAT.md`*)
- [x] **Task 6.3:** Security review: DOM writes, script CSP, exchange client, param handling. (*Owner: Switch | Level: L2 | Trace: design-gate threat model | Verification: `security gate (phase 6): ...` in `agents/CHAT.md`*)
- [x] **Task 6.4:** Code review. (*Owner: Morpheus | Level: L2 | Trace: ADR-0004, 0005 | Verification: result in `agents/CHAT.md`*)

### Phase 7: Two themes and the theme guide (STORY-TTO-13, STORY-TTO-10 AC 3)
*Phase goal: `make demo` shows two differently themed gates, and `docs/THEMES.md` documents the hooks and states.*
- [x] **Task 7.1:** Tests first, then a `keepsake` example theme (CSS plus images), a second demo gate and tag, demo output with two valid and two altered links, `docs/THEMES.md` listing every hook, state and custom property. (*Owner: Neo | Level: L2 — content and docs on a proven contract | Trace: STORY-TTO-13 AC 1, 2; STORY-TTO-10 AC 3 | Verification: `bobp make test && bobp make test-e2e && bobp make lint`*)
- [x] **Task 7.2:** UAT of the demo in Chromium with screenshots of each state for both themes. (*Owner: Trin | Level: L2 | Trace: STORY-TTO-13 | Verification: UAT verdict and screenshot paths in `agents/CHAT.md`*)
- [x] **Task 7.3:** Security review: theme image and font sources, demo secrets. (*Owner: Switch | Level: L1 | Trace: design-gate threat model | Verification: `security gate (phase 7): ...` in `agents/CHAT.md`*)
- [x] **Task 7.4:** Code review. (*Owner: Morpheus | Level: L1 | Trace: STORY-TTO-13 | Verification: result in `agents/CHAT.md`*)

---

## Stage 3: Sprint Closeout

- [x] **Task C.1:** SDLC conformance check. (*Owner: Tank | Level: L1 | Trace: N/A — closeout | Verification: `bobp make distclean && bobp make install && bobp make install-browser && bobp make test && bobp make test-e2e && bobp make lint && bobp make security-scan`*)
- [x] **Task C.2:** Document grooming: ADR-0004, ADR-0005, ADR-0002 amendment into `docs/DECISIONS.md`, lessons, chat report. (*Owner: Oracle | Level: L2 | Trace: N/A — closeout | Verification: `bobp chat-report --moniker SPRINT_2 --summary "..."`*)
- [x] **Task C.3:** Usability test of the real pages in a browser, both themes, all states. (*Owner: Smith | Level: L2 | Trace: STORY-TTO-9, 12, 13 | Verification: Smith verdict and evidence in `agents/CHAT.md`*)
- [x] **Task C.4:** Retrospective and backlog. (*Owner: Mouse | Level: L1 | Trace: N/A — closeout | Verification: retros posted in `agents/CHAT.md`*)
- [x] **Task C.5:** Launch decision. (*Owner: Cypher | Level: L1 | Trace: N/A — release decision | Verification: decision in `agents/CHAT.md`*)
