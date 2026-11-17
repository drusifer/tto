# What pi-patch needs to deploy tto

tto does not deploy anything to the cluster; pi-patch does (ADR-0008). tto's job is to publish the image to Forgejo (`make deploy-forgejo`). This file is the contract between the two: what the image expects and the layout the owner chose. A draft of the Kubernetes objects (not applied anywhere) is in git history at commit `b94bb2a`, `deploy/k8s/`.

## Artifacts on Forgejo

| Image | Published by | Pin |
|---|---|---|
| `forge.pi-patch.lan/pi-patch/tto` | tto, `make deploy-forgejo` (tag `tto-v<version>`) | resolve the digest with `make -C ~/Projects/pi-patch/cluster forgejo-resolve PKG=tto` |
| `forge.pi-patch.lan/pi-patch/tag-validator-service` | `GlobalHeadsOrTails` | `tag-validator-v0.2.1`, digest in tto's `Makefile` (`VALIDATOR_IMAGE`). Not older: v0.2.0's `/healthz` has no `features`, so tto is never ready against it |

## Layout the owner chose

- **One pod, two containers**: tto, and the validator as a sidecar. The validator listens on `127.0.0.1:8082` only. No Service, no LoadBalancer, no LAN address for it: its key API has no authentication. tto's Service is ClusterIP; nginx routes `/g/` and `/_tto/` to it.
- **Validator settings**: `SECRET_STORE_BACKEND=k3s`, `TAG_SECRETS_NAMESPACE=tto-tags`, `HOME=/tmp`, command `gunicorn --bind=127.0.0.1:8082 --workers=2 --worker-tmp-dir=/tmp 'tag_validator.api.app:create_app()'`. One namespace of its own (`tto-tags`) holds tag keys and the `tag-ctr-<uid>` used-counter Secrets, so they persist and agree across replicas. Do not use `tag-secrets` (the coin game's).
- **RBAC**: a Role in `tto-tags` for Secrets (get, list, watch, create, update, patch, delete), bound to a ServiceAccount in tto's namespace. It must not reach tto's own session secret.
- **Token**: disable automount for the pod and project a ServiceAccount token (plus `ca.crt` and the namespace) into the validator container only, at `/var/run/secrets/kubernetes.io/serviceaccount`. The tto container then has no Kubernetes API access.
- **tto settings**: `TTO_CONFIG=/etc/tto/gates.yaml` (a Secret), `TTO_SESSION_SECRET` (a Secret, 32+ characters), `TTO_TAG_VALIDATOR_URL=http://127.0.0.1:8082`; gate content at `/data/gates` read-only (a PVC). Leave `TTO_COOKIE_SECURE` unset (it defaults to secure; behind TLS).
- **Probes**: tto readiness `GET /readyz` (503 until the validator answers and advertises `consume`); liveness `GET /healthz` (never calls the validator). The tto image runs as uid 10001 and needs a writable `/tmp`.
- **Keys**: the owner imports the provisioner CSV from inside the pod (`kubectl exec ... -c validator`, `POST http://127.0.0.1:8082/api/v1/keys/import-csv`), because the validator is not reachable from anywhere else. Back up the `tto-tags` Secrets.

## Accepted risk: SEC-002

Containers in a pod share loopback, and the validator's key API (`GET /api/v1/keys?raw=true`) needs no credential, so a compromised tto container could read the tag keys. Token isolation does not prevent it. The owner accepted this (2026-11-17): a bearer token would not protect against an attacker already on the device, and a separate pod is not wanted. Do not add a Service or any other path to the validator (`agents/switch/findings/2026-11-17-sidecar-key-api-readable-by-tto.md`).

## Not verified

None of this has been applied to a cluster. Things to check when pi-patch deploys it: the validator's `k3s` store reads the projected token; `/readyz` goes 200; a real tap works end to end.
