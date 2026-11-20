# SEC-002: In the sidecar layout, the tto container can read every tag key over loopback

- **Severity:** Medium — a compromised tto container could dump all tag keys; it can already mint sessions for every gate, but stolen keys outlive a redeploy of tto and let an attacker forge taps for as long as the tags are in use.
- **Status:** CLOSED 2026-11-20 by `ntag-tools` 0.4.0 (image `sha256:14e77a47…`, pinned in tto's `Makefile`): no validator route returns a key in any mode, so the shared loopback no longer exposes them. Previously accepted risk (owner, 2026-11-17: a bearer token would not protect against an attacker already on the device, and a separate pod is not wanted). Verified by `make test-forge` against the published image (`test_the_image_hands_out_no_key_and_no_valid_cmac`, which fails on the 0.2.1 image). A related hole in the same wall, SEC-003 (the validate response returned the CMAC a refused tap should have carried), was found and closed in the same release.
- **Verdict:** No blocking findings
- **Date / author:** 2026-11-17 / Switch
- **Affected:** `deploy/k8s/10-deployment.yaml` (validator and tto share one network namespace); `GlobalHeadsOrTails/tag_validator_service` `api/app.py` `_handle_list_keys` (no authentication)
- **Class / reference:** CWE-306 missing authentication for a critical function; weak isolation between co-located containers

## Next Action

| Who | Does what | By / trigger |
|---|---|---|
| Switch | None. Decision recorded: accepted. Revisit if tto ever serves content someone other than the owner writes, or if the tags guard anything more valuable than the owner's own content | When that changes |
| (not taken) Neo | In the shared validator, add an opt-in `KEY_API_TOKEN`: when set, every `/api/v1/keys*` route needs `Authorization: Bearer <token>`; the token comes from a Secret mounted only into the validator container; release 0.2.2 and move both pins | Next sprint, if the user asks |
| Trin | Test that the keys routes answer 401 without the token and that `/api/v1/validate` and `/healthz` are unchanged | With the fix |

## Evidence

- **Reproduce / detect:** `GET /api/v1/keys?raw=true` on the validator returns every uid with its key material and needs no credential (`_handle_list_keys`: `raw` sets `include_secret`). Containers in a pod share `127.0.0.1`, and tto's code can open a socket to `127.0.0.1:8082`.
- **Observed:** the manifests give only the validator container a ServiceAccount token, so tto cannot read the Kubernetes Secrets. That does not help: the key API hands out the same keys over loopback. ADR-0008 and the README first claimed tto "cannot read the keys"; that was wrong and is corrected.
- **Confidence:** High (code read; not run against a cluster).

## Impact and Reachability

Reachable only after code execution inside the tto container (serving owner-controlled gate content in a sandboxed frame, so unlikely). With it, the attacker could already issue sessions for any gate, so the new loss is persistence: keys let them forge taps after tto is fixed and redeployed. Rotating tag keys means re-provisioning physical tags.

## Options

1. Accept the risk (owner-only content, single owner).
2. Token on the key routes (Next Action; small change to the shared validator; needs a 0.2.2 release).
3. A separate pod for the validator with a NetworkPolicy allowing only tto: restores isolation but reintroduces a network hop and a Service; the key API is then reachable by tto's pod again, so it needs the token too.
