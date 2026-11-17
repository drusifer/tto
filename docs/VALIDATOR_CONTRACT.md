# Validator contract

What tto needs from its tag validator. Two implementations satisfy it: tto's own bundled validator (`src/tto_validator/`, ADR-0007; its tests in `tests/test_validator_service.py` drive the real tto client against it) and the shared `GlobalHeadsOrTails/tag_validator_service` (ADR-0006). tto never holds tag keys and keeps no replay store; everything below is the whole interface. The client is `src/tto/validator.py`; its tests (`tests/test_validator.py`) and the validator's `tests/test_consume.py` both pin these shapes. Change one side, change this file and the other side's tests.

## Readiness: `GET /healthz`

Must answer 200 JSON containing `"features": [...]`. tto is **ready** only if the list contains `"consume"`. Anything else (unreachable, slow past the timeout, non-JSON, no `features`, an older validator) means not ready, and tto's `/readyz` answers 503 so Kubernetes keeps traffic away. `/healthz` on tto itself never calls the validator.

## Validate and consume: `POST /api/v1/validate`

Request (JSON): `{"uid": "<14 hex>", "counter": <int>, "cmac": "<16 hex>", "consume": true}`

| Validator answer | tto verdict | tto response to the visitor |
|---|---|---|
| 200 `{"valid": true, "consumed": true, ...}` | `valid` | 200 and the session cookie |
| 200 `{"valid": true}` without `consumed: true` (old validator, or `consumed: false`) | `unavailable` | 503 `{"ok":false,"retry":true}` (fail closed; logged) |
| 200 `{"valid": false, "reason": "replayed", ...}` | `replayed` | 401 `{"ok":false}` |
| 200 `{"valid": false, ...}` (CMAC mismatch) | `invalid` | 401 `{"ok":false}` |
| 400 or 404 with `"valid": false` in the body (bad uid shape, unknown tag) | `invalid` | 401 |
| 503, 5xx, a bare 404, non-JSON, a missing or non-boolean `valid`, timeout, connection error | `unavailable` | 503, nothing recorded |

Guarantees tto relies on:
- The CMAC is checked **before** the counter is recorded, so a forged tap cannot burn a real one.
- A counter is accepted only if strictly greater than every counter consumed before for that tag, atomically across replicas.
- A 503 from the validator means nothing was recorded; retrying is safe.
- Requests without `"consume": true` (and GET) never record anything; the coin game uses those.

## Versioning

The contract is additive. tto's manifest names the minimum validator image that advertises `consume`; roll the validator out first. If a future tto needs a new behaviour, the validator adds a string to `features`, tto checks for it in `ready()`, and the order of rollout is enforced by readiness instead of by memory.
