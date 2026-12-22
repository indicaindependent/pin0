#!/usr/bin/env bash
# Pin 0 front door: measure the security properties on the machine after install.sh. Run with sudo. Prints PASS/FAIL lines.
set -u
RUN="${1:-dogan-run}"; DOGAN="${2:-dogan}"; ok=0; bad=0
p() { echo "PASS $1"; ok=$((ok+1)); }; f() { echo "FAIL $1"; bad=$((bad+1)); }
sudo -u "$RUN" test -r /etc/pin0/handoff.key && f "build account can read the handoff key" || p "build account cannot read the handoff key"
sudo -u "$RUN" /usr/bin/python3 -c 'open("/etc/pin0/handoff.key").read()' 2>&1 | grep -q PermissionError && p "build code gets PermissionError on the key" || f "build code did not get PermissionError on the key"
sudo -u "$RUN" test -r "$(getent passwd "$DOGAN" | cut -d: -f6)/.config/pin0-dogans/config.json" && f "build account can read Calla's config" || p "build account cannot read Calla's config"
sudo -l -U "$RUN" 2>/dev/null | grep -q "may run" && f "build account has sudo rights" || p "build account has no sudo rights"
sudo -l -U "$DOGAN" 2>/dev/null | grep -E "NOPASSWD" | grep -qv "($RUN) NOPASSWD: /usr/local/libexec/pin0-run" && f "$DOGAN has sudo beyond the runner" || p "$DOGAN may only run the runner as $RUN"
code=$(sudo -u "$RUN" curl -s -o /dev/null -w '%{http_code}' -X POST -H 'Content-Type: application/json' -H 'X-Pin0-Ts: 1' -H 'X-Pin0-Nonce: 00000000000000000000000000000000' -H "X-Pin0-Sig: $(printf '0%.0s' $(seq 64))" --data '{"action":"delete","args":{"project":"x"}}' http://127.0.0.1:8481/api/propose)
case "$code" in 401|403) p "forged signed call from the build account refused ($code)";; *) f "forged signed call from the build account got $code";; esac
curl -s -m 3 http://127.0.0.1:2019/config/ >/dev/null 2>&1 && f "Caddy admin API answers on 2019" || p "Caddy admin API is off (2019 refused)"
systemctl is-active --quiet caddy && p "caddy.service is running" || f "caddy.service is running"
[ "$(stat -c '%U:%G %a' /etc/caddy/pin0-apps.caddy 2>/dev/null)" = "root:caddy 640" ] && p "pin0-apps.caddy is root:caddy 640" || f "pin0-apps.caddy is root:caddy 640"
B="$(python3 -c 'import json;print(json.load(open("/etc/pin0/frontdoor.json"))["bind"])' 2>/dev/null)"
hc=$(curl -sk -o /dev/null -w '%{http_code}' -m 10 --resolve "pin0.home.arpa:443:$B" https://pin0.home.arpa/ 2>/dev/null)
case "$hc" in 200|302|403) p "front door answers on 443 (HTTP $hc)";; *) f "front door answers on 443 (got '$hc')";; esac
echo "$ok passed, $bad failed"; [ "$bad" = 0 ]
