#!/usr/bin/env bash
# Pin 0's own certificate authority. A critical name constraint limits it to home.arpa names (and no IP addresses),
# so trusting it cannot vouch for any other site. Usage: make-ca.sh <dir>
# Creates root.crt, root.key, intermediate.crt, intermediate.key once; a re-run keeps them (PCs stay connected).
set -euo pipefail
D="${1:?usage: make-ca.sh <dir>}"; umask 077; mkdir -p "$D"
if [ -s "$D/root.crt" ] && [ -s "$D/root.key" ] && [ -s "$D/intermediate.crt" ] && [ -s "$D/intermediate.key" ]; then
  echo "kept the existing Pin 0 CA in $D" >&2
else
  T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
  NC='critical,permitted;DNS:home.arpa,excluded;IP:0.0.0.0/0.0.0.0,excluded;IP:0:0:0:0:0:0:0:0/0:0:0:0:0:0:0:0'
  openssl ecparam -name prime256v1 -genkey -noout -out "$T/root.key"
  openssl req -x509 -new -key "$T/root.key" -sha256 -days 3650 -subj "/CN=Pin 0 Local Root (home.arpa only)" \
    -addext "basicConstraints=critical,CA:TRUE" -addext "keyUsage=critical,keyCertSign,cRLSign" \
    -addext "nameConstraints=$NC" -addext "subjectKeyIdentifier=hash" -out "$T/root.crt"
  openssl ecparam -name prime256v1 -genkey -noout -out "$T/intermediate.key"
  openssl req -new -key "$T/intermediate.key" -subj "/CN=Pin 0 Local Intermediate (home.arpa only)" -out "$T/int.csr"
  printf 'basicConstraints=critical,CA:TRUE,pathlen:0\nkeyUsage=critical,digitalSignature,keyCertSign,cRLSign\nnameConstraints=%s\nsubjectKeyIdentifier=hash\nauthorityKeyIdentifier=keyid:always\n' "$NC" > "$T/int.ext"
  openssl x509 -req -in "$T/int.csr" -CA "$T/root.crt" -CAkey "$T/root.key" -CAcreateserial -days 1825 -sha256 -extfile "$T/int.ext" -out "$T/intermediate.crt" 2>/dev/null
  for f in root.crt root.key intermediate.crt intermediate.key; do mv "$T/$f" "$D/$f"; done
fi
chmod 0644 "$D/root.crt" "$D/intermediate.crt"; chmod 0600 "$D/root.key" "$D/intermediate.key"
openssl x509 -in "$D/root.crt" -noout -fingerprint -sha256 | cut -d= -f2
