"""Gate-scoped session cookies: base64url(json claims) + "." + base64url(HMAC-SHA256).

Claims hold only {v, g, iat, exp}: no uid, no label. Verification is constant-time on the
signature and rejects anything malformed, expired, issued in the future, or for another gate.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import time

_VERSION = 1
_DOMAIN = b"tto-session-v1\x00"
_MAX_VALUE_CHARS = 1024
_SKEW_SECONDS = 60


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _sign(secret: str, payload: str) -> str:
    key = _DOMAIN + secret.encode("utf-8")
    return _b64(hmac.new(key, payload.encode("ascii"), hashlib.sha256).digest())


def cookie_name(gate: str) -> str:
    return f"tto_{gate}"


def issue(secret: str, gate: str, ttl: int, now: float | None = None) -> str:
    issued = int(time.time() if now is None else now)
    claims = {"v": _VERSION, "g": gate, "iat": issued, "exp": issued + ttl}
    payload = _b64(json.dumps(claims, separators=(",", ":")).encode("utf-8"))
    return f"{payload}.{_sign(secret, payload)}"


def verify(secret: str, gate: str, value: str, now: float | None = None) -> bool:
    if not isinstance(value, str) or not value.isascii() or len(value) > _MAX_VALUE_CHARS:
        return False
    parts = value.split(".")
    if len(parts) != 2:
        return False
    payload, signature = parts
    if not hmac.compare_digest(_sign(secret, payload), signature):
        return False
    try:
        claims = json.loads(_unb64(payload))
    except (ValueError, binascii.Error):
        return False
    if not isinstance(claims, dict) or claims.get("v") != _VERSION or claims.get("g") != gate:
        return False
    iat, exp = claims.get("iat"), claims.get("exp")
    if not all(isinstance(n, int) and not isinstance(n, bool) for n in (iat, exp)):
        return False
    current = time.time() if now is None else now
    return iat <= current + _SKEW_SECONDS and current < exp
