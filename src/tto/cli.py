"""python -m tto serve | demo | link"""

from __future__ import annotations

import argparse
import logging
import os
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

from flask import Flask

from .app import create_app
from .config import ConfigError
from .devvalidator import sample_cmac

DEMO_UID = "04AABBCCDDEEFF"
DEMO_GATE = "demo"
# Public on purpose: the demo only runs with the dev stand-in, on loopback.
_DEMO_SECRET = "tto-demo-secret-not-for-production-0000"
_DEMO_ALBUM = Path(__file__).resolve().parents[2] / "demo" / "album"


@dataclass(frozen=True)
class DemoLinks:
    valid: str
    altered: str


def quiet_access_log() -> None:
    """The dev server's access log prints the raw request line, i.e. the unmasked uid and cmac (SEC-001)."""
    logging.getLogger("werkzeug").setLevel(logging.WARNING)


def sample_link(gate: str, uid: str, counter: int) -> str:
    return f"/g/{gate}?uid={uid}&ctr={counter}&cmac={sample_cmac(uid, counter)}"


def create_serving_app() -> Flask:
    """The real app, configured only from the environment."""
    return create_app()


def build_demo(workdir: Path) -> tuple[Flask, DemoLinks]:
    from .config import Gate, Registry, Settings, Tag
    from .devvalidator import DevValidator
    from .replay import ReplayGuard

    if not _DEMO_ALBUM.is_dir():
        raise ConfigError(f"demo album not found at {_DEMO_ALBUM}")
    if workdir.exists():
        shutil.rmtree(workdir)  # fresh replay state every run, so the sample link always works once
    workdir.mkdir(parents=True)
    db = workdir / "replay.db"
    registry = Registry(
        gates={DEMO_GATE: Gate(DEMO_GATE, _DEMO_ALBUM, 3600)},
        tags={DEMO_UID: Tag(DEMO_UID, DEMO_GATE, "Demo keepsake")},
    )
    settings = Settings(workdir / "gates.toml", _DEMO_SECRET, None, True, str(db), 600, False)
    app = create_app(
        settings=settings,
        registry=registry,
        validator=DevValidator(),
        replay=ReplayGuard(db, grace_seconds=600),
    )
    valid = sample_link(DEMO_GATE, DEMO_UID, 1)
    return app, DemoLinks(valid=valid, altered=valid[:-1] + ("0" if valid[-1] != "0" else "1"))


def _serve(args: argparse.Namespace) -> int:
    try:
        app = create_serving_app()
    except ConfigError as exc:
        print(f"tto: {exc}", file=sys.stderr)
        return 2
    app.run(host=args.host, port=args.port)
    return 0


def _demo(args: argparse.Namespace) -> int:
    try:
        app, links = build_demo(Path(args.workdir))
    except ConfigError as exc:
        print(f"tto: {exc}", file=sys.stderr)
        return 2
    base = f"http://127.0.0.1:{args.port}"
    print("\n  tto demo (dev stand-in checker, loopback only, NOT FOR PRODUCTION)\n")
    print(f"  tap (opens the album, once):  {base}{links.valid}")
    print(f"  altered tap (refused):        {base}{links.altered}")
    print("  another counter:              python -m tto link --counter 2\n")
    app.run(host="127.0.0.1", port=args.port)
    return 0


def _link(args: argparse.Namespace) -> int:
    print(f"http://127.0.0.1:{args.port}{sample_link(DEMO_GATE, DEMO_UID, args.counter)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tto", description="tap-to-open")
    sub = parser.add_subparsers(dest="command", required=True)

    serve = sub.add_parser("serve", help="dev server configured from TTO_* environment variables")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8081")))
    serve.set_defaults(func=_serve)

    demo = sub.add_parser("demo", help="local demo: sample album and stand-in checker on 127.0.0.1")
    demo.add_argument("--port", type=int, default=8081)
    demo.add_argument("--workdir", default=".demo")
    demo.set_defaults(func=_demo)

    link = sub.add_parser("link", help="print a demo tap link for another counter")
    link.add_argument("--counter", type=int, default=1)
    link.add_argument("--port", type=int, default=8081)
    link.set_defaults(func=_link)

    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    quiet_access_log()
    return args.func(args)
