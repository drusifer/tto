"""The gate page in a real browser: every state, the animation hooks, the keyboard, reduced motion.

Stories: STORY-TTO-9 (states), STORY-TTO-12 (access), STORY-TTO-11 AC 3 (the content frame).
"""

from __future__ import annotations

import re

from playwright.sync_api import expect

from .conftest import FAIL_TEXT

RED = "rgb(198, 40, 40)"
DEFAULT_TITLE = "For the grandkids"


def state(page):
    return page.locator("html").get_attribute("data-state")


def wait_state(page, name, timeout=8000):
    expect(page.locator("html")).to_have_attribute("data-state", name, timeout=timeout)


def scene_filter(page):
    return page.eval_on_selector(".gate-scene", "e => getComputedStyle(e).filter")


# ---- start state --------------------------------------------------------------------------------


def test_a_visit_without_a_tap_stays_in_the_grayscale_start_state(site, page):
    page.goto(site.url())
    wait_state(page, "inactive")
    assert scene_filter(page) == "grayscale(1)"
    target = page.locator(".gate-target")
    expect(target).to_have_attribute("aria-disabled", "true")
    expect(page.locator(".gate-title")).to_have_text(DEFAULT_TITLE)
    expect(page.locator(".gate-tile")).to_be_visible()


def test_the_gated_content_is_not_requested_before_the_target_is_opened(site, page):
    requested = []
    page.on("request", lambda r: requested.append(r.url))
    page.goto(site.link())
    wait_state(page, "active")
    assert not [u for u in requested if "/content/" in u], requested
    expect(page.locator(".gate-frame")).not_to_have_attribute("src", re.compile(".+"))


def test_activating_the_inactive_target_shows_a_hint_and_nothing_else(site, page):
    page.goto(site.url())
    wait_state(page, "inactive")
    # force: Playwright treats aria-disabled as disabled and would wait forever; a real finger can press it.
    page.locator(".gate-target").click(force=True)
    expect(page.locator(".gate-status")).to_contain_text("Tap your keepsake")
    assert state(page) == "inactive"
    expect(page.locator(".gate-frame")).not_to_have_attribute("src", re.compile(".+"))


# ---- a valid tap ------------------------------------------------------------------------------


def test_a_valid_tap_fades_to_color_and_activates_the_target(site, page):
    page.goto(site.link())
    wait_state(page, "active")
    page.wait_for_function(
        "() => getComputedStyle(document.querySelector('.gate-scene')).filter === 'grayscale(0)'",
        timeout=5000,
    )
    expect(page.locator(".gate-target")).to_have_attribute("aria-disabled", "false")
    expect(page.locator(".gate-status")).to_contain_text("Unlocked")


def test_the_tap_parameters_leave_the_address_bar(site, page):
    page.goto(site.link())
    wait_state(page, "active")
    assert page.url == site.url()
    assert "uid" not in page.url and "cmac" not in page.url


def test_clicking_the_target_opens_the_gift_in_the_frame(site, page):
    page.goto(site.link())
    wait_state(page, "active")
    page.locator(".gate-target").click()
    wait_state(page, "open")
    frame = page.frame_locator(".gate-frame")
    expect(frame.locator("#h")).to_have_text("Demo album")
    # The sandboxed frame loads its own stylesheet and image with the session cookie (spike S1).
    expect(frame.locator("#h")).to_have_css("color", "rgb(1, 2, 3)")
    assert frame.locator("#img").evaluate("e => e.naturalWidth") == 40
    expect(page.locator(".gate-content")).to_be_visible()


def test_links_inside_the_gift_work(site, page):
    page.goto(site.link())
    wait_state(page, "active")
    page.locator(".gate-target").click()
    wait_state(page, "open")
    page.frame_locator(".gate-frame").locator("#next").click()
    expect(page.frame_locator(".gate-frame").locator("h1")).to_have_text("Trip page")


def test_reloading_keeps_the_gate_open_to_color_without_another_tap(site, page):
    page.goto(site.link())
    wait_state(page, "active")
    page.reload()
    wait_state(page, "active")
    page.locator(".gate-target").click()
    wait_state(page, "open")


def test_the_same_tap_link_cannot_be_used_twice(site, page, new_context):
    link = site.link()
    page.goto(link)
    wait_state(page, "active")
    other = new_context()  # another visitor with the copied link
    other.goto(link)
    expect(other.locator(".gate-title")).to_have_text(FAIL_TEXT)
    assert state(other) == "failed"


def test_a_session_for_one_gate_does_not_open_another(site, page):
    page.goto(site.link())
    wait_state(page, "active")
    page.goto(site.url("quiet"))
    wait_state(page, "inactive")
    assert scene_filter(page) == "grayscale(1)"


# ---- a bad tap ------------------------------------------------------------------------------------


def test_a_bad_tap_shows_red_failure_text_then_returns_to_the_start(site, page):
    page.goto(site.altered())
    wait_state(page, "failed")
    title = page.locator(".gate-title")
    expect(title).to_have_text(FAIL_TEXT)
    expect(title).to_have_css("color", RED)  # waits out the color transition
    expect(page.locator(".gate-status")).to_contain_text("didn")  # failure also in plain words
    assert scene_filter(page) == "grayscale(1)"  # stays gray
    wait_state(page, "inactive")
    expect(title).to_have_text(DEFAULT_TITLE)
    assert scene_filter(page) == "grayscale(1)"
    assert page.url == site.url()  # the bad tap is gone from the address bar too


def test_a_bad_tap_on_a_gate_without_failure_text_still_says_so_in_words(site, page):
    page.goto(site.altered("quiet"))
    wait_state(page, "failed")
    expect(page.locator(".gate-title")).to_have_text("Tap your keepsake to open this")
    expect(page.locator(".gate-status")).to_contain_text("didn")
    wait_state(page, "inactive")


def test_a_tag_from_another_gate_is_refused_in_the_same_way(site, page):
    from .conftest import UID_2

    page.goto(site.link("album", uid=UID_2))
    wait_state(page, "failed")
    expect(page.locator(".gate-title")).to_have_text(FAIL_TEXT)


# ---- the tag check is down -------------------------------------------------------------------------


def test_when_the_tag_check_is_down_the_page_asks_for_a_new_tap_and_drops_the_old_one(site, page):
    """A timeout may have used the counter, so the same tap is never resent; the visitor taps again."""
    site.validator.verdict = "unavailable"
    page.goto(site.link())
    wait_state(page, "unavailable")
    expect(page.locator(".gate-status")).to_contain_text("Tap it again")
    assert page.locator(".gate-title").inner_text() != FAIL_TEXT  # neutral, not the failure text
    wait_state(page, "inactive")
    assert "cmac=" not in page.url  # a reload cannot resend the old tap
    site.validator.verdict = "valid"
    page.goto(site.link())  # a new tap: a new counter
    wait_state(page, "active")


# ---- access ---------------------------------------------------------------------------------------


def test_the_target_works_from_the_keyboard_and_shows_focus(site, page):
    page.goto(site.link())
    wait_state(page, "active")
    page.keyboard.press("Tab")
    target = page.locator(".gate-target")
    expect(target).to_be_focused()
    outline = target.evaluate(
        "e => getComputedStyle(e).outlineStyle + ' ' + getComputedStyle(e).outlineWidth"
    )
    assert outline.startswith("solid") and not outline.endswith(" 0px")
    page.keyboard.press("Enter")
    wait_state(page, "open")


def test_the_inactive_target_is_still_reachable_and_explains_itself(site, page):
    page.goto(site.url())
    wait_state(page, "inactive")
    page.keyboard.press("Tab")
    expect(page.locator(".gate-target")).to_be_focused()
    page.keyboard.press("Space")
    expect(page.locator(".gate-status")).to_contain_text("Tap your keepsake")


def test_the_status_line_is_a_polite_live_region_that_reports_each_step(site, page):
    page.goto(site.link())
    status = page.locator(".gate-status")
    expect(status).to_have_attribute("role", "status")
    wait_state(page, "active")
    expect(status).to_contain_text("Unlocked")
    page.locator(".gate-target").click()
    wait_state(page, "open")
    expect(status).to_contain_text("open")


def test_reduced_motion_changes_state_without_long_animations(site, new_context):
    page = new_context(reduced_motion="reduce", viewport={"width": 900, "height": 700})
    page.goto(site.link())
    wait_state(page, "active")
    duration = page.eval_on_selector(".gate-scene", "e => getComputedStyle(e).transitionDuration")
    assert all(float(part.strip().rstrip("s")) <= 0.05 for part in duration.split(",")), duration
    page.locator(".gate-target").click()
    wait_state(page, "open", timeout=3000)


def test_reduced_motion_failure_still_shows_the_words_and_returns(site, new_context):
    page = new_context(reduced_motion="reduce", viewport={"width": 900, "height": 700})
    page.goto(site.altered())
    wait_state(page, "failed")
    expect(page.locator(".gate-title")).to_have_text(FAIL_TEXT)
    expect(page.locator(".gate-title")).to_be_visible()
    wait_state(page, "inactive", timeout=10000)


def test_without_scripting_the_page_says_it_needs_it(site, new_context):
    page = new_context(java_script_enabled=False)
    page.goto(site.url())
    expect(page.locator(".gate-noscript")).to_be_visible()
    expect(page.locator(".gate-noscript")).to_contain_text("JavaScript")


def test_the_page_makes_no_requests_to_other_sites(site, page):
    hosts = set()
    page.on("request", lambda r: hosts.add(re.sub(r"^(https?://[^/]+).*", r"\1", r.url)))
    page.goto(site.link())
    wait_state(page, "active")
    page.locator(".gate-target").click()
    wait_state(page, "open")
    assert hosts == {site.base}, hosts


KNOWN_CONSOLE_NOISE = (
    "can escape its sandboxing",  # deliberate: allow-scripts + allow-same-origin, decision S1 (ADR-0004)
    "Failed to load resource",  # the 401 a refused tap legitimately gets
)


def _watch(page, problems):
    page.on("pageerror", lambda e: problems.append(str(e)))
    page.on(
        "console",
        lambda m: (
            problems.append(m.text)
            if m.type in ("error", "warning") and not any(n in m.text for n in KNOWN_CONSOLE_NOISE)
            else None
        ),
    )


def test_the_page_logs_no_script_errors_or_csp_violations(site, page, new_context):
    problems = []
    _watch(page, problems)
    page.goto(site.link())
    wait_state(page, "active")
    page.locator(".gate-target").click()
    wait_state(page, "open")
    visitor = new_context()  # a visitor holding a session never reaches the failure path
    _watch(visitor, problems)
    visitor.goto(site.altered())
    wait_state(visitor, "failed")
    assert problems == [], problems
