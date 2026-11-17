"""tto and its bundled validator together over real HTTP: the path a tap takes in production."""

import threading

import pytest
from werkzeug.serving import make_server

from tto.app import create_app
from tto.config import Gate, Registry, Settings, Tag
from tto.validator import TagValidatorClient
from tto_validator.app import create_validator_app
from tto_validator.cmac import calculate_sdm_cmac
from tto_validator.counters import CounterStore

UID = "043F13E2151990"
K3 = "99E88808ADC7885BC7065D739A25E1D0"
SECRET = "s" * 40


def serve(app):
    server = make_server("127.0.0.1", 0, app, threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


@pytest.fixture
def stack(tmp_path):
    validator = serve(create_validator_app({UID: K3}, CounterStore(tmp_path / "c.db")))
    album = tmp_path / "album"
    album.mkdir()
    (album / "index.html").write_text("<h1>Album</h1>")
    registry = Registry(
        gates={"album": Gate("album", album.resolve(), 3600)}, tags={UID: Tag(UID, "album", "Grandma")}
    )
    url = f"http://127.0.0.1:{validator.server_port}"
    app = create_app(
        settings=Settings(tmp_path / "g.yaml", SECRET, url, False, True),
        registry=registry,
        validator=TagValidatorClient(url, timeout=1),
    )
    yield app, validator
    validator.shutdown()


def exchange(client, ctr, cmac=None):
    cmac = cmac or calculate_sdm_cmac(UID, ctr, K3)
    # a real tap URL carries the counter as 6 hex digits
    return client.post("/g/album/api/exchange", json={"uid": UID, "ctr": f"{ctr:06X}", "cmac": cmac})


def test_a_genuine_tap_opens_the_gate_once(stack):
    app, _ = stack
    c = app.test_client()
    assert app.test_client().get("/readyz").status_code == 200
    assert exchange(c, 5).status_code == 200
    assert c.get("/g/album/api/session").json == {"active": True}
    assert c.get("/g/album/content/").status_code == 200
    # the same tap again, from anywhere, opens nothing
    other = app.test_client()
    assert exchange(other, 5).status_code == 401
    assert other.get("/g/album/api/session").json == {"active": False}
    assert exchange(other, 4).status_code == 401
    assert exchange(other, 6).status_code == 200


def test_a_forged_tap_is_refused_and_does_not_burn_the_real_one(stack):
    app, _ = stack
    c = app.test_client()
    assert exchange(c, 5, cmac="0000000000000000").status_code == 401
    assert exchange(c, 5).status_code == 200


def test_when_the_validator_is_down_taps_are_503_and_nothing_is_burnt(stack, tmp_path):
    app, validator = stack
    validator.shutdown()
    validator.server_close()
    c = app.test_client()
    assert app.test_client().get("/readyz").status_code == 503
    assert app.test_client().get("/healthz").status_code == 200
    r = exchange(c, 5)
    assert r.status_code == 503 and r.json == {"ok": False, "retry": True}
