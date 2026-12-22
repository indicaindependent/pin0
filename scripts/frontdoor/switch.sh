#!/usr/bin/env bash
# Pin 0 front door: switch the Build add-on (Calla) to another installed version, or back, and check the front door.
#   sudo scripts/frontdoor/switch.sh calla <VENV> [--user dogan]   stop the running Calla, start the one in VENV, wait up to 30 s
#   sudo scripts/frontdoor/switch.sh verify                        the page and the front door answer (403 from a machine not in --allow is expected)
# Roll back = run "calla" again with the previous VENV. If Calla does not come up, the evidence is kept BEFORE you roll back.
set -u
die() { echo "switch: $*" >&2; exit 1; }
[ "$(id -u)" = 0 ] || die "run with sudo"
cmd="${1:-}"; shift || true; DOGAN="dogan"
fdval() { python3 -c 'import json,sys;print(json.load(open("/etc/pin0/frontdoor.json")).get(sys.argv[1], sys.argv[2]))' "$1" "$2" 2>/dev/null; }
case "$cmd" in
calla)
  VENV="${1:-}"; shift || true; [ "${1:-}" = "--user" ] && DOGAN="${2:-dogan}"
  [ -x "$VENV/bin/dogan" ] || die "no dogan program in $VENV/bin"
  DH="$(getent passwd "$DOGAN" | cut -d: -f6)"; [ -n "$DH" ] || die "no account $DOGAN"
  PORT="$(sudo -u "$DOGAN" -H python3 -c 'import json,os;print(json.load(open(os.path.expanduser("~/.config/pin0-dogans/config.json"))).get("port",8481))' 2>/dev/null || echo 8481)"
  case "$PORT" in ''|*[!0-9]*) die "Calla port '$PORT' in $DOGAN's config is not a number";; esac
  [ "$PORT" -ge 1024 ] && [ "$PORT" -le 65535 ] || die "Calla port $PORT is outside 1024-65535"
  TS="$(date -u +%Y%m%dT%H%M%SZ)"; LOGD="$DH/.local/state/pin0-dogans"; sudo -u "$DOGAN" mkdir -p "$LOGD"; LOG="$LOGD/calla-$TS.log"
  for pid in $(ss -ltnpH "sport = :$PORT" 2>/dev/null | grep -o 'pid=[0-9]*' | cut -d= -f2 | sort -u); do
    [ "$(stat -c %U "/proc/$pid" 2>/dev/null)" = "$DOGAN" ] && sudo -u "$DOGAN" kill "$pid"
  done
  for _ in $(seq 1 20); do ss -ltnH "sport = :$PORT" | grep -q . || break; sleep 0.5; done
  ss -ltnH "sport = :$PORT" | grep -q . && die "port $PORT is still taken by something that is not $DOGAN's Calla"
  sudo -u "$DOGAN" -H bash -c 'cd ~ && nohup "$1/bin/dogan" serve >>"$2" 2>&1 </dev/null & echo $! > "$3"' _ "$VENV" "$LOG" "$LOGD/calla.pid"
  for _ in $(seq 1 30); do
    curl -s -o /dev/null -m 2 "http://127.0.0.1:$PORT/" && { echo "OK: Calla from $VENV is listening on 127.0.0.1:$PORT. Its log: $LOG"; exit 0; }
    sleep 1
  done
  umask 077; install -d -m 0700 -o root -g root /var/lib/pin0/evidence || die "cannot make /var/lib/pin0/evidence"
  KEEP="$(mktemp "/var/lib/pin0/evidence/switch-$TS.XXXX")" || die "cannot create the evidence file"
  { echo "Calla from $VENV did not listen on 127.0.0.1:$PORT within 30 s ($TS)"; echo "--- last 80 lines of $LOG (read as $DOGAN)"; sudo -u "$DOGAN" tail -n 80 "$LOG"
    echo "--- dogan doctor"; sudo -u "$DOGAN" -H "$VENV/bin/dogan" doctor 2>&1 | tail -n 60; } > "$KEEP" 2>&1
  echo "FAILED: Calla did not come up. Evidence kept in $KEEP. Read it, then roll back with: sudo $0 calla <previous venv>"; exit 1;;
verify)
  B="$(fdval bind '')"; PP="$(fdval page_port 8480)"; [ -n "$B" ] || die "the front door is not installed (/etc/pin0/frontdoor.json)"
  curl -s -o /dev/null -m 5 "http://127.0.0.1:$PP/" && echo "OK: Pin 0 page answers on 127.0.0.1:$PP" || { echo "FAILED: nothing answers on 127.0.0.1:$PP"; exit 1; }
  hc="$(curl -sk -o /dev/null -w '%{http_code}' -m 10 --resolve "pin0.home.arpa:443:$B" https://pin0.home.arpa/)"
  case "$hc" in
    200|302) echo "OK: front door answers (HTTP $hc)";;
    403) echo "OK: front door answers. This machine is not in --allow, so 403 here is expected; check from your PC.";;
    *) echo "FAILED: front door answered '$hc'"; exit 1;;
  esac;;
*) die "usage: switch.sh calla <VENV> [--user dogan] | switch.sh verify";;
esac
