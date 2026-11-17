"""Local stand-in for tag-validator. NOT FOR PRODUCTION.

It checks a public, keyless digest, so anyone can mint a "valid" tap. It is only reachable when
TTO_DEV_FAKE_VALIDATOR=1 is set exactly (see config.load_settings), which is never combined
with a real TTO_TAG_VALIDATOR_URL.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import threading

from .validator import Verdict

log = logging.getLogger("tto")


def sample_cmac(uid: str, counter: int) -> str:
    digest = hashlib.sha256(f"{uid}|{counter}|tto-dev".encode()).hexdigest()
    return digest[:16].upper()


class DevValidator:
    def __init__(self) -> None:
        self._last: dict[str, int] = {}
        self._lock = threading.Lock()
        log.warning(
            "DEV TAG VALIDATOR ACTIVE - NOT FOR PRODUCTION: any holder of the sample recipe can open gates"
        )

    def ready(self) -> bool:
        return True

    def validate(self, uid: str, counter: int, cmac: str) -> Verdict:
        """Like the real validator in consume mode: check the CMAC, then record the counter once."""
        if not hmac.compare_digest(sample_cmac(uid, counter), cmac):
            return "invalid"
        with self._lock:
            if counter <= self._last.get(uid, -1):
                return "replayed"
            self._last[uid] = counter
            return "valid"
