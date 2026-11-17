"""The validator's HTTP interface (docs/VALIDATOR_CONTRACT.md). POST /api/v1/validate, /healthz, /readyz.

There is no key-management route: keys come from a file read once at startup."""

from __future__ import annotations

import logging
import os
import re
from typing import Protocol

from flask import Flask, Response, jsonify, request

from .cmac import verify_sdm_cmac
from .counters import CounterStore, CounterStoreError
from .keys import load_keys

log = logging.getLogger("tto_validator")

FEATURES = ["consume"]
_MAX_BODY = 1024
_UID = re.compile(r"[0-9A-F]{14}")
_CMAC = re.compile(r"[0-9A-F]{16}")


class Counters(Protocol):
    def consume(self, uid: str, counter: int) -> bool: ...

    def healthy(self) -> bool: ...


def _mask(uid: str) -> str:
    return f"{uid[:2]}:••:••:••:••:{uid[-2:]}"


def _reply(body: dict, status: int) -> Response:
    response = jsonify(body)
    response.status_code = status
    return response


def create_validator_app(keys: dict[str, str], counters: Counters) -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = _MAX_BODY

    @app.after_request
    def no_store(response: Response) -> Response:
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.get("/healthz")
    def healthz():
        return jsonify(status="ok", service="tto-validator", features=FEATURES)

    @app.get("/readyz")
    def readyz():
        ready = counters.healthy()
        return _reply({"ready": ready}, 200 if ready else 503)

    @app.post("/api/v1/validate")
    def validate():
        body = request.get_json(silent=True)
        parsed = _parse(body)
        if parsed is None:
            return _reply({"valid": False, "error": "malformed request"}, 400)
        uid, counter, cmac = parsed

        key = keys.get(uid)
        if key is None:
            log.info("validate uid=%s: unknown tag", _mask(uid))
            return _reply({"valid": False, "error": "unknown tag"}, 404)

        matches, _ = verify_sdm_cmac(uid, counter, key, cmac)
        result: dict = {"valid": matches, "uid": uid, "counter": counter}
        if not matches:
            log.info("validate uid=%s ctr=%d: cmac mismatch", _mask(uid), counter)
            result["error"] = "CMAC mismatch"
            return _reply(result, 200)

        # Only a real JSON true consumes; the CMAC is already proven, so a forged tap cannot burn a counter.
        if isinstance(body, dict) and body.get("consume") is True:
            try:
                fresh = counters.consume(uid, counter)
            except CounterStoreError:
                log.exception("counter store failure")
                return _reply(
                    {"valid": False, "error": "counter store unavailable; nothing was recorded"}, 503
                )
            result["consumed"] = fresh
            if not fresh:
                result.update(valid=False, reason="replayed", error="counter already used")
                log.info("validate uid=%s ctr=%d: replayed", _mask(uid), counter)
                return _reply(result, 200)
        log.info("validate uid=%s ctr=%d: valid", _mask(uid), counter)
        return _reply(result, 200)

    return app


def _parse(body: object) -> tuple[str, int, str] | None:
    if not isinstance(body, dict):
        return None
    uid, counter, cmac = body.get("uid"), body.get("counter"), body.get("cmac")
    if not isinstance(uid, str) or not isinstance(cmac, str):
        return None
    if isinstance(counter, bool) or not isinstance(counter, int) or not 0 <= counter <= 0xFFFFFF:
        return None
    uid = uid.strip().replace(":", "").replace("-", "").upper()
    cmac = cmac.strip().replace(" ", "").upper()
    if not _UID.fullmatch(uid) or not _CMAC.fullmatch(cmac):
        return None
    return uid, counter, cmac


def create_app() -> Flask:
    """Gunicorn entry point: `gunicorn 'tto_validator.app:create_app()'`. Configured from the environment."""
    keys_path = os.environ.get("TTO_VALIDATOR_KEYS")
    if not keys_path:
        raise SystemExit("TTO_VALIDATOR_KEYS: required, the path to the tag key CSV")
    db = os.environ.get("TTO_VALIDATOR_DB", "counters.db")
    return create_validator_app(load_keys(keys_path), CounterStore(db))
