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


@dataclass(frozen=True)
class Gate:
    name: str
    root: Path
    session_ttl: int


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


def _gate(name: object, raw: object) -> Gate:
    if not isinstance(name, str) or not GATE_NAME.fullmatch(name):
        raise ConfigError(f"gate name {name!r}: use 1-40 characters from a-z, 0-9 and '-'")
    table = _table(raw, f"gates.{name}")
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
    return Gate(name=name, root=root_path.resolve(), session_ttl=ttl)


def _tag(uid: object, raw: object, gates: Mapping[str, Gate]) -> Tag:
    if not isinstance(uid, str):
        raise ConfigError(
            f'tag uid {uid!r}: YAML read this as a number; put the uid in quotes ("04AABBCCDDEEFF":)'
        )
    if not TAG_UID.fullmatch(uid):
        raise ConfigError(f"tag uid {uid!r}: must be 14 upper-case hex characters")
    table = _table(raw, f"tags.{uid}")
    gate = table.get("gate")
    if not isinstance(gate, str) or not gate:
        raise ConfigError(f"tags.{uid}.gate: required, the name of a gate")
    if gate not in gates:
        raise ConfigError(f"tags.{uid}.gate: gate {gate!r} is not defined")
    label = table.get("label")
    if label is not None and not isinstance(label, str):
        raise ConfigError(f"tags.{uid}.label: must be text")
    return Tag(uid=uid, gate=gate, label=label)


def load_registry(path: Path) -> Registry:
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
    gates_raw = top.get("gates")
    tags_raw = top.get("tags")
    gates = {
        name: _gate(name, raw)
        for name, raw in _table({} if gates_raw is None else gates_raw, "gates").items()
    }
    tags = {
        uid: _tag(uid, raw, gates)
        for uid, raw in _table({} if tags_raw is None else tags_raw, "tags").items()
    }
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

    return Settings(
        config_path=Path(config),
        session_secret=secret,
        validator_url=url,
        dev_fake_validator=dev,
        replay_db=env.get("TTO_REPLAY_DB", "replay.db"),
        grace_seconds=_int(env, "TTO_GRACE_SECONDS", 600),
        cookie_secure=env.get("TTO_COOKIE_SECURE", "1") != "0",
    )
