"""Registry (gates.yaml) and environment settings, validated once at startup.

Every problem raises ConfigError with a message that names the offending key.
Secret values are never included in messages.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import yaml

GATE_NAME = re.compile(r"[a-z0-9-]{1,40}")
TAG_UID = re.compile(r"[0-9A-F]{14}")
_TTL = re.compile(r"([1-9][0-9]*)([smhd])")
_UNIT = {"s": 1, "m": 60, "h": 3600, "d": 86400}
DEFAULT_TTL_SECONDS = 30 * 86400
MAX_TTL_SECONDS = 365 * 86400
MIN_SECRET_CHARS = 32


class ConfigError(Exception):
    """Configuration is invalid; the message says which key and why."""


DEFAULT_TITLE = "Tap your keepsake to open this"
DEFAULT_THEME = "plain"
THEME_NAME = re.compile(r"[a-z0-9-]{1,40}")
THEME_FILE = "theme.css"
PACKAGED_THEMES = Path(__file__).parent / "themes"
MAX_TITLE = 120
MAX_FAIL_TEXT = 200
MAX_LABEL = 120
_GATE_KEYS = {"root", "session_ttl", "title", "fail_text", "theme", "tags"}


@dataclass(frozen=True)
class Gate:
    name: str
    root: Path
    session_ttl: int
    title: str = DEFAULT_TITLE
    fail_text: str | None = None
    theme: str = DEFAULT_THEME
    theme_dir: Path | None = None


@dataclass(frozen=True)
class Tag:
    uid: str
    gate: str
    label: str | None


@dataclass(frozen=True)
class Registry:
    gates: dict[str, Gate]
    tags: dict[str, Tag]


@dataclass(frozen=True)
class Settings:
    config_path: Path
    session_secret: str
    validator_url: str | None
    dev_fake_validator: bool
    replay_db: str
    grace_seconds: int
    cookie_secure: bool
    themes_dir: Path | None = None


def parse_ttl(text: object) -> int:
    match = _TTL.fullmatch(text) if isinstance(text, str) else None
    if match is None:
        raise ConfigError(f"session_ttl {text!r}: use a whole number plus s, m, h or d (for example 30d)")
    seconds = int(match.group(1)) * _UNIT[match.group(2)]
    if seconds > MAX_TTL_SECONDS:
        raise ConfigError(f"session_ttl {text!r}: longer than the 365d maximum")
    return seconds


class _StrictLoader(yaml.SafeLoader):
    """SafeLoader that refuses duplicate keys (PyYAML otherwise keeps the last one silently)."""

    def construct_mapping(self, node, deep=False):  # type: ignore[no-untyped-def]
        seen: set[object] = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=deep)
            try:
                if key in seen:
                    raise yaml.constructor.ConstructorError(
                        None, None, f"duplicate key {key!r}", key_node.start_mark
                    )
                seen.add(key)
            except TypeError:
                pass  # unhashable key; the base class reports it
        return super().construct_mapping(node, deep)


def _table(value: object, where: str) -> dict:
    if not isinstance(value, dict):
        raise ConfigError(f"{where}: must be a mapping")
    return value


def _text(table: dict, key: str, where: str, limit: int) -> str | None:
    if key not in table:
        return None
    value = table[key]
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{where}.{key}: must be non-empty text")
    if len(value) > limit:
        raise ConfigError(f"{where}.{key}: longer than {limit} characters")
    return value


def _theme(name: str, where: str, themes_dir: Path | None) -> Path:
    if not THEME_NAME.fullmatch(name):
        raise ConfigError(f"{where}.theme {name!r}: use 1-40 characters from a-z, 0-9 and '-'")
    searched = ([themes_dir] if themes_dir is not None else []) + [PACKAGED_THEMES]
    for base in searched:
        folder = base / name
        if folder.is_dir():
            if not (folder / THEME_FILE).is_file():
                raise ConfigError(f"{where}.theme {name!r}: {folder} has no {THEME_FILE}")
            return folder.resolve()
    raise ConfigError(
        f"{where}.theme {name!r}: no such theme folder (looked in {', '.join(map(str, searched))})"
    )


def _tags(raw: object, gate: str) -> dict[str, str | None]:
    where = f"gates.{gate}.tags"
    if raw is None:
        return {}
    table = _table(raw, where)
    tags: dict[str, str | None] = {}
    for uid, label in table.items():
        if not isinstance(uid, str):
            raise ConfigError(
                f'{where}: tag {uid!r}: YAML read this as a number; put the uid in quotes ("04AABBCCDDEEFF":)'
            )
        if not TAG_UID.fullmatch(uid):
            raise ConfigError(f"{where}: tag uid {uid!r}: must be 14 upper-case hex characters")
        if label is not None and not isinstance(label, str):
            raise ConfigError(f"{where}.{uid}: the label must be text (or empty), got {type(label).__name__}")
        if label is not None and len(label) > MAX_LABEL:
            raise ConfigError(f"{where}.{uid}: label longer than {MAX_LABEL} characters")
        tags[uid] = label
    return tags


def _gate(name: object, raw: object, themes_dir: Path | None) -> tuple[Gate, dict[str, str | None]]:
    if not isinstance(name, str) or not GATE_NAME.fullmatch(name):
        raise ConfigError(f"gate name {name!r}: use 1-40 characters from a-z, 0-9 and '-'")
    table = _table(raw, f"gates.{name}")
    unknown = sorted(str(k) for k in table.keys() - _GATE_KEYS)
    if unknown:
        raise ConfigError(
            f"gates.{name}: unknown key {unknown[0]!r} (allowed: {', '.join(sorted(_GATE_KEYS))})"
        )
    root = table.get("root")
    if not isinstance(root, str) or not root:
        raise ConfigError(f"gates.{name}.root: required, a folder path")
    root_path = Path(root)
    if not root_path.is_absolute():
        raise ConfigError(f"gates.{name}.root: must be an absolute path")
    if not root_path.exists():
        raise ConfigError(f"gates.{name}.root: {root} does not exist")
    if not root_path.is_dir():
        raise ConfigError(f"gates.{name}.root: {root} is not a directory")
    ttl = parse_ttl(table["session_ttl"]) if "session_ttl" in table else DEFAULT_TTL_SECONDS
    title = _text(table, "title", f"gates.{name}", MAX_TITLE) or DEFAULT_TITLE
    fail_text = _text(table, "fail_text", f"gates.{name}", MAX_FAIL_TEXT)
    theme = _text(table, "theme", f"gates.{name}", 40) or DEFAULT_THEME
    theme_dir = _theme(theme, f"gates.{name}", themes_dir)
    gate = Gate(
        name=name,
        root=root_path.resolve(),
        session_ttl=ttl,
        title=title,
        fail_text=fail_text,
        theme=theme,
        theme_dir=theme_dir,
    )
    return gate, _tags(table.get("tags"), name)


def load_registry(path: Path, themes_dir: Path | None = None) -> Registry:
    path = Path(path)
    try:
        data = yaml.load(path.read_text(encoding="utf-8"), Loader=_StrictLoader)
    except FileNotFoundError:
        raise ConfigError(f"{path}: file not found") from None
    except yaml.YAMLError as exc:
        raise ConfigError(f"{path}: invalid YAML ({exc})") from None
    except (OSError, UnicodeDecodeError) as exc:
        raise ConfigError(f"{path}: cannot be read ({exc.__class__.__name__})") from None

    top = _table({} if data is None else data, "file")
    if "tags" in top:
        raise ConfigError("tags: no top-level tags section; list each tag under its gate (gates.<name>.tags)")
    unknown = sorted(str(k) for k in top.keys() - {"gates"})
    if unknown:
        raise ConfigError(f"file: unknown key {unknown[0]!r} (only 'gates' is allowed)")
    gates_raw = top.get("gates")
    gates: dict[str, Gate] = {}
    tags: dict[str, Tag] = {}
    for name, raw in _table({} if gates_raw is None else gates_raw, "gates").items():
        gate, gate_tags = _gate(name, raw, themes_dir)
        gates[gate.name] = gate
        for uid, label in gate_tags.items():
            if uid in tags:
                raise ConfigError(
                    f"tag {uid} is listed under both gate {tags[uid].gate!r} and gate {gate.name!r}; "
                    "a tag opens exactly one gate"
                )
            tags[uid] = Tag(uid=uid, gate=gate.name, label=label)
    return Registry(gates=gates, tags=tags)


def _int(env: Mapping[str, str], key: str, default: int) -> int:
    if key not in env:
        return default
    text = env[key]
    if not text.isascii() or not text.isdigit():
        raise ConfigError(f"{key}: must be a whole number of 0 or more")
    return int(text)


def load_settings(env: Mapping[str, str]) -> Settings:
    config = env.get("TTO_CONFIG")
    if not config:
        raise ConfigError("TTO_CONFIG: required, the path to gates.yaml")
    secret = env.get("TTO_SESSION_SECRET")
    if not secret:
        raise ConfigError("TTO_SESSION_SECRET: required")
    if len(secret) < MIN_SECRET_CHARS:
        raise ConfigError(f"TTO_SESSION_SECRET: must be at least {MIN_SECRET_CHARS} characters")

    dev = env.get("TTO_DEV_FAKE_VALIDATOR") == "1"
    url = env.get("TTO_TAG_VALIDATOR_URL") or None
    if dev and url:
        raise ConfigError(
            "TTO_DEV_FAKE_VALIDATOR=1 together with TTO_TAG_VALIDATOR_URL: choose one, "
            "the stand-in must never run beside a real validator"
        )
    if not dev and not url:
        raise ConfigError("TTO_TAG_VALIDATOR_URL: required (or TTO_DEV_FAKE_VALIDATOR=1 for local demos)")
    if url and not url.startswith(("http://", "https://")):
        raise ConfigError("TTO_TAG_VALIDATOR_URL: must start with http:// or https://")

    themes = env.get("TTO_THEMES_DIR") or None
    if themes is not None and not Path(themes).is_dir():
        raise ConfigError("TTO_THEMES_DIR: not a directory")

    return Settings(
        themes_dir=Path(themes) if themes else None,
        config_path=Path(config),
        session_secret=secret,
        validator_url=url,
        dev_fake_validator=dev,
        replay_db=env.get("TTO_REPLAY_DB", "replay.db"),
        grace_seconds=_int(env, "TTO_GRACE_SECONDS", 600),
        cookie_secure=env.get("TTO_COOKIE_SECURE", "1") != "0",
    )
