"""Flask app: a tap is traded once at POST /g/<gate>/api/exchange for a signed session cookie.

Flow and failure behaviour: docs/sprints/USER_STORIES_SPRINT2.md (Sprint 2 Architecture) and
ADR-0001/0003. Every tap or session failure is the same refusal, so a visitor cannot learn
which check failed; the reason goes only to the log, with the uid masked.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Protocol

from flask import Flask, Response, current_app, jsonify, request, send_file

from . import session
from .config import Gate, Registry, Settings, load_registry, load_settings
from .content import resolve
from .pages import SHELL_CSP, render_shell
from .replay import ReplayGuard
from .tap import mask_uid, normalise
from .validator import TagValidatorClient, Validator

log = logging.getLogger("tto")

# Plain on purpose: error pages carry a locked-down CSP, so they cannot hold inline styles or scripts.
_NOT_FOUND = (
    '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="robots" content="noindex">'
    "<title>Not found</title></head><body><h1>Not found</h1><p>There is nothing at this address.</p>"
    "</body></html>"
)

# Content-Security-Policy per response class (set in harden() unless a route already chose one).
_CSP_LOCKED = "default-src 'none'; frame-ancestors 'none'"  # API, errors, health
_CSP_CONTENT = "frame-ancestors 'self'"  # gated content: only tto's own gate page may frame it

_WEB = Path(__file__).parent / "web"
_SHELL_ASSETS = frozenset({"base.css", "gate.js"})  # the only files served from /_tto/shell/
# Public, identical for every visitor and free of gated data: revalidate instead of "no-store".
_PUBLIC_ENDPOINTS = frozenset({"gate_page", "shell_asset", "theme_file"})


class Replay(Protocol):
    def accept(self, uid: str, counter: int) -> bool: ...


def _not_found() -> Response:
    return Response(_NOT_FOUND, 404, mimetype="text/html")


def _has_session(gate: Gate) -> bool:
    value = request.cookies.get(session.cookie_name(gate.name), "")
    return session.verify(current_app.config["TTO_SECRET"], gate.name, value)


_MAX_EXCHANGE_BYTES = 1024
_OK = {"ok": True}
_REFUSED = {"ok": False}
_RETRY = {"ok": False, "retry": True}


def _json(body: dict, status: int) -> Response:
    response = jsonify(body)
    response.status_code = status
    return response


def _read_exchange_body() -> object | None:
    """The parsed JSON body, or None if it is not JSON, too large, or not text we can parse."""
    if request.mimetype != "application/json":
        return None
    length = request.content_length
    if length is not None and length > _MAX_EXCHANGE_BYTES:
        return None
    raw = request.stream.read(_MAX_EXCHANGE_BYTES + 1)
    if len(raw) > _MAX_EXCHANGE_BYTES:
        return None
    try:
        return json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None


def _exchange(gate: Gate) -> Response:
    """Trade one tap (uid, ctr, cmac) for the gate's session cookie. Every refusal is the same 401."""
    registry: Registry = current_app.config["TTO_REGISTRY"]
    body = _read_exchange_body()
    parsed = normalise(body.get("uid"), body.get("ctr"), body.get("cmac")) if isinstance(body, dict) else None
    if parsed is None:
        log.info("refused exchange for gate=%s: malformed", gate.name)
        return _json(_REFUSED, 401)
    uid, counter, cmac = parsed
    who = mask_uid(uid)

    tag = registry.tags.get(uid)
    if tag is None or tag.gate != gate.name:
        log.info("refused exchange uid=%s gate=%s: tag not registered to this gate", who, gate.name)
        return _json(_REFUSED, 401)

    try:
        verdict = current_app.config["TTO_VALIDATOR"].validate(uid, counter, cmac)
    except Exception:
        log.exception("validator error")
        return _json(_RETRY, 503)
    if verdict == "unavailable":
        return _json(_RETRY, 503)
    if verdict != "valid":
        log.info("refused exchange uid=%s gate=%s ctr=%d: invalid", who, gate.name, counter)
        return _json(_REFUSED, 401)

    try:
        fresh = current_app.config["TTO_REPLAY"].accept(uid, counter)
    except Exception:
        log.exception("replay store error")
        return _json(_RETRY, 503)
    if not fresh:
        log.info("refused exchange uid=%s gate=%s ctr=%d: replayed", who, gate.name, counter)
        return _json(_REFUSED, 401)

    log.info("opened gate=%s uid=%s ctr=%d", gate.name, who, counter)
    response = _json(_OK, 200)
    response.set_cookie(
        session.cookie_name(gate.name),
        session.issue(current_app.config["TTO_SECRET"], gate.name, gate.session_ttl),
        max_age=gate.session_ttl,
        path=f"/g/{gate.name}",
        secure=current_app.config["TTO_COOKIE_SECURE"],
        httponly=True,
        samesite="Lax",
    )
    return response


def _content(gate: Gate, rel: str) -> Response:
    """The gate's own files: only with a valid session for this gate, only inside the gate's folder."""
    if not _has_session(gate):
        response = Response("", 401)
    else:
        target = resolve(gate.root, rel)
        response = _not_found() if target is None else send_file(target, conditional=True)
    response.headers["Content-Security-Policy"] = _CSP_CONTENT
    return response


def _gate_or_none(name: str) -> Gate | None:
    return current_app.config["TTO_REGISTRY"].gates.get(name)


def create_app(
    *,
    settings: Settings | None = None,
    registry: Registry | None = None,
    validator: Validator | None = None,
    replay: Replay | None = None,
) -> Flask:
    """Build the app. Anything not passed in is built from the environment (gunicorn: tto.app:create_app())."""
    if settings is None:
        settings = load_settings(os.environ)
    if registry is None:
        registry = load_registry(settings.config_path, themes_dir=settings.themes_dir)
    if validator is None:
        if settings.dev_fake_validator:
            from .devvalidator import DevValidator

            validator = DevValidator()
        else:
            assert settings.validator_url is not None  # guaranteed by load_settings
            validator = TagValidatorClient(settings.validator_url)
    if replay is None:
        replay = ReplayGuard(settings.replay_db)

    themes = {gate.theme: gate.theme_dir for gate in registry.gates.values()}

    app = Flask(__name__)
    app.config.update(
        TTO_REGISTRY=registry,
        TTO_VALIDATOR=validator,
        TTO_REPLAY=replay,
        TTO_SECRET=settings.session_secret,
        TTO_COOKIE_SECURE=settings.cookie_secure,
    )

    @app.get("/healthz")
    def healthz():
        return jsonify(status="ok")

    # Two explicit rules: strict_slashes=False would turn a POST to the slashless form into a 404, not a 405.
    @app.get("/g/<gate_name>")
    @app.get("/g/<gate_name>/")
    def gate_page(gate_name: str):
        gate = _gate_or_none(gate_name)
        if gate is None:
            return _not_found()
        response = Response(render_shell(gate), mimetype="text/html")
        response.headers["Content-Security-Policy"] = SHELL_CSP
        return response

    @app.get("/_tto/shell/<name>")
    def shell_asset(name: str):
        if name not in _SHELL_ASSETS:
            return _not_found()
        return send_file(_WEB / name, conditional=True)

    @app.get("/_tto/themes/<theme>/<path:rel>")
    def theme_file(theme: str, rel: str):
        folder = themes.get(theme)  # only themes some gate uses are public
        target = resolve(folder, rel) if folder is not None else None
        if target is None:
            return _not_found()
        return send_file(target, conditional=True)

    @app.post("/g/<gate_name>/api/exchange")
    def api_exchange(gate_name: str):
        gate = _gate_or_none(gate_name)
        if gate is None:
            return _not_found()
        return _exchange(gate)

    @app.get("/g/<gate_name>/api/session")
    def api_session(gate_name: str):
        gate = _gate_or_none(gate_name)
        if gate is None:
            return _not_found()
        return jsonify(active=_has_session(gate))

    @app.get("/g/<gate_name>/content/")
    @app.get("/g/<gate_name>/content/<path:rel>")
    def gate_content(gate_name: str, rel: str = ""):
        gate = _gate_or_none(gate_name)
        if gate is None:
            return _not_found()
        return _content(gate, rel)

    @app.errorhandler(404)
    def not_found(_exc):
        return _not_found()

    @app.after_request
    def harden(response: Response) -> Response:
        public = request.endpoint in _PUBLIC_ENDPOINTS and response.status_code == 200
        response.headers["Cache-Control"] = "no-cache" if public else "private, no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers.setdefault("Content-Security-Policy", _CSP_LOCKED)
        return response

    return app
