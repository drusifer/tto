"""Shared fixtures for the real-browser tests: the real tto app on a local port, Chromium via Playwright."""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server

from tto.app import create_app
from tto.config import Gate, Registry, Settings, Tag

CMAC = "0011223344556677"
BAD_CMAC = "FFFFFFFFFFFFFFFF"
UID = "04AABBCCDDEEFF"
UID_2 = "04112233445566"
SECRET = "e" * 40
FAIL_TEXT = "Not quite. Tap again."

INDEX = (
    '<!doctype html><title>Demo album</title><link rel="stylesheet" href="style.css">'
    '<h1 id="h">Demo album</h1><img id="img" src="photo.svg" width="40" height="40">'
    '<a id="next" href="trip/">trip</a>'
)
SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="40" height="40"><rect width="40" height="40" fill="red"/></svg>'


class SwitchableValidator:
    """Stands in for the tag-validator service in consume mode; `verdict` can be flipped mid-test."""

    def __init__(self) -> None:
        self.verdict = "valid"
        self.last: dict[str, int] = {}
        self.lock = threading.Lock()

    def ready(self) -> bool:
        return True

    def validate(self, uid: str, counter: int, cmac: str) -> str:
        if self.verdict != "valid":
            return self.verdict
        if cmac != CMAC:
            return "invalid"
        with self.lock:
            if counter <= self.last.get(uid, -1):
                return "replayed"
            self.last[uid] = counter
            return "valid"


@dataclass
class Site:
    base: str
    validator: SwitchableValidator
    _next: list[int] = field(default_factory=lambda: [0])

    def link(self, gate: str = "album", uid: str = UID, cmac: str = CMAC) -> str:
        """A fresh tap link: every call uses a new counter, like a new tap would."""
        self._next[0] += 1
        return f"{self.base}/g/{gate}?uid={uid}&ctr={self._next[0]:X}&cmac={cmac}"

    def altered(self, gate: str = "album") -> str:
        return self.link(gate, cmac=BAD_CMAC)

    def url(self, gate: str = "album") -> str:
        return f"{self.base}/g/{gate}"


@pytest.fixture
def site(tmp_path: Path):
    album = tmp_path / "album"
    (album / "trip").mkdir(parents=True)
    (album / "index.html").write_text(INDEX)
    (album / "style.css").write_text("h1{color:rgb(1,2,3)}")
    (album / "photo.svg").write_text(SVG)
    (album / "trip" / "index.html").write_text("<!doctype html><title>trip</title><h1>Trip page</h1>")
    quiet = tmp_path / "quiet"
    quiet.mkdir()
    (quiet / "index.html").write_text("<!doctype html><h1>Quiet gate</h1>")

    registry = Registry(
        gates={
            "album": Gate("album", album.resolve(), 3600, title="For the grandkids", fail_text=FAIL_TEXT),
            "quiet": Gate("quiet", quiet.resolve(), 3600),  # no failure text
        },
        tags={UID: Tag(UID, "album", None), UID_2: Tag(UID_2, "quiet", None)},
    )
    settings = Settings(tmp_path / "gates.yaml", SECRET, "http://v", False, False)
    validator = SwitchableValidator()
    app = create_app(settings=settings, registry=registry, validator=validator)
    server = make_server("127.0.0.1", 0, app, threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield Site(f"http://127.0.0.1:{server.server_port}", validator)
    server.shutdown()


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except PlaywrightError as exc:
            pytest.fail(f"Chromium is not installed; run 'make install-browser' ({exc})")
        yield b
        b.close()


@pytest.fixture
def page(browser):
    context = browser.new_context(viewport={"width": 900, "height": 700})
    page = context.new_page()
    page.set_default_timeout(8000)
    yield page
    context.close()


@pytest.fixture
def new_context(browser):
    """Make extra isolated visitors (their own cookies); closed at the end of the test."""
    made = []

    def make(**kwargs):
        context = browser.new_context(**kwargs)
        made.append(context)
        page = context.new_page()
        page.set_default_timeout(8000)
        return page

    yield make
    for context in made:
        context.close()
