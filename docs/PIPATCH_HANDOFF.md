# What pi-patch needs to deploy tto

tto does not deploy anything to the cluster; pi-patch does (ADR-0008). tto's job is to publish the image to Forgejo (`make deploy-forgejo`). This file is the contract between the two: what the image expects and the layout the owner chose. A draft of the Kubernetes objects (not applied anywhere) is in git history at commit `b94bb2a`, `deploy/k8s/`.

## Artifacts on Forgejo

| Image | Published by | Pin |
|---|---|---|
| `forge.pi-patch.lan/pi-patch/tto` | tto, `make deploy-forgejo` (tag `tto-v<version>`) | resolve the digest with `make -C ~/Projects/pi-patch/cluster forgejo-resolve PKG=tto` |
| `forge.pi-patch.lan/pi-patch/tag-validator-service` | `ntag-tools` (moved from `GlobalHeadsOrTails`) | `v0.4.0`, digest in tto's `Makefile` (`VALIDATOR_IMAGE`). Not older: before 0.4.0 the validator returned tag keys over HTTP (SEC-002) and the CMAC a refused tap should have carried (SEC-003), and before 0.2.1 its `/healthz` had no `features`, so tto is never ready |

## Layout the owner chose

- **One pod, two containers**: tto, and the validator as a sidecar. The validator listens on `127.0.0.1:8082` only. No Service, no LoadBalancer, no LAN address for it (defence in depth: 0.4.0 has no route that returns a key, but its key-writing routes have no authentication). tto's Service is ClusterIP; nginx routes `/g/` and `/_tto/` to it.
- **Validator settings**: `SECRET_STORE_BACKEND=k3s`, `TAG_SECRETS_NAMESPACE=tto-tags`, `TAG_VALIDATOR_MODE=validate` (removes the key-writing routes too, so only `/healthz`, `/readyz` and `/api/v1/validate` answer; its `/healthz` then also lists `validate-only`), `HOME=/tmp`, command `gunicorn --bind=127.0.0.1:8082 --workers=2 --worker-tmp-dir=/tmp 'tag_validator.api.app:create_app()'`. One namespace of its own (`tto-tags`) holds tag keys and the `tag-ctr-<uid>` used-counter Secrets, so they persist and agree across replicas. Do not use `tag-secrets` (the coin game's).
- **RBAC**: a Role in `tto-tags` for Secrets (get, list, watch, create, update, patch, delete), bound to a ServiceAccount in tto's namespace. It must not reach tto's own session secret.
- **Token**: disable automount for the pod and project a ServiceAccount token (plus `ca.crt` and the namespace) into the validator container only, at `/var/run/secrets/kubernetes.io/serviceaccount`. The tto container then has no Kubernetes API access.
- **tto settings**: `TTO_CONFIG=/etc/tto/gates.yaml` (a Secret), `TTO_SESSION_SECRET` (a Secret, 32+ characters), `TTO_TAG_VALIDATOR_URL=http://127.0.0.1:8082`; gate content at `/data/gates` read-only (a PVC). Leave `TTO_COOKIE_SECURE` unset (it defaults to secure; behind TLS).
- **Probes**: tto readiness `GET /readyz` (503 until the validator answers and advertises `consume`); liveness `GET /healthz` (never calls the validator). The tto image runs as uid 10001 and needs a writable `/tmp`.
- **Keys**: in validate mode the validator has no key-import route. Keys reach the `tto-tags` Secrets from the provisioner (`ntag-tools`, `NTAG_KEY_STORE=k3s`, `NTAG_K3S_NAMESPACE=tto-tags`, a credential that may create Secrets there), or with `kubectl` from the provisioner's CSV. Back up the `tto-tags` Secrets.

## Closed: SEC-002 and SEC-003

SEC-002 (a compromised tto container could read every tag key from the validator over shared loopback) is closed by `ntag-tools` 0.4.0: no validator route returns a key, in any mode. SEC-003 (found while closing it) is closed by the same release: a refused tap used to return the CMAC it should have carried, which let anyone who could reach the port forge a tap without a key. What remains is outside HTTP: whoever can read the validator's own credential (its ServiceAccount token, which only the validator container gets) or the Secrets themselves. Still do not add a Service or any other path to the validator (`agents/switch/findings/2026-11-17-sidecar-key-api-readable-by-tto.md`).

## Not verified

None of this has been applied to a cluster. Things to check when pi-patch deploys it: the validator's `k3s` store reads the projected token; `/readyz` goes 200; a real tap works end to end.
