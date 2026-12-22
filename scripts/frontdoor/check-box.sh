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
CP="$(sudo -u "$DOGAN" -H python3 -c 'import json,os;print(json.load(open(os.path.expanduser("~/.config/pin0-dogans/config.json"))).get("port",8481))' 2>/dev/null || echo 8481)"
if curl -s -o /dev/null -m 3 "http://127.0.0.1:$CP/"; then
  p "Calla is listening on 127.0.0.1:$CP"
  code=$(sudo -u "$RUN" curl -s -o /dev/null -w '%{http_code}' -X POST -H 'Content-Type: application/json' -H 'X-Pin0-Ts: 1' -H 'X-Pin0-Nonce: 00000000000000000000000000000000' -H "X-Pin0-Sig: $(printf '0%.0s' $(seq 64))" --data '{"action":"delete","args":{"project":"x"}}' http://127.0.0.1:$CP/api/propose)
  case "$code" in 401|403) p "forged signed call from the build account refused ($code)";; *) f "forged signed call from the build account got $code";; esac
else f "Calla is not running; start it (sudo scripts/frontdoor/switch.sh calla <venv>), then re-run. If it exits at once, run dogan doctor: a missing passphrase shows as WARN passphrase set"; fi
curl -s -m 3 http://127.0.0.1:2019/config/ >/dev/null 2>&1 && f "Caddy admin API answers on 2019" || p "Caddy admin API is off (2019 refused)"
systemctl is-active --quiet caddy && p "caddy.service is running" || f "caddy.service is running"
[ "$(stat -c '%U:%G %a' /etc/caddy/pin0-apps.caddy 2>/dev/null)" = "root:caddy 640" ] && p "pin0-apps.caddy is root:caddy 640" || f "pin0-apps.caddy is root:caddy 640"
B="$(python3 -c 'import json;print(json.load(open("/etc/pin0/frontdoor.json"))["bind"])' 2>/dev/null)"
hc=$(curl -sk -o /dev/null -w '%{http_code}' -m 10 --resolve "pin0.home.arpa:443:$B" https://pin0.home.arpa/ 2>/dev/null)
case "$hc" in 200|302|403) p "front door answers on 443 (HTTP $hc)";; *) f "front door answers on 443 (got '$hc')";; esac
SBR="$(python3 -c 'import json;print(json.load(open("/etc/pin0/run.json"))["sandbox"])')"
sudo -u "$RUN" touch "$SBR/.pin0-probe" 2>/dev/null && { rm -f "$SBR/.pin0-probe"; f "build account can create files in the sandbox root"; } || p "build account cannot create files in the sandbox root ($(stat -c '%a %U:%G' "$SBR"))"
# F1b race: build code swaps projects/racetest/src for a symlink into Calla's home while Calla writes 200 times.
DH="$(getent passwd "$DOGAN" | cut -d: -f6)"; SB="$(python3 -c 'import json;print(json.load(open("/etc/pin0/run.json"))["sandbox"])')"; PY="${DOGAN_PY:-$DH/venv/bin/python}"
if [ -x "$PY" ]; then
  sudo -u "$RUN" mkdir -p "$SB/projects/racetest/src"
  sudo -u "$RUN" bash -c "end=\$((SECONDS+40)); while [ \$SECONDS -lt \$end ]; do rm -rf '$SB/projects/racetest/src'; ln -s '$DH' '$SB/projects/racetest/src'; rm -f '$SB/projects/racetest/src'; mkdir '$SB/projects/racetest/src'; done" & SW=$!
  sudo -u "$DOGAN" "$PY" - "$SB" "$RUN" <<'PYEOF' >/dev/null 2>&1
import sys; from pin0_dogans.sandbox import Sandbox; from pin0_dogans.calla import Calla
sb = Sandbox(sys.argv[1]); c = Calla(sb, {"run_as": sys.argv[2], "runner": "/usr/local/libexec/pin0-run", "publish_bind": "127.0.0.1", "publish_ports": [8500, 8509], "allow": ["127.0.0.1"]})
for i in range(200):
    try: c.write_files("racetest", [{"path": "src/race-canary-%d.txt" % i, "content": "x"}])
    except Exception: pass
PYEOF
  kill $SW 2>/dev/null; wait $SW 2>/dev/null
  n=$(find "$DH" -maxdepth 2 -name 'race-canary-*' 2>/dev/null | wc -l)
  [ "$n" = 0 ] && p "race: 0 of 200 writes landed in $DOGAN's home" || f "race: $n writes landed in $DOGAN's home"
  rm -rf "$SB/projects/racetest"; find "$DH" -maxdepth 2 -name 'race-canary-*' -delete 2>/dev/null
else f "race test needs Calla's python at $PY (set DOGAN_PY)"; fi
echo "$ok passed, $bad failed"; [ "$bad" = 0 ]
