"""Parse and mask the SDM tap parameters (?uid=...&ctr=...&cmac=...)."""

from __future__ import annotations

import re
from urllib.parse import parse_qs

_HEX = re.compile(r"[0-9A-F]+", re.ASCII)


def parse_tap(query: str) -> tuple[str, int, str] | None:
    """Return (uid, counter, cmac) normalised to upper case, or None if anything is off."""
    qs = parse_qs(query)
    uid = (qs.get("uid") or [""])[0].replace(":", "").strip().upper()
    ctr = (qs.get("ctr") or [""])[0].strip().upper()
    cmac = (qs.get("cmac") or [""])[0].strip().upper()
    if len(uid) != 14 or not _HEX.fullmatch(uid):
        return None
    if not 1 <= len(ctr) <= 6 or not _HEX.fullmatch(ctr):
        return None
    if len(cmac) != 16 or not _HEX.fullmatch(cmac):
        return None
    return uid, int(ctr, 16), cmac


def mask_uid(uid: str) -> str:
    """04AABBCCDDEEFF -> 04:AA:••:••:••:EE:FF (for logs and anything a person can read)."""
    pairs = [uid[i : i + 2] for i in range(0, 14, 2)]
    return ":".join(pairs[:2] + ["••"] * 3 + pairs[5:])
