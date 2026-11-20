"""tto against the real validator image (S6.1). Run with `make test-forge`; skipped otherwise.

The validator is the published container with its in-memory store and one worker; tto is the real app in
this process with its real client. Nothing about the validator is mocked."""

import json
import subprocess
import urllib.error
import urllib.request

import pytest
from sdm import THROWAWAY_K3, UID, tap_cmac

from tto.app import create_app
from tto.config import Gate, Registry, Settings, Tag
from tto.validator import TagValidatorClient

pytestmark = pytest.mark.forge
SECRET = "s" * 40


@pytest.fixture
def tto(validator_url, tmp_path):
    album = tmp_path / "album"
    album.mkdir()
    (album / "index.html").write_text("<h1>Album</h1>")
    registry = Registry(
        gates={"album": Gate("album", album.resolve(), 3600)}, tags={UID: Tag(UID, "album", "Grandma")}
    )
    url = validator_url["url"]
    return create_app(
        settings=Settings(tmp_path / "g.yaml", SECRET, url, False, True),
        registry=registry,
        validator=TagValidatorClient(url, timeout=2),
    )


def exchange(client, ctr, cmac=None):
    cmac = cmac or tap_cmac(UID, ctr, THROWAWAY_K3)
    return client.post("/g/album/api/exchange", json={"uid": UID, "ctr": f"{ctr:06X}", "cmac": cmac})


def test_the_image_advertises_consume_and_tto_is_ready(validator_url, tto):
    health = json.load(urllib.request.urlopen(validator_url["url"] + "/healthz", timeout=2))
    assert "consume" in health.get("features", []), "this image predates /healthz features (need >= v0.2.1)"
    assert tto.test_client().get("/readyz").status_code == 200


def test_a_genuine_tap_opens_the_gate_once_and_counters_only_go_up(tto):
    c = tto.test_client()
    assert exchange(c, 10).status_code == 200
    assert c.get("/g/album/api/session").json == {"active": True}
    assert c.get("/g/album/content/").status_code == 200

    other = tto.test_client()
    assert exchange(other, 10).status_code == 401  # replay
    assert other.get("/g/album/api/session").json == {"active": False}
    assert exchange(other, 9).status_code == 401  # earlier counter
    assert exchange(other, 11).status_code == 200  # a later tap


def test_a_forged_tap_is_refused_and_does_not_burn_the_real_counter(tto):
    c = tto.test_client()
    assert exchange(c, 20, cmac="0000000000000000").status_code == 401
    assert exchange(c, 20).status_code == 200


def test_an_unknown_tag_is_refused(tto):
    c = tto.test_client()
    other = "04AABBCCDDEEFF"
    cmac = tap_cmac(other, 5, THROWAWAY_K3)
    r = c.post("/g/album/api/exchange", json={"uid": other, "ctr": "000005", "cmac": cmac})
    assert r.status_code == 401


def _call(url, method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        url + path, data=data, method=method, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=3) as resp:
            return resp.status, resp.read().decode()
    except urllib.error.HTTPError as err:
        return err.code, err.read().decode()


def test_the_image_hands_out_no_key_and_no_valid_cmac(validator_url):
    """SEC-002 and SEC-003: the keys are not readable over the port, and a refused tap does not teach a valid CMAC."""
    url = validator_url["url"]
    right = tap_cmac(UID, 77, THROWAWAY_K3)
    seen = []
    for method, path, body in [
        ("GET", "/api/v1/keys?raw=true&details=true", None),
        ("GET", f"/api/v1/keys/{UID}?raw=true", None),
        ("POST", "/api/v1/keys/generate", {"uid": "04998877665544"}),
        ("POST", "/api/v1/validate", {"uid": UID, "counter": 77, "cmac": "0000000000000000"}),
        (
            "POST",
            "/api/v1/validate",
            {"uid": UID, "counter": 77, "cmac": "0000000000000000", "consume": True},
        ),
    ]:
        status, text = _call(url, method, path, body)
        seen.append((method, path, status))
        assert THROWAWAY_K3 not in text.upper() and THROWAWAY_K3[:8] not in text.upper(), (method, path, text)
        assert THROWAWAY_K3[-8:] not in text.upper(), (method, path, text)
        assert right not in text.upper(), (method, path, text)
    assert {(m, p): s for m, p, s in seen}[("POST", "/api/v1/keys/generate")] in (404, 405)
    assert (
        _call(url, "POST", "/api/v1/validate", {"uid": UID, "counter": 77, "cmac": right, "consume": True})[0]
        == 200
    )


def test_when_the_validator_is_stopped_taps_are_503(validator_url, tto):
    """Keep this test last: it stops the container (the session fixture removes it afterwards).

    A stopped container refuses the connection, so nothing reaches the validator. (A validator that is
    merely slow is different: it can record a counter after tto's client has timed out; see BACKLOG.)"""
    subprocess.run(
        [validator_url["engine"], "stop", "-t", "1", validator_url["name"]], check=True, capture_output=True
    )
    c = tto.test_client()
    assert tto.test_client().get("/readyz").status_code == 503
    r = exchange(c, 30)
    assert r.status_code == 503 and r.json == {"ok": False, "retry": True}
