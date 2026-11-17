"""Make taps for the compose stack (build/compose/keys.csv): `link` prints a valid tap URL, `smoke` checks it.

    uv run --no-sync python scripts/compose_tap.py link|smoke [base_url]

Needs the dev dependency `cryptography`. The tap side of SDM is in tests/forge/sdm.py."""

import csv
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tests" / "forge"))
from sdm import tap_cmac  # noqa: E402

KEYS = Path("build/compose/keys.csv")


def _tag() -> tuple[str, str]:
    with KEYS.open() as f:
        row = next(csv.DictReader(f))
    return row["uid"], row["k3"]


def _counter() -> int:
    return int(time.time()) % 0xFFFFFF  # rises every second; fine for a demo


def _post(base: str, uid: str, ctr: int, cmac: str) -> int:
    body = json.dumps({"uid": uid, "ctr": f"{ctr:06X}", "cmac": cmac}).encode()
    req = urllib.request.Request(
        base + "/g/album/api/exchange", data=body, headers={"Content-Type": "application/json"}
    )
    try:
        return urllib.request.urlopen(req, timeout=5).status
    except urllib.error.HTTPError as err:
        return err.code


def main(argv: list[str]) -> int:
    cmd = argv[1] if len(argv) > 1 else ""
    base = argv[2] if len(argv) > 2 else "http://127.0.0.1:8080"
    uid, k3 = _tag()
    ctr = _counter()
    if cmd == "link":
        print(f"{base}/g/album?uid={uid}&ctr={ctr:06X}&cmac={tap_cmac(uid, ctr, k3)}")
        return 0
    if cmd != "smoke":
        print(__doc__)
        return 2
    ready = urllib.request.urlopen(base + "/readyz", timeout=5).status
    checks = [
        ("readyz", ready, 200),
        ("forged tap", _post(base, uid, ctr, "0" * 16), 401),
        ("genuine tap", _post(base, uid, ctr, tap_cmac(uid, ctr, k3)), 200),
        ("same tap again", _post(base, uid, ctr, tap_cmac(uid, ctr, k3)), 401),
        ("earlier counter", _post(base, uid, ctr - 1, tap_cmac(uid, ctr - 1, k3)), 401),
        ("later counter", _post(base, uid, ctr + 1, tap_cmac(uid, ctr + 1, k3)), 200),
    ]
    bad = [(n, got, want) for n, got, want in checks if got != want]
    for name, got, want in checks:
        print(f"{'ok  ' if got == want else 'FAIL'} {name}: {got} (want {want})")
    return 1 if bad else 0


raise SystemExit(main(sys.argv))
