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

tto runs beside its own tag validator (`tto_validator`, shipped in the same package). The validator checks each tap's CMAC and remembers used counters; it holds the tag keys, tto never does. Run two processes:

```sh
# 1. the validator (loopback only; only tto should reach it)
TTO_VALIDATOR_KEYS=/etc/tto/tag_keys.csv TTO_VALIDATOR_DB=/var/lib/tto/counters.db \
  gunicorn --bind 127.0.0.1:8082 "tto_validator.app:create_app()"

# 2. tto
TTO_CONFIG=/etc/tto/gates.yaml TTO_SESSION_SECRET=<32+ characters> TTO_TAG_VALIDATOR_URL=http://127.0.0.1:8082 \
  gunicorn --bind 0.0.0.0:8080 "tto.app:create_app()"        # behind TLS
```

For development, `make run-validator` and `make run` do the same with the dev servers. `TTO_VALIDATOR_KEYS` is the CSV the NTAG provisioner writes (columns `uid` and `sdm_mac_key` are read; the rest is ignored); a bad row refuses to start and names the line. tto's `/readyz` is 503 until the validator answers. Keep the key file and `counters.db` out of git and on a volume that survives restarts (a lost `counters.db` would let old taps work once more). `docs/VALIDATOR_CONTRACT.md` is the interface between the two.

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
