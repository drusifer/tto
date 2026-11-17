"""The bundled validator's HTTP contract (docs/VALIDATOR_CONTRACT.md) and the real tto client against it."""

import json
import threading

import pytest
from werkzeug.serving import make_server

from tto.validator import TagValidatorClient
from tto_validator.app import create_validator_app
from tto_validator.cmac import calculate_sdm_cmac
from tto_validator.counters import CounterStore, CounterStoreError

UID, UID2 = "043F13E2151990", "04AABBCCDDEEFF"
K3 = "99E88808ADC7885BC7065D739A25E1D0"


def cmac(uid, ctr):
    return calculate_sdm_cmac(uid, ctr, K3)


@pytest.fixture
def counters(tmp_path):
    return CounterStore(tmp_path / "c.db")


@pytest.fixture
def client(counters):
    return create_validator_app({UID: K3, UID2: K3}, counters).test_client()


def post(client, body=None, **kw):
    return client.post("/api/v1/validate", json=body, **kw)


def tap(ctr, uid=UID, **extra):
    return {"uid": uid, "counter": ctr, "cmac": cmac(uid, ctr), **extra}


def test_healthz_advertises_consume(client):
    r = client.get("/healthz")
    assert r.status_code == 200 and r.json["features"] == ["consume"]


def test_readyz_follows_the_counter_database(tmp_path):
    ok = create_validator_app({UID: K3}, CounterStore(tmp_path / "c.db")).test_client()
    bad = create_validator_app({UID: K3}, CounterStore(tmp_path / "nope" / "c.db")).test_client()
    assert ok.get("/readyz").status_code == 200
    assert bad.get("/readyz").status_code == 503
    assert bad.get("/healthz").status_code == 200  # alive even when not ready


def test_fresh_counter_is_valid_and_consumed(client):
    r = post(client, tap(5, consume=True))
    assert r.status_code == 200 and r.json["valid"] is True and r.json["consumed"] is True


def test_same_or_older_counter_is_replayed(client):
    post(client, tap(5, consume=True))
    for ctr in (5, 4):
        r = post(client, tap(ctr, consume=True))
        assert r.status_code == 200
        assert r.json["valid"] is False and r.json["reason"] == "replayed" and r.json["consumed"] is False


def test_a_forged_cmac_never_burns_the_counter(client):
    bad = tap(5, consume=True)
    bad["cmac"] = "0000000000000000"
    r = post(client, bad)
    assert r.json["valid"] is False and "reason" not in r.json and "consumed" not in r.json
    assert post(client, tap(5, consume=True)).json["valid"] is True


@pytest.mark.parametrize("flag", ["true", 1, "yes", None, [True]])
def test_only_a_real_boolean_true_consumes(client, flag):
    post(client, tap(5, consume=flag))
    assert post(client, tap(5, consume=True)).json["valid"] is True


def test_without_the_flag_the_check_is_stateless(client):
    for _ in range(2):
        assert post(client, tap(7)).json["valid"] is True


def test_unknown_tag_is_404_valid_false_and_leaks_nothing(client):
    r = post(client, tap(1, uid="04DEADBEEF0000", consume=True))
    assert r.status_code == 404 and r.json["valid"] is False
    assert K3 not in r.get_data(as_text=True)


@pytest.mark.parametrize(
    "body",
    [
        None,
        {},
        {"uid": UID},
        {"uid": "short", "counter": 1, "cmac": "0" * 16},
        {"uid": UID, "counter": -1, "cmac": "0" * 16},
        {"uid": UID, "counter": 0x1000000, "cmac": "0" * 16},
        {"uid": UID, "counter": "x", "cmac": "0" * 16},
        {"uid": UID, "counter": 1, "cmac": "short"},
        {"uid": UID, "counter": True, "cmac": "0" * 16},
        {"uid": 5, "counter": 1, "cmac": "0" * 16},
    ],
)
def test_malformed_requests_are_400_valid_false(client, body):
    r = post(client, body)
    assert r.status_code == 400 and r.json["valid"] is False


def test_non_json_body_is_400(client):
    r = client.post("/api/v1/validate", data="nope", content_type="application/json")
    assert r.status_code == 400 and r.json["valid"] is False


def test_oversized_body_is_refused(client):
    r = client.post("/api/v1/validate", data=b"{" + b" " * 5000 + b"}", content_type="application/json")
    assert r.status_code in (400, 413)


def test_only_post_validates_and_there_is_no_key_management_api(client):
    assert client.get("/api/v1/validate").status_code == 405
    for path in ("/api/v1/keys", "/api/v1/keys/generate", "/api/v1/keys/" + UID):
        assert client.get(path).status_code == 404
        assert client.post(path, json={}).status_code == 404


def test_a_counter_store_failure_is_503_and_not_valid(tmp_path):
    class Broken:
        def consume(self, uid, counter):
            raise CounterStoreError("down")

        def healthy(self):
            return False

    client = create_validator_app({UID: K3}, Broken()).test_client()
    r = post(client, tap(5, consume=True))
    assert r.status_code == 503 and r.json["valid"] is False


def test_logs_never_contain_keys_or_cmacs(client, caplog):
    caplog.set_level("DEBUG")
    post(client, tap(5, consume=True))
    post(client, {**tap(6), "cmac": "0000000000000000"})
    text = caplog.text
    assert K3 not in text and cmac(UID, 5) not in text


def test_responses_are_never_cached(client):
    assert "no-store" in post(client, tap(1)).headers["Cache-Control"]
    assert "no-store" in client.get("/healthz").headers["Cache-Control"]


# --- the real tto client against the real service over HTTP -----------------------------------


@pytest.fixture
def live(counters):
    app = create_validator_app({UID: K3}, counters)
    server = make_server("127.0.0.1", 0, app, threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield TagValidatorClient(f"http://127.0.0.1:{server.server_port}")
    server.shutdown()


def test_tto_client_and_bundled_validator_agree_on_the_contract(live):
    assert live.ready() is True
    assert live.validate(UID, 5, cmac(UID, 5)) == "valid"
    assert live.validate(UID, 5, cmac(UID, 5)) == "replayed"
    assert live.validate(UID, 4, cmac(UID, 4)) == "replayed"
    assert live.validate(UID, 6, "0000000000000000") == "invalid"
    assert live.validate(UID, 6, cmac(UID, 6)) == "valid"
    assert live.validate("04DEADBEEF0000", 1, "0" * 16) == "invalid"


def test_the_wire_format_has_not_drifted(live, counters):
    # the exact request tto sends is accepted as written in docs/VALIDATOR_CONTRACT.md
    import urllib.request

    body = json.dumps({"uid": UID, "counter": 9, "cmac": cmac(UID, 9), "consume": True}).encode()
    req = urllib.request.Request(
        live.endpoint, data=body, headers={"Content-Type": "application/json"}, method="POST"
    )
    data = json.loads(urllib.request.urlopen(req, timeout=3).read())
    assert data["valid"] is True and data["consumed"] is True
