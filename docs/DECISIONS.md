# Decisions

## ADR-0008: tto deploys the shared validator; it does not copy it

*   **Status**: Accepted (2026-11-17, owner). Supersedes ADR-0007; ADR-0006 and the contract stand.
*   **Related**: ADR-0006, ADR-0007; `docs/VALIDATOR_CONTRACT.md`; `~/Projects/GlobalHeadsOrTails/tag_validator_service`

**Context.** ADR-0007 bundled a copy of the validator (CMAC, key CSV, SQLite counters) in this repo to avoid depending on the shared service. The owner does not want duplicated code: tto should include a deployment of the validator, not a copy of it.

**Decision.** `src/tto_validator/`, its tests, `make run-validator` and the `cryptography` dependency are removed. The `consume` feature is implemented once, in `tag_validator_service` (on `GlobalHeadsOrTails` main, 0.2.0). tto's deployment runs that service's image beside tto; tto talks to it only over the HTTP contract.

**Where it runs (owner, 2026-11-17, amended the same day).** The owner first chose the one shared cluster instance, then rejected it because of the LAN exposure of its unauthenticated key API. tto does not deploy to the cluster: it publishes its image to Forgejo (`make deploy-forgejo`) and pi-patch deploys it (`docs/PIPATCH_HANDOFF.md` is the contract; the manifest draft is in git history at `b94bb2a`). The layout the owner chose: the validator runs as a second container in tto's own pod, the same image, on `127.0.0.1:8082`, with no Service and no LAN address. It uses the `k3s` backend, with tag keys and `tag-ctr-<uid>` counter Secrets in a dedicated `tto-tags` namespace, so they persist and agree across replicas, and tto's tags stay apart from the coin game's. The pod mounts no ServiceAccount token by default and only the validator container gets one (a projected volume), so the tto container cannot read the Kubernetes Secrets, and the validator's Role covers Secrets in `tto-tags` only, not tto's session secret. **Was not isolated, now closed (2026-11-20):** containers in a pod share loopback, and the validator's key API (`GET /api/v1/keys?raw=true`) had no authentication, so a compromised tto container could have read the tag keys (SEC-002, first accepted by the owner: a bearer token would not stop an attacker already on the device, and a separate pod is not wanted). `ntag-tools` 0.4.0 removed every key-returning route and the expected-CMAC echo (SEC-003), so tto's pin moved to it and the sidecar runs with `TAG_VALIDATOR_MODE=validate`; keys arrive in `tto-tags` from the provisioner, not through the validator's API. The shared `tag-secrets` instance is not used by tto.

**Consequences.** Good: one CMAC implementation, one place to fix it; tto's runtime dependencies shrink. Bad: the shared validator's `consume` build must be rolled out before tto (an older validator makes every tap a 503, by design); the shared service keeps counters in Kubernetes Secrets, so it needs the cluster; tto's default test suite no longer exercises a real validator (Sprint 6 added `make test-forge`, which runs tto against the published image, and `compose.yaml` for local use); Kubernetes manifests for tto are still to be written. The published `v0.2.0` image predated `/healthz` features, so tto could not be ready against it; `v0.2.1` fixed that and is the pin.

## ADR-0001: Gate-scoped signed session cookie after a verified tap

*   **Status**: Accepted (Sprint 1, 2026-11-11)
*   **Related**: STORY-TTO-1, 2, 3; `docs/ARCH.md`; gsworks ADR-0004, ADR-0006

**Context.** gsworks' contact gateway releases one JSON payload per tap and survives reloads only through a 10-minute same-counter grace window. An album has many assets and is browsed for much longer than 10 minutes.

**Options.** (1) Keep tap parameters on every request. (2) Server-side session table. (3) Signed, stateless cookie scoped to one gate.

**Decision.** Option 3: after a valid, fresh tap, set `tto_<gate>` = base64url(`{v,g,iat,exp}`) + HMAC-SHA256 under a server secret; `HttpOnly; Secure; SameSite=Lax; Path=/g/<gate>`. The cookie holds no uid and no label. The replay guard and its grace window stay, so an NFC reader or link-preview bot that opens the URL twice does not lock the human out. *(Amended Sprint 2: the grace window was removed and the cookie is now issued by `POST api/exchange`, not by a GET of the tap URL: see ADR-0005. The sandbox-and-same-origin consequence below is revisited in ADR-0004.)*

**Consequences.** Good: multi-page content works, tap params leave the URL, no session store. Bad: a stolen cookie works until expiry and cannot be revoked per session (accepted for the possession model; a per-gate epoch claim is the planned fix). Rotating `TTO_SESSION_SECRET` logs everyone out. Gate HTML runs same-origin with every other gate, so a hostile gate owner could script against a gate the visitor also holds a session for; acceptable while one owner controls all content (revisit with CSP or per-gate hosts).

## ADR-0002: Registry and gate config in a hand-edited YAML file outside git

*   **Status**: Accepted (Sprint 1, 2026-11-11); amended 2026-11-11: format changed from TOML to YAML at the owner's direction (one format only, no dual support).
*   **Related**: STORY-TTO-4

**Context.** Tags, gates and content folders are the owner's private data (same reasoning as gsworks ADR-0005). The first version used stdlib `tomllib`; the owner prefers YAML for hand-editing.

**Decision.** `gates.yaml` (path in `TTO_CONFIG`), parsed with PyYAML through a `SafeLoader` subclass that rejects duplicate keys (PyYAML otherwise keeps the last one silently), validated completely at startup; any problem exits non-zero naming the key. Tag uids must be quoted: an unquoted all-digit uid is read as an integer and is rejected with a hint. Cost: one new runtime dependency (PyYAML) and `types-pyyaml` for dev. The file is read once, so edits need a restart. Gate names are `[a-z0-9-]{1,40}`, tag uids 14 upper-hex, roots absolute existing folders, session TTL at most 365 days.

**Consequences.** Simple and reviewable; no admin surface to defend. No hot reload and no tooling for provisioning yet (backlog).

**Amendment (Sprint 2, 2026-11-16).** Tags now live inside their gate (`gates.<name>.tags`, a map of quoted uid to optional label) instead of a separate top-level `tags:` section, which is rejected with a hint. A tag may appear under only one gate (a startup error naming both gates). Each gate may also set `title` (up to 120 characters), `fail_text` (up to 200) and `theme` (default `plain`, a folder with `theme.css` found in `TTO_THEMES_DIR` then the packaged themes). Unknown keys are errors so typos do not pass silently. `TTO_GRACE_SECONDS` is removed and setting it is an error, not an ignored value.

## ADR-0003: One uniform refusal for every tap and session failure

*   **Status**: Accepted (Sprint 1, 2026-11-11)
*   **Related**: STORY-TTO-2

**Decision.** Bad CMAC, replay, unregistered tag, wrong gate, unknown gate, malformed tap, and missing/forged/expired/foreign session all return the same 401 page ("Tap your keepsake to open this"), byte for byte. Only validator or replay-store trouble returns a distinct 503 ("Please try again shortly"), and it records nothing so the tap is not burnt. Reasons go to the log with the uid masked and never the cmac or cookie. A missing file behind a valid session is a plain 404.

**Consequences.** An attacker learns nothing from the response. A legitimate visitor with a stale link gets one friendly instruction instead of a diagnosis. Support has to read logs.

**Amendment (Sprint 2).** The uniform refusal is now the JSON `401 {"ok":false}` from `POST api/exchange` (identical for bad CMAC, replay, wrong or unregistered tag, and every malformed, oversize or non-JSON request) and an empty-body `401` from `/content/`. Validator or replay-store trouble stays a distinct `503 {"ok":false,"retry":true}` that records nothing.

## ADR-0004: One public gate page and one CSS file per theme; sandboxed content frame with `allow-same-origin`

*   **Status**: Accepted (Sprint 2, 2026-11-16)
*   **Related**: STORY-TTO-9, 10, 11, 12, 13; `docs/THEMES.md`; `docs/findings/FINDING_S1_sandbox_cookies.md`

**Context.** The owner wants every gate to behave the same (grayscale until a valid tap, color and an active target after, press to open, red fading text on a bad tap) and wants gates to be easy to restyle without guessing every option.

**Options.** (1) Per-gate HTML pages. (2) One page with a growing set of theme options in config. (3) One fixed page, a documented hook-and-state contract, and a theme that is one CSS file in a folder.

**Decision.** Option 3. `GET /g/<gate>` serves the same HTML shell to every visitor (only the owner's escaped title and failure text, theme name and gate name vary). `gate.js` is one state machine (`inactive`, `validating`, `active`, `opening`, `open`, `failed`, `unavailable`) written to `html[data-state]`; `base.css` gives the behavior and a theme's `theme.css` restyles it. The shell has a strict CSP (no inline script or style, same-origin sources only), so a theme cannot run script or load another site's files. `docs/THEMES.md` lists every hook, state and custom property, and tests keep it in step with the code.

The gated content shows in an iframe loaded only after the visitor presses Open. Spike S1 showed that a sandbox without `allow-same-origin` loses the `SameSite=Lax` session cookie for every request the frame makes after its own document, so images, stylesheets and links fail. The frame therefore uses `sandbox="allow-scripts allow-same-origin allow-popups"` (owner pre-approved 2026-11-12, because gate content needs JavaScript), and content responses carry `Content-Security-Policy: frame-ancestors 'self'` so only tto's own page can frame them.

**Consequences.** Good: one page to test and secure; themes are small, reviewable and cannot execute code; the guide cannot drift from the code. Bad: with `allow-scripts allow-same-origin` the content runs as tto's origin, can read the shell, call the API and remove its own sandbox, and a script in one gate's content could fetch another gate's content if the visitor holds both sessions. Accepted only while one owner writes all gate content; browsers log a warning about this combination. Revisit with per-gate hosts if that ever changes (backlog). The page needs JavaScript. A theme can still point a stylesheet at any same-origin URL.

## ADR-0005: A tap is exchanged once, with a strictly increasing counter and no grace window

*   **Status**: Accepted (Sprint 2, 2026-11-16)
*   **Related**: STORY-TTO-8; ADR-0001, ADR-0003; gsworks ADR-0006

**Context.** Sprint 1 made the tap URL itself check the tag and set the cookie, and let the same counter be reused for 10 minutes so reloads and NFC double-opens worked. The session cookie already covers reloads, so the grace only widened the replay window. The owner asked that a counter be usable once and traded for a regular session (a signed cookie).

**Decision.** The tap URL is a static page. Its script sends `{uid, ctr, cmac}` to `POST /g/<gate>/api/exchange` (JSON only, 1 KB cap), which checks in order: well-formed, tag registered to this gate, CMAC valid at the tag-validator (tto never holds keys), counter strictly greater than any seen for that tag (atomic SQLite `BEGIN IMMEDIATE`), then sets the gate-scoped cookie. The counter is recorded only after a valid CMAC, so a forged tap cannot burn a real one; a 503 records nothing. A visitor who already holds a valid session never sends the tap (`GET api/session` first), so reloading or re-opening an old link costs no counter. The tap parameters are removed from the address bar after a 200 or 401 and kept after a 503 so a reload can retry.

**Consequences.** A copied or replayed link opens nothing and a lost response costs one more tap. A script-running link scanner could use a counter before the person does (they tap again). CMAC validation stays at the validator; counter tracking there is a backlog item that would let tto drop its own table. *(Done in Sprint 3: ADR-0006.)*

## ADR-0007: tto ships its own validator as a separate process (sidecar)

*   **Status**: Superseded by ADR-0008 (2026-11-17); the bundled code was removed.
*   **Related**: ADR-0001, ADR-0006; `docs/VALIDATOR_CONTRACT.md`

**Context.** ADR-0006 moved counting into the shared GlobalHeadsOrTails validator, which keeps keys and counters in Kubernetes Secrets, is shared with the coin game, and has an unauthenticated key-management API. Getting tto working then depended on changing, building and deploying that shared service first.

**Options.** (1) Shared validator (ADR-0006). (2) Validator as an in-process library in tto (tto would hold the keys). (3) tto's own validator as a second process beside tto, same HTTP contract.

**Decision.** Option 3, chosen by the owner. `src/tto_validator/` is a small service in this repo: it verifies the SDM CMAC (ported from the shared validator, pinned by vectors computed with it), reads tag keys from the provisioner's CSV (`uid`, `sdm_mac_key` only), and records used counters in SQLite (strictly increasing, `BEGIN IMMEDIATE`). It answers exactly the contract tto already uses, so the tto client did not change. It has no key-management route, listens on loopback by default, and tto reaches it only through `TTO_TAG_VALIDATOR_URL`. tto never reads the key file.

**Consequences.** Good: no cross-repo rollout order; no Kubernetes API or RBAC; key isolation between the tto process (which serves gate content) and the keys is kept; the admin-API exposure of the shared validator does not apply. Bad: the CMAC code is now duplicated (kept honest by test vectors, but a fix in one place must be copied); the key file and `counters.db` are state tto's deployment must provide and keep (a lost counter database lets old taps work once more); `cryptography` becomes a runtime dependency; two processes to run and monitor. The shared validator's `consume` feature stays available for others.

## ADR-0006: The tag-validator records used counters; tto keeps no replay store

*   **Status**: Accepted (Sprint 3, 2026-11-16)
*   **Related**: ADR-0005; `GlobalHeadsOrTails/tag_validator_service` (branch `sprint/validator-consume`)

**Context.** tto kept its own SQLite table of the highest counter per tag. That tied tto to one replica and a PVC, and put the "is this tap fresh" decision in a second place from the "is this tap genuine" decision. The validator is shared with the coin game, which relies on it being stateless.

**Options.** (1) Keep tto's SQLite. (2) Validator counts for every caller. (3) Validator counts only when asked (`consume: true`). Counters in SQLite on a PVC (single replica) or in Kubernetes objects.

**Decision.** Option 3 with counters in Kubernetes. `POST /api/v1/validate` with JSON `"consume": true` checks the CMAC, then records the counter only if it is strictly greater than any consumed before, answering `valid:false, reason:"replayed"` otherwise. Counters live in one `tag-ctr-<uid>` Secret per tag, never in the key Secret, updated with resourceVersion compare-and-set, so replicas agree. GET and requests without the flag are unchanged (the coin game is untouched). A store failure is `503` and records nothing. tto sends the flag on every exchange, deletes `replay.py` and its SQLite file, and refuses `TTO_REPLAY_DB` as a removed setting. tto treats `valid:true` **without `consumed:true`** as unavailable (503), so a validator that predates the flag cannot silently turn replay protection off.

**Consequences.** Good: tto is stateless apart from the signing secret (several replicas, no PVC); the counter and the CMAC are decided in one atomic place. Bad: deploying tto now requires the new validator first (an old one makes every tap a 503 until upgraded, by design); the counter Secrets add one small object per tag to the validator's namespace; the in-memory validator backend forgets counters on restart (tests only). A scanner that runs the page script can still burn a counter (unchanged; the person taps again).
