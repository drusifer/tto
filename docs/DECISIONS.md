# Decisions

## ADR-0001: Gate-scoped signed session cookie after a verified tap

*   **Status**: Accepted (Sprint 1, 2026-11-11)
*   **Related**: STORY-TTO-1, 2, 3; `docs/ARCH.md`; gsworks ADR-0004, ADR-0006

**Context.** gsworks' contact gateway releases one JSON payload per tap and survives reloads only through a 10-minute same-counter grace window. An album has many assets and is browsed for much longer than 10 minutes.

**Options.** (1) Keep tap parameters on every request. (2) Server-side session table. (3) Signed, stateless cookie scoped to one gate.

**Decision.** Option 3: after a valid, fresh tap, set `tto_<gate>` = base64url(`{v,g,iat,exp}`) + HMAC-SHA256 under a server secret; `HttpOnly; Secure; SameSite=Lax; Path=/g/<gate>`. The cookie holds no uid and no label. The replay guard and its grace window stay, so an NFC reader or link-preview bot that opens the URL twice does not lock the human out.

**Consequences.** Good: multi-page content works, tap params leave the URL, no session store. Bad: a stolen cookie works until expiry and cannot be revoked per session (accepted for the possession model; a per-gate epoch claim is the planned fix). Rotating `TTO_SESSION_SECRET` logs everyone out. Gate HTML runs same-origin with every other gate, so a hostile gate owner could script against a gate the visitor also holds a session for; acceptable while one owner controls all content (revisit with CSP or per-gate hosts).

## ADR-0002: Registry and gate config in a hand-edited YAML file outside git

*   **Status**: Accepted (Sprint 1, 2026-11-11); amended 2026-11-11: format changed from TOML to YAML at the owner's direction (one format only, no dual support).
*   **Related**: STORY-TTO-4

**Context.** Tags, gates and content folders are the owner's private data (same reasoning as gsworks ADR-0005). The first version used stdlib `tomllib`; the owner prefers YAML for hand-editing.

**Decision.** `gates.yaml` (path in `TTO_CONFIG`), parsed with PyYAML through a `SafeLoader` subclass that rejects duplicate keys (PyYAML otherwise keeps the last one silently), validated completely at startup; any problem exits non-zero naming the key. Tag uids must be quoted: an unquoted all-digit uid is read as an integer and is rejected with a hint. Cost: one new runtime dependency (PyYAML) and `types-pyyaml` for dev. The file is read once, so edits need a restart. Gate names are `[a-z0-9-]{1,40}`, tag uids 14 upper-hex, roots absolute existing folders, session TTL at most 365 days.

**Consequences.** Simple and reviewable; no admin surface to defend. No hot reload and no tooling for provisioning yet (backlog).

## ADR-0003: One uniform refusal for every tap and session failure

*   **Status**: Accepted (Sprint 1, 2026-11-11)
*   **Related**: STORY-TTO-2

**Decision.** Bad CMAC, replay, unregistered tag, wrong gate, unknown gate, malformed tap, and missing/forged/expired/foreign session all return the same 401 page ("Tap your keepsake to open this"), byte for byte. Only validator or replay-store trouble returns a distinct 503 ("Please try again shortly"), and it records nothing so the tap is not burnt. Reasons go to the log with the uid masked and never the cmac or cookie. A missing file behind a valid session is a plain 404.

**Consequences.** An attacker learns nothing from the response. A legitimate visitor with a stale link gets one friendly instruction instead of a diagnosis. Support has to read logs.
