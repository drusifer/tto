# Backlog

Owner: Cypher. Ordered roughly by when it is likely to matter. Items name where they came from.

## Next candidates
- **Validator-side counter tracking** (owner, Sprint 2 planning): let the tag-validator in GlobalHeadsOrTails remember the last counter per tag and answer `valid: false, reason: replayed`, so tto could drop its own replay guard and SQLite file. Needs a change to a shared service (also used by the coin game); tto keeps its replay guard until then.
- **Deployment** (Sprint 1 retro b): container image, Helm chart and k3s manifests, nginx `location /g/` (GET and POST on `/g/<gate>/api/exchange`, rate limit, log `$uri` not the query string), NetworkPolicies, volumes and secrets. Touches `pi-patch/cluster`, outside this repo.
- **Real-tag end-to-end test** (retro a): a real NTAG 424 tag against the in-cluster tag-validator.
- **Migrate `/contact/` as a gate** (retro c).

- **Keep the tag-validator off the public path** (owner, Sprint 2 design review): only tto may reach it; NetworkPolicy plus no ingress route. Part of Deployment.
- **Gates index page** (owner, Sprint 2 design review): gates are browsable; without a valid tap each renders the grayscale start state, and an index page could list them to spark curiosity. Needs a per-gate "listed" flag so private gates stay unlisted.

## Later
- **Per-tag personalization** (retro d): show the tag's label on the page.
- **Instant revocation** (retro e): a per-gate epoch claim in the cookie, or server-side sessions.
- **No-NFC hint and retry button** (retro f, Smith): partly covered by Sprint 2 stories 9.5 and 9.7.
- **Provisioning helper** for `gates.yaml` (retro g).
- **Owner admin page** for gates and tags.
- **CSP or per-gate hosts** if more than one owner ever controls gate content.
