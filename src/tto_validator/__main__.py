"""python -m tto_validator serve  (development server; production uses gunicorn 'tto_validator.app:create_app()')"""

from __future__ import annotations

import argparse
import logging
import os
import sys

from .app import create_validator_app
from .counters import CounterStore
from .keys import KeyFileError, load_keys


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tto_validator", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    serve = sub.add_parser("serve", help="run the validator from TTO_VALIDATOR_* environment variables")
    serve.add_argument("--host", default="127.0.0.1", help="loopback by default: only tto should reach it")
    serve.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8082")))
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    keys_path = os.environ.get("TTO_VALIDATOR_KEYS")
    if not keys_path:
        print("TTO_VALIDATOR_KEYS: required, the path to the tag key CSV", file=sys.stderr)
        return 2
    try:
        keys = load_keys(keys_path)
    except KeyFileError as exc:
        print(f"TTO_VALIDATOR_KEYS: {exc}", file=sys.stderr)
        return 2

    from werkzeug.serving import run_simple

    app = create_validator_app(keys, CounterStore(os.environ.get("TTO_VALIDATOR_DB", "counters.db")))
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    run_simple(args.host, args.port, app, threaded=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
