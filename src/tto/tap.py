"""Parse and mask the SDM tap parameters (?uid=...&ctr=...&cmac=...)."""

from __future__ import annotations

import re
from urllib.parse import parse_qs

_HEX = re.compile(r"[0-9A-F]+", re.ASCII)


def parse_tap(query: str) -> tuple[str, int, str] | None:
    """Return (uid, counter, cmac) normalised to upper case, or None if anything is off."""
    qs = parse_qs(query)
    return normalise((qs.get("uid") or [""])[0], (qs.get("ctr") or [""])[0], (qs.get("cmac") or [""])[0])


def normalise(uid: object, ctr: object, cmac: object) -> tuple[str, int, str] | None:
    """Same checks for values that arrive as text (query string or JSON). Non-text is refused."""
    if not (isinstance(uid, str) and isinstance(ctr, str) and isinstance(cmac, str)):
        return None
    uid_hex = uid.replace(":", "").strip().upper()
    ctr_hex = ctr.strip().upper()
    cmac_hex = cmac.strip().upper()
    if len(uid_hex) != 14 or not _HEX.fullmatch(uid_hex):
        return None
    if not 1 <= len(ctr_hex) <= 6 or not _HEX.fullmatch(ctr_hex):
        return None
    if len(cmac_hex) != 16 or not _HEX.fullmatch(cmac_hex):
        return None
    return uid_hex, int(ctr_hex, 16), cmac_hex


def mask_uid(uid: str) -> str:
    """04AABBCCDDEEFF -> 04:AA:••:••:••:EE:FF (for logs and anything a person can read)."""
    pairs = [uid[i : i + 2] for i in range(0, 14, 2)]
    return ":".join(pairs[:2] + ["••"] * 3 + pairs[5:])
