# tto (tap-to-open) — Architecture

tto gates web content behind an NTAG 424 DNA SDM tap. Possession of the tag is the credential: no account, no password, and the server never learns who the holder is. It generalizes the `/contact/` feature in `gsworks` (`services/contact_gateway`, ADR-0004..0006), which today gates one vCard behind one owner tag.

Example: a photo album that opens only when the NFC tag on a related keepsake is tapped.

## 1. What contact_gateway hard-codes (and tto must parameterize)

| Concern | contact_gateway today | tto |
|---|---|---|
| Content | one vCard file (`VCARD_PATH`) | many **gates**, each with a content root and a kind |
| Tag → content | implicit (any valid tag opens the vCard) | explicit **tag registry** mapping uid → gate (+ label) |
| After the tap | one JSON response; reload works only via a 10-min same-counter grace | **signed session cookie** scoped to the gate |
| Replay | per-uid max counter + grace window (SQLite) | per-uid max counter, recorded **by the tag-validator** (`consume: true`, ADR-0006); tto keeps no replay store; applies to the *tap* only, the session covers reloads |
| CMAC check | delegated to in-cluster `tag-validator` | unchanged (reused, behind the same client interface) |
| Keys | `tag-validator` / `GlobalHeadsOrTails` CSV | unchanged; tto never holds AES keys |

Kept as is: validate-then-release ordering, `no-store` responses, no CORS, generic failure reasons, stdlib-only WSGI, validator behind a `Validator` Protocol so tests use a fake.

## 2. Concepts

- **Gate** — a named piece of gated content: `id`, `kind` (`card` | `album` | `static`), content root, session TTL, optional per-tag variants.
- **Tag** — an SDM tag identified by `uid`. Registry row: `uid → gate_id, label?`. Many tags per gate; each tag opens exactly one gate.
- **Tap** — `?uid&ctr&cmac` from the NFC URL. Verified by tag-validator, then replay-checked. A tap never itself returns content for multi-asset gates; it mints a session.
- **Session** — HMAC-signed cookie `{gate, tag_label?, iat, exp}`, `HttpOnly; Secure; SameSite=Lax; Path=/g/<gate>/`. Server-side secret only; no session table needed.

## 3. Flow

```
NFC tap → https://<host>/g/<gate>?uid=..&ctr=..&cmac=..
  1. parse params (uid 14 hex, ctr ≤ 6 hex, cmac 16 hex)      → 400
  2. registry: uid is bound to <gate>?                         → 401 invalid (same as bad CMAC; no oracle)
  3. tag-validator POST /api/v1/validate {consume:true}: checks CMAC, then records ctr
     only if ctr > max_ctr(uid)                                → 401 invalid or replayed / 503 unavailable
     (a "valid" without consumed:true is treated as 503: an old validator must not disable replay protection)
  5. Set-Cookie session; 303 → /g/<gate>/   (tap params stripped from the URL)
GET /g/<gate>/…  (cookie required) → serves the gate's content, else 401 → "tap your keepsake" page
```

Step 5's redirect removes the one-time params from history/bookmarks. A reload or a revisit within the TTL uses the cookie, so the same-counter grace window is no longer needed for the new gate kinds (keep it for `card` compatibility during migration).

## 4. Identity-unaware personalization

The session carries only `gate` and the tag's `label` (e.g. "Grandma's copy"), so a page can greet or vary content per physical keepsake with no account. `uid` is a stable identifier, so it is never logged in full beyond what the replay table needs (`badge_number()`-style masking in user-visible output), never put in the cookie, and never sent to third parties. The counter gives a free "tap number" without identifying anyone.

## 5. Content serving

- Gate content lives outside git (PVC or k3s Secret for small `card` payloads, as ADR-0005), mounted read-only into the gateway.
- Asset path resolution is jailed to the gate root (reject `..`, absolute paths, symlinks escaping the root); `X-Content-Type-Options: nosniff`; `Cache-Control: private, no-store` on gated responses.
- Gate kinds: `card` (today's vCard JSON, so `/contact/` can migrate as gate #1), `album` (index + assets), `static` (arbitrary bundle).

## 6. Deployment

New service `tto` in the same k3s cluster, successor to `contact_gateway`. nginx proxies `/g/` to it (GET only, per-IP rate limit like `/api/contact/card`); tag-validator stays ClusterIP-only (NetworkPolicy: nginx → tto → tag-validator). State: only a session-signing secret. Used counters live in the tag-validator (one `tag-ctr-<uid>` Secret per tag in its namespace, Kubernetes compare-and-set), so tto needs no PVC and may run more than one replica.

## 7. Config shape (sketch)

```yaml
# gates.yaml — mounted from a Secret/ConfigMap, never in git
gates:
  grandkids-2026:
    root: /data/gates/grandkids-2026
    session_ttl: 30d
    title: "For the grandkids"
    fail_text: "Not quite. Tap again."
    theme: plain
    tags:
      "04AABBCCDDEEFF": "Grandma's copy"
```

(Sprint 2: tags moved under their gate; the old top-level `tags:` section is rejected.)

## 8. Open items

1. Migration: does `/contact/` become a `card` gate in tto, or stay in gsworks until tto is proven?
2. Tag provisioning: tag-validator's key CSV is the source of truth for keys; who writes registry rows (hand-edited YAML first, CLI later)?
3. Revocation: removing a registry row kills new taps but not live sessions until `exp`; add a per-gate `epoch` in the cookie if instant revoke is needed.
4. Share link: optional owner-minted expiring link for showing others (deferred).
5. tag-validator admin API is unauthenticated (known debt, ADR-0004); tto must keep it unreachable from the public path.

## 9. Suggested first slice

1. Port `ReplayGuard`, `TagValidatorClient`, `_parse_tap` unchanged with their tests.
2. Registry + gate config loader, with tests.
3. Session sign/verify (HMAC, expiry, gate scope), with tests.
4. `/g/<gate>` tap endpoint + `/g/<gate>/<path>` jailed static serving.
5. A fake-validator dev mode (like `tools/contact_fixture.py`) to demo an album locally.
