#!/usr/bin/env bash
# Undo the Pin 0 front door: stop Caddy, remove the routes unit, the key and the firewall rule, and restore any
# Caddyfile that was there before. Caddy stays installed but disabled. Then start Pin 0 and Calla the old way.
set -uo pipefail
[ "$(id -u)" = 0 ] || { echo "run with sudo" >&2; exit 1; }
BIND=""; ALLOW=""
if [ -r /etc/pin0/frontdoor.json ]; then
  BIND="$(python3 -c 'import json;print(json.load(open("/etc/pin0/frontdoor.json"))["bind"])')"
  ALLOW="$(python3 -c 'import json;print(json.load(open("/etc/pin0/frontdoor.json"))["allow"])')"
fi
systemctl disable --now pin0-routes.path 2>/dev/null
rm -f /etc/systemd/system/pin0-routes.path /etc/systemd/system/pin0-routes.service /usr/local/sbin/pin0-routes
systemctl daemon-reload
systemctl disable --now caddy 2>/dev/null
if [ -e /etc/caddy/Caddyfile.pre-pin0 ]; then mv -f /etc/caddy/Caddyfile.pre-pin0 /etc/caddy/Caddyfile; fi
rm -f /etc/caddy/pin0-apps.caddy /etc/caddy/pub/frontdoor-root.crt
if command -v ufw >/dev/null && [ -n "$BIND" ] && [ -n "$ALLOW" ]; then IFS=',' read -ra AS <<< "$ALLOW"; for a in "${AS[@]}"; do ufw delete allow from "$a" to "$BIND" port 443 proto tcp; done; fi
rm -f /etc/sudoers.d/pin0-dogans /usr/local/libexec/pin0-run /usr/local/libexec/pin0-serve.py
rm -rf /etc/pin0
id dogan-run >/dev/null 2>&1 && userdel dogan-run
echo "Front door removed. Set run_as back to null in Calla's config. Start Pin 0 the old way (its own TLS on your LAN address and its own ufw rule) and Calla with its previous config."
systemctl disable --now pin0-dns.service 2>/dev/null || true; rm -f /etc/systemd/system/pin0-dns.service /etc/pin0/pin0-dns.conf; rm -rf /etc/caddy/pub/connect; systemctl daemon-reload
echo "Pin 0 CA kept in /etc/pin0/ca (so a reinstall keeps PCs connected); delete it to retire it. On each PC: Connect-Pin0.ps1 -Remove"
