# Sprint 2 User Stories: One Gate Page, Themed by CSS

*   **Branch**: `sprint/2-gate-pages` (branched from `sprint/1-tap-to-open`, which the owner has not merged yet)
*   **Source**: Owner's direction in this session: a standalone gate page shared by every gate; grayscale until a valid tap, then color; click to open; one CSS file per theme; tags nested under their gate; counter strictly single-use; cmac exchanged for the signed cookie.
*   **Status**: Approved — Smith Gate 1 (2026-11-11)

## Goal

When this sprint is done, every gate opens the same way for the visitor. The page loads in grayscale with an inactive open target. A valid tap fades it to color and activates the target; tapping the target opens the gate and shows the gated content in the page. A bad tap shows the gate's own message in fading red and returns to the grayscale start. The owner changes how a gate looks by pointing it at a theme, which is one CSS file plus its images, and describes a gate and its keepsakes in one short block of the config.

## Assumptions made for the owner

1. "Standalone web app" means one deployable: tto serves the page shell, its script and the theme files itself. The front end lives in its own folder so it could be split out later.
2. The front end is plain HTML, CSS and JavaScript with no framework and no build step.
3. The tile is a card showing an image and the gate's title; the open target is a separate control on or beside it. Themes decide the exact look.
4. Gated content is a folder with an `index.html`, as today, shown inside the page in a sandboxed frame. Whether the frame can load its own images is confirmed by an early spike (see Open Questions); if it cannot, the fallback is described there.
5. Theme files, the page shell and its script are public. Only the gate's content folder is protected.
6. Every failed exchange shows the same configured text; the visitor is never told which check failed (ADR-0003).
7. The tag's label stays in the config and is not shown yet.
8. The config format changes with no migration, because nothing is deployed.

---

## STORY-TTO-7: A gate and its keepsakes are one block of config
**As a** gate owner,
**I want** to list a gate's tags and labels inside the gate's own entry,
**so that** the gate, its look, and its keepsakes are edited in one place.

### Acceptance Criteria
1. Each gate entry has a content folder, an optional session length, an optional title, an optional failure text, a theme name, and a list of tags with optional labels.
2. A tag listed under two different gates stops the service from starting, with a message naming the tag and both gates.
3. A tag listed twice in one gate, an unquoted number as a tag, a missing content folder, and a missing theme each stop the service from starting with a message naming the problem.
4. A gate with no tags is allowed and cannot be opened by anyone.

## STORY-TTO-8: A tap can be used exactly once and is traded for a session
*Depends on STORY-TTO-7 (needs the gate's tags).*

**As a** gate owner,
**I want** each tap's code and counter to be accepted once and then replaced by a session,
**so that** a copied or replayed link opens nothing.

### Acceptance Criteria
1. A valid, never-used code from a tag assigned to the gate gives the visitor a session for that gate only.
2. Presenting the same counter again, or a lower one, is refused, with no grace period.
3. Two requests with the same counter sent at the same moment: exactly one succeeds.
4. A wrong code, a replay, a tag from another gate, an unregistered tag and malformed values all produce the same refusal; the response does not say which.
5. If the tag-checking service is unreachable, the visitor gets a "try again" answer and the counter is not used up.
6. The code and counter never appear in the address bar after the exchange, and the session holds no tag identity.

## STORY-TTO-9: The gate page walks the visitor through tap, color and open
*Depends on STORY-TTO-8 (exchange), STORY-TTO-10 (page and theme), STORY-TTO-11 (content).*

**As a** keepsake holder,
**I want** the gate page to show me what to do and respond when I tap and when I open,
**so that** unlocking the gift feels like a small ceremony and I always know where I am.

### Acceptance Criteria
1. Loading a gate page shows its background, tile and open target in grayscale, with the target inactive.
2. When the page loads from a valid tap, it fades to full color and the target becomes active.
3. Activating the target animates to the open state and shows the gated content in the content area of the page.
4. When the tap is invalid, the gate's failure text (if the gate has one) appears in the title in red, fades away, and the page returns to the grayscale start state.
5. A visit with no tap stays in the start state; activating the inactive target shows no gated content, leaves the page in the start state, and shows a short hint to tap the keepsake.
6. A visitor who already holds a valid session for the gate sees the page already in color with the target active, even after a reload.
7. When the tag check is down, the visitor sees a neutral "try again" message instead of the failure text, and the page returns to the start state.
8. With scripting turned off, the visitor sees a short message saying the page needs it.

## STORY-TTO-10: A theme is one CSS file
*Depends on STORY-TTO-7 (the gate names its theme).*

**As a** gate owner,
**I want** to restyle a gate by choosing a theme folder holding a CSS file and its images,
**so that** I can make each gift look right without asking for new options.

### Acceptance Criteria
1. A gate names one theme; several gates can share a theme.
2. A theme's stylesheet is applied on top of a base stylesheet and can restyle the title, tile, open target, content area, status text and each page state.
3. A short guide lists every element and state a theme can style, and a sample theme proves it.
4. A theme can load images and fonts only from its own folder; a reference to another site is blocked.
5. A plain default theme ships with tto and is used when a gate names none.
6. A missing theme folder or stylesheet stops the service from starting with a message naming the theme.

## STORY-TTO-11: Gated content appears only after the gate is open
*Depends on STORY-TTO-8 (the session).*

**As a** gate owner,
**I want** the gate's content delivered only to a visitor with a valid session who has opened the target,
**so that** the gift stays hidden until the keepsake is tapped.

### Acceptance Criteria
1. A request for the gate's content with no session, an expired session, or a session for another gate is refused.
2. Files outside the gate's folder, hidden files, and folders without an index are never served (as in Sprint 1).
3. The content shows inside the page's content area and cannot read or change the rest of the page.
4. The page shell and theme files are public and contain none of the gate's gated content.

## STORY-TTO-12: Everyone can use the page
*Depends on STORY-TTO-9.*

**As a** keepsake holder who uses a keyboard, a screen reader, or reduced motion,
**I want** the gate page to work for me,
**so that** the gift is not only for people who can see a color fade.

### Acceptance Criteria
1. The open target can be reached and activated with the keyboard and shows a visible focus.
2. A status line announces each change (waiting, unlocked, ready to open, failed) to screen readers.
3. With reduced motion requested, the page changes state without long animations.
4. Failure is shown in words as well as red, and the grayscale-to-color change is never the only signal.

## STORY-TTO-13: See two themes on a laptop
*Depends on STORY-TTO-9 and STORY-TTO-10.*

**As a** gate owner,
**I want** the demo to show two differently themed gates,
**so that** I can see the shared behavior and the different looks before deploying.

### Acceptance Criteria
1. `make demo` serves two gates with different themes and prints a valid tap link and an altered tap link for each.
2. Each link behaves as the stories above describe in a real browser.

---

## Out of Scope
- Server-side sessions, revocation and per-session controls; the signed cookie stays.
- Showing the tag's label or personalizing the page.
- Container image, k3s, nginx changes, rate limiting.
- Migrating `/contact/`.
- An admin page for editing gates.
- Testing with a real NTAG 424 tag and the real tag-validator.

## Open Questions
1. **Can a sandboxed frame without `allow-same-origin` load its own images and CSS?** Browsers may refuse to send the session cookie for requests from such a frame, which would break an album's images. The first implementation phase settles this in a real browser. Assumed fallback if it fails: serve content in the frame with the same-origin permission, keeping the same-origin risk accepted in ADR-0001, and ask the owner before shipping it.
2. **How long should each animation run?** Assumed about 1 second for the fade to color, 0.6 seconds to open, and 2.5 seconds for the failure text, all overridable by a theme.

---

# Sprint 2 Architecture: One Gate Page, Themed by CSS

*   **Status**: Approved — Smith Gate 2, Switch design gate (2026-11-11)
*   **Author**: Morpheus
*   **Last Updated**: 2026-11-11
*   **Scope**: Sprint 2 Architecture (changes Sprint 1's tap flow; amends ADR-0001, ADR-0002 and the grace rule inherited from gsworks ADR-0006)

## 1. Executive Summary & System Overview

Sprint 1 treated the tap URL as the request that checks the tag. Sprint 2 makes it a static, public **page shell**. The shell's script trades the tap's `uid`/`ctr`/`cmac` for the existing signed session cookie through one API call, then drives a small state machine (inactive → validating → active → opening → open, with failed and unavailable). Every gate uses the same shell and script; a gate differs only by config text and a theme, which is one CSS file. Gated content is a separate, session-protected route loaded into a sandboxed frame after the visitor opens the target. **Non-goals:** server-side sessions, labels on the page, deployment, a build step or framework for the front end.

## 2. System Context & Boundaries

- **Visitor's browser** (untrusted): loads the shell, runs `gate.js`, calls the API, shows the frame.
- **`tto`** (this sprint's boundary): public side (shell, script, base CSS, themes) and protected side (exchange, session, content).
- **tag-validator** (in-cluster): the only place a CMAC is checked; tto never holds keys and never computes a CMAC. It does not remember counters (verified in GlobalHeadsOrTails), so single use is enforced by tto's replay table.
- **Trust line:** everything public is the same for every visitor and contains no gated data. Only the session cookie unlocks `/content/`.

## 3. Component & Container Architecture

| Component | Responsibility | Inputs | Outputs |
|---|---|---|---|
| `tto.config` (changed) | Nested gates (`tags`, `title`, `fail_text`, `theme`); one tag in one gate; theme exists | `gates.yaml`, env | `Registry` with `gates` and a uid→gate map |
| `tto.replay` (changed) | Strictly greater counter per uid, atomic; grace window removed | uid, ctr | bool |
| `tto.session` (unchanged) | Signed gate-scoped cookie | gate, ttl | cookie / verdict |
| `tto.content` (unchanged) | Jailed file resolution; reused for gate content and for theme files | root, rel | path or `None` |
| `tto.pages` (new) | Render the shell HTML from a fixed template with escaped title/fail text | gate | HTML string |
| `tto.app` (changed) | Routes below; exchange orchestration; security headers per response class | HTTP | HTTP |
| `tto/web/` (new, static) | `base.css`, `gate.js`, default `plain` theme | — | files served at `/_tto/shell/` |
| `themes/` (new, static) | Example themes (`keepsake`); optional extra folder from `TTO_THEMES_DIR` | — | files served at `/_tto/themes/<theme>/` |
| `tests/e2e` (new) | Real-browser checks of the state machine and the frame | Playwright + Chromium | pass/fail |

## 4. Runtime Interaction & Critical Flows

**Page load** — `GET /g/<gate>` (also `/g/<gate>/`): unknown gate → 404 plain page; else the shell, identical for everyone.

**Boot (`gate.js`)**
1. `GET api/session`. `active: true` → state `active`; strip any tap params from the address bar with `history.replaceState`; stop.
2. Else if `uid`, `ctr` and `cmac` are in the address bar → state `validating` (still grayscale), `POST api/exchange` with JSON `{uid, ctr, cmac}`.
   - `200` → strip params, state `active` (fade to color, target enabled).
   - `401` → strip params, state `failed`: the title shows `fail_text` in red and fades; on `animationend` (timer fallback) return to `inactive`.
   - `503` or network error → keep params so a reload can retry, show a neutral "try again" in the status line, return to `inactive`.
3. Else → `inactive`.

**Exchange (server)** — `POST /g/<gate>/api/exchange`: require `Content-Type: application/json` and a body under 1 KB → parse → uid registered to *this* gate → `validator.validate` → `replay.accept` (strictly greater, atomic, recorded only after a valid CMAC) → `Set-Cookie tto_<gate>` and `200 {"ok":true}`. Every refusal is `401 {"ok":false}`, byte-identical. Validator or replay-store trouble is `503 {"ok":false,"retry":true}` and records nothing.

**Open** — the visitor activates the target (state `active` only) → `opening` → the script sets the frame's `src` to `/g/<gate>/content/` → on load, state `open`.

## 5. Interface & Contract Specifications

| Route | Auth | Result |
|---|---|---|
| `GET /g/<gate>`, `/g/<gate>/` | none | shell HTML; `404` for unknown gate |
| `GET /g/<gate>/api/session` | cookie | `200 {"active": bool}` always |
| `POST /g/<gate>/api/exchange` | possession of a valid tap | `200`, `401`, `503` as above |
| `GET /g/<gate>/content/`, `/content/<path>` | session cookie | jailed file; `401` with an empty body if no session; plain `404` for a missing file |
| `GET /_tto/shell/<file>` | none | `base.css`, `gate.js` |
| `GET /_tto/themes/<theme>/<file>` | none | files from that theme folder, jailed |
| `GET /healthz` | none | `{"status":"ok"}` |

**Removed:** the Sprint 1 `GET /g/<gate>?uid…` tap with `303`, and `GET /g/<gate>/<path>` for content (now under `/content/`).

**Shell contract (themes target this)** — `html[data-gate]`, `html[data-state]`, `.gate-stage` (full-page, owns background and the grayscale filter), `.gate-title`, `.gate-tile`, `.gate-target` (a `<button>`, `disabled` while inactive), `.gate-status` (`role="status"`), `.gate-content` and `.gate-frame`. CSS custom properties with defaults in `base.css`: `--tto-fade`, `--tto-open`, `--tto-fail`, `--tto-fail-color`. The theme stylesheet loads after `base.css`.

**Headers**
- Shell, scripts, themes: `Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; connect-src 'self'; frame-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'`. No inline script or style in the shell.
- Content responses: `Content-Security-Policy: sandbox allow-scripts allow-popups` (the frame element carries the same sandbox), so even opening a content URL directly gives an opaque origin.
- All responses: `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`. Gated and API responses: `Cache-Control: private, no-store`; public assets: `no-cache` (revalidate).

**Config (`gates.yaml`)**
```yaml
gates:
  grandkids-2026:
    root: /data/gates/grandkids-2026   # required, absolute, exists
    session_ttl: 30d                   # optional, default 30d
    title: "For the grandkids"         # optional, max 120 chars; default "Tap your keepsake to open this"
    fail_text: "Not quite. Tap again." # optional, max 200 chars
    theme: keepsake                    # optional; default "plain"
    tags:                              # optional
      "04AABBCCDDEEFF": "Grandma's copy"   # value is the label, may be empty
```
Theme lookup: `TTO_THEMES_DIR` (optional) first, then the packaged themes. `TTO_GRACE_SECONDS` is removed.

## 6. Cross-Cutting Concepts & Resilience

### Failure Modes & Error Handling
| Failure Mode | Trigger / Condition | System Behavior | User / Client Impact | Blast Radius |
|---|---|---|---|---|
| Bad CMAC, replay, wrong gate, unregistered, malformed | exchange checks fail | identical `401`, masked log line | red `fail_text`, then back to start | none |
| Second use of a counter | same or lower counter | `401` as above | failed state (a visitor already holding a session never reaches this path) | none |
| Concurrent same counter | two requests together | database serializes; one wins | loser sees failed | none |
| Validator down or slow | timeout, 5xx, bad JSON | `503`, nothing recorded | neutral "try again"; params kept in the URL | exchange only |
| Replay store error | sqlite exception | `503`, nothing recorded | same | exchange only |
| Response lost after counter used | connection drops after the server accepted | none possible | visitor must tap the tag again (accepted trade-off of strict single use) | one visit |
| No valid session on `/content/` | missing, forged, expired, foreign | `401`, empty body | frame stays empty; page returns to start | none |
| Unknown theme or gate config | startup validation | process exits non-zero naming the key | does not start | startup |
| Script off | `<noscript>` | message in the shell | "this page needs scripting" | one visitor |
| Frame blocked from its own assets | sandbox cookie rules | see Risk below | content may lack images | per gate |

### Security & Privacy
- **Trust boundaries:** CMAC only at tag-validator; cookie signed server-side; exchange is POST JSON-only with a size cap; the shell's strict CSP means a theme or content bug cannot inject script into it. [Drew] +1 but also the tag-validator should not be externally exposed
- **Escaping:** `title` and `fail_text` are HTML-escaped when the shell is rendered; the script sets text with `textContent`; gate and theme names are regex-checked before they reach a path or an attribute.
- **Public vs protected:** shell, script, base CSS and themes are the same for all visitors and hold no gated data. The gate name appears in public URLs, and an unknown gate returns 404, so a visitor can learn which gate names exist (accepted: names are already in the tag URL). [Drew] I actually want the gates to be browsable but wihout the validation will just render the default black and white style. An index page might be a fun way to generate curiousity about what's  behind the gate.

- **Clickjacking:** `frame-ancestors 'none'` on the shell.
- **Privacy:** theme loads are same-origin only; no third-party requests; uid is logged masked. 
- **Risk — sandbox and cookies (spike S1):** browsers may not send a `SameSite=Lax` cookie for requests made by a sandboxed frame that lacks `allow-same-origin`, so images inside gate content could fail. Phase 3 tests this in Chromium. If it fails, the fallback is `allow-same-origin` on the frame, which restores the same-origin exposure ADR-0001 accepted; that needs the owner's approval before it ships. [Drew] why not just use 'allow-same-origin' one the frame?
  **Result (spike S1, `docs/findings/FINDING_S1_sandbox_cookies.md`):** confirmed in Chromium — the strict sandbox loses the cookie on every request after the frame's own document, so images, CSS and sub-pages all return 401. **Decision (Morpheus, owner pre-approved 2026-11-12):** the frame uses `sandbox="allow-scripts allow-same-origin allow-popups"`, and content responses carry `Content-Security-Policy: frame-ancestors 'self'` (replacing the `sandbox` response header listed above).

## 7. Technical Stack & SDLC / Build Impact

* **Languages & Runtime:** Python 3.13 and Flask as before; **plain JavaScript and CSS** for the front end, served as static files, with no build step or framework.
* **Core Libraries & Tools:** new dev dependency **Playwright** with Chromium, for end-to-end tests of `gate.js` and the frame (the only practical test for a state machine driven by CSS and events).
* **Build-Environment Check (CRITICAL):**
  * New language, package manager, runtime version or external tool? **Yes.** JavaScript is added as shipped source, and Playwright plus a browser download are new tools.
  * **Flag for Mouse: schedule Tank Phase 0** (`*devops sdlc`): add the Playwright dev dependency, a `make install-browser` target (network) and a `make test-e2e` target, keep `make test` browser-free, and update `docs/SDLC.md` sections 1, 3, 5 and 9 (JavaScript has no linter or unit-test runner; it is covered by the e2e suite).

## 8. Architectural Decisions (ADRs) & Technical Debt

### Decision Records (`docs/DECISIONS.md`, written by Oracle at close)
* `ADR-0004`: One static gate page shell and one CSS file per theme, with a documented hook-and-state contract (instead of per-gate HTML or a growing theme config).
* `ADR-0005`: The tap is exchanged once through `POST api/exchange` for the signed cookie, with a strictly increasing counter and no grace window (amends ADR-0001 and the grace rule from gsworks ADR-0006).
* `ADR-0002` amended again: tags nested under their gate; one tag in one gate; title, fail text and theme live in the gate entry.

### Acknowledged Technical Debt & Trade-offs
* `JavaScript is tested only end to end`: no unit runner or linter for `gate.js`; revisit if the script grows past a few hundred lines.
* `Strict single use`: a lost exchange response costs one more tap; a script-running scanner can burn a counter before the person (they re-tap).
* `Frame isolation depends on spike S1`: the fallback weakens isolation.
* `Themes are arbitrary CSS`: a theme can hide the target or break the page; the owner writes them, so only a docs guide protects against it.
* `Gate-name oracle`: public 404 versus shell reveals which names exist.
