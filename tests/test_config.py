from pathlib import Path

import pytest

from tto.config import ConfigError, load_registry, load_settings, parse_ttl

UID = "04AABBCCDDEEFF"
UID2 = "04112233445566"
SECRET = "x" * 32


def write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "gates.toml"
    path.write_text(text, encoding="utf-8")
    return path


def good(tmp_path: Path) -> str:
    album = tmp_path / "album"
    album.mkdir(exist_ok=True)
    return f"""
[gates.album-2026]
root = "{album}"
session_ttl = "7d"

[tags."{UID}"]
gate = "album-2026"
label = "Grandma's copy"

[tags."{UID2}"]
gate = "album-2026"
"""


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
    reg = load_registry(write(tmp_path, f'[gates.a]\nroot = "{tmp_path / "a"}"\n'))
    assert reg.gates["a"].session_ttl == 30 * 86400


@pytest.mark.parametrize(
    ("text", "seconds"),
    [("90s", 90), ("5m", 300), ("2h", 7200), ("30d", 2592000)],
)
def test_parse_ttl(text, seconds):
    assert parse_ttl(text) == seconds


@pytest.mark.parametrize("bad", ["", "30", "d", "0d", "-1d", "1w", "1.5d", "abc", "99999d"])
def test_parse_ttl_rejects(bad):
    with pytest.raises(ConfigError):
        parse_ttl(bad)


def test_malformed_toml(tmp_path):
    with pytest.raises(ConfigError, match="gates.toml"):
        load_registry(write(tmp_path, "[gates.a\n"))


def test_missing_file(tmp_path):
    with pytest.raises(ConfigError, match="not found"):
        load_registry(tmp_path / "nope.toml")


@pytest.mark.parametrize("name", ["Album", "a_b", "a b", "", "x" * 41, "../x", "a.b"])
def test_bad_gate_name(tmp_path, name):
    (tmp_path / "a").mkdir()
    text = f'[gates."{name}"]\nroot = "{tmp_path / "a"}"\n'
    with pytest.raises(ConfigError, match="gate name"):
        load_registry(write(tmp_path, text))


def test_missing_root_key(tmp_path):
    with pytest.raises(ConfigError, match="root"):
        load_registry(write(tmp_path, "[gates.a]\n"))


def test_root_must_exist_and_be_directory(tmp_path):
    with pytest.raises(ConfigError, match="does not exist"):
        load_registry(write(tmp_path, f'[gates.a]\nroot = "{tmp_path / "nope"}"\n'))
    afile = tmp_path / "f"
    afile.write_text("x")
    with pytest.raises(ConfigError, match="not a directory"):
        load_registry(write(tmp_path, f'[gates.a]\nroot = "{afile}"\n'))


def test_root_must_be_absolute(tmp_path):
    with pytest.raises(ConfigError, match="absolute"):
        load_registry(write(tmp_path, '[gates.a]\nroot = "relative/dir"\n'))


@pytest.mark.parametrize("uid", ["04aabbccddeeff", "04AABB", "ZZAABBCCDDEEFF", "04AABBCCDDEEFF00"])
def test_bad_tag_uid(tmp_path, uid):
    text = good(tmp_path) + f'\n[tags."{uid}"]\ngate = "album-2026"\n'
    with pytest.raises(ConfigError, match="tag uid"):
        load_registry(write(tmp_path, text))


def test_tag_references_missing_gate(tmp_path):
    text = good(tmp_path) + '\n[tags."04DEADBEEF0001"]\ngate = "ghost"\n'
    with pytest.raises(ConfigError, match="ghost"):
        load_registry(write(tmp_path, text))


def test_tag_without_gate(tmp_path):
    text = good(tmp_path) + '\n[tags."04DEADBEEF0001"]\nlabel = "x"\n'
    with pytest.raises(ConfigError, match="gate"):
        load_registry(write(tmp_path, text))


def test_duplicate_uid_is_rejected_even_with_different_case_keys(tmp_path):
    # TOML itself rejects a repeated key; the loader must surface that as ConfigError.
    text = good(tmp_path) + f'\n[tags."{UID}"]\ngate = "album-2026"\n'
    with pytest.raises(ConfigError):
        load_registry(write(tmp_path, text))


def test_error_names_the_problem_not_the_secret_paths(tmp_path):
    with pytest.raises(ConfigError) as exc:
        load_registry(write(tmp_path, "[gates.a]\n"))
    assert "gates.a" in str(exc.value)


def env(tmp_path, **extra):
    base = {
        "TTO_CONFIG": str(tmp_path / "gates.toml"),
        "TTO_SESSION_SECRET": SECRET,
        "TTO_TAG_VALIDATOR_URL": "http://validator:8080",
    }
    base.update(extra)
    return base


def test_settings_defaults(tmp_path):
    s = load_settings(env(tmp_path))
    assert s.config_path == tmp_path / "gates.toml"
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
