# Sprint 7 Task Board: tto publishes its image; pi-patch deploys

*   **Goal**: tto does not deploy to the cluster. It produces an image on Forgejo for pi-patch, and `docs/PIPATCH_HANDOFF.md` tells pi-patch how to run it with the validator as a loopback sidecar (ADR-0008 amended).
*   **Tier**: Tier 2
*   **Branch**: `sprint/7-k8s-sidecar` (from `sprint/6-forge-validator`, which is not yet merged)
*   **Status**: Complete (2026-11-17), awaiting the owner's merge. `make image-check` passed (first time). The image is **not yet published**: `make deploy-forgejo` writes to the shared registry and waits for the owner. SEC-002 open (owner decides).

## Phases

### Phase 1: Publish target and handoff
- [x] **Task 1.1:** `make deploy-forgejo` (export, then `forgejo-publish.sh image ... tto tto-v<version>`). (*Owner: Tank | L2*)
- [x] **Task 1.2:** `docs/PIPATCH_HANDOFF.md`: the contract with pi-patch (images and pins, sidecar layout, RBAC and token, settings, probes, key import, SEC-002). README, ADR-0008, SDLC and backlog updated. The draft Kubernetes manifests were removed from the repo (they are in git history at `b94bb2a`). (*Owner: Tank/Oracle | L1*)
- [x] **Task 1.3:** `make image-check` passed against the tto image. (*Owner: Trin | L2*)
- [x] **Task 1.4:** Security review: SEC-002 filed (Medium, open); an overclaim in the docs corrected. (*Owner: Switch | L2*)
- [x] **Task 1.5:** Morpheus review: accepted. (*Owner: Morpheus*)

## Not done (owner)
- Run `make deploy-forgejo` (publishes `tto:tto-v0.1.0` to the shared registry) when ready.
- Decide SEC-002: accept, or ask for a bearer token on the validator's key routes (shared repo, release 0.2.2, then move the pins).
- Merge sprints 6 and 7 and push; push `GlobalHeadsOrTails` `c0d6323` and the `tag-validator-v0.2.1` tag.
- pi-patch: write the deployment from the handoff, apply it, import keys, confirm `/readyz` is 200.
- The timeout-burn decision, the real-tag test, NXP's test vector (backlog).
