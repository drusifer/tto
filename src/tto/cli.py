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

# Public on purpose: the demo only runs with the dev stand-in, on loopback.
_DEMO_SECRET = "tto-demo-secret-not-for-production-0000"
_DEMO_DIR = Path(__file__).resolve().parents[2] / "demo"


@dataclass(frozen=True)
class DemoGate:
    name: str
    uid: str
    theme: str
    title: str
    fail_text: str
    label: str


DEMO_GATES = (
    DemoGate(
        "album", "04AABBCCDDEEFF", "plain", "For the grandkids", "Not quite. Tap again.", "Grandma's copy"
    ),
    DemoGate(
        "postcard",
        "04112233445566",
        "keepsake",
        "A postcard for you",
        "That isn’t the right keepsake.",
        "The postcard",
    ),
)


@dataclass(frozen=True)
class DemoLinks:
    valid: str
    altered: str


def quiet_access_log() -> None:
    """The dev server's access log prints the raw request line, i.e. the unmasked uid and cmac (SEC-001)."""
    logging.getLogger("werkzeug").setLevel(logging.WARNING)


LOOPBACK = ("127.0.0.1", "localhost", "::1")


def sample_link(gate: str, uid: str, counter: int) -> str:
    return f"/g/{gate}?uid={uid}&ctr={counter}&cmac={sample_cmac(uid, counter)}"


def create_serving_app() -> Flask:
    """The real app, configured only from the environment."""
    return create_app()


def build_demo(workdir: Path) -> tuple[Flask, dict[str, DemoLinks]]:
    """Two sample gates with different themes. Returns the app and a valid and an altered link for each."""
    from .config import PACKAGED_THEMES, Gate, Registry, Settings, Tag
    from .devvalidator import DevValidator

    for demo in DEMO_GATES:
        if not (_DEMO_DIR / demo.name).is_dir():
            raise ConfigError(f"demo content not found at {_DEMO_DIR / demo.name}")
        if not (PACKAGED_THEMES / demo.theme / "theme.css").is_file():
            raise ConfigError(f"demo theme {demo.theme!r} not found in {PACKAGED_THEMES}")
    if workdir.exists():
        shutil.rmtree(workdir)
    workdir.mkdir(parents=True)
    registry = Registry(
        gates={
            demo.name: Gate(
                demo.name,
                _DEMO_DIR / demo.name,
                3600,
                title=demo.title,
                fail_text=demo.fail_text,
                theme=demo.theme,
                theme_dir=(PACKAGED_THEMES / demo.theme).resolve(),
            )
            for demo in DEMO_GATES
        },
        tags={demo.uid: Tag(demo.uid, demo.name, demo.label) for demo in DEMO_GATES},
    )
    settings = Settings(workdir / "gates.yaml", _DEMO_SECRET, None, True, False)
    # A new DevValidator remembers no counters, so the sample links work once per run.
    app = create_app(settings=settings, registry=registry, validator=DevValidator())
    links = {}
    for demo in DEMO_GATES:
        valid = sample_link(demo.name, demo.uid, 1)
        links[demo.name] = DemoLinks(valid=valid, altered=valid[:-1] + ("0" if valid[-1] != "0" else "1"))
    return app, links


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
    base = f"http://{args.host}:{args.port}"
    if args.host in LOOPBACK:
        print("\n  tto demo (dev stand-in checker, loopback only, NOT FOR PRODUCTION)")
    else:
        print(f"\n  tto demo on {args.host}: reachable from your network. The stand-in checker accepts the")
        print("  published sample recipe, so anyone who can reach this port can open the SAMPLE gates")
        print("  (sample content only). NOT FOR PRODUCTION.")
    for demo in DEMO_GATES:
        print(f"\n  {demo.name} ({demo.theme} theme)")
        print(f"    tap (opens it, once):  {base}{links[demo.name].valid}")
        print(f"    altered tap (refused): {base}{links[demo.name].altered}")
    print("\n  another counter:  python -m tto link --gate album --counter 2\n")
    app.run(host=args.host, port=args.port)
    return 0


def _link(args: argparse.Namespace) -> int:
    demo = next(d for d in DEMO_GATES if d.name == args.gate)
    print(f"http://{args.host}:{args.port}{sample_link(demo.name, demo.uid, args.counter)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tto", description="tap-to-open")
    sub = parser.add_subparsers(dest="command", required=True)

    serve = sub.add_parser("serve", help="dev server configured from TTO_* environment variables")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8081")))
    serve.set_defaults(func=_serve)

    demo = sub.add_parser(
        "demo", help="local demo: sample gates and stand-in checker (127.0.0.1 unless --host)"
    )
    demo.add_argument(
        "--host",
        default="127.0.0.1",
        help="address to bind (and print in links); a non-loopback address exposes the sample gates to that network",
    )
    demo.add_argument("--port", type=int, default=8081)
    demo.add_argument("--workdir", default=".demo")
    demo.set_defaults(func=_demo)

    link = sub.add_parser("link", help="print a demo tap link for another counter")
    link.add_argument("--gate", choices=[d.name for d in DEMO_GATES], default=DEMO_GATES[0].name)
    link.add_argument("--counter", type=int, default=1)
    link.add_argument("--host", default="127.0.0.1", help="host shown in the link (match the demo's --host)")
    link.add_argument("--port", type=int, default=8081)
    link.set_defaults(func=_link)

    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    quiet_access_log()
    return args.func(args)
