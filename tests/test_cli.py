import logging

import pytest

from tto import cli
from tto.devvalidator import sample_cmac

ALBUM_UID = "04AABBCCDDEEFF"
POSTCARD_UID = "04112233445566"


def exchange_link(client, link):
    """Do what the gate page's script does: send the link's tap parameters to the exchange."""
    path, _, query = link.partition("?")
    params = dict(pair.split("=", 1) for pair in query.split("&"))
    return client.post(f"{path}/api/exchange", json=params)


def test_demo_has_two_gates_with_two_different_themes(tmp_path):
    app, links = cli.build_demo(tmp_path / ".demo")
    assert set(links) == {"album", "postcard"}
    gates = app.config["TTO_REGISTRY"].gates
    assert gates["album"].theme == "plain" and gates["postcard"].theme == "keepsake"
    assert gates["album"].title != gates["postcard"].title
    assert (
        gates["album"].fail_text
        and gates["postcard"].fail_text
        and gates["album"].fail_text != gates["postcard"].fail_text
    )


def test_each_demo_gate_opens_with_its_own_valid_link(tmp_path):
    app, links = cli.build_demo(tmp_path / ".demo")
    c = app.test_client()
    assert exchange_link(c, links["album"].valid).status_code == 200
    assert b"Demo album" in c.get("/g/album/content/").data
    assert c.get("/g/album/content/trip/").status_code == 200  # no second tap needed
    assert c.get("/g/album/content/sunrise.svg").status_code == 200
    assert c.get("/g/postcard/content/").status_code == 401  # the album tap opened only the album
    assert exchange_link(c, links["postcard"].valid).status_code == 200
    assert b"postcard" in c.get("/g/postcard/content/").data.lower()


def test_each_demo_gates_tag_opens_only_its_own_gate(tmp_path):
    app, links = cli.build_demo(tmp_path / ".demo")
    c = app.test_client()
    wrong = links["postcard"].valid.replace("/g/postcard", "/g/album")
    assert exchange_link(c, wrong).status_code == 401


def test_demo_altered_links_are_refused(tmp_path):
    app, links = cli.build_demo(tmp_path / ".demo")
    for gate in ("album", "postcard"):
        r = exchange_link(app.test_client(), links[gate].altered)
        assert r.status_code == 401 and r.json == {"ok": False}


def test_demo_shell_pages_use_their_own_theme(tmp_path):
    app, _ = cli.build_demo(tmp_path / ".demo")
    c = app.test_client()
    assert b"/_tto/themes/plain/theme.css" in c.get("/g/album").data
    assert b"/_tto/themes/keepsake/theme.css" in c.get("/g/postcard").data
    assert c.get("/_tto/themes/keepsake/theme.css").status_code == 200


def test_demo_sample_links_work_once_per_run(tmp_path):
    work = tmp_path / ".demo"
    app, links = cli.build_demo(work)
    assert exchange_link(app.test_client(), links["album"].valid).status_code == 200
    assert exchange_link(app.test_client(), links["album"].valid).status_code == 401  # single use
    app2, links2 = cli.build_demo(work)
    assert exchange_link(app2.test_client(), links2["album"].valid).status_code == 200


def test_demo_cookie_is_not_secure_so_plain_http_localhost_works(tmp_path):
    app, links = cli.build_demo(tmp_path / ".demo")
    assert "Secure" not in exchange_link(app.test_client(), links["album"].valid).headers["Set-Cookie"]


def test_link_for_other_counters(tmp_path):
    app, _ = cli.build_demo(tmp_path / ".demo")
    url = cli.sample_link("album", ALBUM_UID, 9)
    assert f"cmac={sample_cmac(ALBUM_UID, 9)}" in url and "ctr=9" in url
    assert exchange_link(app.test_client(), url).status_code == 200


def test_link_command_prints_a_link_for_the_chosen_gate(capsys):
    assert cli.main(["link", "--gate", "postcard", "--counter", "3", "--port", "8123"]) == 0
    out = capsys.readouterr().out.strip()
    assert (
        out.startswith("http://127.0.0.1:8123/g/postcard?")
        and f"uid={POSTCARD_UID}" in out
        and "ctr=3" in out
    )
    assert cli.main(["link"]) == 0
    assert "/g/album?" in capsys.readouterr().out


def test_demo_command_prints_a_valid_and_an_altered_link_for_each_gate(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("flask.Flask.run", lambda self, **kw: None)  # print the banner, do not serve
    assert cli.main(["demo", "--workdir", str(tmp_path / ".demo"), "--port", "8124"]) == 0
    out = capsys.readouterr().out
    for gate in ("album", "postcard"):
        assert out.count(f"http://127.0.0.1:8124/g/{gate}?") == 2, out
    assert "NOT FOR PRODUCTION" in out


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
    app = cli.create_serving_app()
    assert type(app.config["TTO_VALIDATOR"]).__name__ == "TagValidatorClient"


@pytest.mark.parametrize("argv", [[], ["bogus"]])
def test_bad_usage_exits_nonzero(argv, capsys):
    with pytest.raises(SystemExit) as exc:
        cli.main(argv)
    assert exc.value.code != 0


def test_access_log_is_silenced_so_tap_urls_are_not_logged():
    cli.quiet_access_log()
    assert logging.getLogger("werkzeug").level >= logging.WARNING


def test_demo_binds_loopback_by_default_and_only_elsewhere_when_asked(monkeypatch, capsys, tmp_path):
    seen = []
    monkeypatch.setattr("flask.Flask.run", lambda self, host, port: seen.append(host))
    assert cli.main(["demo", "--workdir", str(tmp_path / "d")]) == 0
    assert seen == ["127.0.0.1"] and "loopback only" in capsys.readouterr().out
    assert cli.main(["demo", "--host", "192.168.1.20", "--workdir", str(tmp_path / "d2")]) == 0
    out = capsys.readouterr().out
    assert seen[-1] == "192.168.1.20"
    assert "http://192.168.1.20:8081/g/album?" in out and "reachable from your network" in out
