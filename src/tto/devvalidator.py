"""Local stand-in for tag-validator. NOT FOR PRODUCTION.

It checks a public, keyless digest, so anyone can mint a "valid" tap. It is only reachable when
TTO_DEV_FAKE_VALIDATOR=1 is set exactly (see config.load_settings), which is never combined
with a real TTO_TAG_VALIDATOR_URL.
"""

from __future__ import annotations

import hashlib
import hmac
import logging

from .validator import Verdict

log = logging.getLogger("tto")


def sample_cmac(uid: str, counter: int) -> str:
    digest = hashlib.sha256(f"{uid}|{counter}|tto-dev".encode()).hexdigest()
    return digest[:16].upper()


class DevValidator:
    def __init__(self) -> None:
        log.warning(
            "DEV TAG VALIDATOR ACTIVE - NOT FOR PRODUCTION: any holder of the sample recipe can open gates"
        )

    def validate(self, uid: str, counter: int, cmac: str) -> Verdict:
        return "valid" if hmac.compare_digest(sample_cmac(uid, counter), cmac) else "invalid"
