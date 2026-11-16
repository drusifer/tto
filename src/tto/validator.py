"""Tag validation: the Validator protocol and the client for the in-cluster tag-validator service
(POST /api/v1/validate). Ported from gsworks contact_gateway."""

from __future__ import annotations

import json
import logging
from typing import Literal, Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

log = logging.getLogger(__name__)

Verdict = Literal["valid", "invalid", "replayed", "unavailable"]


class Validator(Protocol):
    def validate(self, uid: str, counter: int, cmac: str) -> Verdict: ...


def _says_invalid(exc: HTTPError) -> bool:
    try:
        data = json.loads(exc.read().decode("utf-8"))
    except (ValueError, OSError):
        return False
    return isinstance(data, dict) and data.get("valid") is False


class TagValidatorClient:
    def __init__(self, base_url: str, timeout: float = 3.0) -> None:
        if not base_url.startswith(("http://", "https://")):
            raise ValueError(f"tag-validator URL must be http(s): {base_url!r}")
        self.endpoint = base_url.rstrip("/") + "/api/v1/validate"
        self.timeout = timeout

    def validate(self, uid: str, counter: int, cmac: str) -> Verdict:
        # consume: the validator records the counter after a valid CMAC, so a tap works once.
        payload = json.dumps({"uid": uid, "counter": counter, "cmac": cmac, "consume": True}).encode()
        req = Request(
            self.endpoint, data=payload, headers={"Content-Type": "application/json"}, method="POST"
        )
        try:
            with urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except HTTPError as exc:
            # 400/404 mean "bad or unknown tag" only when tag-validator itself says valid:false;
            # a bare 404 (wrong URL, proxy page) is a configuration fault, not a bad tap.
            if exc.code in (400, 404) and _says_invalid(exc):
                return "invalid"
            log.warning("tag-validator HTTP %s", exc.code)
            return "unavailable"
        except (URLError, TimeoutError, OSError, ValueError) as exc:
            log.warning("tag-validator unreachable or bad response: %s", exc.__class__.__name__)
            return "unavailable"

        if not isinstance(data, dict):
            log.warning("tag-validator response is not an object")
            return "unavailable"
        valid = data.get("valid")
        if valid is True:
            # A validator that predates "consume" answers valid without recording anything. Accepting
            # that would silently turn replay protection off, so only an explicit consumed:true opens.
            if data.get("consumed") is True:
                return "valid"
            log.warning(
                "tag-validator did not confirm the counter was consumed; refusing (is it up to date?)"
            )
            return "unavailable"
        if valid is False:
            return "replayed" if data.get("reason") == "replayed" else "invalid"
        log.warning("tag-validator response missing boolean 'valid'")
        return "unavailable"
