# Backlog

Owner: Cypher. Ordered roughly by when it is likely to matter. Items name where they came from.

## Next candidates
- **Deploy tto together with the shared validator** (ADR-0008): tto's deployment (compose or k8s manifests; form not yet chosen) runs the `tag_validator_service` image beside tto. `consume` is already on `GlobalHeadsOrTails` main (0.2.0), but the image must be built and rolled out **before** tto, or every tap is a 503 by design (ADR-0006). The coin game is unaffected.
- **Apply `deploy/k8s/` to the cluster and import tag keys** (ADR-0008): manifests exist and parse (`make k8s-check`) but have never been applied. Needs: the `tto-session` and `tto-gates` Secrets, a `tto-gates-content` PVC, the tto image on Forgejo (`forge.pi-patch.lan/pi-patch/tto:0.1.0`; `make export-image` then `forgejo-publish.sh image`), nginx routes for `/g/` and `/_tto/`, then the key import from the README. Check on a real cluster that the validator's `k3s` store reads the projected token, and that `/readyz` goes 200.
- **Back up the `tto-tags` Secrets** (key material and used counters).
- **A slow validator can burn a counter** (Sprint 6, found by pausing the container): tto's client times out and answers 503 `retry:true`, but the validator had already received the request and records the counter when it wakes. Retrying the same tap then gets 401. The contract says a validator 503 records nothing; it says nothing about a client timeout. Options: the page retries by asking for a fresh tap; tto treats a timeout as "tap again"; or the validator makes consume idempotent per `(uid, counter, cmac)` for a short window. Decide before wide use.
- **Real tag test** against the deployed validator and the real provisioner keys; add NXP's published SDM test vector to the shared validator's `test_cmac_engine.py`.
- **Deployment** (Sprint 1 retro b): container image, Helm chart and k3s manifests, nginx `location /g/` (GET and POST on `/g/<gate>/api/exchange`, rate limit, log `$uri` not the query string), NetworkPolicies, secrets. No PVC is needed any more (ADR-0006). Touches `pi-patch/cluster`, outside this repo.
- **Prune old counter Secrets** (Sprint 3): one small `tag-ctr-<uid>` Secret per tapped tag accumulates in the validator's namespace; delete them when a tag's key is deleted.
- **Real-tag end-to-end test** (retro a): a real NTAG 424 tag against the in-cluster tag-validator.
- **Migrate `/contact/` as a gate** (retro c).

- **Keep the tag-validator off the public path** (owner, Sprint 2 design review): only tto may reach it; NetworkPolicy plus no ingress route. Part of Deployment.
- **Gates index page** (owner, Sprint 2 design review): gates are browsable; without a valid tap each renders the grayscale start state, and an index page could list them to spark curiosity. Needs a per-gate "listed" flag so private gates stay unlisted.

- **Cross-browser check** (Sprint 2 retro): the e2e suite runs Chromium only. Run it in Firefox and WebKit, especially the sandboxed-frame cookie behavior (finding S1) and the `grayscale` filter transition.
- **nginx must route `/_tto/` as well as `/g/`** (Sprint 2): the shell loads `/_tto/shell/*` and `/_tto/themes/*`. Part of Deployment; also keep log lines free of query strings.
- **Per-gate hosts or a CSP-based design** if anyone but the owner ever writes gate content (ADR-0004: scripts in one gate's content can reach another gate the visitor also holds).
- **Instant "tap again" for scanners** (Sprint 2): a script-running link scanner can use a counter before the person does. Validator-side counting (done, ADR-0006) does not change this; it needs a short "pending" step.
- **Version bump and tag** for Sprint 2 (owner): `pyproject.toml` and `src/tto/__init__.py` are still 0.1.0.

- **A way back from the gift** (Sprint 2, Smith): once open, the gift fills the screen with no link back to the gate page; add an optional, themable close control.

- **Rebuild the pi-patch cluster on current k3s and standardize app packaging** (owner, Sprint 4, 2026-11-17; a pi-patch project, not tto): the cluster is on k3s v1.31.5 (all five nodes). The owner will rebuild it, not upgrade in place, so it can go straight to the newest minor (k3s 1.37 as of September 2026, containerd 2.3.x; verify the stable channel and pin `k3s_version` in `inventory/hosts.yml`), with Cilium, MetalLB and Helm versions pinned to match. Kubernetes 1.36+ makes image volumes GA (mount a runnable OCI image read-only, no init container; not arbitrary ORAS artifacts, per a March 2026 issue). Back up `/opt/forgejo` (not backed up today) before tearing down. Alongside it:
  - **Fast, language-agnostic builds:** BuildKit with real layer caching and a direct push to Forgejo, or buildpacks (Paketo) if one contract across languages is wanted; measure on the Pi first (buildpack cold builds were slow in 2026 reports).
  - **One generic app chart** with a small values file per project, replacing the per-project Helm charts.
  - **Optional later:** Flux in place of the Ansible `helm upgrade` playbooks; Gateway API (bundled in k3s 1.37) in place of the nginx routing.
  - **Until then**, tto's packaging stays as built in Sprint 4 (Dockerfile and `make image*`), not yet verified (see `docs/SDLC.md` section 9).

## Later
- **Per-tag personalization** (retro d): show the tag's label on the page.
- **Instant revocation** (retro e): a per-gate epoch claim in the cookie, or server-side sessions.
- **No-NFC hint and retry button** (retro f, Smith): partly covered by Sprint 2 stories 9.5 and 9.7.
- **Provisioning helper** for `gates.yaml` (retro g).
- **Owner admin page** for gates and tags.
- **CSP or per-gate hosts** if more than one owner ever controls gate content.
