# tto — tap to open

Web content gated behind an NTAG 424 DNA SDM NFC tap. Holding the tag is the credential: no account, no password, and the server never learns who you are. Example: a photo album that opens only when the tag on a related keepsake is tapped.

Successor to the `/contact/` gate in gsworks. Design: [`docs/ARCH.md`](docs/ARCH.md), sprint architecture in [`docs/sprints/USER_STORIES_SPRINT1.md`](docs/sprints/USER_STORIES_SPRINT1.md), build and change rules in [`docs/SDLC.md`](docs/SDLC.md).

## Try it

```sh
make install
make demo      # sample album + stand-in checker on 127.0.0.1 (NOT FOR PRODUCTION)
```

Open the tap link it prints. The album opens, and reloading or following links keeps working with no second tap. Open the altered link to see a refusal.

## Develop

```sh
make test    # pytest
make lint    # ruff
make security-scan
make help
```

## Run for real

Set `TTO_CONFIG` (path to a `gates.yaml`), `TTO_SESSION_SECRET` (32+ characters) and `TTO_TAG_VALIDATOR_URL`, then `gunicorn "tto.app:create_app()"` behind TLS. Gate content and `gates.yaml` stay out of git.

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
