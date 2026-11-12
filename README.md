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

Set `TTO_CONFIG` (path to a `gates.toml`), `TTO_SESSION_SECRET` (32+ characters) and `TTO_TAG_VALIDATOR_URL`, then `gunicorn "tto.app:create_app()"` behind TLS. Gate content and `gates.toml` stay out of git. See the architecture section for the file format.
