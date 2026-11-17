import logging
import os
import threading

import pytest

from tto import session
from tto.app import create_app
from tto.config import Gate, Registry, Settings, Tag

UID, UID2, UID_OTHER, UID_UNKNOWN = "04AABBCCDDEEFF", "04112233445566", "04CCCCCCCCCCCC", "04DEADBEEF0000"
CMAC = "0011223344556677"
BAD_CMAC = "FFFFFFFFFFFFFFFF"
SECRET = "k" * 40
REFUSAL = b"Tap your keepsake to open this"


class FakeValidator:
    """Behaves like the real validator in consume mode: CMAC first, then the counter is recorded once."""

    def __init__(self, verdict="valid"):
        self.verdict = verdict
        self.calls = []
        self.last = {}
        self.lock = threading.Lock()
        self.is_ready = True

    def ready(self):
        return self.is_ready

    def validate(self, uid, counter, cmac):
        self.calls.append((uid, counter, cmac))
        if cmac != CMAC:
            return "invalid"
        if self.verdict != "valid":
            return self.verdict
        with self.lock:
            if counter <= self.last.get(uid, -1):
                return "replayed"
            self.last[uid] = counter
            return "valid"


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
    settings = Settings(tmp_path / "gates.yaml", SECRET, "http://v", False, True)
    validator = FakeValidator()
    app = create_app(settings=settings, registry=registry, validator=validator)
    return app, validator, tmp_path


def exchange(client, gate="album", uid=UID, ctr="1", cmac=CMAC, body=None, **kwargs):
    payload = {"uid": uid, "ctr": ctr, "cmac": cmac} if body is None else body
    return client.post(f"/g/{gate}/api/exchange", json=payload, **kwargs)


def open_session(client, gate="album", uid=UID, ctr="1"):
    r = exchange(client, gate=gate, uid=uid, ctr=ctr)
    assert r.status_code == 200
    return r


def cookie_for(client, gate="album"):
    return client.get_cookie(session.cookie_name(gate), path=f"/g/{gate}")


# ---- exchange: success ---------------------------------------------------------------------


def test_valid_exchange_sets_a_gate_scoped_cookie_and_says_ok(world):
    app, *_ = world
    c = app.test_client()
    r = exchange(c)
    assert r.status_code == 200 and r.json == {"ok": True}
    set_cookie = r.headers["Set-Cookie"]
    assert "HttpOnly" in set_cookie and "Secure" in set_cookie and "SameSite=Lax" in set_cookie
    assert "Path=/g/album" in set_cookie and "Max-Age=3600" in set_cookie
    assert UID not in set_cookie and CMAC not in set_cookie


def test_cookie_holds_no_tag_identity(world):
    app, *_ = world
    c = app.test_client()
    open_session(c)
    value = cookie_for(c).value
    import base64

    claims = base64.urlsafe_b64decode(value.split(".")[0] + "==").decode()
    assert UID not in claims and "Grandma" not in claims and "uid" not in claims


def test_session_ttl_comes_from_the_gate(world):
    app, *_ = world
    gates = app.config["TTO_REGISTRY"].gates
    gates["album"] = Gate("album", gates["album"].root, 90)
    assert "Max-Age=90" in exchange(app.test_client()).headers["Set-Cookie"]


def test_second_tag_on_same_gate_opens_same_gate(world):
    app, *_ = world
    c = app.test_client()
    open_session(c, uid=UID2)
    assert c.get("/g/album/content/").data == b"<h1>Album</h1>"


def test_each_tag_opens_its_own_gate(world):
    app, *_ = world
    c = app.test_client()
    open_session(c, gate="other", uid=UID_OTHER)
    assert c.get("/g/other/content/").data == b"<h1>Other</h1>"


# ---- exchange: single use ------------------------------------------------------------------


def test_a_counter_works_once_and_never_again(world):
    app, *_ = world
    assert exchange(app.test_client(), ctr="5").status_code == 200
    again = exchange(app.test_client(), ctr="5")
    assert again.status_code == 401 and "Set-Cookie" not in again.headers


def test_lower_counter_is_refused_higher_is_accepted(world):
    app, *_ = world
    assert exchange(app.test_client(), ctr="5").status_code == 200
    assert exchange(app.test_client(), ctr="4").status_code == 401
    assert exchange(app.test_client(), ctr="6").status_code == 200


def test_there_is_no_grace_window_even_for_an_immediate_reopen(world):
    app, *_ = world
    assert exchange(app.test_client(), ctr="5").status_code == 200
    assert exchange(app.test_client(), ctr="5").status_code == 401
    assert exchange(app.test_client(), ctr="5").status_code == 401


def test_two_simultaneous_exchanges_of_one_counter_open_exactly_one(world):
    app, *_ = world
    barrier = threading.Barrier(6)
    codes = []

    def go():
        client = app.test_client()
        barrier.wait()
        codes.append(exchange(client, ctr="77").status_code)

    threads = [threading.Thread(target=go) for _ in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(codes) == [200] + [401] * 5


# ---- exchange: refusals --------------------------------------------------------------------


def test_tag_for_another_gate_does_not_open_this_one(world):
    app, validator, _ = world
    c = app.test_client()
    r = exchange(c, uid=UID_OTHER)
    assert r.status_code == 401 and cookie_for(c) is None
    assert validator.calls == []  # registry is checked before the validator is bothered


def test_wrong_cmac_refused_and_does_not_use_up_the_counter(world):
    app, *_ = world
    c = app.test_client()
    r = exchange(c, ctr="9", cmac=BAD_CMAC)
    assert r.status_code == 401 and cookie_for(c) is None
    assert exchange(c, ctr="9").status_code == 200  # a forged tap cannot burn the real counter


JUNK_BODIES = [
    {"uid": UID, "ctr": "1"},  # missing cmac
    {"uid": UID, "ctr": 1, "cmac": CMAC},  # number, not text
    {"uid": UID, "ctr": "1", "cmac": None},
    {"uid": [UID], "ctr": "1", "cmac": CMAC},
    {"uid": "zz", "ctr": "1", "cmac": CMAC},
    {"uid": UID, "ctr": "1", "cmac": "short"},
    {"uid": UID, "ctr": "1000000", "cmac": CMAC},  # counter longer than 24 bits
    [UID, "1", CMAC],  # not an object
    "just text",
    {},
]


def _refusal_bytes(response):
    return response.status_code, response.data, response.headers["Content-Type"]


def test_every_refusal_is_byte_identical(world):
    app, *_ = world
    c = app.test_client()
    exchange(c, ctr="10")  # so ctr=10 is a replay
    seen = {
        _refusal_bytes(exchange(c, cmac=BAD_CMAC)),  # bad cmac
        _refusal_bytes(exchange(c, uid=UID_UNKNOWN)),  # unregistered
        _refusal_bytes(exchange(c, uid=UID_OTHER)),  # wrong gate
        _refusal_bytes(exchange(c, ctr="10")),  # replay
        _refusal_bytes(exchange(c, ctr="3")),  # lower counter
        *(_refusal_bytes(exchange(c, body=body)) for body in JUNK_BODIES),
        _refusal_bytes(c.post("/g/album/api/exchange", data="not json", content_type="application/json")),
        _refusal_bytes(c.post("/g/album/api/exchange", data=b"\xff\xfe", content_type="application/json")),
    }
    assert len(seen) == 1
    status, body, ctype = seen.pop()
    assert status == 401 and body.strip() == b'{"ok":false}' and ctype.startswith("application/json")


@pytest.mark.parametrize(
    "content_type", ["application/x-www-form-urlencoded", "text/plain", "multipart/form-data", None]
)
def test_exchange_refuses_anything_but_json_without_calling_the_validator(world, content_type):
    app, validator, *_ = world
    body = f'{{"uid":"{UID}","ctr":"1","cmac":"{CMAC}"}}'
    kwargs = {"data": body}
    if content_type:
        kwargs["content_type"] = content_type
    r = app.test_client().post("/g/album/api/exchange", **kwargs)
    assert r.status_code == 401 and r.json == {"ok": False}
    assert validator.calls == []


def test_form_encoded_tap_is_not_accepted_as_json(world):
    app, validator, *_ = world
    r = app.test_client().post("/g/album/api/exchange", data={"uid": UID, "ctr": "1", "cmac": CMAC})
    assert r.status_code == 401 and validator.calls == []


def test_oversize_body_is_refused_before_parsing(world):
    app, validator, *_ = world
    big = {"uid": UID, "ctr": "1", "cmac": CMAC, "pad": "x" * 2000}
    r = exchange(app.test_client(), body=big)
    assert r.status_code == 401 and validator.calls == []


def test_extra_keys_do_not_matter_but_the_three_are_required(world):
    app, *_ = world
    ok = exchange(app.test_client(), body={"uid": UID, "ctr": "1", "cmac": CMAC, "x": 1})
    assert ok.status_code == 200


def test_the_old_get_tap_link_no_longer_opens_anything(world):
    app, validator, *_ = world
    c = app.test_client()
    c.get(f"/g/album?uid={UID}&ctr=1&cmac={CMAC}")
    assert cookie_for(c) is None and validator.calls == []
    assert c.get("/g/album/content/").status_code == 401


# ---- exchange: service trouble -------------------------------------------------------------


def test_validator_unavailable_is_503_and_records_nothing(world):
    app, validator, *_ = world
    validator.verdict = "unavailable"
    c = app.test_client()
    r = exchange(c, ctr="7")
    assert r.status_code == 503 and r.json == {"ok": False, "retry": True}
    assert cookie_for(c) is None
    validator.verdict = "valid"
    assert exchange(c, ctr="7").status_code == 200  # counter not burnt


def test_a_replayed_verdict_is_the_same_401_and_sets_no_cookie(world):
    app, *_ = world
    c = app.test_client()
    assert exchange(c, ctr="9").status_code == 200
    c2 = app.test_client()
    r = exchange(c2, ctr="9")
    assert r.status_code == 401 and r.json == {"ok": False} and cookie_for(c2) is None


def test_tto_asks_the_validator_to_consume_and_keeps_no_counter_state_of_its_own(world):
    app, validator, tmp = world
    exchange(app.test_client(), ctr="3")
    assert validator.calls == [(UID, 3, CMAC)]
    assert not list(tmp.glob("*.db")), "tto must not keep its own replay database"


def test_validator_exception_is_503(world):
    app, validator, *_ = world

    def boom(*a):
        raise RuntimeError("x")

    validator.validate = boom
    assert exchange(app.test_client()).status_code == 503


def test_unknown_gate_is_404_for_the_api(world):
    app, *_ = world
    c = app.test_client()
    assert exchange(c, gate="nosuchgate").status_code == 404
    assert c.get("/g/nosuchgate/api/session").status_code == 404


def test_exchange_only_accepts_post_and_session_only_get(world):
    app, *_ = world
    c = app.test_client()
    assert c.get("/g/album/api/exchange").status_code == 405
    assert c.put("/g/album/api/exchange", json={}).status_code == 405
    assert c.post("/g/album/api/session").status_code == 405


# ---- session endpoint ----------------------------------------------------------------------


def test_session_endpoint_reports_state_and_always_answers_200(world):
    app, *_ = world
    c = app.test_client()
    r = c.get("/g/album/api/session")
    assert r.status_code == 200 and r.json == {"active": False}
    open_session(c)
    assert c.get("/g/album/api/session").json == {"active": True}


def test_session_for_one_gate_is_not_active_for_another(world):
    app, *_ = world
    c = app.test_client()
    open_session(c)
    assert c.get("/g/other/api/session").json == {"active": False}


def test_forged_expired_and_foreign_cookies_are_not_active(world):
    app, *_ = world
    c = app.test_client()
    c.set_cookie("tto_album", session.issue("z" * 40, "album", 3600), path="/g/album")  # wrong secret
    assert c.get("/g/album/api/session").json == {"active": False}
    c.set_cookie("tto_album", session.issue(SECRET, "album", 60, now=1.0), path="/g/album")  # expired
    assert c.get("/g/album/api/session").json == {"active": False}
    c.set_cookie("tto_album", session.issue(SECRET, "other", 3600), path="/g/album")  # other gate's
    assert c.get("/g/album/api/session").json == {"active": False}
    c.set_cookie("tto_album", "garbage", path="/g/album")
    assert c.get("/g/album/api/session").json == {"active": False}


# ---- gated content: /g/<gate>/content/ -----------------------------------------------------


def test_no_session_means_401_with_an_empty_body(world):
    app, *_ = world
    c = app.test_client()
    for path in ("/g/album/content/", "/g/album/content/photo.txt", "/g/album/content/nope.txt"):
        r = c.get(path)
        assert r.status_code == 401 and r.data == b"", path


def test_session_lets_visitor_browse_and_reload(world):
    app, *_ = world
    c = app.test_client()
    open_session(c)
    assert c.get("/g/album/content/").data == b"<h1>Album</h1>"
    assert c.get("/g/album/content/").data == b"<h1>Album</h1>"  # reload: no second tap needed
    assert c.get("/g/album/content/photo.txt").data == b"photo"
    assert c.get("/g/album/content/sub/").data == b"sub"


def test_session_for_one_gate_does_not_open_another(world):
    app, *_ = world
    c = app.test_client()
    open_session(c)
    r = c.get("/g/other/content/")
    assert r.status_code == 401 and r.data == b""


def test_unknown_gate_content_is_404(world):
    app, *_ = world
    assert app.test_client().get("/g/nosuchgate/content/").status_code == 404


def test_forged_cookie_for_other_gate_is_refused(world):
    app, *_ = world
    c = app.test_client()
    c.set_cookie("tto_other", session.issue(SECRET, "album", 3600), path="/g/other")
    assert c.get("/g/other/content/").status_code == 401


def test_cookie_signed_with_another_secret_refused(world):
    app, *_ = world
    c = app.test_client()
    c.set_cookie("tto_album", session.issue("z" * 40, "album", 3600), path="/g/album")
    assert c.get("/g/album/content/").status_code == 401


def test_expired_session_needs_a_new_tap(world):
    app, *_ = world
    c = app.test_client()
    c.set_cookie("tto_album", session.issue(SECRET, "album", 60, now=1.0), path="/g/album")
    assert c.get("/g/album/content/").status_code == 401


def test_missing_file_with_session_is_plain_404(world):
    app, *_ = world
    c = app.test_client()
    open_session(c)
    r = c.get("/g/album/content/nope.txt")
    assert r.status_code == 404 and b"Not found" in r.data


@pytest.mark.parametrize(
    "path",
    [
        "/g/album/content/../secret.txt",
        "/g/album/content/%2e%2e/secret.txt",
        "/g/album/content/..%2fsecret.txt",
        "/g/album/content/%252e%252e/secret.txt",
        "/g/album/content/.hidden",
        "/g/album/content//etc/passwd",
        "/g/album/content/sub/../../secret.txt",
    ],
)
def test_traversal_and_hidden_files_are_not_served(world, path):
    app, *_ = world
    c = app.test_client()
    open_session(c)
    r = c.get(path)
    assert b"top secret" not in r.data and b"hidden" not in r.data
    assert r.status_code in (301, 308, 404, 401)


def test_symlink_out_of_gate_is_not_served(world):
    app, _, tmp = world
    os.symlink(tmp / "secret.txt", tmp / "album" / "leak.txt")
    c = app.test_client()
    open_session(c)
    r = c.get("/g/album/content/leak.txt")
    assert r.status_code == 404 and b"top secret" not in r.data


def test_directory_without_index_is_not_listed(world):
    app, _, tmp = world
    (tmp / "album" / "bare").mkdir()
    c = app.test_client()
    open_session(c)
    assert c.get("/g/album/content/bare/").status_code == 404


def test_content_without_trailing_slash_redirects_to_it(world):
    app, *_ = world
    c = app.test_client()
    open_session(c)
    r = c.get("/g/album/content")
    assert r.status_code in (301, 308) and r.headers["Location"].endswith("/g/album/content/")


def test_the_old_content_paths_are_gone(world):
    app, *_ = world
    c = app.test_client()
    open_session(c)
    assert c.get("/g/album/photo.txt").status_code == 404
    assert c.get("/g/album/sub/").status_code == 404


def test_content_may_be_framed_only_by_tto_itself(world):
    app, *_ = world
    c = app.test_client()
    open_session(c)
    for path in ("/g/album/content/", "/g/album/content/photo.txt", "/g/album/content/nope"):
        assert c.get(path).headers["Content-Security-Policy"] == "frame-ancestors 'self'", path
    # Even the refusal must not be framable from elsewhere.
    assert c.get("/g/other/content/").headers["Content-Security-Policy"] == "frame-ancestors 'self'"


def test_content_requests_cannot_change_state(world):
    app, *_ = world
    c = app.test_client()
    open_session(c)
    for method in (c.post, c.put, c.delete, c.patch):
        assert method("/g/album/content/").status_code == 405


# ---- headers, logging ----------------------------------------------------------------------


def test_every_response_is_not_cacheable_and_carries_hardening_headers(world):
    app, *_ = world
    c = app.test_client()
    responses = [
        exchange(c),
        exchange(c, cmac=BAD_CMAC),
        c.get("/g/album/api/session"),
        c.get("/g/album/content/"),
        c.get("/g/album/content/photo.txt"),
        c.get("/g/album/content/nope"),
        c.get("/g/nosuchgate/content/"),
        c.get("/g/nosuchgate/api/session"),
        c.get("/g/album/photo.txt"),  # not a route at all
    ]
    for r in responses:
        assert r.headers["Cache-Control"] == "private, no-store"
        assert r.headers["X-Content-Type-Options"] == "nosniff"
        assert r.headers["Referrer-Policy"] == "no-referrer"


def test_api_and_error_responses_carry_a_locked_down_csp(world):
    app, validator, *_ = world
    c = app.test_client()
    lockdown = "default-src 'none'; frame-ancestors 'none'"
    validator.verdict = "unavailable"
    for r in (
        exchange(c),  # 503
        c.get("/g/album/api/session"),
        c.get("/g/nosuchgate/api/session"),  # 404 page
        c.get("/nowhere"),
        c.get("/healthz"),
    ):
        assert r.headers["Content-Security-Policy"] == lockdown
    validator.verdict = "valid"
    assert exchange(c).headers["Content-Security-Policy"] == lockdown
    assert exchange(c, cmac=BAD_CMAC).headers["Content-Security-Policy"] == lockdown


def test_503_is_not_cacheable_either(world):
    app, validator, *_ = world
    validator.verdict = "unavailable"
    assert exchange(app.test_client()).headers["Cache-Control"] == "private, no-store"


def test_healthz(world):
    app, *_ = world
    r = app.test_client().get("/healthz")
    assert r.status_code == 200 and r.json == {"status": "ok"}


def test_readyz_is_200_only_while_the_validator_can_consume_counters(world):
    app, validator, _ = world
    c = app.test_client()
    r = c.get("/readyz")
    assert r.status_code == 200 and r.json == {"ready": True}
    validator.is_ready = False
    r = c.get("/readyz")
    assert r.status_code == 503 and r.json == {"ready": False}
    assert r.headers["Cache-Control"] == "private, no-store"


def test_readyz_treats_a_validator_that_raises_as_not_ready(world):
    app, validator, _ = world

    def boom():
        raise RuntimeError("x")

    validator.ready = boom
    assert app.test_client().get("/readyz").status_code == 503


def test_healthz_stays_up_when_the_validator_is_down(world):
    app, validator, _ = world
    validator.is_ready = False
    assert app.test_client().get("/healthz").status_code == 200


def test_logs_mask_the_uid_and_never_the_cmac_or_cookie(world, caplog):
    app, *_ = world
    caplog.set_level(logging.INFO, logger="tto")
    c = app.test_client()
    exchange(c)
    exchange(c, ctr="2", cmac=BAD_CMAC)
    exchange(c, ctr="1")  # replay
    text = caplog.text
    assert UID not in text and CMAC not in text and BAD_CMAC not in text
    assert "04:AA:••:••:••:EE:FF" in text
    assert SECRET not in text and "tto_album" not in text
