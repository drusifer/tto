# Finding: Does a sandboxed frame get the session cookie for its own assets?

- **Type:** Spike
- **Date / author:** 2026-11-16 / Neo (decision: Morpheus)
- **Status:** Complete
- **Related work:** Sprint 2 Architecture §6 (risk S1), ADR-0001 (same-origin exposure), task 3.1 and 3.2

## Question and Context

- **Question or objective:** Can gate content shown in an iframe with `sandbox="allow-scripts allow-popups"` (no `allow-same-origin`) load its own images, stylesheet and sub-pages from the session-protected content route?
- **Expected outcome / hypothesis:** No. A sandbox without `allow-same-origin` gives the frame an opaque origin, and Chromium withholds `SameSite=Lax` cookies from requests made by such a document.
- **Trigger and scope:** The architecture planned the strict sandbox so a bug or script in gate content could not reach tto. Scope: Chromium only, plain HTTP on `127.0.0.1`, cookie `HttpOnly; SameSite=Lax; Path=/g/album`. Not tested: Firefox, Safari, `SameSite=None`.
- **Timebox:** one short session.

## Method and Evidence

`spikes/s1_sandbox_cookies.py` starts the real tto app (Sprint 2 Phase 2 code) with an album holding `index.html`, `style.css`, `photo.svg`, a sub-page, and a script that fetches `photo.svg`. A host page frames `/g/album/` under three sandbox settings. In each run the script opens a session with `POST api/exchange`, reloads the host page, and records what the server saw per request (cookie present or not, status), and what the frame showed. Playwright 1.65.2, headless Chromium 159.

- **Sources / reproduction:** `uv run --no-sync python spikes/s1_sandbox_cookies.py`

| Sandbox | Frame document | `style.css` | `photo.svg` (img) | `fetch("photo.svg")` in frame | Link to `sub/` |
|---|---|---|---|---|---|
| `allow-scripts allow-popups` (strict) | cookie sent, 200 | **no cookie, 401**; CSS not applied | **no cookie, 401**; image not loaded | error | **no cookie, 401**; refusal page shown |
| `allow-scripts allow-popups allow-same-origin` | cookie, 200 | cookie, 200; applied | cookie, 200; loaded | 200 | cookie, 200; sub page shown |
| `allow-same-origin` (no scripts) | cookie, 200 | cookie, 200; applied | cookie, 200; loaded | not run (no scripts) | cookie, 200; sub page shown |

The first request (the frame's own document) carries the cookie in the strict case, because it is a navigation. Every request made by the frame's document afterwards has no cookie.

## Alternatives (when relevant)

| Approach | Evidence-based benefit | Cost / limitation | Outcome |
|---|---|---|---|
| Strict sandbox (`allow-scripts allow-popups`) | Opaque origin; content cannot touch tto | Album images, CSS and links all fail with 401 (observed) | Rejected |
| `allow-scripts allow-same-origin allow-popups` | Everything loads; content may use JavaScript (owner requirement) | Content runs as tto's origin; it can read the shell page, call tto's API, and can remove its own sandbox | **Selected** (owner pre-approved, 2026-11-12) |
| `allow-same-origin` only | Everything loads; no content script can run | Albums cannot use JavaScript | Rejected: owner needs JavaScript in content |
| `SameSite=None; Secure` cookie with the strict sandbox | Not tested | Third-party-cookie blocking in browsers would break it; weakens CSRF defaults | Not pursued |
| Session token in the content URL path | Not tested | Tokens in URLs leak through logs and history | Not pursued |

## Conclusion and Follow-up

- **Conclusion:** A sandbox without `allow-same-origin` cannot load its own authenticated assets under `SameSite=Lax` (hypothesis confirmed in Chromium). The frame needs `allow-same-origin`.
- **Recommendation:** Proceed with `sandbox="allow-scripts allow-same-origin allow-popups"` as pre-approved by the owner. Add what the sandbox no longer gives: content responses carry `Content-Security-Policy: frame-ancestors 'self'` so only tto's own pages can frame them. Record the trust model in the ADR: only the gate owner writes gate content, and a script in one gate's content could request another gate's content if the same visitor holds both sessions.
- **Temporary code:** `spikes/s1_sandbox_cookies.py` stays in the repo as the reproduction; it is not part of the package.
- **Actions:** Phase 4 implements the decision (Neo). Oracle records it in ADR-0004 at sprint close. Backlog: per-gate hosts or a CSP-based design if more than one person ever authors gate content.
