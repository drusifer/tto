from pathlib import Path

import pytest

from tto.config import ConfigError, load_registry, load_settings, parse_ttl

UID = "04AABBCCDDEEFF"
UID2 = "04112233445566"
SECRET = "x" * 32


def write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "gates.yaml"
    path.write_text(text, encoding="utf-8")
    return path


def good(tmp_path: Path) -> str:
    album = tmp_path / "album"
    album.mkdir(exist_ok=True)
    return f"""\
gates:
  album-2026:
    root: {album}
    session_ttl: 7d
    title: "For the grandkids"
    fail_text: "Not quite. Tap again."
    tags:
      "{UID}": "Grandma's copy"
      "{UID2}":
"""


def with_tag(tmp_path: Path, tag_line: str) -> str:
    """The good config plus one more tag line (already indented to sit under the gate's tags)."""
    return good(tmp_path) + tag_line


def two_gates(tmp_path: Path, extra_a: str = "", extra_b: str = "") -> str:
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir(exist_ok=True)
    b.mkdir(exist_ok=True)
    return f"""\
gates:
  one:
    root: {a}
    tags:
      "{UID}": x
{extra_a}  two:
    root: {b}
    tags:
      "{UID2}": y
{extra_b}"""


def test_loads_gate_with_nested_tags(tmp_path):
    reg = load_registry(write(tmp_path, good(tmp_path)))
    gate = reg.gates["album-2026"]
    assert gate.root == (tmp_path / "album").resolve()
    assert gate.session_ttl == 7 * 86400
    assert gate.title == "For the grandkids"
    assert gate.fail_text == "Not quite. Tap again."
    assert gate.theme == "plain"
    assert reg.tags[UID].gate == "album-2026"
    assert reg.tags[UID].label == "Grandma's copy"
    assert reg.tags[UID2].label is None


def test_title_and_fail_text_default(tmp_path):
    (tmp_path / "a").mkdir()
    reg = load_registry(write(tmp_path, f"gates:\n  a:\n    root: {tmp_path / 'a'}\n"))
    gate = reg.gates["a"]
    assert gate.title == "Tap your keepsake to open this"
    assert gate.fail_text is None


def test_gate_with_no_tags_is_allowed_and_opens_for_nobody(tmp_path):
    (tmp_path / "a").mkdir()
    for body in ("", "    tags:\n", "    tags: {}\n"):
        reg = load_registry(write(tmp_path, f"gates:\n  a:\n    root: {tmp_path / 'a'}\n{body}"))
        assert "a" in reg.gates and reg.tags == {}


def test_same_tag_in_two_gates_names_the_tag_and_both_gates(tmp_path):
    text = two_gates(tmp_path, extra_b=f'      "{UID}": z\n')
    with pytest.raises(ConfigError) as exc:
        load_registry(write(tmp_path, text))
    msg = str(exc.value)
    assert UID in msg and "'one'" in msg and "'two'" in msg


def test_old_top_level_tags_section_is_rejected_with_a_hint(tmp_path):
    text = good(tmp_path) + f'tags:\n  "{UID}":\n    gate: album-2026\n'
    with pytest.raises(ConfigError, match="tags.*under"):
        load_registry(write(tmp_path, text))


def test_unknown_gate_key_is_rejected(tmp_path):
    (tmp_path / "a").mkdir()
    with pytest.raises(ConfigError, match="gates.a.*colour"):
        load_registry(write(tmp_path, f"gates:\n  a:\n    root: {tmp_path / 'a'}\n    colour: red\n"))


@pytest.mark.parametrize("key,limit", [("title", 120), ("fail_text", 200)])
def test_text_limits(tmp_path, key, limit):
    (tmp_path / "a").mkdir()
    base = f"gates:\n  a:\n    root: {tmp_path / 'a'}\n"
    load_registry(write(tmp_path, base + f'    {key}: "{"x" * limit}"\n'))
    with pytest.raises(ConfigError, match=f"gates.a.{key}"):
        load_registry(write(tmp_path, base + f'    {key}: "{"x" * (limit + 1)}"\n'))


@pytest.mark.parametrize("key", ["title", "fail_text", "theme"])
@pytest.mark.parametrize("value", ["123", "true", "[a]", '""'])
def test_text_options_must_be_non_empty_text(tmp_path, key, value):
    (tmp_path / "a").mkdir()
    with pytest.raises(ConfigError, match=f"gates.a.{key}"):
        load_registry(write(tmp_path, f"gates:\n  a:\n    root: {tmp_path / 'a'}\n    {key}: {value}\n"))


def make_theme(base: Path, name: str, css: str = "/* t */") -> Path:
    d = base / name
    d.mkdir(parents=True)
    (d / "theme.css").write_text(css)
    return d


def test_theme_found_in_the_configured_themes_dir(tmp_path):
    (tmp_path / "a").mkdir()
    themes = tmp_path / "themes"
    want = make_theme(themes, "keepsake")
    text = f"gates:\n  a:\n    root: {tmp_path / 'a'}\n    theme: keepsake\n"
    reg = load_registry(write(tmp_path, text), themes_dir=themes)
    assert reg.gates["a"].theme == "keepsake"
    assert reg.gates["a"].theme_dir == want.resolve()


def test_packaged_plain_theme_is_the_default(tmp_path):
    (tmp_path / "a").mkdir()
    reg = load_registry(write(tmp_path, f"gates:\n  a:\n    root: {tmp_path / 'a'}\n"))
    assert (reg.gates["a"].theme_dir / "theme.css").is_file()


def test_configured_themes_dir_wins_over_packaged(tmp_path):
    (tmp_path / "a").mkdir()
    themes = tmp_path / "themes"
    mine = make_theme(themes, "plain", "/* mine */")
    reg = load_registry(write(tmp_path, f"gates:\n  a:\n    root: {tmp_path / 'a'}\n"), themes_dir=themes)
    assert reg.gates["a"].theme_dir == mine.resolve()


def test_missing_theme_names_the_theme(tmp_path):
    (tmp_path / "a").mkdir()
    text = f"gates:\n  a:\n    root: {tmp_path / 'a'}\n    theme: ghost\n"
    with pytest.raises(ConfigError, match="theme.*ghost"):
        load_registry(write(tmp_path, text))


def test_theme_folder_without_stylesheet_is_rejected(tmp_path):
    (tmp_path / "a").mkdir()
    themes = tmp_path / "themes"
    (themes / "empty").mkdir(parents=True)
    text = f"gates:\n  a:\n    root: {tmp_path / 'a'}\n    theme: empty\n"
    with pytest.raises(ConfigError, match="theme.css"):
        load_registry(write(tmp_path, text), themes_dir=themes)


@pytest.mark.parametrize("name", ["../x", "a/b", "A", "a_b", ".hidden", "x" * 41])
def test_theme_name_cannot_escape_the_themes_folder(tmp_path, name):
    (tmp_path / "a").mkdir()
    text = f'gates:\n  a:\n    root: {tmp_path / "a"}\n    theme: "{name}"\n'
    with pytest.raises(ConfigError, match="theme"):
        load_registry(write(tmp_path, text))


def test_several_gates_can_share_a_theme(tmp_path):
    themes = tmp_path / "themes"
    make_theme(themes, "shared")
    text = two_gates(tmp_path, extra_a="    theme: shared\n", extra_b="    theme: shared\n")
    reg = load_registry(write(tmp_path, text), themes_dir=themes)
    assert reg.gates["one"].theme_dir == reg.gates["two"].theme_dir


def test_default_ttl_is_30_days(tmp_path):
    (tmp_path / "a").mkdir()
    reg = load_registry(write(tmp_path, f"gates:\n  a:\n    root: {tmp_path / 'a'}\n"))
    assert reg.gates["a"].session_ttl == 30 * 86400


def test_empty_file_is_an_empty_registry(tmp_path):
    reg = load_registry(write(tmp_path, ""))
    assert reg.gates == {} and reg.tags == {}


@pytest.mark.parametrize(
    ("text", "seconds"),
    [("90s", 90), ("5m", 300), ("2h", 7200), ("30d", 2592000)],
)
def test_parse_ttl(text, seconds):
    assert parse_ttl(text) == seconds


@pytest.mark.parametrize("bad", ["", "30", "d", "0d", "-1d", "1w", "1.5d", "abc", "99999d", 30, None, True])
def test_parse_ttl_rejects(bad):
    with pytest.raises(ConfigError):
        parse_ttl(bad)


def test_unquoted_number_as_session_ttl_is_rejected(tmp_path):
    (tmp_path / "a").mkdir()
    text = f"gates:\n  a:\n    root: {tmp_path / 'a'}\n    session_ttl: 30\n"
    with pytest.raises(ConfigError, match="session_ttl"):
        load_registry(write(tmp_path, text))


def test_malformed_yaml_names_the_file(tmp_path):
    with pytest.raises(ConfigError, match="gates.yaml"):
        load_registry(write(tmp_path, "gates: [unclosed\n"))


def test_top_level_must_be_a_mapping(tmp_path):
    with pytest.raises(ConfigError, match="mapping"):
        load_registry(write(tmp_path, "- just\n- a list\n"))


def test_unknown_python_tags_are_refused(tmp_path):
    with pytest.raises(ConfigError, match="gates.yaml"):
        load_registry(write(tmp_path, 'gates: !!python/object/apply:os.system ["echo hi"]\n'))


def test_missing_file(tmp_path):
    with pytest.raises(ConfigError, match="not found"):
        load_registry(tmp_path / "nope.yaml")


@pytest.mark.parametrize("name", ["Album", "a_b", "a b", "", "x" * 41, "../x", "a.b"])
def test_bad_gate_name(tmp_path, name):
    (tmp_path / "a").mkdir()
    text = f'gates:\n  "{name}":\n    root: {tmp_path / "a"}\n'
    with pytest.raises(ConfigError, match="gate name"):
        load_registry(write(tmp_path, text))


def test_numeric_gate_name_is_text_not_a_number(tmp_path):
    (tmp_path / "a").mkdir()
    reg = load_registry(write(tmp_path, f"gates:\n  '2026':\n    root: {tmp_path / 'a'}\n"))
    assert "2026" in reg.gates
    with pytest.raises(ConfigError, match="gate name"):
        load_registry(write(tmp_path, f"gates:\n  2026:\n    root: {tmp_path / 'a'}\n"))


def test_missing_root_key(tmp_path):
    with pytest.raises(ConfigError, match="gates.a.root"):
        load_registry(write(tmp_path, "gates:\n  a: {}\n"))


def test_root_must_exist_and_be_directory(tmp_path):
    with pytest.raises(ConfigError, match="does not exist"):
        load_registry(write(tmp_path, f"gates:\n  a:\n    root: {tmp_path / 'nope'}\n"))
    afile = tmp_path / "f"
    afile.write_text("x")
    with pytest.raises(ConfigError, match="not a directory"):
        load_registry(write(tmp_path, f"gates:\n  a:\n    root: {afile}\n"))


def test_root_must_be_absolute(tmp_path):
    with pytest.raises(ConfigError, match="absolute"):
        load_registry(write(tmp_path, "gates:\n  a:\n    root: relative/dir\n"))


@pytest.mark.parametrize("uid", ["04aabbccddeeff", "04AABB", "ZZAABBCCDDEEFF", "04AABBCCDDEEFF00"])
def test_bad_tag_uid(tmp_path, uid):
    text = with_tag(tmp_path, f'      "{uid}": x\n')
    with pytest.raises(ConfigError, match="tag uid"):
        load_registry(write(tmp_path, text))


@pytest.mark.parametrize("uid", ["04112233445566", "12345678901234"])
def test_unquoted_uid_that_yaml_reads_as_a_number_is_rejected_with_a_hint(tmp_path, uid):
    # YAML turns these into integers or floats; the owner must quote them.
    text = with_tag(tmp_path, f"      {uid}: x\n")
    with pytest.raises(ConfigError, match="quote"):
        load_registry(write(tmp_path, text))


def test_old_style_tag_table_is_explained(tmp_path):
    text = with_tag(tmp_path, '      "04DEADBEEF0001":\n        gate: album-2026\n')
    with pytest.raises(ConfigError, match="04DEADBEEF0001.*text"):
        load_registry(write(tmp_path, text))


@pytest.mark.parametrize("value", ["123", "true", "[a]"])
def test_label_must_be_text(tmp_path, value):
    text = with_tag(tmp_path, f'      "04DEADBEEF0001": {value}\n')
    with pytest.raises(ConfigError, match="04DEADBEEF0001"):
        load_registry(write(tmp_path, text))


def test_label_length_is_limited(tmp_path):
    with pytest.raises(ConfigError, match="label"):
        load_registry(write(tmp_path, with_tag(tmp_path, f'      "04DEADBEEF0001": "{"x" * 121}"\n')))


def test_tags_must_be_a_mapping(tmp_path):
    (tmp_path / "a").mkdir()
    text = f'gates:\n  a:\n    root: {tmp_path / "a"}\n    tags:\n      - "{UID}"\n'
    with pytest.raises(ConfigError, match="gates.a.tags"):
        load_registry(write(tmp_path, text))


def test_duplicate_tag_in_one_gate_is_rejected_not_silently_overridden(tmp_path):
    # PyYAML alone keeps the last duplicate; a registry must not.
    text = with_tag(tmp_path, f'      "{UID}": again\n')
    with pytest.raises(ConfigError, match="duplicate"):
        load_registry(write(tmp_path, text))


def test_duplicate_gate_is_rejected(tmp_path):
    text = good(tmp_path) + f"  album-2026:\n    root: {tmp_path}\n"
    with pytest.raises(ConfigError, match="duplicate"):
        load_registry(write(tmp_path, text))


def test_error_names_the_problem(tmp_path):
    with pytest.raises(ConfigError) as exc:
        load_registry(write(tmp_path, "gates:\n  a: {}\n"))
    assert "gates.a" in str(exc.value)


def env(tmp_path, **extra):
    base = {
        "TTO_CONFIG": str(tmp_path / "gates.yaml"),
        "TTO_SESSION_SECRET": SECRET,
        "TTO_TAG_VALIDATOR_URL": "http://validator:8080",
    }
    base.update(extra)
    return base


def test_settings_defaults(tmp_path):
    s = load_settings(env(tmp_path))
    assert s.config_path == tmp_path / "gates.yaml"
    assert s.validator_url == "http://validator:8080"
    assert s.dev_fake_validator is False
    assert s.cookie_secure is True


def test_settings_overrides(tmp_path):
    s = load_settings(env(tmp_path, TTO_COOKIE_SECURE="0"))
    assert s.cookie_secure is False


def test_the_removed_replay_db_setting_is_an_error_not_ignored(tmp_path):
    with pytest.raises(ConfigError, match="TTO_REPLAY_DB: removed"):
        load_settings(env(tmp_path, TTO_REPLAY_DB="/d/r.db"))


@pytest.mark.parametrize("missing", ["TTO_CONFIG", "TTO_SESSION_SECRET"])
def test_settings_required(tmp_path, missing):
    e = env(tmp_path)
    del e[missing]
    with pytest.raises(ConfigError, match=missing):
        load_settings(e)


def test_secret_must_be_at_least_32_chars(tmp_path):
    with pytest.raises(ConfigError, match="TTO_SESSION_SECRET"):
        load_settings(env(tmp_path, TTO_SESSION_SECRET="short"))


def test_secret_value_never_appears_in_errors(tmp_path):
    with pytest.raises(ConfigError) as exc:
        load_settings(env(tmp_path, TTO_SESSION_SECRET="hunter2"))
    assert "hunter2" not in str(exc.value)


def test_validator_url_required_unless_dev(tmp_path):
    e = env(tmp_path)
    del e["TTO_TAG_VALIDATOR_URL"]
    with pytest.raises(ConfigError, match="TTO_TAG_VALIDATOR_URL"):
        load_settings(e)
    s = load_settings({**e, "TTO_DEV_FAKE_VALIDATOR": "1"})
    assert s.dev_fake_validator is True and s.validator_url is None


def test_dev_stand_in_and_real_url_together_is_an_error(tmp_path):
    with pytest.raises(ConfigError, match="TTO_DEV_FAKE_VALIDATOR"):
        load_settings(env(tmp_path, TTO_DEV_FAKE_VALIDATOR="1"))


def test_dev_flag_only_enabled_by_exact_1(tmp_path):
    e = env(tmp_path, TTO_DEV_FAKE_VALIDATOR="true")
    s = load_settings(e)
    assert s.dev_fake_validator is False


def test_validator_url_must_be_http(tmp_path):
    with pytest.raises(ConfigError, match="TTO_TAG_VALIDATOR_URL"):
        load_settings(env(tmp_path, TTO_TAG_VALIDATOR_URL="file:///etc/passwd"))


def test_themes_dir_setting(tmp_path):
    assert load_settings(env(tmp_path)).themes_dir is None
    d = tmp_path / "themes"
    d.mkdir()
    assert load_settings(env(tmp_path, TTO_THEMES_DIR=str(d))).themes_dir == d


def test_themes_dir_must_exist(tmp_path):
    with pytest.raises(ConfigError, match="TTO_THEMES_DIR"):
        load_settings(env(tmp_path, TTO_THEMES_DIR=str(tmp_path / "nope")))


@pytest.mark.parametrize("val", ["0", "600", "abc", ""])
def test_removed_grace_setting_is_refused_not_silently_ignored(tmp_path, val):
    with pytest.raises(ConfigError, match="TTO_GRACE_SECONDS.*single use"):
        load_settings(env(tmp_path, TTO_GRACE_SECONDS=val))
