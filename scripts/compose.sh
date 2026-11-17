#!/usr/bin/env bash
# tto + the shared validator via compose.yaml. Usage: scripts/compose.sh up|down  (VALIDATOR_IMAGE required)
# `up` makes build/compose/{keys.csv,secret} on first use (random, throwaway, git-ignored), starts both
# services and imports the keys, because the validator's in-memory store starts empty.
set -euo pipefail
cd "$(dirname "$0")/.."

dir=build/compose
uid=043F13E2151990   # the demo tag listed in deploy/compose/gates.yaml
compose() { docker compose "$@"; }

case "${1:?usage: compose.sh up|down}" in
up)
    : "${VALIDATOR_IMAGE:?set VALIDATOR_IMAGE (make compose-up does)}"
    : "${TTO_IMAGE:?set TTO_IMAGE (make compose-up does)}"
    mkdir -p "$dir"
    [ -f "$dir/secret" ] || { umask 077; head -c 32 /dev/urandom | base64 | tr -d '\n=' >"$dir/secret"; }
    [ -f "$dir/keys.csv" ] || { umask 077; printf 'uid,k3\n%s,%s\n' "$uid" "$(head -c 16 /dev/urandom | od -An -tx1 | tr -d ' \n' | tr a-f A-F)" >"$dir/keys.csv"; }
    export VALIDATOR_IMAGE TTO_IMAGE TTO_SESSION_SECRET="$(cat "$dir/secret")"
    compose up -d --wait --pull missing
    compose exec -T validator python -c '
import sys, urllib.request
r = urllib.request.Request("http://127.0.0.1:8080/api/v1/keys/import-csv", data=sys.stdin.buffer.read(), method="POST")
print(urllib.request.urlopen(r, timeout=5).read().decode())' <"$dir/keys.csv"
    echo "tto is on http://127.0.0.1:8080/g/album ; a valid tap link: make compose-tap"
    ;;
down)
    export VALIDATOR_IMAGE="${VALIDATOR_IMAGE:-x}" TTO_IMAGE="${TTO_IMAGE:-x}" TTO_SESSION_SECRET=x
    compose down
    ;;
*) echo "usage: compose.sh up|down" >&2; exit 2 ;;
esac
