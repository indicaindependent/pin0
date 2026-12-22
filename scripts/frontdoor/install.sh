#!/usr/bin/env bash
# Pin 0 front door installer. Run once, as root, on the Pin 0 machine:
#   sudo scripts/frontdoor/install.sh --bind <THIS-MACHINE-LAN-IP> --allow <YOUR-PC-IP>[,<ANOTHER-IP>] --routes <DOGAN-SANDBOX>/routes.json
# Safe to run again (for example to change --allow): the key is kept, the config and firewall rules are rewritten.
# Installs Caddy from its official apt repository, writes the front door config, the handoff key for the Build add-on,
# and a root-owned unit that turns published apps into routes. It does not restart Pin 0 or Calla; it prints how.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
BIND=""; ALLOW=""; ROUTES=""; DOGAN="dogan"; RUNUSER_="dogan-run"; PAGEUSER=""; PAGEPORT="8480"; SANDBOX=""; KITCACHE=""
while [ $# -gt 0 ]; do case "$1" in
  --bind) BIND="$2"; shift 2;; --allow) ALLOW="$2"; shift 2;; --routes) ROUTES="$2"; shift 2;;
  --dogan-user) DOGAN="$2"; shift 2;; --sandbox) SANDBOX="$2"; shift 2;; --page-user) PAGEUSER="$2"; shift 2;; --page-port) PAGEPORT="$2"; shift 2;; --kit-cache) KITCACHE="$2"; shift 2;;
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
command -v dnsmasq >/dev/null || apt-get install --yes dnsmasq-base

# Pin 0's own CA, limited to home.arpa names. The 1.3.0 Caddy root (if any) is remembered so Connect-Pin0 can retire it.
install -d -m 0755 -o root -g root /etc/pin0
FP="$("$HERE/make-ca.sh" /etc/pin0/ca)"
chown root:root /etc/pin0/ca; chmod 0755 /etc/pin0/ca; chown caddy:caddy /etc/pin0/ca/root.key /etc/pin0/ca/intermediate.key
OURSHA1="$(openssl x509 -in /etc/pin0/ca/root.crt -noout -fingerprint -sha1 | cut -d= -f2 | tr -d ':')"; RETIRE=""
OLDROOT="$(find /var/lib/caddy -path '*authorities/local/root.crt' 2>/dev/null | head -1)"
[ -n "$OLDROOT" ] && RETIRE="$(openssl x509 -in "$OLDROOT" -noout -fingerprint -sha1 | cut -d= -f2 | tr -d ':')"
[ "$RETIRE" = "$OURSHA1" ] && RETIRE=""
# Leaf certificates Caddy stored earlier (under 1.3.0's CA, or after a rollback and re-install) would keep being
# served, so every install clears Caddy's stored local leaf certs; Caddy re-issues them from the Pin 0 CA on restart.
find /var/lib/caddy -type d -path '*/certificates/local' -prune -exec rm -rf {} + 2>/dev/null || true
install -d -m 0755 /etc/caddy/pub; install -m 0644 /etc/pin0/ca/root.crt /etc/caddy/pub/frontdoor-root.crt
python3 "$HERE/render-connect.py" /etc/pin0/ca/root.crt "$BIND" /etc/caddy/pub/connect "$RETIRE" >/dev/null; chmod -R a+rX /etc/caddy/pub

# answer-only DNS for home.arpa names (no recursion), so no PC ever needs a hosts file
sed -e "s/@BIND@/$BIND/g" -e "s/@PORT@/53/g" "$HERE/pin0-dns.conf.in" > /etc/pin0/pin0-dns.conf; chmod 0644 /etc/pin0/pin0-dns.conf
install -m 0644 "$HERE/pin0-dns.service" /etc/systemd/system/pin0-dns.service

# handoff key: root-owned, readable only by the page user and the build user (ACL, so no re-login is needed)
install -d -m 0755 -o root -g root /etc/pin0
if [ ! -s /etc/pin0/handoff.key ]; then (umask 077; head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n' > /etc/pin0/handoff.key); fi
chown root:root /etc/pin0/handoff.key; chmod 0600 /etc/pin0/handoff.key
setfacl -m "u:$PAGEUSER:r,u:$DOGAN:r" /etc/pin0/handoff.key
printf '{"routes_file": "%s", "dogan_user": "%s", "bind": "%s", "allow": "%s", "page_port": %s, "ca": "/etc/pin0/ca/root.crt", "retire_sha1": "%s"}\n' "$ROUTES" "$DOGAN" "$BIND" "$ALLOW" "$PAGEPORT" "$RETIRE" > /etc/pin0/frontdoor.json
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
# the kit's dependencies, offline: a pinned cache checked against KIT-CACHE.sha256 (a release download, not in git)
[ -n "$KITCACHE" ] || KITCACHE="$(ls "$HERE"/../../pin0-kit-cache-*.tgz 2>/dev/null | tail -1 || true)"
if [ -n "$KITCACHE" ]; then
  want="$(cut -c1-64 "$HERE/../../KIT-CACHE.sha256")"; got="$(sha256sum "$KITCACHE" | cut -c1-64)"
  [ "$got" = "$want" ] || die "kit cache $KITCACHE has sha256 $got, expected $want (KIT-CACHE.sha256)"
  KT="$(mktemp -d)"; tar -xzf "$KITCACHE" -C "$KT"; [ -d "$KT/kitcache" ] || die "kit cache has no kitcache folder"
  rm -rf "$SANDBOX/kit-cache"; mv "$KT/kitcache" "$SANDBOX/kit-cache"; rmdir "$KT"
  chown -R "$RUNUSER_:$RUNUSER_" "$SANDBOX/kit-cache"; chmod 0700 "$SANDBOX/kit-cache"; echo "kit cache: installed (sha256 ${got:0:16})"
else
  echo "kit cache: NOT FOUND. Put pin0-kit-cache-*.tgz from the release next to this folder's README and re-run; until then Build uses a normal npm install."
fi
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
systemctl enable pin0-dns.service >/dev/null 2>&1; systemctl restart pin0-dns.service
/usr/local/sbin/pin0-routes || true
systemctl enable --now pin0-routes.path


if command -v ufw >/dev/null; then
  # drop every earlier pin0-frontdoor rule first, so a removed --allow address loses access (highest number first)
  for n in $(ufw status numbered | grep 'pin0-frontdoor' | sed -n 's/^\[ *\([0-9]*\)\].*/\1/p' | sort -rn); do ufw --force delete "$n" >/dev/null; done
  for a in "${ALLOWS[@]}"; do
  ufw allow from "$a" to "$BIND" port 443 proto tcp comment pin0-frontdoor
  ufw allow from "$a" to "$BIND" port 80 proto tcp comment pin0-frontdoor
  ufw allow from "$a" to "$BIND" port 53 proto udp comment pin0-frontdoor
  ufw allow from "$a" to "$BIND" port 53 proto tcp comment pin0-frontdoor
done; fi

cat <<EOF

Front door installed.
Pin 0 root certificate SHA-256 (home.arpa names only). Connect-Pin0 asks for its first 16 characters:
  $FP
Connect-Pin0.ps1 SHA-256. Before running it on a PC, run  Get-FileHash .\Connect-Pin0.ps1  there and check it matches:
  $(sha256sum /etc/caddy/pub/connect/Connect-Pin0.ps1 | cut -d' ' -f1 | tr a-f A-F)

Next, restart the two services on loopback:
  Pin 0 page (as $PAGEUSER):  PIN0_BIND=127.0.0.1 PIN0_PLAIN=1 PIN0_ALLOW=127.0.0.1 PIN0_HANDOFF_KEY=/etc/pin0/handoff.key python3 web/server.py
  Calla (as $DOGAN), in ~/.config/pin0-dogans/config.json:
    "bind": "127.0.0.1", "allow": ["127.0.0.1"], "tls_cert": null, "tls_key": null,
    "handoff_key": "/etc/pin0/handoff.key", "routes_file": "$ROUTES", "publish_ports": [8500, 8509],
    "run_as": "$RUNUSER_", "runner": "/usr/local/libexec/pin0-run"
Check the box: sudo $HERE/check-box.sh
Then, on each allowed PC, once: open http://$BIND/ and run Connect-Pin0.ps1 (docs/FRONT-DOOR.md).
Undo everything: sudo $HERE/uninstall.sh
EOF
