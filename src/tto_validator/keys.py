"""The tag key file: the CSV the NTAG provisioner writes. Only the `uid` and `sdm_mac_key` columns are read."""

from __future__ import annotations

import csv
import logging
import re
from pathlib import Path

log = logging.getLogger(__name__)

_HEX = re.compile(r"[0-9A-F]+")


class KeyFileError(Exception):
    """The key file is missing or wrong. Messages name the line and never include a key."""


def _normalise_uid(raw: str) -> str:
    return raw.strip().replace(":", "").replace("-", "").upper()


def load_keys(path: str | Path) -> dict[str, str]:
    """uid -> 32-hex SDM MAC key. Strict: a bad row, or a tag listed twice, refuses the whole file."""
    p = Path(path)
    if not p.is_file():
        raise KeyFileError(f"key file not found: {p}")
    lines = p.read_text(encoding="utf-8", errors="replace").splitlines()

    header: list[str] | None = None
    keys: dict[str, str] = {}
    skipped = 0
    for number, line in enumerate(lines, start=1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        row = next(csv.reader([line]))
        if header is None:
            header = [name.strip().lower() for name in row]
            for required in ("uid", "sdm_mac_key"):
                if required not in header:
                    raise KeyFileError(f"{p.name}: header has no {required!r} column")
            uid_at, key_at = header.index("uid"), header.index("sdm_mac_key")
            continue

        uid = _normalise_uid(row[uid_at]) if uid_at < len(row) else ""
        key = (row[key_at] if key_at < len(row) else "").strip().replace(" ", "").upper()
        if not key:
            skipped += 1  # a tag that was never fully provisioned has no MAC key yet
            continue
        if len(uid) != 14 or not _HEX.fullmatch(uid):
            raise KeyFileError(f"{p.name} line {number}: uid must be 14 hex characters")
        if len(key) != 32 or not _HEX.fullmatch(key):
            raise KeyFileError(f"{p.name} line {number}: sdm_mac_key must be 32 hex characters")
        if uid in keys:
            raise KeyFileError(f"{p.name} line {number}: tag {uid[:2]}…{uid[-2:]} is listed twice")
        keys[uid] = key

    if header is None:
        raise KeyFileError(f"{p.name}: file is empty")
    if skipped:
        log.warning("%d row(s) without an sdm_mac_key were skipped", skipped)
    log.info("loaded %d tag key(s)", len(keys))
    return keys
