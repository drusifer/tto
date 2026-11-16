import pytest

from tto import cli
from tto.devvalidator import sample_cmac

UID = "04AABBCCDDEEFF"


def exchange_link(client, link):
    """Do what the gate page's script does: send the link's tap parameters to the exchange."""
    path, _, query = link.partition("?")
    params = dict(pair.split("=", 1) for pair in query.split("&"))
    return client.post(f"{path}/api/exchange", json=params)


def test_demo_app_serves_the_sample_album_end_to_end(tmp_path):
    app, links = cli.build_demo(tmp_path / ".demo")
    c = app.test_client()
    assert exchange_link(c, links.valid).status_code == 200
    r = c.get("/g/demo/content/")
    assert r.status_code == 200 and b"Demo album" in r.data
    assert c.get("/g/demo/content/trip/").status_code == 200  # no second tap needed
    assert c.get("/g/demo/content/sunrise.svg").status_code == 200


def test_demo_altered_link_is_refused(tmp_path):
    app, links = cli.build_demo(tmp_path / ".demo")
    r = exchange_link(app.test_client(), links.altered)
    assert r.status_code == 401 and r.json == {"ok": False}


def test_demo_replay_state_starts_fresh_each_time(tmp_path):
    work = tmp_path / ".demo"
    app, links = cli.build_demo(work)
    assert exchange_link(app.test_client(), links.valid).status_code == 200
    assert exchange_link(app.test_client(), links.valid).status_code == 401  # single use
    app2, links2 = cli.build_demo(work)
    assert exchange_link(app2.test_client(), links2.valid).status_code == 200


def test_demo_cookie_is_not_secure_so_plain_http_localhost_works(tmp_path):
    app, links = cli.build_demo(tmp_path / ".demo")
    assert "Secure" not in exchange_link(app.test_client(), links.valid).headers["Set-Cookie"]


def test_link_for_other_counters(tmp_path):
    app, _ = cli.build_demo(tmp_path / ".demo")
    url = cli.sample_link("demo", UID, 9)
    assert f"cmac={sample_cmac(UID, 9)}" in url and "ctr=9" in url
    assert exchange_link(app.test_client(), url).status_code == 200


def test_serve_without_config_exits_2_with_a_message(capsys, monkeypatch):
    for key in ("TTO_CONFIG", "TTO_SESSION_SECRET", "TTO_TAG_VALIDATOR_URL", "TTO_DEV_FAKE_VALIDATOR"):
        monkeypatch.delenv(key, raising=False)
    assert cli.main(["serve"]) == 2
    assert "TTO_CONFIG" in capsys.readouterr().err


def test_serve_refuses_stand_in_without_explicit_opt_in(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("TTO_CONFIG", str(tmp_path / "gates.yaml"))
    monkeypatch.setenv("TTO_SESSION_SECRET", "x" * 32)
    monkeypatch.delenv("TTO_TAG_VALIDATOR_URL", raising=False)
    monkeypatch.setenv("TTO_DEV_FAKE_VALIDATOR", "yes")
    assert cli.main(["serve"]) == 2
    assert "TTO_TAG_VALIDATOR_URL" in capsys.readouterr().err


def test_serve_never_uses_the_stand_in_by_default(tmp_path, monkeypatch):
    (tmp_path / "g").mkdir()
    (tmp_path / "gates.yaml").write_text(f"gates:\n  a:\n    root: {tmp_path / 'g'}\n")
    monkeypatch.setenv("TTO_CONFIG", str(tmp_path / "gates.yaml"))
    monkeypatch.setenv("TTO_SESSION_SECRET", "x" * 32)
    monkeypatch.setenv("TTO_TAG_VALIDATOR_URL", "http://127.0.0.1:9")
    monkeypatch.delenv("TTO_DEV_FAKE_VALIDATOR", raising=False)
    monkeypatch.setenv("TTO_REPLAY_DB", str(tmp_path / "r.db"))
    app = cli.create_serving_app()
    assert type(app.config["TTO_VALIDATOR"]).__name__ == "TagValidatorClient"


@pytest.mark.parametrize("argv", [[], ["bogus"]])
def test_bad_usage_exits_nonzero(argv, capsys):
    with pytest.raises(SystemExit) as exc:
        cli.main(argv)
    assert exc.value.code != 0


def test_access_log_is_silenced_so_tap_urls_are_not_logged():
    import logging

    cli.quiet_access_log()
    assert logging.getLogger("werkzeug").level >= logging.WARNING
