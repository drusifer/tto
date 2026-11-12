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
tags:
  "{UID}":
    gate: album-2026
    label: "Grandma's copy"
  "{UID2}":
    gate: album-2026
"""


def with_tag(tmp_path: Path, tag_block: str) -> str:
    return good(tmp_path) + tag_block


def test_loads_gates_and_tags(tmp_path):
    reg = load_registry(write(tmp_path, good(tmp_path)))
    gate = reg.gates["album-2026"]
    assert gate.root == (tmp_path / "album").resolve()
    assert gate.session_ttl == 7 * 86400
    assert reg.tags[UID].gate == "album-2026"
    assert reg.tags[UID].label == "Grandma's copy"
    assert reg.tags[UID2].label is None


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
    text = with_tag(tmp_path, f'  "{uid}":\n    gate: album-2026\n')
    with pytest.raises(ConfigError, match="tag uid"):
        load_registry(write(tmp_path, text))


@pytest.mark.parametrize("uid", ["04112233445566", "12345678901234"])
def test_unquoted_uid_that_yaml_reads_as_a_number_is_rejected_with_a_hint(tmp_path, uid):
    # YAML turns these into integers or floats; the owner must quote them.
    text = with_tag(tmp_path, f"  {uid}:\n    gate: album-2026\n").replace(
        f'  "{UID2}"', '  "04DEADBEEF0002"'
    )
    with pytest.raises(ConfigError, match="quote"):
        load_registry(write(tmp_path, text))


def test_tag_references_missing_gate(tmp_path):
    text = with_tag(tmp_path, '  "04DEADBEEF0001":\n    gate: ghost\n')
    with pytest.raises(ConfigError, match="ghost"):
        load_registry(write(tmp_path, text))


@pytest.mark.parametrize("value", ["", "yes", "123", "[a]"])
def test_tag_gate_must_be_text(tmp_path, value):
    text = with_tag(tmp_path, f'  "04DEADBEEF0001":\n    gate: {value}\n')
    with pytest.raises(ConfigError):
        load_registry(write(tmp_path, text))


def test_tag_without_gate(tmp_path):
    text = with_tag(tmp_path, '  "04DEADBEEF0001":\n    label: x\n')
    with pytest.raises(ConfigError, match="gate"):
        load_registry(write(tmp_path, text))


def test_label_must_be_text(tmp_path):
    text = with_tag(tmp_path, '  "04DEADBEEF0001":\n    gate: album-2026\n    label: 123\n')
    with pytest.raises(ConfigError, match="label"):
        load_registry(write(tmp_path, text))


def test_duplicate_tag_is_rejected_not_silently_overridden(tmp_path):
    # PyYAML alone keeps the last duplicate; a registry must not.
    text = with_tag(tmp_path, f'  "{UID}":\n    gate: album-2026\n')
    with pytest.raises(ConfigError, match="duplicate"):
        load_registry(write(tmp_path, text))


def test_duplicate_gate_is_rejected(tmp_path):
    text = good(tmp_path).replace("tags:", f"  album-2026:\n    root: {tmp_path}\ntags:", 1)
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
    assert s.replay_db == "replay.db"
    assert s.grace_seconds == 600
    assert s.cookie_secure is True


def test_settings_overrides(tmp_path):
    s = load_settings(env(tmp_path, TTO_REPLAY_DB="/d/r.db", TTO_GRACE_SECONDS="5", TTO_COOKIE_SECURE="0"))
    assert (s.replay_db, s.grace_seconds, s.cookie_secure) == ("/d/r.db", 5, False)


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


@pytest.mark.parametrize("val", ["abc", "-1", ""])
def test_grace_must_be_non_negative_int(tmp_path, val):
    with pytest.raises(ConfigError, match="TTO_GRACE_SECONDS"):
        load_settings(env(tmp_path, TTO_GRACE_SECONDS=val))
