"""NTAG 424 DNA SDM CMAC (NXP AN12196 section 9.3.9.1), ported from the tag-validator service in
GlobalHeadsOrTails so tags provisioned for it verify here unchanged. The message MACed is the SDM mirror
`<UID>&ctr=<6 hex>&cmac=`, matching how those tags are configured."""

from __future__ import annotations

import hmac

from cryptography.hazmat.primitives import cmac as crypto_cmac
from cryptography.hazmat.primitives.ciphers import algorithms


def _cmac_aes(key: bytes, data: bytes) -> bytes:
    c = crypto_cmac.CMAC(algorithms.AES(key))
    c.update(data)
    return c.finalize()


def _clean_uid(uid: str) -> str:
    return uid.strip().replace(":", "").replace("-", "").upper()


def build_system_vector(uid: str, counter: int) -> bytes:
    """SV2 = 3C C3 00 01 00 80 || UID (7 bytes) || counter (3 bytes, little-endian)."""
    clean = _clean_uid(uid)
    if len(clean) != 14:
        raise ValueError("UID must be 14 hex characters (7 bytes)")
    try:
        uid_bytes = bytes.fromhex(clean)
    except ValueError as exc:
        raise ValueError("invalid hex characters in UID") from exc
    if counter < 0 or counter > 0xFFFFFF:
        raise ValueError("counter out of the 24-bit range")
    return bytes.fromhex("3CC300010080") + uid_bytes + counter.to_bytes(3, "little")


def truncate_cmac(full: bytes) -> bytes:
    """The even-numbered bytes (1-indexed) of the 16-byte CMAC, i.e. indices 1, 3, ..., 15."""
    if len(full) != 16:
        raise ValueError("a full CMAC is 16 bytes")
    return bytes(full[i] for i in range(1, 16, 2))


def calculate_sdm_cmac(uid: str, counter: int, key_hex: str) -> str:
    """The 16-hex-character truncated CMAC the tag should send for this UID and counter."""
    clean_key = key_hex.strip().replace(" ", "").upper()
    if len(clean_key) != 32:
        raise ValueError("key must be 32 hex characters (16 bytes)")
    key = bytes.fromhex(clean_key)
    session_key = _cmac_aes(key, build_system_vector(uid, counter))
    message = f"{_clean_uid(uid)}&ctr={counter:06X}&cmac=".encode("ascii")
    return truncate_cmac(_cmac_aes(session_key, message)).hex().upper()


def verify_sdm_cmac(uid: str, counter: int, key_hex: str, received: str) -> tuple[bool, str]:
    """(matches, expected). Compared in constant time."""
    expected = calculate_sdm_cmac(uid, counter, key_hex)
    return hmac.compare_digest(expected, received.strip().replace(" ", "").upper()), expected
