import base64
import json

import pytest

from tto import session

SECRET = "s" * 40
NOW = 1_800_000_000.0


def test_roundtrip():
    value = session.issue(SECRET, "album", ttl=3600, now=NOW)
    assert session.verify(SECRET, "album", value, now=NOW + 10)


def test_expires_exactly_at_ttl():
    value = session.issue(SECRET, "album", ttl=3600, now=NOW)
    assert session.verify(SECRET, "album", value, now=NOW + 3599)
    assert not session.verify(SECRET, "album", value, now=NOW + 3600)


def test_other_gate_rejected():
    value = session.issue(SECRET, "album", ttl=3600, now=NOW)
    assert not session.verify(SECRET, "other", value, now=NOW)


def test_other_secret_rejected():
    value = session.issue(SECRET, "album", ttl=3600, now=NOW)
    assert not session.verify("t" * 40, "album", value, now=NOW)


def test_tampered_payload_rejected():
    value = session.issue(SECRET, "album", ttl=3600, now=NOW)
    payload, sig = value.split(".")
    claims = json.loads(base64.urlsafe_b64decode(payload + "=="))
    claims["exp"] += 10**9
    forged = base64.urlsafe_b64encode(json.dumps(claims).encode()).rstrip(b"=").decode()
    assert not session.verify(SECRET, "album", f"{forged}.{sig}", now=NOW)


def test_tampered_signature_rejected():
    value = session.issue(SECRET, "album", ttl=3600, now=NOW)
    payload, sig = value.split(".")
    flipped = ("A" if sig[0] != "A" else "B") + sig[1:]
    assert not session.verify(SECRET, "album", f"{payload}.{flipped}", now=NOW)


@pytest.mark.parametrize("junk", ["", ".", "a.b", "a.b.c", "no-dot", "!!!.???", "e30.e30", "é.é", "x" * 5000])
def test_garbage_rejected(junk):
    assert not session.verify(SECRET, "album", junk, now=NOW)


def test_cookie_holds_no_uid_or_label():
    value = session.issue(SECRET, "album", ttl=60, now=NOW)
    payload = base64.urlsafe_b64decode(value.split(".")[0] + "==")
    assert set(json.loads(payload)) == {"v", "g", "iat", "exp"}


def test_future_issue_time_rejected():
    value = session.issue(SECRET, "album", ttl=3600, now=NOW + 7200)
    assert not session.verify(SECRET, "album", value, now=NOW)


def test_unknown_version_rejected():
    value = session.issue(SECRET, "album", ttl=3600, now=NOW)
    payload, _ = value.split(".")
    claims = json.loads(base64.urlsafe_b64decode(payload + "=="))
    claims["v"] = 2
    body = base64.urlsafe_b64encode(json.dumps(claims, separators=(",", ":")).encode()).rstrip(b"=").decode()
    assert not session.verify(SECRET, "album", f"{body}.{value.split('.')[1]}", now=NOW)


def test_cookie_name_is_per_gate():
    assert session.cookie_name("album-2026") == "tto_album-2026"
