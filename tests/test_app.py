import logging
import os

import pytest

from tto import session
from tto.app import create_app
from tto.config import Gate, Registry, Settings, Tag
from tto.replay import ReplayGuard

UID, UID2, UID_OTHER, UID_UNKNOWN = "04AABBCCDDEEFF", "04112233445566", "04CCCCCCCCCCCC", "04DEADBEEF0000"
CMAC = "0011223344556677"
SECRET = "k" * 40
REFUSAL = b"Tap your keepsake to open this"
RETRY = b"try again shortly"


class FakeValidator:
    def __init__(self, verdict="valid"):
        self.verdict = verdict
        self.calls = []

    def validate(self, uid, counter, cmac):
        self.calls.append((uid, counter, cmac))
        return self.verdict if cmac == CMAC else "invalid"


class FailingReplay:
    def accept(self, uid, counter):
        raise RuntimeError("disk gone")


@pytest.fixture
def world(tmp_path):
    album = tmp_path / "album"
    (album / "sub").mkdir(parents=True)
    (album / "index.html").write_text("<h1>Album</h1>")
    (album / "photo.txt").write_text("photo")
    (album / "sub" / "index.html").write_text("sub")
    (album / ".hidden").write_text("hidden")
    other = tmp_path / "other"
    other.mkdir()
    (other / "index.html").write_text("<h1>Other</h1>")
    (tmp_path / "secret.txt").write_text("top secret")
    registry = Registry(
        gates={
            "album": Gate("album", album.resolve(), 3600),
            "other": Gate("other", other.resolve(), 3600),
        },
        tags={
            UID: Tag(UID, "album", "Grandma's copy"),
            UID2: Tag(UID2, "album", None),
            UID_OTHER: Tag(UID_OTHER, "other", None),
        },
    )
    settings = Settings(tmp_path / "gates.yaml", SECRET, "http://v", False, str(tmp_path / "r.db"), 600, True)
    validator = FakeValidator()
    replay = ReplayGuard(tmp_path / "r.db", grace_seconds=600)
    app = create_app(settings=settings, registry=registry, validator=validator, replay=replay)
    return app, validator, replay, tmp_path


def tap(uid=UID, ctr="1", cmac=CMAC):
    return f"?uid={uid}&ctr={ctr}&cmac={cmac}"


def cookie_for(client, gate="album"):
    return client.get_cookie(session.cookie_name(gate))


def test_valid_tap_sets_cookie_and_redirects_without_tap_params(world):
    app, _, _, _ = world
    c = app.test_client()
    r = c.get("/g/album" + tap())
    assert r.status_code == 303
    assert r.headers["Location"] == "/g/album/"
    assert "uid" not in r.headers["Location"] and "cmac" not in r.headers["Location"]
    set_cookie = r.headers["Set-Cookie"]
    assert "HttpOnly" in set_cookie and "Secure" in set_cookie and "SameSite=Lax" in set_cookie
    assert "Path=/g/album" in set_cookie and "Max-Age=3600" in set_cookie
    assert UID not in set_cookie


def test_following_the_redirect_shows_the_content(world):
    app, *_ = world
    c = app.test_client()
    r = c.get("/g/album" + tap(), follow_redirects=True)
    assert r.status_code == 200 and b"<h1>Album</h1>" in r.data
    assert r.request.url.endswith("/g/album/") and "uid" not in r.request.url


def test_second_tag_on_same_gate_opens_same_content(world):
    app, *_ = world
    r = app.test_client().get("/g/album" + tap(uid=UID2), follow_redirects=True)
    assert b"<h1>Album</h1>" in r.data


def test_tag_for_another_gate_does_not_open_this_one(world):
    app, validator, _, _ = world
    c = app.test_client()
    r = c.get("/g/album" + tap(uid=UID_OTHER))
    assert r.status_code == 401 and REFUSAL in r.data and cookie_for(c) is None
    assert validator.calls == []  # registry is checked before the validator is bothered


def test_each_tag_opens_its_own_gate(world):
    app, *_ = world
    r = app.test_client().get("/g/other" + tap(uid=UID_OTHER), follow_redirects=True)
    assert b"<h1>Other</h1>" in r.data


def test_wrong_cmac_refused(world):
    app, *_ = world
    c = app.test_client()
    r = c.get("/g/album" + tap(cmac="FFFFFFFFFFFFFFFF"))
    assert r.status_code == 401 and REFUSAL in r.data and cookie_for(c) is None


def test_replay_refused_but_grace_reopen_allowed(world):
    app, *_ = world
    first = app.test_client().get("/g/album" + tap(ctr="5"))
    assert first.status_code == 303
    again = app.test_client().get("/g/album" + tap(ctr="5"))  # NFC double-open inside grace
    assert again.status_code == 303
    older = app.test_client().get("/g/album" + tap(ctr="4"))
    assert older.status_code == 401 and REFUSAL in older.data


def test_replay_refused_after_grace(world):
    app, _, replay, _ = world
    clock = [1_000_000.0]
    replay.clock = lambda: clock[0]
    assert app.test_client().get("/g/album" + tap(ctr="5")).status_code == 303
    clock[0] += 601
    assert app.test_client().get("/g/album" + tap(ctr="5")).status_code == 401


def test_all_refusals_are_byte_identical(world):
    app, *_ = world
    c = app.test_client()
    bodies = {
        c.get("/g/album" + tap(cmac="FFFFFFFFFFFFFFFF")).data,  # bad cmac
        c.get("/g/album" + tap(uid=UID_UNKNOWN)).data,  # unregistered tag
        c.get("/g/album" + tap(uid=UID_OTHER)).data,  # wrong gate
        c.get("/g/album?uid=zz&ctr=1&cmac=1").data,  # malformed
        c.get("/g/album").data,  # no tap, no session
        c.get("/g/nosuchgate" + tap()).data,  # unknown gate
        c.get("/g/nosuchgate/").data,
        c.get("/g/album/photo.txt").data,  # browse without session
    }
    assert len(bodies) == 1 and REFUSAL in bodies.pop()


def test_replayed_tap_page_matches_other_refusals(world):
    app, *_ = world
    c = app.test_client()
    c.get("/g/album" + tap(ctr="9"))
    c.get("/g/album" + tap(ctr="10"))
    assert c.get("/g/album" + tap(ctr="9")).data == app.test_client().get("/g/album").data


def test_validator_unavailable_is_503_and_records_nothing(world):
    app, validator, _, _ = world
    validator.verdict = "unavailable"
    r = app.test_client().get("/g/album" + tap(ctr="7"))
    assert r.status_code == 503 and RETRY in r.data and REFUSAL not in r.data
    validator.verdict = "valid"
    assert app.test_client().get("/g/album" + tap(ctr="7")).status_code == 303  # counter not burnt


def test_replay_store_error_is_503(world):
    app, _, _, _ = world
    app.config["TTO_REPLAY"] = FailingReplay()
    r = app.test_client().get("/g/album" + tap())
    assert r.status_code == 503 and RETRY in r.data


def test_validator_exception_is_503(world):
    app, validator, _, _ = world

    def boom(*a):
        raise RuntimeError("x")

    validator.validate = boom
    assert app.test_client().get("/g/album" + tap()).status_code == 503


def test_session_lets_visitor_browse_and_reload(world):
    app, *_ = world
    c = app.test_client()
    c.get("/g/album" + tap())
    assert c.get("/g/album/").data == b"<h1>Album</h1>"
    assert c.get("/g/album/").data == b"<h1>Album</h1>"
    assert c.get("/g/album/photo.txt").data == b"photo"
    assert c.get("/g/album/sub/").data == b"sub"
    r = c.get("/g/album")  # no slash, no tap params, valid session
    assert r.status_code == 303 and r.headers["Location"] == "/g/album/"


def test_session_for_one_gate_does_not_open_another(world):
    app, *_ = world
    c = app.test_client()
    c.get("/g/album" + tap())
    r = c.get("/g/other/")
    assert r.status_code == 401 and REFUSAL in r.data


def test_forged_cookie_for_other_gate_is_refused(world):
    app, *_ = world
    c = app.test_client()
    c.set_cookie("tto_other", session.issue(SECRET, "album", 3600), path="/g/other")
    assert c.get("/g/other/").status_code == 401


def test_cookie_signed_with_another_secret_refused(world):
    app, *_ = world
    c = app.test_client()
    c.set_cookie("tto_album", session.issue("z" * 40, "album", 3600), path="/g/album")
    assert c.get("/g/album/").status_code == 401


def test_expired_session_needs_a_new_tap(world):
    app, *_ = world
    c = app.test_client()
    c.set_cookie("tto_album", session.issue(SECRET, "album", 60, now=1.0), path="/g/album")
    assert c.get("/g/album/").status_code == 401


def test_session_ttl_comes_from_the_gate(world):
    app, *_ = world
    app.config["TTO_REGISTRY"].gates["album"] = Gate(
        "album", app.config["TTO_REGISTRY"].gates["album"].root, 90
    )
    r = app.test_client().get("/g/album" + tap())
    assert "Max-Age=90" in r.headers["Set-Cookie"]


def test_tap_with_valid_session_still_checks_the_tap(world):
    app, *_ = world
    c = app.test_client()
    c.get("/g/album" + tap())
    r = c.get("/g/album" + tap(cmac="FFFFFFFFFFFFFFFF"))
    assert r.status_code == 401


def test_missing_file_with_session_is_plain_404(world):
    app, *_ = world
    c = app.test_client()
    c.get("/g/album" + tap())
    r = c.get("/g/album/nope.txt")
    assert r.status_code == 404 and REFUSAL not in r.data


@pytest.mark.parametrize(
    "path",
    [
        "/g/album/../secret.txt",
        "/g/album/%2e%2e/secret.txt",
        "/g/album/..%2fsecret.txt",
        "/g/album/%252e%252e/secret.txt",
        "/g/album/.hidden",
        "/g/album//etc/passwd",
    ],
)
def test_traversal_and_hidden_files_are_not_served(world, path):
    app, *_ = world
    c = app.test_client()
    c.get("/g/album" + tap())
    r = c.get(path)
    assert b"top secret" not in r.data and b"hidden" not in r.data
    assert r.status_code in (301, 308, 404, 401)


def test_symlink_out_of_gate_is_not_served(world):
    app, _, _, tmp = world
    os.symlink(tmp / "secret.txt", tmp / "album" / "leak.txt")
    c = app.test_client()
    c.get("/g/album" + tap())
    r = c.get("/g/album/leak.txt")
    assert r.status_code == 404 and b"top secret" not in r.data


def test_gated_responses_are_not_cacheable_and_carry_hardening_headers(world):
    app, *_ = world
    c = app.test_client()
    responses = [
        c.get("/g/album" + tap()),
        c.get("/g/album/"),
        c.get("/g/album/photo.txt"),
        c.get("/g/album/nope"),
        c.get("/g/nosuchgate/"),
        c.get("/g/album" + tap(cmac="FFFFFFFFFFFFFFFF")),
    ]
    for r in responses:
        assert r.headers["Cache-Control"] == "private, no-store"
        assert r.headers["X-Content-Type-Options"] == "nosniff"
        assert r.headers["Referrer-Policy"] == "no-referrer"


def test_directory_without_index_is_not_listed(world):
    app, _, _, tmp = world
    (tmp / "album" / "bare").mkdir()
    c = app.test_client()
    c.get("/g/album" + tap())
    assert c.get("/g/album/bare/").status_code == 404


def test_only_get_is_allowed(world):
    app, *_ = world
    c = app.test_client()
    assert c.post("/g/album" + tap()).status_code == 405
    assert c.delete("/g/album/").status_code == 405


def test_healthz(world):
    app, *_ = world
    r = app.test_client().get("/healthz")
    assert r.status_code == 200 and r.json == {"status": "ok"}


def test_logs_mask_the_uid_and_never_the_cmac_or_cookie(world, caplog):
    app, *_ = world
    caplog.set_level(logging.INFO, logger="tto")
    c = app.test_client()
    c.get("/g/album" + tap())
    c.get("/g/album" + tap(cmac="FFFFFFFFFFFFFFFF"))
    text = caplog.text
    assert UID not in text and CMAC not in text and "FFFFFFFFFFFFFFFF" not in text
    assert "04:AA:••:••:••:EE:FF" in text
    assert SECRET not in text


def test_label_never_leaks_to_the_visitor(world):
    app, *_ = world
    c = app.test_client()
    r = c.get("/g/album" + tap())
    assert b"Grandma" not in r.data and "Grandma" not in r.headers["Set-Cookie"]
