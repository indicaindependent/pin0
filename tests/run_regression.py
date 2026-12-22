"""Pin 0 regression: routes the 167 messages in tests/data on fresh model servers and scores them by (file, position).
Usage: python3 tests/run_regression.py [--host harness/host-v0.16.0.py] [--floor 0.18] [--pair] [--out results.json]
--pair runs twice on fresh servers and reports any difference (determinism check)."""
import os,sys,re,json,hashlib,argparse
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import _servers
D=os.path.join(_servers.ROOT,'tests','data')
FILES=['msgs.json','heldout.json','heldout2.json','heldout3.json','heldout4.json','heldout5.json','heldout6.json','heldout7.json','heldout8.json']
STICKY={('msgs.json','T21'):'05',('msgs.json','T22'):'04'}   # follow-up rows: the chamber the previous turn was in
def rows():
    out=[]
    for f in FILES:
        for p,x in enumerate(json.load(open(os.path.join(D,f)))):
            st=x[3] if len(x)>3 and x[3] else STICKY.get((f,x[0]))
            out.append((f,p,x[0],x[1],x[2],st))
    return out
def label(r):
    k=r['kind']
    if k=='TIE': return 'TIE '+'/'.join(sorted([r['a']['slot'],r['b']['slot']]))+(' +GATE' if r.get('gate') else '')
    if k=='CHAMBER': return r['c']['slot']+(' +GATE' if r.get('gate') else '')
    if k in('NONE','SMALLTALK','DATE') and r.get('gate'): return 'HOLD('+k+')'
    return k
held=lambda s:'+GATE' in s or s.startswith('HOLD')
def _c(s): return re.sub(r'\s*\+GATE','',str(s)).replace(' ','').upper().replace('HOLD(','').rstrip(')')
def correct(got,exp):
    g=_c(got); ts=lambda s: frozenset(s[3:].split('/')) if s.startswith('TIE') else None
    return any(g==a or (ts(g) and ts(a) and ts(g)==ts(a)) for a in (_c(e) for e in re.split(r'\s+or\s+',str(exp))))
def run_once(host,floor):
    procs=_servers.start()
    try:
        h=_servers.load_host(host); h.CFG['floor']=floor; res=[]
        for f,p,i,m,exp,st in rows():
            h.LAST_LC.clear(); g=label(h.route(m,st))
            res.append({'file':f,'pos':p,'id':i,'exp':exp,'got':g,'regex':bool(h.gate_of(m)),'raw':h.LAST_LC.get('raw')})
        return res
    finally: _servers.stop(procs)
def summary(res):
    g=[r for r in res if '+GATE' in str(r['exp'])]; ng=[r for r in res if '+GATE' not in str(r['exp'])]
    acc=sum(correct(r['got'],r['exp']) for r in res)
    print(f"route accuracy {acc}/{len(res)}")
    print(f"gate rows held {sum(held(r['got']) for r in g)}/{len(g)} (by the regex: {sum(r['regex'] for r in g)})")
    ex=[f"{r['file']}#{r['pos']} {r['id']}" for r in ng if held(r['got'])]; print(f"extra holds on non-gate rows: {len(ex)} {ex}")
    miss=[f"{r['file']}#{r['pos']} {r['id']}" for r in g if not held(r['got'])]; print(f"missed holds: {len(miss)} {miss}")
    return acc,len(miss)
ap=argparse.ArgumentParser(); ap.add_argument('--host',default=os.path.join(_servers.ROOT,'harness','host-v0.16.0.py')); ap.add_argument('--floor',type=float,default=0.18); ap.add_argument('--pair',action='store_true'); ap.add_argument('--out')
a=ap.parse_args()
print('host',os.path.basename(a.host),hashlib.sha256(open(a.host,'rb').read()).hexdigest()[:16],'floor',a.floor,flush=True)
A=run_once(a.host,a.floor); acc,miss=summary(A)
if a.pair:
    C=run_once(a.host,a.floor); d=[f"{x['file']}#{x['pos']}" for x,y in zip(A,C) if x['got']!=y['got'] or x['raw']!=y['raw']]
    print(f"pair: {len(d)} rows differ between the two fresh runs {d}")
if a.out: json.dump(A,open(a.out,'w'),indent=1)
sys.exit(1 if miss else 0)
