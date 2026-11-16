"""The `make demo` app, walked through in a real browser for both themes (STORY-TTO-13).

Set TTO_E2E_SHOTS=<folder> to also save a screenshot of each state for each theme.
"""

from __future__ import annotations

import os
import threading
from pathlib import Path

import pytest
from playwright.sync_api import expect
from werkzeug.serving import make_server

from tto import cli

GATES = {
    "album": {
        "theme": "plain",
        "title": "For the grandkids",
        "fail": "Not quite. Tap again.",
        "gift": "Demo album",
    },
    "postcard": {
        "theme": "keepsake",
        "title": "A postcard for you",
        "fail": "That isn’t the right keepsake.",
        "gift": "A postcard for you",
    },
}


@pytest.fixture
def demo(tmp_path):
    app, links = cli.build_demo(tmp_path / ".demo")
    server = make_server("127.0.0.1", 0, app, threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}", links
    server.shutdown()


def shot(page, gate, name):
    folder = os.environ.get("TTO_E2E_SHOTS")
    if folder:
        Path(folder).mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(Path(folder) / f"{gate}-{name}.png"))


def state(page, name, timeout=8000):
    expect(page.locator("html")).to_have_attribute("data-state", name, timeout=timeout)


@pytest.mark.parametrize("gate", list(GATES))
def test_a_valid_demo_link_walks_start_color_open(demo, page, gate):
    base, links = demo
    spec = GATES[gate]
    page.goto(f"{base}/g/{gate}")
    state(page, "inactive")
    expect(page.locator(".gate-title")).to_have_text(spec["title"])
    expect(page.locator("link[href$='theme.css']")).to_have_attribute(
        "href", f"/_tto/themes/{spec['theme']}/theme.css"
    )
    page.wait_for_timeout(300)
    shot(page, gate, "1-start-gray")

    page.goto(base + links[gate].valid)
    state(page, "active")
    page.wait_for_function(
        "() => getComputedStyle(document.querySelector('.gate-scene')).filter === 'grayscale(0)'",
        timeout=6000,
    )
    page.wait_for_timeout(300)
    shot(page, gate, "2-active-color")

    # force: the keepsake seal pulses forever, and Playwright waits for a still element before clicking.
    page.locator(".gate-target").click(force=True)
    state(page, "open")
    expect(page.frame_locator(".gate-frame").locator("h1")).to_contain_text(spec["gift"])
    page.wait_for_timeout(300)
    shot(page, gate, "3-open")


@pytest.mark.parametrize("gate", list(GATES))
def test_an_altered_demo_link_fails_with_its_own_text_then_resets(demo, page, gate):
    base, links = demo
    page.goto(base + links[gate].altered)
    state(page, "failed")
    expect(page.locator(".gate-title")).to_have_text(GATES[gate]["fail"])
    page.wait_for_timeout(500)
    shot(page, gate, "4-failed")
    state(page, "inactive")


@pytest.mark.parametrize("gate", list(GATES))
def test_the_page_fits_a_phone_screen_in_every_state(demo, new_context, gate):
    base, links = demo
    page = new_context(viewport={"width": 360, "height": 640}, has_touch=True, is_mobile=True)

    def fits():
        overflow = page.evaluate(
            "document.documentElement.scrollWidth - document.documentElement.clientWidth"
        )
        assert overflow <= 0, f"horizontal scroll of {overflow}px"
        box = page.locator(".gate-target").bounding_box()
        assert box and box["x"] >= 0 and box["x"] + box["width"] <= 360 and box["y"] + box["height"] <= 640

    page.goto(f"{base}/g/{gate}")
    state(page, "inactive")
    fits()
    shot(page, gate, "5-phone-start")
    page.goto(base + links[gate].valid)
    state(page, "active")
    fits()
    page.wait_for_function(
        "() => getComputedStyle(document.querySelector('.gate-scene')).filter === 'grayscale(0)'",
        timeout=6000,
    )
    shot(page, gate, "6-phone-active")
    page.locator(".gate-target").tap(force=True)
    state(page, "open")
    expect(page.frame_locator(".gate-frame").locator("h1")).to_be_visible()
    shot(page, gate, "7-phone-open")


def test_the_two_themes_really_look_different(demo, page):
    base, _ = demo
    seen = {}
    for gate in GATES:
        page.goto(f"{base}/g/{gate}")
        state(page, "inactive")
        seen[gate] = page.eval_on_selector(
            ".gate-target",
            "e => getComputedStyle(e).borderRadius + '|' + getComputedStyle(e).backgroundImage",
        )
    assert seen["album"] != seen["postcard"], seen
