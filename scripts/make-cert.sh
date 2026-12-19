#!/usr/bin/env bash
# Self-signed TLS certificate for the Pin 0 page (your browser will warn once; that is expected for a self-signed cert).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; mkdir -p "$ROOT/web/tls"
[ -f "$ROOT/web/tls/cert.pem" ] && { echo "web/tls/cert.pem exists; delete it to make a new one."; exit 0; }
openssl req -x509 -newkey rsa:3072 -sha256 -days 825 -nodes -keyout "$ROOT/web/tls/key.pem" -out "$ROOT/web/tls/cert.pem" -subj "/CN=pin0.local"
chmod 600 "$ROOT/web/tls/key.pem"; echo "Wrote web/tls/cert.pem and web/tls/key.pem"
