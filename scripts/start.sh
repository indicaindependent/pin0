#!/usr/bin/env bash
# Start the Pin 0 page. Models load on the first message and unload after PIN0_IDLE_SECS of no use.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export PIN0_DIR="$ROOT"
export PIN0_BIND="${PIN0_BIND:-127.0.0.1}" PIN0_PORT="${PIN0_PORT:-8480}" PIN0_ALLOW="${PIN0_ALLOW:-127.0.0.1}"
[ -f "$ROOT/web/secret/pass.hash" ] || { echo "No passphrase yet: run python3 web/setpass.py first."; exit 1; }
[ -f "$ROOT/web/tls/cert.pem" ] || { echo "No TLS cert yet: run bash scripts/make-cert.sh first."; exit 1; }
echo "Pin 0 on https://$PIN0_BIND:$PIN0_PORT (allowed clients: $PIN0_ALLOW)"
exec python3 "$ROOT/web/server.py"
