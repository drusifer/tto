"""Theme contract: packaged themes stay inside their folder, and docs/THEMES.md matches the code."""

import re
from pathlib import Path

import pytest

from tto.config import PACKAGED_THEMES

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "src" / "tto" / "web"
THEMES_DOC = (ROOT / "docs" / "THEMES.md").read_text(encoding="utf-8")
BASE_CSS = (WEB / "base.css").read_text(encoding="utf-8")
GATE_JS = (WEB / "gate.js").read_text(encoding="utf-8")
SHELL_PY = (ROOT / "src" / "tto" / "pages.py").read_text(encoding="utf-8")

THEMES = sorted(p for p in PACKAGED_THEMES.iterdir() if p.is_dir())
HOOKS = [
    "gate-stage",
    "gate-scene",
    "gate-tile",
    "gate-target",
    "gate-title",
    "gate-status",
    "gate-content",
    "gate-frame",
]


def test_there_are_at_least_two_packaged_themes():
    assert {p.name for p in THEMES} >= {"plain", "keepsake"}


@pytest.mark.parametrize("theme", THEMES, ids=lambda p: p.name)
def test_theme_has_a_stylesheet_and_stays_inside_its_folder(theme):
    css = (theme / "theme.css").read_text(encoding="utf-8")
    assert "@import" not in css
    assert not re.search(r"(https?:)?//", css.replace("/*", " ").replace("*/", " ")), "foreign URL in theme"
    assert "expression(" not in css and "javascript:" not in css.lower()
    for ref in re.findall(r"url\(\s*['\"]?([^'\")\s]+)", css):
        assert not ref.startswith(("/", "data:")) or ref.startswith("data:image/"), ref
        assert ".." not in ref, ref
        if not ref.startswith("data:"):
            assert (theme / ref).is_file(), f"{theme.name}: {ref} is not in the theme folder"


@pytest.mark.parametrize("theme", THEMES, ids=lambda p: p.name)
def test_theme_files_are_small_static_assets(theme):
    for path in theme.rglob("*"):
        if path.is_file():
            assert path.stat().st_size < 200_000, path
            assert path.suffix.lower() in {
                ".css",
                ".svg",
                ".png",
                ".jpg",
                ".jpeg",
                ".webp",
                ".woff2",
                ".txt",
                ".md",
            }, path


def test_keepsake_theme_restyles_every_part_and_the_main_states():
    css = (PACKAGED_THEMES / "keepsake" / "theme.css").read_text(encoding="utf-8")
    for hook in ("gate-scene", "gate-tile", "gate-target", "gate-title", "gate-status", "gate-content"):
        assert f".{hook}" in css, hook
    for state in ("inactive", "validating", "active", "opening", "open", "failed", "unavailable"):
        assert f'data-state="{state}"' in css, state
    assert "--tto-fail-color" in css


@pytest.mark.parametrize("hook", HOOKS)
def test_every_hook_is_in_the_shell_and_documented(hook):
    assert f'class="{hook}"' in SHELL_PY
    assert f"`.{hook}`" in THEMES_DOC


def test_every_state_the_script_sets_is_documented():
    states = set(re.findall(r'setState\("([a-z]+)"', GATE_JS))
    assert states >= {"inactive", "validating", "active", "opening", "open", "failed", "unavailable"}
    for state in states:
        assert f"`{state}`" in THEMES_DOC, state


def test_every_custom_property_in_base_css_is_documented():
    declared = set(re.findall(r"(--tto-[a-z-]+)\s*:", BASE_CSS))
    assert declared
    for name in declared:
        assert f"`{name}`" in THEMES_DOC, name


def test_the_guide_states_the_rules_that_the_policy_enforces():
    for phrase in ("theme.css", "its own folder", "TTO_THEMES_DIR", "prefers-reduced-motion"):
        assert phrase in THEMES_DOC, phrase
