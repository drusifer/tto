"""The public gate page shell, its static assets and theme files (STORY-TTO-10, STORY-TTO-11 AC 4)."""

import re

import pytest
import yaml

from tto.app import create_app
from tto.config import load_registry, load_settings

UID = "04AABBCCDDEEFF"
CMAC = "0011223344556677"
SECRET = "k" * 40
SHELL_CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; "
    "connect-src 'self'; frame-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)
NASTY = "<script>alert(1)</script> \"quoted\" 'single' & <b>bold</b>"


class FakeValidator:
    def validate(self, uid, counter, cmac):
        return "valid" if cmac == CMAC else "invalid"


@pytest.fixture
def world(tmp_path):
    album = tmp_path / "album"
    album.mkdir()
    (album / "index.html").write_text("<h1>SECRET ALBUM PAGE</h1>")
    (album / "photo.txt").write_text("SECRET PHOTO")
    (tmp_path / "other").mkdir()
    themes = tmp_path / "themes"
    (themes / "keepsake" / "img").mkdir(parents=True)
    (themes / "keepsake" / "theme.css").write_text("/* keepsake */ .gate-title{color:red}")
    (themes / "keepsake" / "img" / "bg.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>")
    (themes / "keepsake" / ".secret").write_text("hidden")
    (themes / "unused").mkdir()
    (themes / "unused" / "theme.css").write_text("/* nobody uses me */")
    (tmp_path / "outside.css").write_text("OUTSIDE")
    config = {
        "gates": {
            "album": {
                "root": str(album),
                "title": NASTY,
                "fail_text": NASTY,
                "theme": "keepsake",
                "tags": {UID: "Grandma's copy"},
            },
            "plain-gate": {"root": str(tmp_path / "other")},
        }
    }
    (tmp_path / "gates.yaml").write_text(yaml.safe_dump(config))
    env = {
        "TTO_CONFIG": str(tmp_path / "gates.yaml"),
        "TTO_SESSION_SECRET": SECRET,
        "TTO_TAG_VALIDATOR_URL": "http://v",
        "TTO_REPLAY_DB": str(tmp_path / "r.db"),
        "TTO_COOKIE_SECURE": "0",
        "TTO_THEMES_DIR": str(themes),
    }
    settings = load_settings(env)
    registry = load_registry(settings.config_path, themes_dir=settings.themes_dir)
    app = create_app(settings=settings, registry=registry, validator=FakeValidator())
    return app, tmp_path


def get(app, path, **kw):
    return app.test_client().get(path, **kw)


# ---- shell ---------------------------------------------------------------------------------


@pytest.mark.parametrize("path", ["/g/album", "/g/album/"])
def test_shell_is_served_at_both_forms(world, path):
    app, _ = world
    r = get(app, path)
    assert r.status_code == 200 and r.mimetype == "text/html"
    html = r.get_data(as_text=True)
    assert 'data-gate="album"' in html and 'data-state="inactive"' in html
    assert 'data-base="/g/album/"' in html


def test_unknown_gate_is_a_plain_404(world):
    app, _ = world
    for path in ("/g/nosuchgate", "/g/nosuchgate/", "/g/NoSuch/"):
        assert get(app, path).status_code == 404


def test_shell_is_the_same_for_everyone(world):
    app, _ = world
    c = app.test_client()
    anonymous = c.get("/g/album").data
    c.post("/g/album/api/exchange", json={"uid": UID, "ctr": "1", "cmac": CMAC})
    assert c.get("/g/album").data == anonymous  # a session changes nothing in the HTML
    assert c.get(f"/g/album?uid={UID}&ctr=2&cmac={CMAC}").data == anonymous  # nor do tap parameters
    assert c.get("/g/album/").data == anonymous


def test_shell_holds_no_gated_content_labels_or_identifiers(world):
    app, _ = world
    html = get(app, "/g/album").get_data(as_text=True)
    for secret in ("SECRET ALBUM PAGE", "SECRET PHOTO", UID, "Grandma", CMAC, "index.html", "photo.txt"):
        assert secret not in html


def test_title_and_fail_text_are_escaped_everywhere_they_appear(world):
    app, _ = world
    html = get(app, "/g/album").get_data(as_text=True)
    assert "<script>alert" not in html and "<b>bold</b>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "&#34;quoted&#34;" in html or "&quot;quoted&quot;" in html
    # exactly one script tag, and it is the external gate script
    assert re.findall(r"<script\b[^>]*>", html) == ['<script src="/_tto/shell/gate.js" defer>']


def test_shell_has_no_inline_script_or_style_and_no_foreign_urls(world):
    app, _ = world
    html = get(app, "/g/album").get_data(as_text=True)
    assert "<style" not in html and " style=" not in html
    assert not re.search(r"\son[a-z]+\s*=", html)  # no inline event handlers
    assert not re.search(r"(?:src|href)=[\"']https?://", html)
    assert "javascript:" not in html


def test_shell_exposes_the_documented_hooks(world):
    app, _ = world
    html = get(app, "/g/album").get_data(as_text=True)
    for hook in (
        "gate-stage",
        "gate-scene",
        "gate-title",
        "gate-tile",
        "gate-target",
        "gate-status",
        "gate-content",
        "gate-frame",
    ):
        assert f'class="{hook}"' in html, hook
    assert re.search(r'<button class="gate-target" type="button" aria-disabled="true"', html)
    assert 'role="status"' in html
    assert "<noscript>" in html


def test_frame_is_sandboxed_and_starts_empty(world):
    app, _ = world
    html = get(app, "/g/album").get_data(as_text=True)
    frame = re.search(r"<iframe[^>]*>", html).group(0)
    assert 'sandbox="allow-scripts allow-same-origin allow-popups"' in frame
    assert " src=" not in frame  # the content is requested only after the target is opened


def test_shell_links_the_gates_own_theme_after_the_base_styles(world):
    app, _ = world
    html = get(app, "/g/album").get_data(as_text=True)
    base = html.index("/_tto/shell/base.css")
    theme = html.index("/_tto/themes/keepsake/theme.css")
    assert base < theme
    plain = get(app, "/g/plain-gate").get_data(as_text=True)
    assert "/_tto/themes/plain/theme.css" in plain and "/themes/keepsake" not in plain


def test_shell_text_defaults(world):
    app, _ = world
    html = get(app, "/g/plain-gate").get_data(as_text=True)
    assert "Tap your keepsake to open this" in html
    assert 'data-fail-text=""' in html


def test_shell_headers(world):
    app, _ = world
    r = get(app, "/g/album")
    assert r.headers["Content-Security-Policy"] == SHELL_CSP
    assert r.headers["Cache-Control"] == "no-cache"
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["Referrer-Policy"] == "no-referrer"
    assert "Set-Cookie" not in r.headers


def test_shell_only_answers_get(world):
    app, _ = world
    c = app.test_client()
    assert c.post("/g/album").status_code == 405
    assert c.delete("/g/album/").status_code == 405


def test_shell_page_has_a_language_viewport_and_noindex(world):
    app, _ = world
    html = get(app, "/g/album").get_data(as_text=True)
    assert '<html lang="en"' in html
    assert 'name="viewport"' in html and 'name="robots" content="noindex"' in html


# ---- shell assets --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("path", "mimetype"), [("/_tto/shell/base.css", "text/css"), ("/_tto/shell/gate.js", "text/javascript")]
)
def test_shell_assets_are_public_and_revalidated(world, path, mimetype):
    app, _ = world
    r = get(app, path)
    assert r.status_code == 200 and r.mimetype == mimetype and len(r.data) > 0
    assert r.headers["Cache-Control"] == "no-cache"
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["Content-Security-Policy"] == "default-src 'none'; frame-ancestors 'none'"


@pytest.mark.parametrize(
    "path",
    [
        "/_tto/shell/nope.js",
        "/_tto/shell/../app.py",
        "/_tto/shell/..%2fapp.py",
        "/_tto/shell/.hidden",
        "/_tto/shell/",
        "/_tto/shell/base.css/x",
    ],
)
def test_only_the_two_shell_assets_exist(world, path):
    app, _ = world
    assert get(app, path).status_code == 404


@pytest.mark.parametrize(
    "banned", ["innerHTML", "outerHTML", "insertAdjacentHTML", "eval(", "document.write", "new Function"]
)
def test_gate_script_never_writes_markup_or_evaluates_text(world, banned):
    app, _ = world
    assert banned not in get(app, "/_tto/shell/gate.js").get_data(as_text=True)


def test_shell_assets_contain_no_gated_data_or_secrets(world):
    app, _ = world
    for path in ("/_tto/shell/base.css", "/_tto/shell/gate.js"):
        text = get(app, path).get_data(as_text=True)
        assert SECRET not in text and UID not in text and "SECRET" not in text


# ---- themes --------------------------------------------------------------------------------


def test_theme_files_come_from_the_gates_theme_folder(world):
    app, _ = world
    r = get(app, "/_tto/themes/keepsake/theme.css")
    assert r.status_code == 200 and r.mimetype == "text/css" and b"keepsake" in r.data
    assert r.headers["Cache-Control"] == "no-cache"
    assert r.headers["Content-Security-Policy"] == "default-src 'none'; frame-ancestors 'none'"
    img = get(app, "/_tto/themes/keepsake/img/bg.svg")
    assert img.status_code == 200 and img.mimetype == "image/svg+xml"
    assert img.headers["Content-Security-Policy"] == "default-src 'none'; frame-ancestors 'none'"


def test_packaged_plain_theme_is_served(world):
    app, _ = world
    assert get(app, "/_tto/themes/plain/theme.css").status_code == 200


def test_a_theme_no_gate_uses_is_not_served(world):
    app, _ = world
    assert get(app, "/_tto/themes/unused/theme.css").status_code == 404


@pytest.mark.parametrize(
    "path",
    [
        "/_tto/themes/keepsake/../../outside.css",
        "/_tto/themes/keepsake/..%2f..%2foutside.css",
        "/_tto/themes/keepsake/%2e%2e/%2e%2e/outside.css",
        "/_tto/themes/keepsake/.secret",
        "/_tto/themes/..%2f/x",
        "/_tto/themes/nosuchtheme/theme.css",
        "/_tto/themes/Keepsake/theme.css",
        "/_tto/themes/keepsake/nope.css",
        "/_tto/themes/keepsake/img/",
        "/_tto/themes/",
    ],
)
def test_theme_paths_are_jailed(world, path):
    app, _ = world
    r = get(app, path)
    assert r.status_code in (308, 404) and b"OUTSIDE" not in r.data and b"hidden" not in r.data
    if r.status_code == 308:  # a normalising redirect must land on something equally refused
        assert get(app, r.headers["Location"]).status_code == 404


def test_theme_symlink_out_of_the_folder_is_not_served(world):
    import os

    app, tmp = world
    os.symlink(tmp / "outside.css", tmp / "themes" / "keepsake" / "leak.css")
    assert get(app, "/_tto/themes/keepsake/leak.css").status_code == 404


def test_themes_cannot_change_state(world):
    app, _ = world
    assert app.test_client().post("/_tto/themes/keepsake/theme.css").status_code == 405


def test_old_gate_paths_are_gone(world):
    app, _ = world
    c = app.test_client()
    assert c.get("/g/album/index.html").status_code == 404
    assert c.get("/g/album/photo.txt").status_code == 404
