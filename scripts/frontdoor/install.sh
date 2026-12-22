#!/usr/bin/env bash
# Pin 0 front door installer. Run once, as root, on the Pin 0 machine:
#   sudo scripts/frontdoor/install.sh --bind <THIS-MACHINE-LAN-IP> --allow <YOUR-PC-IP>[,<ANOTHER-IP>] --routes <DOGAN-SANDBOX>/routes.json
# Safe to run again (for example to change --allow): the key is kept, the config and firewall rules are rewritten.
# Installs Caddy from its official apt repository, writes the front door config, the handoff key for the Build add-on,
# and a root-owned unit that turns published apps into routes. It does not restart Pin 0 or Calla; it prints how.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
BIND=""; ALLOW=""; ROUTES=""; DOGAN="dogan"; RUNUSER_="dogan-run"; PAGEUSER=""; PAGEPORT="8480"; SANDBOX=""
while [ $# -gt 0 ]; do case "$1" in
  --bind) BIND="$2"; shift 2;; --allow) ALLOW="$2"; shift 2;; --routes) ROUTES="$2"; shift 2;;
  --dogan-user) DOGAN="$2"; shift 2;; --sandbox) SANDBOX="$2"; shift 2;; --page-user) PAGEUSER="$2"; shift 2;; --page-port) PAGEPORT="$2"; shift 2;;
  *) echo "unknown option $1"; exit 2;; esac; done
die() { echo "install: $*" >&2; exit 1; }
[ "$(id -u)" = 0 ] || die "run with sudo"
command -v apt-get >/dev/null && command -v systemctl >/dev/null || die "needs a Debian or Ubuntu system with apt and systemd"
ip4='^([0-9]{1,3}\.){3}[0-9]{1,3}$'
[[ "$BIND" =~ $ip4 ]] || die "--bind must be an IPv4 address"
IFS=',' read -ra ALLOWS <<< "$ALLOW"; [ "${#ALLOWS[@]}" -ge 1 ] || die "--allow needs at least one address"
for a in "${ALLOWS[@]}"; do [[ "$a" =~ $ip4 ]] || die "--allow must be IPv4 addresses, comma-separated"; done
[[ "$PAGEPORT" =~ ^[0-9]{2,5}$ ]] || die "--page-port must be a port number"
[ -n "$ROUTES" ] && [[ "$ROUTES" = /* ]] || die "--routes must be an absolute path inside the dogan sandbox"
id "$DOGAN" >/dev/null 2>&1 || die "no account named $DOGAN (create it first; see docs/BUILD.md)"
[ -n "$SANDBOX" ] || SANDBOX="$(dirname "$ROUTES")"
[ -d "$SANDBOX/projects" ] || die "no projects folder in $SANDBOX (pass --sandbox, the Build sandbox folder)"
if [ -z "$PAGEUSER" ]; then
  pid="$(pgrep -f 'web/server.py' | head -1 || true)"; [ -n "$pid" ] || die "Pin 0 page not running; pass --page-user"
  PAGEUSER="$(ps -o user= -p "$pid" | tr -d ' ')"
fi
[ "$PAGEUSER" != root ] || die "the Pin 0 page must not run as root"
echo "page user: $PAGEUSER   build user: $DOGAN   bind: $BIND   allow: $ALLOW   page port: $PAGEPORT"

if ! command -v caddy >/dev/null; then
  apt-get install --yes debian-keyring debian-archive-keyring apt-transport-https curl gnupg
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' > /etc/apt/sources.list.d/caddy-stable.list
  chmod o+r /usr/share/keyrings/caddy-stable-archive-keyring.gpg /etc/apt/sources.list.d/caddy-stable.list
  apt-get update && apt-get install --yes caddy
fi
command -v setfacl >/dev/null || apt-get install --yes acl
echo "caddy: $(caddy version)"

# handoff key: root-owned, readable only by the page user and the build user (ACL, so no re-login is needed)
install -d -m 0755 -o root -g root /etc/pin0
if [ ! -s /etc/pin0/handoff.key ]; then (umask 077; head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n' > /etc/pin0/handoff.key); fi
chown root:root /etc/pin0/handoff.key; chmod 0600 /etc/pin0/handoff.key
setfacl -m "u:$PAGEUSER:r,u:$DOGAN:r" /etc/pin0/handoff.key
printf '{"routes_file": "%s", "dogan_user": "%s", "bind": "%s", "allow": "%s"}\n' "$ROUTES" "$DOGAN" "$BIND" "$ALLOW" > /etc/pin0/frontdoor.json
chmod 0644 /etc/pin0/frontdoor.json
[ -e "$ROUTES" ] || install -o "$DOGAN" -g "$DOGAN" -m 0644 /dev/null "$ROUTES"
[ -s "$ROUTES" ] || echo '{}' > "$ROUTES"; chown "$DOGAN:$DOGAN" "$ROUTES"

# F1: a second account runs all build code and published apps. It cannot read the key, Calla's home or its config.
id "$RUNUSER_" >/dev/null 2>&1 || useradd --system --no-create-home --home-dir "$SANDBOX/run-home" --shell /usr/sbin/nologin "$RUNUSER_"
groupadd -f dogans-share; usermod -aG dogans-share "$DOGAN"; usermod -aG dogans-share "$RUNUSER_"
install -d -m 0700 -o "$RUNUSER_" -g "$RUNUSER_" "$SANDBOX/run-home"
install -d -m 2770 -o "$DOGAN" -g dogans-share "$SANDBOX/run-logs"
chgrp dogans-share "$SANDBOX" && chmod 0750 "$SANDBOX"
chgrp -R dogans-share "$SANDBOX/projects" && chmod 2770 "$SANDBOX/projects"
setfacl -R -m g:dogans-share:rwX "$SANDBOX/projects" "$SANDBOX/run-logs"; setfacl -R -d -m g:dogans-share:rwX "$SANDBOX/projects" "$SANDBOX/run-logs"
[ -d "$SANDBOX/toolchain" ] && setfacl -R -m "u:$RUNUSER_:rX" "$SANDBOX/toolchain"
[ -d "$SANDBOX/venv" ] && setfacl -R -m "u:$RUNUSER_:rX" "$SANDBOX/venv"
install -d -m 0755 /usr/local/libexec
install -m 0755 -o root -g root "$HERE/pin0-run" /usr/local/libexec/pin0-run
install -m 0644 -o root -g root "$HERE/../../addons/dogans/src/pin0_dogans/serve.py" /usr/local/libexec/pin0-serve.py
printf '{"sandbox": "%s", "run_uid": %s}\n' "$SANDBOX" "$(id -u "$RUNUSER_")" > /etc/pin0/run.json; chmod 0644 /etc/pin0/run.json
printf '%s ALL=(%s) NOPASSWD: /usr/local/libexec/pin0-run\n' "$DOGAN" "$RUNUSER_" > /etc/sudoers.d/pin0-dogans.new
chmod 0440 /etc/sudoers.d/pin0-dogans.new; visudo -cf /etc/sudoers.d/pin0-dogans.new >/dev/null && mv /etc/sudoers.d/pin0-dogans.new /etc/sudoers.d/pin0-dogans || die "sudoers line failed visudo"

# Caddy config
[ -e /etc/caddy/Caddyfile.pre-pin0 ] || cp -a /etc/caddy/Caddyfile /etc/caddy/Caddyfile.pre-pin0 2>/dev/null || true
sed -e "s/@BIND@/$BIND/g" -e "s/@ALLOW@/${ALLOW//,/ }/g" -e "s/@PAGEPORT@/$PAGEPORT/g" "$HERE/Caddyfile.in" > /etc/caddy/Caddyfile
install -m 0640 -o root -g caddy /dev/null /etc/caddy/pin0-apps.caddy; install -d -m 0755 /etc/caddy/pub   # F4: caddy must read it
install -m 0755 -o root -g root "$HERE/pin0-routes" /usr/local/sbin/pin0-routes
sed -e "s#@ROUTES@#$ROUTES#g" "$HERE/pin0-routes.path" > /etc/systemd/system/pin0-routes.path
install -m 0644 "$HERE/pin0-routes.service" /etc/systemd/system/pin0-routes.service
caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
systemctl daemon-reload; systemctl enable --now caddy; systemctl restart caddy
/usr/local/sbin/pin0-routes || true
systemctl enable --now pin0-routes.path

# the local CA's root certificate, for your PC to trust (served at https://pin0.home.arpa/frontdoor-root.crt)
for i in $(seq 1 20); do crt="$(find /var/lib/caddy -path '*authorities/local/root.crt' 2>/dev/null | head -1)"; [ -n "$crt" ] && break; sleep 1; done
[ -n "${crt:-}" ] || die "Caddy did not create its local CA; check: journalctl -u caddy"
install -m 0644 "$crt" /etc/caddy/pub/frontdoor-root.crt

if command -v ufw >/dev/null; then for a in "${ALLOWS[@]}"; do ufw allow from "$a" to "$BIND" port 443 proto tcp comment pin0-frontdoor; done; fi

cat <<EOF

Front door installed.
Root certificate SHA-256 (compare this on your PC before trusting it):
  $(openssl x509 -in /etc/caddy/pub/frontdoor-root.crt -noout -fingerprint -sha256 | cut -d= -f2)

Next, restart the two services on loopback:
  Pin 0 page (as $PAGEUSER):  PIN0_BIND=127.0.0.1 PIN0_PLAIN=1 PIN0_ALLOW=127.0.0.1 PIN0_HANDOFF_KEY=/etc/pin0/handoff.key python3 web/server.py
  Calla (as $DOGAN), in ~/.config/pin0-dogans/config.json:
    "bind": "127.0.0.1", "allow": ["127.0.0.1"], "tls_cert": null, "tls_key": null,
    "handoff_key": "/etc/pin0/handoff.key", "routes_file": "$ROUTES", "publish_ports": [8500, 8509],
    "run_as": "$RUNUSER_", "runner": "/usr/local/libexec/pin0-run"
Check the box: sudo $HERE/check-box.sh
Then do the one-time steps on your PC: docs/FRONT-DOOR.md.
Undo everything: sudo $HERE/uninstall.sh
EOF
