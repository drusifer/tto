#!/usr/bin/env bash
# Boot the image the way the cluster runs it (non-root, read-only root, tmpfs /tmp, gates mounted
# read-only) and check it serves. Usage: scripts/image-check.sh <image:tag>
set -euo pipefail

image="${1:?usage: image-check.sh <image:tag>}"
work="$(mktemp -d)"
name="tto-image-check-$$"
trap 'docker rm -f "$name" >/dev/null 2>&1 || true; rm -rf "$work"' EXIT

mkdir -p "$work/gates/album"
printf '<h1>hello</h1>' >"$work/gates/album/index.html"
cat >"$work/gates.yaml" <<YAML
gates:
  album:
    root: /data/gates/album
    tags:
      "04AABBCCDDEEFF": "check"
YAML
chmod -R a+rX "$work"

docker run -d --name "$name" --read-only --tmpfs /tmp --user 10001 -p 127.0.0.1::8080 \
    -v "$work/gates.yaml:/etc/tto/gates.yaml:ro" -v "$work/gates:/data/gates:ro" \
    -e TTO_SESSION_SECRET="image-check-secret-image-check-secret" \
    -e TTO_TAG_VALIDATOR_URL="http://127.0.0.1:9" \
    "$image" >/dev/null

port="$(docker port "$name" 8080/tcp | head -1 | sed 's/.*://')"
base="http://127.0.0.1:$port"

for _ in $(seq 1 40); do
    curl -fsS "$base/healthz" >/dev/null 2>&1 && break
    sleep 0.5
done

fail() { echo "image-check FAILED: $1" >&2; docker logs "$name" 2>&1 | tail -20 >&2; exit 1; }

[ "$(curl -s -o /dev/null -w '%{http_code}' "$base/healthz")" = 200 ] || fail "/healthz is not 200"
# no validator is reachable, so tto is alive but not ready
[ "$(curl -s -o /dev/null -w '%{http_code}' "$base/readyz")" = 503 ] || fail "/readyz should be 503 with no validator"
[ "$(curl -s -o /dev/null -w '%{http_code}' "$base/g/album")" = 200 ] || fail "gate page is not 200"
curl -fsS "$base/_tto/shell/gate.js" | grep -q 'data-state' || fail "gate.js not served"
curl -fsS "$base/_tto/themes/plain/theme.css" >/dev/null || fail "plain theme not served"
[ "$(curl -s -o /dev/null -w '%{http_code}' "$base/g/album/content/")" = 401 ] || fail "content is not gated"

# a tap URL's query string must not reach the access log
curl -s -o /dev/null "$base/g/album?uid=04AABBCCDDEEFF&ctr=1&cmac=0011223344556677"
sleep 1
# Capture the log first: with pipefail, `docker logs | grep -q` fails when grep exits early (SIGPIPE).
log="$(docker logs "$name" 2>&1)"
if grep -qE 'cmac=|uid=04AABB' <<<"$log"; then fail "query string leaked into the log"; fi
grep -q '"GET /g/album"' <<<"$log" || fail "access log line missing"

echo "image-check ok: $image"
