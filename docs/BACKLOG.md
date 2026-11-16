# Backlog

Owner: Cypher. Ordered roughly by when it is likely to matter. Items name where they came from.

## Next candidates
- **Validator-side counter tracking** (owner, Sprint 2 planning): let the tag-validator in GlobalHeadsOrTails remember the last counter per tag and answer `valid: false, reason: replayed`, so tto could drop its own replay guard and SQLite file. Needs a change to a shared service (also used by the coin game); tto keeps its replay guard until then.
- **Deployment** (Sprint 1 retro b): container image, Helm chart and k3s manifests, nginx `location /g/` (GET and POST on `/g/<gate>/api/exchange`, rate limit, log `$uri` not the query string), NetworkPolicies, volumes and secrets. Touches `pi-patch/cluster`, outside this repo.
- **Real-tag end-to-end test** (retro a): a real NTAG 424 tag against the in-cluster tag-validator.
- **Migrate `/contact/` as a gate** (retro c).

- **Keep the tag-validator off the public path** (owner, Sprint 2 design review): only tto may reach it; NetworkPolicy plus no ingress route. Part of Deployment.
- **Gates index page** (owner, Sprint 2 design review): gates are browsable; without a valid tap each renders the grayscale start state, and an index page could list them to spark curiosity. Needs a per-gate "listed" flag so private gates stay unlisted.

- **Cross-browser check** (Sprint 2 retro): the e2e suite runs Chromium only. Run it in Firefox and WebKit, especially the sandboxed-frame cookie behavior (finding S1) and the `grayscale` filter transition.
- **nginx must route `/_tto/` as well as `/g/`** (Sprint 2): the shell loads `/_tto/shell/*` and `/_tto/themes/*`. Part of Deployment; also keep log lines free of query strings.
- **Per-gate hosts or a CSP-based design** if anyone but the owner ever writes gate content (ADR-0004: scripts in one gate's content can reach another gate the visitor also holds).
- **Instant "tap again" for scanners** (Sprint 2): a script-running link scanner can use a counter before the person does. Consider a short server-side "pending" step or validator-side counting (above).
- **Version bump and tag** for Sprint 2 (owner): `pyproject.toml` and `src/tto/__init__.py` are still 0.1.0.

- **A way back from the gift** (Sprint 2, Smith): once open, the gift fills the screen with no link back to the gate page; add an optional, themable close control.

## Later
- **Per-tag personalization** (retro d): show the tag's label on the page.
- **Instant revocation** (retro e): a per-gate epoch claim in the cookie, or server-side sessions.
- **No-NFC hint and retry button** (retro f, Smith): partly covered by Sprint 2 stories 9.5 and 9.7.
- **Provisioning helper** for `gates.yaml` (retro g).
- **Owner admin page** for gates and tags.
- **CSP or per-gate hosts** if more than one owner ever controls gate content.
