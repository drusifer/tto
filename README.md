# tto — tap to open

Web content gated behind an NTAG 424 DNA SDM NFC tap. Holding the tag is the credential: no account, no password, and the server never learns who you are. Example: a photo album that opens only when the tag on a related keepsake is tapped.

Successor to the `/contact/` gate in gsworks. Design: [`docs/ARCH.md`](docs/ARCH.md), sprint architecture in [`docs/sprints/USER_STORIES_SPRINT1.md`](docs/sprints/USER_STORIES_SPRINT1.md), build and change rules in [`docs/SDLC.md`](docs/SDLC.md).

## Try it

```sh
make install
make demo      # two sample gates + stand-in checker on 127.0.0.1 (NOT FOR PRODUCTION)
```

It prints a valid and an altered tap link for each of two gates, `album` (the plain theme) and `postcard` (the keepsake theme). Open a gate's page: it starts in grayscale. Open its valid link: the page fades to color and the Open target comes alive; press it and the gift appears. A tap works once; the same link a second time, or the altered link, shows the gate's failure text in red and returns to the start. Reloading after a valid tap keeps working with no second tap.

How a gate page works and how to restyle one: [`docs/THEMES.md`](docs/THEMES.md).

## Develop

```sh
make test          # pytest, no browser needed
make lint          # ruff
make install-browser   # once: downloads Chromium for the browser tests
make test-e2e      # real-browser tests of the gate page
make security-scan
make help
```

## Run for real

tto needs the shared tag validator (`ntag-tools` `tag_validator_service`, 0.4.0 or later) running beside it. The validator checks each tap's CMAC and remembers used counters; it holds the tag keys, tto never does. tto's code contains no validator; its deployment includes one. Point tto at it:

```sh
TTO_CONFIG=/etc/tto/gates.yaml TTO_SESSION_SECRET=<32+ characters> TTO_TAG_VALIDATOR_URL=http://<validator>:8080 \
  gunicorn --bind 0.0.0.0:8080 "tto.app:create_app()"        # behind TLS
```

tto's `/readyz` is 503 until the validator answers and advertises `consume`. Only tto should reach the validator. `docs/VALIDATOR_CONTRACT.md` is the interface between the two.

### Release

tto does not deploy to the cluster. `make deploy-forgejo` publishes the image to the pi-patch Forgejo registry (`tto:tto-v<version>`) and pi-patch deploys it. `docs/PIPATCH_HANDOFF.md` says what pi-patch needs: the image's settings, and the validator (`ntag-tools` 0.4.0, which returns no key over HTTP) running beside tto as a loopback sidecar in validate mode.

### Both together on your machine (compose)

```sh
make compose-up      # builds tto, pulls the pinned validator image, imports throwaway keys, serves 127.0.0.1:8080
make compose-tap     # prints a valid tap link for the demo gate (open it, once)
make compose-smoke   # forged, genuine, replay, earlier and later counters
make compose-down
```

The validator image is pinned by digest in the `Makefile` (`VALIDATOR_IMAGE`). The validator is not published on any port. Keys are random, live in `build/compose/` (git-ignored) and are re-imported on every `up`, because the validator's in-memory store starts empty. Needs `docker compose` (with podman: `systemctl --user start podman.socket`) and access to `forge.pi-patch.lan`. `make test-forge` runs the automated version of the same checks against the image.

tto needs `TTO_CONFIG` (path to a `gates.yaml`), `TTO_SESSION_SECRET` (32+ characters) and `TTO_TAG_VALIDATOR_URL`. Gate content and `gates.yaml` stay out of git.

```yaml
gates:
  grandkids-2026:                  # name: a-z, 0-9, '-', up to 40 characters
    root: /data/gates/grandkids-2026   # absolute path to an existing folder
    session_ttl: 30d               # optional: s, m, h or d; default 30d
    title: "For the grandkids"     # optional, up to 120 characters; default "Tap your keepsake to open this"
    fail_text: "Not quite. Tap again."  # optional, up to 200; shown in red on a bad tap
    theme: plain                   # optional; a folder holding theme.css (default: plain)
    tags:                          # the keepsakes that open this gate
      "04AABBCCDDEEFF": "Grandma's copy"   # uid in quotes (unquoted digits become a number); label optional
      "04112233445566":
```

Themes are looked up in `TTO_THEMES_DIR` first (optional), then in the themes shipped with tto. The file is read once at startup; edits need a restart. Mistakes (a tag under two gates, repeated tag, unquoted uid, missing folder or theme, unknown key) stop the service with a message naming the key.
