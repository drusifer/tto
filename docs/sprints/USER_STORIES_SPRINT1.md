# Sprint 1 User Stories: Tap Opens a Gate

*   **Branch**: `sprint/1-tap-to-open`
*   **Source**: Owner request in this session ("generalize the contact card feature … tap-to-open"); design sketch in `docs/ARCH.md`; owner answers on session (signed cookie), tag mapping (many tags per gate, one gate per tag) and deployment (same k3s cluster, reuse tag-validator).
*   **Status**: Approved — Smith Gate 1 (2026-11-11)

## Goal

When this sprint is done, a keepsake holder can tap an NFC tag and see the web content (for example a photo album) that its owner attached to that tag, with no account or password, and can reload or return to it for a while without tapping again. A copied, old or forged tap link opens nothing. The owner can describe which tags open which content in one file and try the whole thing on a laptop. This is the first vertical slice of the generalized contact-card feature.

## Assumptions made for the owner

1. The page shown after a tap is a plain, static album page served from a folder the owner provides; richer album features come later.
2. A session lasts 30 days unless the gate says otherwise.
3. When a tap is refused, people see a single friendly "Tap your keepsake to open this" page that never says why; the reason is only in the server log.
4. Tags are checked by the existing in-cluster tag-validator, as the contact card does today; this sprint does not provision or manage tag keys.
5. The tag and gate registry is a hand-edited file kept outside git, as the contact card's vCard is.
6. This sprint does not migrate the existing `/contact/` page.

---

## STORY-TTO-1: A valid tap opens the gate
*Depends on STORY-TTO-4 (needs a gate and tag to exist) and STORY-TTO-5 (serves the content).*

**As a** keepsake holder,
**I want** to tap my keepsake and land on its content,
**so that** I can see it without making an account or typing a password.

### Acceptance Criteria
1. Tapping a tag that is registered to a gate and has a valid, never-used tap code shows that gate's content page.
2. The address bar after landing does not contain the tap's `uid`, `ctr` or `cmac` values.
3. Two different tags registered to the same gate each open that same content.
4. A tag registered to one gate does not open a different gate.

## STORY-TTO-2: Bad taps open nothing and reveal nothing
*Depends on STORY-TTO-4.*

**As a** gate owner,
**I want** forged, copied, replayed or unregistered tap links to be refused,
**so that** nobody can see the content without physically holding the keepsake.

### Acceptance Criteria
1. A tap link with a wrong or altered code is refused and no content is shown.
2. A tap link that was already used (same or older counter) is refused, except that re-opening the same link within a short grace period still works.
3. A tap from a tag that is not registered to the requested gate is refused.
4. Every refusal above shows the same "Tap your keepsake to open this" page, so the page does not tell an attacker which check failed.
5. When the tag-checking service is unreachable, the visitor sees a "try again shortly" page and nothing is shown or recorded as used.
6. A tap link with missing or malformed values shows the same refusal page.

## STORY-TTO-3: The gate stays open for a while
*Depends on STORY-TTO-1.*

**As a** keepsake holder,
**I want** to reload the album, follow its links and come back later without tapping again,
**so that** browsing a multi-page album is not a chore.

### Acceptance Criteria
1. After a valid tap, every page and image of that gate loads without another tap until the session ends.
2. A visitor with no session, an expired session, or a session for a different gate sees the "Tap your keepsake" page, not the content.
3. A session for one gate does not open another gate.
4. After the session length passes, the visitor needs to tap again.

## STORY-TTO-4: The owner describes gates and tags in one file
**As a** gate owner,
**I want** to list my gates and which tags open them in one file,
**so that** I can add a keepsake or an album without changing code.

### Acceptance Criteria
1. Each gate in the file has a name, a content folder and (optionally) a session length.
2. Each tag in the file names the gate it opens and may carry a label.
3. After the file is edited and the service restarted, the new tag opens its gate.
4. A file that is malformed, names a missing gate, lists the same tag twice, or points at a missing folder makes the service refuse to start with a message that names the problem.

## STORY-TTO-5: Only the gate's own files can be reached
**As a** gate owner,
**I want** a gate to serve only files inside its own folder,
**so that** a visitor cannot read anything else on the server.

### Acceptance Criteria
1. A request that tries to climb out of the gate's folder (for example with `..` or an encoded equivalent) returns the same refusal as a missing file.
2. A symbolic link inside the folder that points outside it is not followed.
3. Files are not listed when a visitor asks for a folder with no index page.
4. Gated pages and files are marked so that browsers and shared caches do not keep them for others.

## STORY-TTO-6: Try it on a laptop
**As a** gate owner,
**I want** to run the service locally with a stand-in for the tag-checking service and a sample album,
**so that** I can see a tap work before deploying anything.

### Acceptance Criteria
1. One documented `make` command starts the service with a sample gate and a stand-in checker.
2. The stand-in accepts a documented sample tap link and rejects an altered one.
3. The stand-in refuses to run unless explicitly requested, so it cannot be left on in a real deployment.

---

## Out of Scope
- Per-tag personalization on pages (using the label in the album); the label is stored only.
- Migrating `/contact/` into a gate.
- Provisioning or editing tag keys; the container image, k3s manifests and nginx proxying.
- Owner-made shareable links; instant revocation of live sessions.
- Album features beyond serving static files (captions, download, search).

## Open Questions
1. What host and path will the NFC URLs use? Assumed `/g/<gate>` on the same host as the service until the owner decides.
2. Should a refused visitor ever see the gate's name? Assumed no.

---

# Sprint 1 Architecture: Tap Opens a Gate

*   **Status**: Approved — Smith Gate 2, Switch design gate (2026-11-11)
*   **Author**: Morpheus
*   **Last Updated**: 2026-11-11
*   **Scope**: Sprint 1 Architecture (refines the project sketch in `docs/ARCH.md`)

## 1. Executive Summary & System Overview

A small Flask application, `tto`, serves gated content under `/g/<gate>/`. A tap verifies once (registry → tag-validator CMAC → replay guard), then mints a signed, gate-scoped session cookie; every later request is authorized by the cookie alone. It ports three pieces from gsworks' `contact_gateway` (tap parsing, `TagValidatorClient`, `ReplayGuard`) so behaviour stays identical. **Non-goals:** deployment artifacts, `/contact/` migration, tag provisioning, personalization (see Out of Scope).

## 2. System Context & Boundaries

- **Visitor's browser** (untrusted) → HTTPS via nginx (future) → `tto` (this sprint's boundary).
- `tto` → **tag-validator** (`POST /api/v1/validate`, in-cluster, trusted, holds all AES keys; tto never sees them).
- `tto` → **SQLite** replay DB (local file) and **gate folders** (read-only, outside git).
- Trust boundary: everything in the query string and cookie is attacker-controlled until verified.

## 3. Component & Container Architecture

| Component | Responsibility | Inputs | Outputs |
|---|---|---|---|
| `tto.config` | Load and validate `gates.yaml` and environment settings; fail fast | file path, env | immutable `Config` (gates, tags, secrets) or startup error naming the problem |
| `tto.tap` | Parse and normalise `uid`/`ctr`/`cmac` | query string | `(uid, counter, cmac)` or `None` |
| `tto.validator` | `TagValidatorClient` (HTTP) and `DevValidator` (opt-in stand-in) behind one `Validator` protocol | uid, ctr, cmac | `valid`/`invalid`/`unavailable` |
| `tto.replay` | Strictly-increasing counter per uid with same-counter grace (ported unchanged) | uid, ctr | bool |
| `tto.session` | Sign and verify gate-scoped cookies (HMAC-SHA256, expiry) | gate, ttl / cookie value | cookie value / verified claims or `None` |
| `tto.content` | Resolve a request path inside a gate root; jail, index, headers | gate root, path | file response or "not found" |
| `tto.app` | Flask factory and routes; orchestrates the tap flow; renders refusal pages | HTTP | HTTP |
| `tto.__main__` | `python -m tto` dev server, demo mode | argv/env | running server |

## 4. Runtime Interaction & Critical Flows

**Tap** — `GET /g/<gate>?uid&ctr&cmac`:
1. Gate unknown → refusal page (same as any failure).
2. Parse params; malformed → refusal.
3. Registry: `uid` bound to `<gate>`? No → refusal.
4. `validator.validate` → `invalid` → refusal; `unavailable` → 503 "try again shortly" (nothing recorded).
5. `replay.accept(uid, ctr)` false → refusal. (Recorded only after steps 3–4 pass.)
6. Set `tto_<gate>` cookie; `303 Location: /g/<gate>/`.

**Browse** — `GET /g/<gate>/<path>`: verify the cookie for this gate (signature, expiry, gate match). No valid cookie → the uniform refusal page. Valid cookie → resolve the path in the jail and serve it; a missing file, escaped path or folder without an index returns a plain 404 page (a visitor who already holds a session may learn that a file is absent).
`GET /g/<gate>` with no tap params and a valid cookie redirects to `/g/<gate>/`; with no cookie shows the refusal page.

## 5. Interface & Contract Specifications

- **Routes:** `GET /g/<gate>`, `GET /g/<gate>/` and `/g/<gate>/<path>`, `GET /healthz`. All other methods → 405.
- **Cookie:** `tto_<gate>` = `base64url(json{v:1,g,iat,exp}) + "." + base64url(hmac)`; `HttpOnly; Secure; SameSite=Lax; Path=/g/<gate>; Max-Age=<ttl>`. Holds no uid and no label.
- **Responses:** refusal `401` HTML; unavailable `503` HTML; all gated responses carry `Cache-Control: private, no-store`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`.
- **`gates.yaml`** (format changed from TOML to YAML after the sprint closed, ADR-0002 amendment):
  ```yaml
  gates:
    <name>:                  # name: [a-z0-9-]{1,40}
      root: /abs/folder      # must exist, be a directory
      session_ttl: 30d       # optional; s/m/h/d suffix; default 30d
  tags:
    "04AABBCCDDEEFF":        # 14 upper-hex, always quoted
      gate: <name>           # must exist
      label: "Grandma's copy"  # optional, stored only
  ```
- **Environment:** `TTO_CONFIG` (path, required), `TTO_SESSION_SECRET` (≥32 chars, required), `TTO_TAG_VALIDATOR_URL` (required unless dev), `TTO_REPLAY_DB` (default `replay.db`), `TTO_GRACE_SECONDS` (600), `TTO_COOKIE_SECURE` (default `1`), `TTO_DEV_FAKE_VALIDATOR` (`1` enables the stand-in; anything else disables).

## 6. Cross-Cutting Concepts & Resilience

### Failure Modes & Error Handling
| Failure Mode | Trigger / Condition | System Behavior | User / Client Impact | Blast Radius |
|---|---|---|---|---|
| Bad/forged CMAC | validator says invalid | refusal page, log masked uid | uniform refusal | none |
| Replay | counter ≤ max and past grace | refusal page | uniform refusal | none |
| Unregistered tag / unknown gate | registry miss | refusal page, no validator call | uniform refusal | none |
| Validator down/slow | timeout 3 s, non-JSON, 5xx | 503 page; replay NOT recorded | "try again shortly" | tap only |
| Replay DB error | sqlite exception | 503 page | "try again shortly" | tap only |
| Bad/missing/expired/foreign cookie | verify fails | refusal page | uniform refusal | none |
| Path escape / symlink out / dir without index | jail check fails | 404 not-found page | plain 404 | none |
| Bad config / short secret | startup validation | process exits non-zero, message names key | service does not start | startup |

### Security & Privacy
- **Trust boundaries:** keys stay in tag-validator; cookie signed with a server-only secret; compare with `hmac.compare_digest`; secret never logged.
- **Sensitive data:** uid is logged only masked (`04:AA:••:••:••:EE:FF`); cookie holds no identifier; no analytics, no third-party requests.
- **Dev stand-in** is off unless `TTO_DEV_FAKE_VALIDATOR=1`, logs a warning at startup, and is refused when `TTO_TAG_VALIDATOR_URL` is also set (ambiguity is an error).
- **Known residual risk:** a stolen cookie works until expiry (possession model); revocation is out of scope.

## 7. Technical Stack & SDLC / Build Impact

* **Languages & Runtime:** Python 3.13, Flask and PyYAML (both in `pyproject.toml`; PyYAML replaced stdlib `tomllib` after the sprint, ADR-0002), `sqlite3`, `hmac`, `urllib`.
* **Core Libraries & Tools:** pytest, ruff; no new dependencies.
* **Build-Environment Check (CRITICAL):**
  * New language, package manager, runtime version or external tool? **No.**
  * Two standard-target additions are made through the SDLC mechanism class: `run` (`python -m tto`) and `demo` (sample gate + stand-in). Tank wires them in Phase 1; `security-scan` is also required before the first security review (SDLC §9). Mouse schedules this as Tank work in Phase 0.

## 8. Architectural Decisions (ADRs) & Technical Debt

### Decision Records (`docs/DECISIONS.md`)
* `ADR-0001`: Gate-scoped signed session cookie after a verified tap, instead of per-request tap parameters.
* `ADR-0002`: Registry and gate config in a hand-edited YAML file outside git; fail-fast validation.
* `ADR-0003`: One uniform refusal response for every tap/cookie failure.

### Acknowledged Technical Debt & Trade-offs
* `Stolen-cookie window`: accepted for the possession model; revisit with a per-gate epoch if instant revocation is wanted.
* `Single replica / SQLite`: inherited from ADR-0006 in gsworks; revisit if tto needs scale-out.
* `Registry is read at startup`: edits need a restart (matches story 4 AC 3).
* `Registry check before validator` leaks via timing that a uid is unregistered; accepted (uid is already public in the URL).
