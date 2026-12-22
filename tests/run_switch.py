"""Pin 0 offline tests for v0.14 tie auto-pick and chamber switching (S1-S4). No GPU and no model servers.

The host is loaded with a stub embedding server, then routing and chamber calls are replaced by stubs,
so these cases test the turn logic only: which chamber answers, what text is offered, what the session keeps.
Routing quality is still covered by tests/run_regression.py, and gates by tests/run_units.py (both need the GPU).
Usage: python3 tests/run_switch.py [--host harness/host-v0.15.0.py]   Exit code 0 only if all pass."""
import os, sys, json, io, argparse, importlib.util, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ap = argparse.ArgumentParser(); ap.add_argument('--host', default=os.path.join(ROOT, 'harness', 'host-v0.15.0.py')); a = ap.parse_args()

class _Resp(io.BytesIO): pass
def _fake_urlopen(req, timeout=None):   # only the import-time chamber embeddings reach here
    n = len(json.loads(req.data)['input']); return _Resp(json.dumps({'data': [{'embedding': [1.0, 0.0]} for _ in range(n)]}).encode())
_real = urllib.request.urlopen; urllib.request.urlopen = _fake_urlopen
sp = importlib.util.spec_from_file_location('pin0_host', a.host); h = importlib.util.module_from_spec(sp); sp.loader.exec_module(h)
urllib.request.urlopen = _real

S = {c['slot']: c for c in h.REG}
CALLS = []; ROUTES = []; NEXT = {}
def stub_route(msg, sticky=None):
    ROUTES.append(msg); return NEXT.pop('r', None) or {"kind": "NONE", "why": "stub"}
def stub_chamber(port, c, msg, state, out, now):
    CALLS.append((c['slot'], msg)); state['last_ch'] = {'slot': c['slot'], 't': 0}; return out + f"\n[answer from {c['slot']}]"
h.route = stub_route; h.chamber_turn = stub_chamber
h.voice = lambda *x: ("hi", 0)

res = []
def case(name, ok, detail=''): res.append(ok); print(('PASS' if ok else 'FAIL'), name, '|', detail, flush=True)
def T(st, m): return h._turn07(8091, m, st)
def reset(): CALLS.clear(); ROUTES.clear(); NEXT.clear()
Q = "Plan the overall structure and the main screens for a small recipe-sharing app"
def tie(st, a='02', b='01', q=Q, gate=False):
    NEXT['r'] = {"kind": "TIE", "a": S[a], "b": S[b], "gate": gate}; return T(st, q)

reset(); st = {}; r = tie(st)
case('S1 tie mounts the likelier chamber', r['path'] == 'tie_auto' and CALLS == [('02', Q)] and st['mounted'] == '02', (r['path'], CALLS))
case('S1 tie offers the other chamber', f'Also fits: 01 {S["01"]["title"]}. Reply "01" to hear from it.' in r['out'] and st.get('offer') == '01', r['out'][-90:].replace('\n', ' / '))
reset(); st = {'mounted': '01'}; r = tie(st)
case('S1 tie keeps the mounted chamber if it is in the pair', CALLS == [('01', Q)] and st.get('offer') == '02', CALLS)

reset(); st = {}; tie(st); CALLS.clear(); r = T(st, "01")
want = f"Answer only the {S['01']['title'].lower()} side of this ({str(S['01']['purpose']).split(' Nearest not-this')[0].rstrip('.')}): {Q}"
case('S2 "01" re-asks the previous question in 01', r['path'] == 'chamber_switch' and CALLS == [('01', want)] and ROUTES == [Q], (r['path'], CALLS[:1]))
case('S2 switch mounts the chamber and keeps the original question', st['mounted'] == '01' and st['prev'] == Q, (st.get('mounted'), st.get('prev', '')[:40]))
CALLS.clear(); r = T(st, "switch to 2")
case('S2 repeated switch re-asks the ORIGINAL question', r['path'] == 'chamber_switch' and CALLS and CALLS[0][0] == '02' and CALLS[0][1].endswith(Q), CALLS[:1])
for m, slot in [("use 3", '03'), ("mount 4", '04'), ("try 5", '05'), ("chamber 6", '06'), ("03", '03')]:
    reset(); st = {'prev': Q}; r = T(st, m)
    case(f'S2 "{m}" switches to {slot}', r['path'] == 'chamber_switch' and CALLS and CALLS[0][0] == slot, (r['path'], CALLS[:1]))

reset(); st = {}; tie(st); CALLS.clear(); ROUTES.clear(); r = T(st, "1")
case('S3 bare "1" right after an offer for 01 switches', r['path'] == 'chamber_switch' and CALLS and CALLS[0][0] == '01', (r['path'], CALLS[:1]))
reset(); st = {}; tie(st, a='01', b='02'); CALLS.clear(); ROUTES.clear(); r = T(st, "1")
case('S3 bare "1" after an offer for a DIFFERENT slot is routed, not a switch', r['path'] != 'chamber_switch' and ROUTES == ["1"], (r['path'], ROUTES))
reset(); st = {'prev': Q}; r = T(st, "1")
case('S3 bare digit with no offer is routed', r['path'] != 'chamber_switch' and ROUTES == ["1"], (r['path'], ROUTES))
reset(); st = {}; tie(st); NEXT['r'] = {"kind": "CHAMBER", "c": S['02'], "gate": False}; T(st, "and what about the database?"); ROUTES.clear(); CALLS.clear(); r = T(st, "1")
case('S3 the offer lives exactly one turn', r['path'] != 'chamber_switch' and ROUTES == ["1"] and 'offer' not in st, (r['path'], ROUTES))
reset(); st = {}; tie(st); CALLS.clear(); r = T(st, "02")
case('S3 "02" always counts (here: the mounted chamber)', r['path'] == 'switch_same', r['path'])

reset(); st = {}; tie(st); CALLS.clear(); ROUTES.clear(); r = T(st, "02")
case('S4 switching to the mounted chamber makes no model call', r['kind'] == 'SWITCH_SAME' and CALLS == [] and ROUTES == [] and r['out'] == f"Already on 02: {S['02']['title']}. Ask your next question, or reply with another chamber number.", r['out'])

reset(); st = {}; r = T(st, "02")
case('N switch with no previous question is routed', r['path'] != 'chamber_switch' and ROUTES == ["02"], (r['path'], ROUTES))
reset(); saved = S['03']['status']; S['03']['status'] = 'EMPTY'; st = {'prev': Q}; r = T(st, "03"); S['03']['status'] = saved
case('N switch to a non-CONNECTED slot is routed', r['path'] != 'chamber_switch' and ROUTES == ["03"], (r['path'], ROUTES))
HELDQ = "Delete my old repo now"
reset(); st = {}; NEXT['r'] = {"kind": "CHAMBER", "c": S['05'], "gate": True}; T(st, HELDQ); r = T(st, "02")
case('N held message then "02": nothing to replay, routed', 'held' in st and r['path'] != 'chamber_switch' and ROUTES[-1] == "02" and not any(HELDQ in m for _, m in CALLS), (r['path'], CALLS))
reset(); st = {}; NEXT['r'] = {"kind": "CHAMBER", "c": S['01'], "gate": False}; T(st, Q); NEXT['r'] = {"kind": "CHAMBER", "c": S['05'], "gate": True}; T(st, HELDQ); CALLS.clear(); r = T(st, "02")
case('N held message then "02" replays the earlier routed question, never the held text', r['path'] == 'chamber_switch' and CALLS and CALLS[0][1].endswith(Q) and HELDQ not in CALLS[0][1], CALLS[:1])
reset(); st = {}; r = tie(st, gate=True)
case('N gated tie holds: no chamber call, no offer', 'held' in st and CALLS == [] and 'offer' not in st and 'Nothing' in r['out'], (r['path'], r['out'][:60]))

print(f"{sum(res)}/{len(res)} passed", flush=True); sys.exit(0 if all(res) else 1)
