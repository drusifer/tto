# Sprint 6: tto against the real validator image (Tier 2: stories and architecture in one document)

Cypher and Morpheus, 2026-11-17. Follows ADR-0008: tto holds no validator code; its deployment includes the shared `tag_validator_service` image.

## Why

Removing the bundled copy also removed the only test that ran tto against a real validator. Until tto is tested against the image that production will run, "tto works" is an assumption. The image is on Forgejo (`tag-validator-service`, `tag-validator-v0.2.0`, digest `sha256:2a12f565...bdfea2`).

## Stories

**S6.1 Prove the contract against the real image.** As the owner, I can run one command that starts the published validator image and shows tto accepting a genuine tap once, refusing a replay and a forged tap, and answering 503 when the validator is gone, so I know the pair works before deploying.
- AC1: `make test-forge` pulls the image by digest, runs it with the in-memory store and one worker, loads a throwaway key, and runs the tests below. It needs no cluster, no real keys and no NFC tag.
- AC2: `/readyz` is 200 against the image (it advertises `consume`).
- AC3: A genuine tap opens the gate once; the same tap again is refused; an earlier counter is refused; a later one is accepted.
- AC4: A forged CMAC is refused and does not burn the real counter.
- AC5: Stopping the container makes taps 503 and `/readyz` 503, with nothing recorded.
- AC6: If no container engine or no image is available, the tests skip with a clear reason; `make test` never runs them and never fails because of them.
- AC7: No tag key from a real tag appears in the repo; the test key is a documented throwaway.

**S6.2 Run tto and the validator together locally.** As the owner, I can bring up tto and the validator with one command for manual testing (including tapping with a phone against throwaway keys), so the deployment shape is a file, not a memory.
- AC1: `compose.yaml` runs the tto image and the validator image (same pinned digest) on a private network; only tto's port is published; the validator is not.
- AC2: `make compose-up` / `make compose-down` wrap it; the throwaway key is imported on start.
- AC3: `README.md` documents it in under 15 lines. Production (k8s) stays in the backlog.
- AC4: *Tank:* `docs/SDLC.md` records the image pin, the new targets and how to move the pin.
- AC5: *Switch:* `*sec review` finds nothing blocking (no key in git, validator not published, pinned by digest, key import route not reachable from outside).

**Not in this sprint:** k8s manifests, Helm, the real-tag test, cluster rollout (backlog).

## Architecture

- **Test location.** `tests/forge/` with a pytest marker `forge`, excluded from the default run (`-m "not forge"` in `pyproject.toml`); `make test-forge` runs `-m forge`. A session fixture starts the container.
- **Container.** `podman run -d -p 127.0.0.1::8080 -e SECRET_STORE_BACKEND=memory <image@digest> gunicorn --bind 0.0.0.0:8080 --workers 1 'tag_validator.api.app:create_app()'`. One worker, because the memory store is per process. The Makefile detects `podman` or `docker`; Forgejo is plain HTTP, so podman needs `--tls-verify=false` for that registry only.
- **Key loading.** `POST /api/v1/keys/import-csv` with a CSV body (`uid,k3`, Layout B). The key is a fixed throwaway constant in the test, never a real one.
- **Taps.** The test computes the CMAC itself (AES-CMAC per NXP AN12196 SDM, truncated to 8 bytes) so it does not import validator code. This is an independent implementation of the checking side; if it disagrees with the image, the test fails, which is the point.
- **tto under test.** `create_app` in-process with the real `TagValidatorClient` pointed at the container's mapped port, and a temporary gate. No mocks of the validator.
- **Pin.** `VALIDATOR_IMAGE` in the Makefile holds the digest; one place to move.
- **Compose.** tto image from `make image`; validator image by digest; the key CSV is imported by a one-shot step after start; tto's `TTO_TAG_VALIDATOR_URL=http://validator:8080`.

## Design-gate finding (Morpheus, 2026-11-17, from a spike before any code)

The published `tag-validator-v0.2.0` image (digest `sha256:2a12f565...`) was built from `GlobalHeadsOrTails` commit `a5899ee` ("bump to 0.2.0"), which is **one commit before** `070e6d0` ("advertise features on /healthz"). Its `/healthz` answers `{"status","service","stateless"}` with no `features`, so tto's `/readyz` would be 503 forever against it. Pulling it anonymously, running it with `SECRET_STORE_BACKEND=memory`, and importing a key through `POST /api/v1/keys/import-csv` all work (spike).

Consequences for this sprint:
- S6.2 AC2 (`/readyz` is 200) is the check that catches this, as intended; it is expected to fail against the current pin.
- The pin must move to a build that includes `070e6d0`. Publishing it (bump to 0.2.1, `make deploy-forgejo` in `GlobalHeadsOrTails`) writes to the shared registry, so it needs the owner's go-ahead; it is **not** done by an agent unasked.
- Meanwhile `make validator-image-local` builds the image from the `GlobalHeadsOrTails` checkout (default `~/Projects/GlobalHeadsOrTails`, ref `070e6d0`) with no push, and `VALIDATOR_IMAGE` can point at it. Tests and compose use `$(VALIDATOR_IMAGE)`.

## Risks and assumptions

- Forgejo is LAN-only; `make test-forge` needs the network. Skips otherwise (AC6).
- The key-import route is unauthenticated in the image. Fine for a loopback-only test container; why the compose validator is never published.
- Assumption: `forge.pi-patch.lan` resolves from this machine (the registry answered `forgejo-resolve` earlier).
- Assumption: the image is the `consume` build. S6.1 AC2 is what proves it.
- Compose rather than k8s was chosen as the local deployment form because the owner has not picked one; it is easy to replace.
