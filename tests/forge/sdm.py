"""The tap side of NTAG 424 DNA SDM (NXP AN12196), written for the tests only.

It computes what a tag would send. The validator image checks it, so a disagreement between this file
and the image fails the forge tests. The MACed text is the SDM mirror `<UID>&ctr=<6 hex>&cmac=`, which is
how the tags are configured."""

from cryptography.hazmat.primitives import cmac as crypto_cmac
from cryptography.hazmat.primitives.ciphers import algorithms

UID = "043F13E2151990"
# A throwaway key, used only against a throwaway container. Never a real tag key.
THROWAWAY_K3 = "99E88808ADC7885BC7065D739A25E1D0"


def _cmac(key: bytes, data: bytes) -> bytes:
    c = crypto_cmac.CMAC(algorithms.AES(key))
    c.update(data)
    return c.finalize()


def tap_cmac(uid: str, counter: int, key_hex: str) -> str:
    """The 16 hex characters the tag sends for this UID and counter."""
    key = bytes.fromhex(key_hex)
    system_vector = bytes.fromhex("3CC300010080") + bytes.fromhex(uid) + counter.to_bytes(3, "little")
    session_key = _cmac(key, system_vector)
    full = _cmac(session_key, f"{uid}&ctr={counter:06X}&cmac=".encode("ascii"))
    return bytes(full[i] for i in range(1, 16, 2)).hex().upper()
