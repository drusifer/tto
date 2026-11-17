# Sprint 7 Task Board: the validator as a loopback sidecar in tto's pod

*   **Goal**: tto's Kubernetes deployment runs the shared validator image as a second container in tto's pod, on loopback, with no LAN exposure (owner's request, ADR-0008 amended).
*   **Tier**: Tier 2
*   **Branch**: `sprint/7-k8s-sidecar` (from `sprint/6-forge-validator`, which is not yet merged)
*   **Status**: Complete (2026-11-17), awaiting the owner's merge. Manifests parse (`make k8s-check`); **never applied to a cluster**. SEC-002 open (owner decides).

## Phases

### Phase 1: Manifests and docs
- [x] **Task 1.1:** `deploy/k8s/`: namespaces `tto` and `tto-tags`, ServiceAccount, Role and RoleBinding scoped to `tto-tags`, Deployment (2 replicas, tto plus validator, token projected into the validator only), ClusterIP Service. (*Owner: Tank | L2*)
- [x] **Task 1.2:** `make k8s-check`; README "Deploy"; ADR-0008, SDLC, backlog updated. (*Owner: Tank/Oracle | L1*)
- [x] **Task 1.3:** Security review: SEC-002 filed (Medium, open); an overclaim in the docs corrected. (*Owner: Switch | L2*)
- [x] **Task 1.4:** Morpheus review: accepted. (*Owner: Morpheus*)

## Not done (owner)
- Decide SEC-002: accept, or ask for a bearer token on the validator's key routes (shared repo, release 0.2.2, then move both pins).
- Merge sprints 6 and 7 and push; push `GlobalHeadsOrTails` `c0d6323` and the `tag-validator-v0.2.1` tag.
- Apply `deploy/k8s/` to a real cluster: Secrets, content PVC, publish the tto image, nginx routes, import keys, confirm `/readyz` is 200 and the `k3s` store accepts the projected token.
- The timeout-burn decision, the real-tag test, NXP's test vector (backlog).
