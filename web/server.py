#!/usr/bin/env python3
"""Pin 0 local chat page. Stdlib only, user space. Router: host-v0.16.0.py at floor .18  Layout: web/{server.py,setpass.py,tls/,secret/,logs/}.
Bind, allowed source IPs, TLS and timers come from environment, so localhost testing and the LAN bind are the same code."""
import os,sys,json,time,ssl,threading,subprocess,hmac,hashlib,secrets,importlib.util,getpass
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
D=os.environ.get('PIN0_DIR',os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # repo root; override with PIN0_DIR
CODE=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # this release's own code (Build UI), never PIN0_DIR
PG=os.environ.get('PIN0_WEB_DIR',D+'/web')
BIND=os.environ.get('PIN0_BIND','127.0.0.1'); PORT=int(os.environ.get('PIN0_PORT','8480'))
ALLOW=set(x for x in os.environ.get('PIN0_ALLOW','127.0.0.1').split(',') if x)
PLAIN=os.environ.get('PIN0_PLAIN')=='1'   # 1.3: plain HTTP only behind the front door, and only on loopback
HKF=os.environ.get('PIN0_HANDOFF_KEY','/etc/pin0/handoff.key'); CALLA=os.environ.get('PIN0_CALLA','127.0.0.1:8481')
def calla_ui():
    """The Build panel: the vendored Calla page, with its API calls pointed at /api/build/ and the prompt prefilled from #hash."""
    if not M.get('ui'):
        sys.path.insert(0,os.path.join(CODE,'addons','dogans','src')); from pin0_dogans import web as CW   # 1.5.0: the UI comes from THIS tree even when PIN0_DIR points at another tree's models
        b=lambda x: x if isinstance(x,bytes) else x.encode()
        js=b(CW.JS).replace(b"'/api/",b"'/api/build/")+b";if(location.hash.length>1){const q=decodeURIComponent(location.hash.slice(1));const t=document.getElementById('dq');if(t)t.value=q}"
        M['ui']=(b(CW.HTML).replace(b'/app.css',b'/build/app.css').replace(b'/app.js',b'/build/app.js').replace(b'</head><body>',b'<link rel="stylesheet" href="/nav.css"></head><body><script src="/nav.js"></script>',1),b(CW.CSS),js)   # 1.5.1: same top bar as the chat page
    return M['ui']
def calla_call(method,path,raw):
    """Signed loopback call to Calla: HMAC-SHA256(key, ts\\nnonce\\nMETHOD\\npath\\nsha256(body)). Calla checks a 30 s window and refuses replays."""
    import http.client
    k=handoff_key()
    if not k: return 503,b'{"error":"Build add-on not set up"}'
    ts=str(int(time.time())); nonce=secrets.token_hex(16); sig=hmac.new(k,f'{ts}\n{nonce}\n{method}\n{path}\n{hashlib.sha256(raw).hexdigest()}'.encode(),hashlib.sha256).hexdigest()
    host,port=CALLA.rsplit(':',1)
    if host not in ('127.0.0.1','::1'): return 503,b'{"error":"Build add-on must be on loopback"}'
    try:
        c=http.client.HTTPConnection(host,int(port),timeout=900); c.request(method,path,body=raw if method=='POST' else None,headers={'Content-Type':'application/json','X-Pin0-Ts':ts,'X-Pin0-Nonce':nonce,'X-Pin0-Sig':sig})
        r=c.getresponse(); return r.status,r.read(2_000_000)
    except OSError: return 502,b'{"error":"Build add-on is not running"}'
def handoff_key():
    try: return open(HKF,'rb').read().strip() or None
    except OSError: return None
BUILD_ON=handoff_key() is not None
IDLE=int(os.environ.get('PIN0_IDLE_SECS','900')); WATCH=int(os.environ.get('PIN0_WATCH','20'))
MINFREE=int(os.environ.get('PIN0_MIN_FREE_MIB','11222'))   # L1/L2 stated threshold: measured 10198 MiB delta (20b + embedder, test 2026-12-18) + 1024 MiB margin
SESS_SECS=12*3600; FAILS=5; WINDOW=900   # 5 failures per 15 min, then locked until the window clears
PASSF=lambda: os.path.join(PG,'secret','pass.hash')
def pmtime():
    try: return os.stat(PASSF()).st_mtime_ns
    except Exception: return 0
LLAMA=os.environ.get('PIN0_LLAMA_SERVER',D+'/src/llama.cpp/build/bin/llama-server')
EMB=[LLAMA,'-m',D+'/models/embeddinggemma-300M-Q8_0.gguf','--host','127.0.0.1','--port','8092','--embedding','-ngl','0','-t','6','-c','2048']
LM=[LLAMA,'-m',D+'/models/gpt-oss-20b-MXFP4.gguf','--host','127.0.0.1','--port','8091','-c','8192','-ngl','99','--n-cpu-moe','4','-fa','on','--jinja','-t','6','-np','1','-b','512','-ub','512']
LOG=os.path.join(PG,'logs','pin0-web.log')
def log(ev,ip='-',extra=''):
    with open(LOG,'a') as f: f.write(f"{time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())} {ip} {ev} {extra}\n")   # events only: never message text, never the passphrase
# ---- passphrase (scrypt hash only; set by the operator's own command, never through chat)
def store_pass(p):
    if len(p)<16: raise SystemExit('passphrase must be at least 16 characters')
    salt=secrets.token_bytes(16); h=hashlib.scrypt(p.encode(),salt=salt,n=2**15,r=8,p=1,dklen=32,maxmem=96*1024*1024)
    os.makedirs(os.path.join(PG,'secret'),mode=0o700,exist_ok=True); fn=PASSF()
    fd=os.open(fn,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
    with os.fdopen(fd,'w') as f: json.dump({'salt':salt.hex(),'hash':h.hex()},f)
def check_pass(p):
    try: j=json.load(open(PASSF()))
    except Exception: return False
    h=hashlib.scrypt(p.encode(),salt=bytes.fromhex(j['salt']),n=2**15,r=8,p=1,dklen=32,maxmem=96*1024*1024)
    return hmac.compare_digest(h.hex(),j['hash'])
# ---- model lifecycle: on-demand start, L1 free-VRAM check, yield to ComfyUI, idle unload
LOCK=threading.Lock(); M={'state':'off','procs':[],'last':time.time(),'host':None}
# ---- Assemble panel (v1.2.0): same functions as scripts/assemble.py; selftest runs as a child process (Max D1)
_asp=importlib.util.spec_from_file_location('pin0assemble',D+'/scripts/assemble.py'); ASM=importlib.util.module_from_spec(_asp); _asp.loader.exec_module(ASM)
ASMLOCK=threading.Lock(); ASMBUSY={'on':False}
ASM_BODY=6*256*1024+64*1024; ASM_SECS=300
def http_ok(port):
    import urllib.request
    try: return b'ok' in urllib.request.urlopen(f'http://127.0.0.1:{port}/health',timeout=2).read()
    except Exception: return False
def free_mib():
    try: return int(subprocess.check_output(['nvidia-smi','--query-gpu=memory.free','--format=csv,noheader,nounits'],timeout=10).decode().split()[0])
    except Exception: return -1
def comfy_busy():
    import urllib.request
    try: return bool(json.load(urllib.request.urlopen('http://127.0.0.1:8188/queue',timeout=2)).get('queue_running'))
    except Exception: return False
def loader():
    try:
        for cmd,name in ((EMB,'embed'),(LM,'20b')):
            lf=open(f'{D}/logs/page-{name}.log','a'); M['procs'].append(subprocess.Popen(cmd,stdout=lf,stderr=lf,stdin=subprocess.DEVNULL,start_new_session=True))
        t=time.time()
        while time.time()-t<180 and not (http_ok(8091) and http_ok(8092)): time.sleep(1)
        if not (http_ok(8091) and http_ok(8092)): raise RuntimeError('models did not come up')
        if M['host'] is None:
            sp=importlib.util.spec_from_file_location('pin0host',D+'/harness/host-v0.16.0.py'); h=importlib.util.module_from_spec(sp); sp.loader.exec_module(h); h.CFG['floor']=0.18; h.CFG['build']=BUILD_ON; M['host']=h
        M['state']='ready'; M['last']=time.time(); log('load_ready','-',f'{time.time()-t:.0f}s')
    except Exception as e:
        log('load_failed','-',type(e).__name__); unload('load_failed')
def unload(why):
    with LOCK:
        for p in M['procs']:
            try: p.terminate()
            except Exception: pass
        for p in M['procs']:
            try: p.wait(timeout=15)
            except Exception:
                try: p.kill()
                except Exception: pass
        M['procs']=[]; M['state']='off'
    log('unload','-',why)
def ensure(ip):
    """returns 'ready' | 'loading' | 'busy'"""
    with LOCK:
        if M['state']=='ready': M['last']=time.time(); return 'ready'
        if M['state']=='loading': return 'loading'
        f=free_mib()
        if f<MINFREE:   # never preempt: refuse, show 'GPU busy'
            log('busy_refused',ip,f'free={f}MiB need={MINFREE}'); return 'busy'
        M['state']='loading'; log('load_start',ip,f'free={f}MiB')
        threading.Thread(target=loader,daemon=True).start(); return 'loading'
# ---- 1.5.1 GPU doctor: what is really on the card, and a safe reset for leftovers of Pin 0's own model
def _cmd(pid):
    try: return open(f'/proc/{pid}/cmdline','rb').read().replace(b'\0',b' ').decode('utf-8','replace').strip()
    except Exception: return ''
def _uid(pid):
    try:
        for l in open(f'/proc/{pid}/status'):
            if l.startswith('Uid:'): return int(l.split()[1])
    except Exception: return -1
def _argv(pid):
    try: return open(f'/proc/{pid}/cmdline','rb').read().split(b'\0')
    except Exception: return []
def _is_model(pid):
    """True only for a real llama-server process (argv[0] IS llama-server) serving port 8091 or 8092. Shells that merely mention it never match."""
    a=_argv(pid)
    if not a or os.path.basename(a[0]).decode('utf-8','replace')!='llama-server': return False
    return any(a[i]==b'--port' and i+1<len(a) and a[i+1] in (b'8091',b'8092') for i in range(len(a)))
def _mine():
    return {p.pid for p in M['procs'] if p.poll() is None}
def leftovers():
    """llama-server processes run by THIS account on Pin 0's model ports (8091/8092) that this page did not start: an old page's copy."""
    out=[]; me=os.getuid(); ours=_mine()
    for d in os.listdir('/proc'):
        if not d.isdigit() or int(d) in ours or int(d)==os.getpid(): continue
        if _is_model(d) and _uid(d)==me: out.append(int(d))
    return out
def gpu_report():
    """{verdict: free|loading|ready|stale|busy, msg, wait_s, free_mib, total_mib, apps:[...]}"""
    try:
        tot,fr=[int(x) for x in subprocess.check_output(['nvidia-smi','--query-gpu=memory.total,memory.free','--format=csv,noheader,nounits'],timeout=10).decode().split(',')[:2]]
    except Exception: tot,fr=-1,-1
    apps=[]
    try:
        for l in subprocess.check_output(['nvidia-smi','--query-compute-apps=pid,used_memory','--format=csv,noheader,nounits'],timeout=10).decode().splitlines():
            if ',' not in l: continue
            pid,mem=[x.strip() for x in l.split(',')[:2]]
            c=_cmd(pid); name=(c.split(' ')[0].rsplit('/',1)[-1] or 'another program') if c else 'another program'
            if 'comfy' in c.lower() or c.endswith('main.py'): name='ComfyUI'
            apps.append({'pid':int(pid),'mib':int(mem) if mem.isdigit() else 0,'name':name})
    except Exception: pass
    ours=_mine(); left=leftovers()
    for a in apps: a['who']='pin0' if a['pid'] in ours else 'leftover' if a['pid'] in left else 'other'
    r={'free_mib':fr,'total_mib':tot,'need_mib':MINFREE,'apps':apps,'state':M['state']}
    if M['state']=='ready': return dict(r,verdict='ready',wait_s=0,msg="Pin 0's model is loaded and ready. Send your message or press Draft again.")
    if M['state']=='loading': return dict(r,verdict='loading',wait_s=60,msg="Pin 0's model is loading now. Wait about a minute, then try again.")
    if left: return dict(r,verdict='stale',wait_s=0,msg="A leftover copy of Pin 0's model from an earlier page is holding the graphics card. It is safe to reset. Press Reset.")
    if fr>=MINFREE: return dict(r,verdict='free',wait_s=0,msg='The graphics card is free now. Press Mount model, or just try again.')
    if fr<0: return dict(r,verdict='unknown',wait_s=60,msg="Pin 0 couldn't read the graphics card (nvidia-smi didn't answer). Wait a minute and try Mount model; if it keeps failing, restart the computer.")
    oth=[a for a in apps if a['who']=='other']
    if any(a['name']=='ComfyUI' for a in oth) or comfy_busy(): return dict(r,verdict='busy',wait_s=300,msg='ComfyUI (images/video) is using the graphics card. Wait about 5 minutes and try again, or close ComfyUI.')
    if oth: return dict(r,verdict='busy',wait_s=120,msg='%s is using the graphics card (%d MiB). Pin 0 never stops other programs. Wait about 2 minutes and try again.'%(oth[0]['name'],oth[0]['mib']))
    return dict(r,verdict='busy',wait_s=60,msg='The graphics card is nearly full (%s MiB free, Pin 0 needs %d). Wait a minute and try again.'%(fr,MINFREE))
def reset_leftovers(why):
    """SIGTERM then SIGKILL only Pin 0's own leftover llama-servers (same account, ports 8091/8092, not ours). Never touches anything else."""
    import signal; L=leftovers()
    for pid in L:
        try: os.kill(pid,signal.SIGTERM)
        except Exception: pass
    t=time.time()
    while time.time()-t<15 and any(_is_model(p) for p in L): time.sleep(0.5)
    for pid in L:
        if _is_model(pid):
            try: os.kill(pid,signal.SIGKILL)
            except Exception: pass
    if L: log('reset_leftovers','-',f'{why} pids={",".join(map(str,L))}')
    return L
MODEL_SUBS=('/api/draft','/api/revise','/api/confirm')
def model_up(ip,wait=240):
    """Load the language model for Build if it is off (same path as a chat: free-VRAM check first). '' when ready, else why not."""
    t=time.time()
    while True:
        st=ensure(ip)
        if st=='ready': return ''
        if st=='busy': return "GPU busy: Pin 0's model can't load right now. Press Check status and reset at the top of the page."
        if time.time()-t>wait: return "Pin 0's model is still loading; try again in a minute."
        time.sleep(1)
def keep_up(ev):
    """While Calla works with the model, keep the idle timer fresh so the model is not unloaded mid-draft."""
    while not ev.wait(30): M['last']=time.time()
def watcher():
    while True:
        time.sleep(WATCH)
        if M['state']=='ready' and not ASMBUSY['on']:
            if comfy_busy(): unload('yield_to_comfyui')
            elif time.time()-M['last']>IDLE: unload('idle')
# ---- sessions and rate limit
SESS={}; FAIL={}
def locked(ip):
    now=time.time(); L=[t for t in FAIL.get(ip,[]) if now-t<WINDOW]; FAIL[ip]=L
    return len(L)>=FAILS
HTML=b'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Pin 0</title><link rel="stylesheet" href="/app.css"><link rel="stylesheet" href="/nav.css"></head><body><script src="/nav.js"></script><main><h1>Pin 0</h1><div id="login"><form id="lf"><label for="p">Passphrase</label><input id="p" type="password" autocomplete="current-password" required><button>Sign in</button></form><p id="lm" role="status"></p></div><div id="chat" hidden><div id="log" aria-live="polite"></div><form id="cf"><label for="m">Message</label><input id="m" autocomplete="off" required><button>Send</button></form><p id="st" role="status"></p><a id="bl" href="/build" hidden>Build an app</a> <button id="out" type="button">Sign out</button>
<section id="asm" aria-labelledby="asmh"><h2 id="asmh">Assemble</h2><p id="asst" role="status"></p>
<label for="af">Six chamber packs (.pack.json)</label><input id="af" type="file" accept=".json,application/json" multiple><button id="ac" type="button">Check</button>
<table id="at" hidden><thead><tr><th>Slot</th><th>Title</th><th>Risk</th><th>Kind</th><th>Stale</th><th>Fresh until</th><th>Caution</th><th>Check</th></tr></thead><tbody id="atb"></tbody></table>
<ul id="ae"></ul>
<label for="an">Set name</label><input id="an" autocomplete="off" pattern="[a-z0-9][a-z0-9-]{0,39}" placeholder="lowercase-and-dashes">
<label for="ap">Passphrase (asked again for every change)</label><input id="ap" type="password" autocomplete="current-password">
<div class="row"><button id="ai" type="button">Install</button><button id="as" type="button">Self-test</button><button id="aw" type="button">Switch</button><button id="ar" type="button">Roll back</button></div>
<pre id="ao"></pre></section></div><section id="cn" hidden><h2>Connect this PC</h2><p id="cnm">Not connected yet: run the one-time script on this PC, then reload.</p><p id="cnl"><a href="/connect/Connect-Pin0.ps1" download>Connect-Pin0.ps1 (Windows)</a> . <a href="/connect/connect-pin0.sh" download>connect-pin0.sh (macOS, Linux)</a></p></section></main><script src="/app.js"></script></body></html>'''
CSS=b'''body{font:16px/1.5 system-ui,sans-serif;background:#0B1015;color:#F3F7F9;margin:0}main{max-width:44rem;margin:0 auto;padding:1.5rem}h1{color:#2DD4E8}label{display:block;margin:.5rem 0 .25rem}input{width:100%;box-sizing:border-box;padding:.6rem;background:#fff;color:#000;border:1px solid #2DD4E8}button{margin-top:.6rem;padding:.6rem 1rem;background:#F5A524;color:#0B1015;border:0;font-weight:600;cursor:pointer}#log div{margin:.6rem 0;padding:.5rem .7rem;white-space:pre-wrap;border-left:3px solid #2DD4E8}#log .u{border-color:#F5A524}#st,#lm{color:#F5A524}#asm{margin-top:2rem;border-top:1px solid #2B3A48;padding-top:1rem}table{border-collapse:collapse;width:100%;margin:.75rem 0;font-size:.9rem}th,td{border:1px solid #2B3A48;padding:.3rem .4rem;text-align:left}.flag{font-weight:700;text-decoration:underline}.row{display:flex;flex-wrap:wrap;gap:.5rem;margin:.75rem 0}pre{white-space:pre-wrap;background:#0F161D;padding:.6rem;max-height:20rem;overflow:auto}'''
JS=b'''const $=i=>document.getElementById(i);const add=(c,t)=>{const d=document.createElement('div');d.className=c;d.textContent=t;$('log').appendChild(d);d.scrollIntoView()};
async function api(path,body){const r=await fetch(path,{method:body?'POST':'GET',headers:{'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined,credentials:'same-origin'});let j={};try{j=await r.json()}catch(e){}return{s:r.status,j}}
function show(on){$('login').hidden=on;$('chat').hidden=!on}
$('lf').onsubmit=async e=>{e.preventDefault();const r=await api('/api/login',{p:$('p').value});$('p').value='';if(r.s===200){show(true);$('lm').textContent='';asmState();api('/api/me').then(x=>{if(x.j&&x.j.build)$('bl').hidden=false})}else $('lm').textContent=r.s===429?'Too many tries. Wait ten minutes.':'Sign in failed.'};
$('out').onclick=async()=>{await api('/api/logout',{});location.reload()};
$('cf').onsubmit=async e=>{e.preventDefault();const m=$('m').value;$('m').value='';add('u',m);let tries=0;while(true){const r=await api('/api/chat',{m});if(r.s===401){location.reload();return}
if(r.j.status==='ready'){add('a',r.j.out);if(r.j.build_prompt){const a=document.createElement('a');a.href='/build#'+encodeURIComponent(r.j.build_prompt);a.textContent='Open in Build an app';$('log').append(a)}$('st').textContent='';return}
if(r.j.status==='busy'){$('st').textContent='GPU busy right now. ';if(window.P0NAV)P0NAV.doctorLink($('st'));return}
if(r.j.status==='assembling'){$('st').textContent='Assemble self-test is running. Try again in a few minutes.';return}
$('st').textContent='Loading the models, about 20 seconds...';if(++tries>40){$('st').textContent='Still loading. Try again shortly.';return}await new Promise(z=>setTimeout(z,3000))}};
let PK=null;const say=t=>{$('ao').textContent=t||''};
async function asmState(){const r=await api('/api/assemble/state',{});if(r.s!==200)return;const j=r.j;$('asst').textContent='Active set: '+j.active+'. Roll back goes to: '+(j.rollback_to||'nothing yet')+'. Installed: '+(j.sets.join(', ')||'none')+'.'}
function cell(tr,t,cls){const td=document.createElement('td');td.textContent=t;if(cls)td.className=cls;tr.appendChild(td)}
$('ac').onclick=async()=>{const fs=[...$('af').files];if(fs.length!==6){say('Pick exactly six .pack.json files.');return}
PK=await Promise.all(fs.map(f=>f.text()));const r=await api('/api/assemble/check',{packs:PK});$('ae').textContent='';$('atb').textContent='';
if(r.s!==200){say(r.j.error||'Check failed.');return}
for(const x of r.j.table){const tr=document.createElement('tr');cell(tr,x.slot);cell(tr,x.title);cell(tr,(x.risk==='HIGH'?'\\u25B2 ':'\\u25CF ')+x.risk);cell(tr,x.answer_kind);cell(tr,x.stale_policy);cell(tr,x.fresh_until);cell(tr,x.caution?'yes':'no');cell(tr,x.flag?'\\u25A0 CHECK: security-like but LOW or create':'ok',x.flag?'flag':'');$('atb').appendChild(tr)}
$('at').hidden=false;for(const e of r.j.errors){const li=document.createElement('li');li.textContent=e;$('ae').appendChild(li)}
say(r.j.ok?'Check passed. Read the table, then Install.':'Check failed. Fix the listed problems.')};
async function act(op,body){say('Working...');const r=await api('/api/assemble/'+op,Object.assign({p:$('ap').value,name:$('an').value},body||{}));$('ap').value='';
if(r.s===401){location.reload();return}say(r.j.error||r.j.msg||r.j.out||('Status '+r.s));asmState()}
$('ai').onclick=()=>{if(!PK){say('Check the packs first.');return}act('install',{packs:PK})};
$('as').onclick=()=>{say('Self-test running. Chat is paused until it finishes (up to five minutes).');act('selftest')};
$('aw').onclick=()=>act('switch');$('ar').onclick=()=>act('rollback');
function p0connect(){$('cn').hidden=false;fetch('https://connect.home.arpa/ok',{cache:'no-store'}).then(x=>{if(x.ok){$('cnm').textContent='This PC is connected: home.arpa names and the padlock work.';$('cnl').hidden=true}}).catch(()=>{})}
api('/api/me').then(r=>{if(r.s===200){show(true);asmState();if(r.j&&r.j.build)$('bl').hidden=false;if(r.j&&r.j.connect)p0connect()}});'''
class H(BaseHTTPRequestHandler):
    server_version='pin0'; sys_version=''; timeout=15
    def log_message(self,*a): pass
    def ip(self): return self.client_address[0]
    def send(self,code,body=b'',ctype='application/json',extra=()):
        self.send_response(code); self.send_header('Content-Type',ctype); self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self' https://connect.home.arpa; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
        for k,v in extra: self.send_header(k,v)
        self.end_headers(); self.wfile.write(body)
    def sid(self):
        for c in (self.headers.get('Cookie') or '').split(';'):
            k,_,v=c.strip().partition('=')
            if k=='pin0s': return v
        return None
    def sess(self):
        s=SESS.get(self.sid()); 
        if s and time.time()<s['exp'] and s.get('pm')==pmtime() and pmtime()!=0: return s   # a changed pass.hash logs everyone out
        return None
    def body(self,maxn=4096):
        n=int(self.headers.get('Content-Length') or 0)
        if n>maxn: return None
        try: return json.loads((self.rfile.read(n) or b'{}').decode('utf-8'))   # strict UTF-8 (D2)
        except Exception: return None
    def gate_ip(self):
        if self.ip() not in ALLOW:
            log('refused_ip',self.ip()); self.send(403,b'{"error":"forbidden"}'); return False
        return True
    def do_GET(self):
        if not self.gate_ip(): return
        p=self.path.split('?')[0]
        if p=='/': return self.send(200,HTML,'text/html; charset=utf-8')
        if p=='/app.css': return self.send(200,CSS,'text/css')
        if p=='/app.js': return self.send(200,JS,'application/javascript')
        if p=='/nav.js': return self.send(200,NAV_JS,'application/javascript')
        if p=='/nav.css': return self.send(200,NAV_CSS,'text/css')
        if p=='/api/me': return self.send(200 if self.sess() else 401,json.dumps({'build':BUILD_ON,'connect':os.path.exists(os.environ.get('PIN0_CONNECT_DIR','/etc/caddy/pub/connect')+'/Connect-Pin0.ps1')}).encode())
        if p=='/apps':   # 1.5.2: My Apps
            if not (BUILD_ON and self.sess()): return self.send(302,b'',extra=[('Location','/')])
            return self.send(200,APPS_HTML,'text/html; charset=utf-8')
        if p in ('/build','/build/app.css','/build/app.js'):
            if not (BUILD_ON and self.sess()): return self.send(302,b'',extra=[('Location','/')])
            u=calla_ui(); return self.send(200,*{'/build':(u[0],'text/html; charset=utf-8'),'/build/app.css':(u[1],'text/css'),'/build/app.js':(u[2],'application/javascript')}[p])
        if p in ('/api/build/me','/api/build/state'):
            if not (BUILD_ON and self.sess()): return self.send(401,b'{}')
            st,body=calla_call('GET','/api/'+p[11:],b''); return self.send(st,body)
        self.send(404,b'{}')
    def do_POST(self):
        if not self.gate_ip(): return
        p=self.path.split('?')[0]; ip=self.ip()
        if self.headers.get('Origin')!='https://'+str(self.headers.get('Host')): log('bad_origin',ip); return self.send(403,b'{}')
        b=self.body(ASM_BODY if p.startswith('/api/assemble/') else 65536 if p.startswith('/api/build/') else 4096)
        if b is None or not isinstance(b,dict): return self.send(400,b'{}')
        if p=='/api/login':
            if pmtime()==0: log('login_refused_not_setup',ip); return self.send(503,b'{"error":"not set up"}')
            if locked(ip): log('login_locked',ip); return self.send(429,b'{}')
            if check_pass(str(b.get('p',''))):
                t=secrets.token_urlsafe(32); SESS[t]={'exp':time.time()+SESS_SECS,'state':{},'pm':pmtime()}; FAIL.pop(ip,None); log('login_ok',ip)
                return self.send(200,b'{}',extra=[('Set-Cookie',f'pin0s={t}; HttpOnly; Secure; SameSite=Strict; Path=/; Max-Age={SESS_SECS}')])
            FAIL.setdefault(ip,[]).append(time.time()); log('login_fail',ip); time.sleep(1); return self.send(401,b'{}')
        s=self.sess()
        if not s: return self.send(401,b'{}')
        if p=='/api/logout': SESS.pop(self.sid(),None); return self.send(200,b'{}')
        if p=='/api/gpu': return self.jsend(200,gpu_report())
        if p=='/api/gpu/reset':
            L=reset_leftovers('button'); r=gpu_report(); r['reset']=len(L)
            if L: r['msg']=('Reset done: stopped %d leftover copy of the model. '%len(L))+r['msg']
            return self.jsend(200,r)
        if p=='/api/model': return self.jsend(200,{'state':M['state'],'build':BUILD_ON})
        if p=='/api/model/mount':
            st=ensure(ip)
            if st=='busy': return self.jsend(200,dict(gpu_report(),state='busy'))
            return self.jsend(200,{'state':st})
        if p.startswith('/api/assemble/'): return self.assemble(p[14:],b,ip)
        if p.startswith('/api/build/'):
            if not (BUILD_ON and self.sess()): return self.send(401,b'{}')
            sub='/api/'+p[11:]
            if sub=='/api/login': return self.send(404,b'{}')
            if sub=='/api/logout': SESS.pop(self.sid(),None); return self.send(200,b'{}')
            if sub=='/api/confirm' and 'p' in b:   # one sign-in: re-check Pin 0's own passphrase, then tell Calla it was re-confirmed
                if not self.passok(b,ip): return
                b=dict(b); b.pop('p',None); b['reconfirmed']=True
            hold=None
            if sub in MODEL_SUBS:   # 1.5.0: Draft and Change it need Pin 0's model: load it (wait) and keep it up meanwhile
                why=model_up(ip) if sub!='/api/confirm' else ''   # Build only needs it for its one automatic fix: start loading, never wait or refuse
                if sub=='/api/confirm': ensure(ip)
                if why: return self.send(503,json.dumps({'error':why}).encode())
                hold=threading.Event(); threading.Thread(target=keep_up,args=(hold,),daemon=True).start()
            try: st,body=calla_call('POST',sub,json.dumps(b).encode())
            finally:
                if hold: hold.set(); M['last']=time.time()
            log('build',ip,f'{sub[5:]} {st}'); return self.send(st,body)
        if p=='/api/chat':
            if ASMBUSY['on']: return self.send(200,b'{"status":"assembling"}')
            m=str(b.get('m',''))[:2000]
            st=ensure(ip)
            if st!='ready': return self.send(200,json.dumps({'status':st}).encode())
            with LOCK2:
                M['last']=time.time()
                try: res=M['host'].turn(8091,m,s['state']); out=res['out']
                except Exception as e: log('turn_error',ip,type(e).__name__); return self.send(200,json.dumps({'status':'loading'}).encode())
                M['last']=time.time()
            import re as _re; k=_re.match(r'(Chamber \d\d|No chamber|Already on|Unmounting|Out of capacity|This is a build job)',out); log('chat',ip,f'len={len(m)} route={k.group(1) if k else "other"}')
            return self.send(200,json.dumps({'status':'ready','out':out,**({'build_prompt':m} if res.get('kind')=='BUILD' and BUILD_ON else {})}).encode())
        self.send(404,b'{}')
    def jsend(self,code,o): return self.send(code,json.dumps(o).encode())
    def passok(self,b,ip):
        if locked(ip): log('asm_locked',ip); self.jsend(429,{'error':'Too many tries. Wait fifteen minutes.'}); return False
        if check_pass(str(b.get('p',''))): return True
        FAIL.setdefault(ip,[]).append(time.time()); log('asm_pass_fail',ip); time.sleep(1); self.jsend(403,{'error':'Wrong passphrase.'}); return False
    def assemble(self,op,b,ip):
        if op=='state':
            a,pv=ASM.active_names(); return self.jsend(200,{'active':a,'rollback_to':pv,'sets':ASM.list_sets(),'busy':ASMBUSY['on']})
        if op in('check','install'):
            raw=b.get('packs')
            if not isinstance(raw,list) or not 1<=len(raw)<=6 or not all(isinstance(x,str) and len(x)<=256*1024 for x in raw):
                return self.jsend(400,{'error':'Pick six .pack.json files (256 KB each at most).'})
            packs=[]
            for i,x in enumerate(raw):
                try: packs.append(('file %d'%(i+1),ASM.sanitize_pack(json.loads(x))))
                except Exception: return self.jsend(400,{'error':'File %d is not valid JSON.'%(i+1)})
            if not all(isinstance(q,dict) for _,q in packs): return self.jsend(400,{'error':'Each file must hold one pack.'})
            errs=ASM.check_list(packs)
            if op=='check':
                log('asm_check',ip,'ok' if not errs else 'errors=%d'%len(errs)); return self.jsend(200,{'ok':not errs,'errors':errs[:20],'table':ASM.summary(packs)})
            if errs: return self.jsend(400,{'error':'The packs did not pass the check.'})
            if not self.passok(b,ip): return
            name=str(b.get('name',''))
            with ASMLOCK:
                try: ASM.install_packs(packs,name)
                except ASM.Refused as e: log('asm_install',ip,'refused'); return self.jsend(400,{'error':str(e)})
            log('asm_install',ip,name); return self.jsend(200,{'msg':'Installed %s. Next: self-test.'%name})
        if op not in('selftest','switch','rollback'): return self.send(404,b'{}')
        if not self.passok(b,ip): return
        name=str(b.get('name',''))
        if op!='rollback' and (not ASM.NAME_RE.match(name) or name in ASM.RESERVED): return self.jsend(400,{'error':'Bad set name.'})
        if not ASMLOCK.acquire(blocking=False): return self.jsend(409,{'error':'Assemble is already running.'})
        try:
            if op=='selftest':
                st=ensure(ip)
                if st!='ready': return self.jsend(200,{'status':st,'msg':'Loading the models first. Press Self-test again in a moment.' if st=='loading' else 'GPU busy, try again soon.'})
                with LOCK2: ASMBUSY['on']=True   # waits for a chat turn in flight; new chat is refused until done
                try:
                    env={'PATH':os.environ.get('PATH','/usr/bin:/bin'),'HOME':os.environ.get('HOME','/'),'LANG':'C.UTF-8','PIN0_DIR':D}   # built explicitly; PIN0_REGISTRY is set only inside the child
                    cmd=[sys.executable,D+'/scripts/assemble.py','selftest',name,'--reuse']
                    if os.path.exists('/usr/bin/nice'): cmd=['/usr/bin/nice','-n','10']+cmd
                    try: r=subprocess.run(cmd,env=env,cwd=D,capture_output=True,timeout=ASM_SECS,stdin=subprocess.DEVNULL); out=r.stdout.decode('utf-8','replace'); code=r.returncode; eb=len(r.stderr)   # 1.2.1: result and miss lines only; raw stderr stays out of the panel
                    except subprocess.TimeoutExpired: out='Self-test timed out.'; code=124; eb=0
                    except OSError: out='Self-test could not start.'; code=127; eb=0
                finally:
                    ASMBUSY['on']=False; M['last']=time.time()
                log('asm_selftest',ip,'%s rc=%d stderr_bytes=%d'%(name,code,eb)); return self.jsend(200,{'pass':code==0,'out':out[-4000:]})   # byte count only, never content (D5)
            try: msg=ASM.do_switch(name) if op=='switch' else ASM.do_rollback()
            except ASM.Refused as e: log('asm_'+op,ip,'refused'); return self.jsend(400,{'error':str(e)})
            unload('assemble_'+op); M['host']=None
            for x in SESS.values(): x['state']={}   # mounted chambers belonged to the old set
            log('asm_'+op,ip,name or '-'); a,pv=ASM.active_names()
            return self.jsend(200,{'msg':'Done. Active set: %s. The next message loads it.'%a,'active':a,'rollback_to':pv})
        finally:
            ASMLOCK.release()
NAV_JS=b"(function(){\nconst P=(u,b)=>fetch(u,{method:'POST',headers:{'Content-Type':'application/json'},credentials:'same-origin',body:JSON.stringify(b||{})}).then(async r=>({s:r.status,j:await r.json().catch(()=>({}))}));\nconst E=(t,c,x)=>{const e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e};\nconst bar=E('nav','p0nav');bar.hidden=true;bar.setAttribute('aria-label','Pin 0');\nconst back=E('button','p0b','\\u2190 Back'),fwd=E('button','p0b','Forward \\u2192');back.type=fwd.type='button';back.onclick=()=>history.back();fwd.onclick=()=>history.forward();\nconst brand=E('a','p0brand','Pin 0');brand.href='/';\nconst chat=E('a','p0l','Chat');chat.href='/';const build=E('a','p0l','Build an app');build.href='/build';build.hidden=true;const myapps=E('a','p0l','My Apps');myapps.href='/apps';myapps.hidden=true;\nconst here=location.pathname.startsWith('/build')?build:location.pathname.startsWith('/apps')?myapps:chat;here.setAttribute('aria-current','page');\nconst chip=E('span','p0chip','Model: ...');chip.setAttribute('role','status');\nconst mount=E('button','p0b p0go','Mount model');mount.type='button';\nconst doc=E('button','p0b','Check status and reset');doc.type='button';\nconst out=E('button','p0b','Sign out');out.type='button';\nconst sp=E('span','p0sp');\nbar.append(back,fwd,brand,chat,build,myapps,sp,chip,mount,doc,out);\nconst panel=E('div','p0panel');panel.hidden=true;panel.setAttribute('role','status');panel.setAttribute('aria-live','polite');\nlet st='',poll=null,tick=null;\nfunction show(s){st=s;const L={off:'Model: off',loading:'Model: loading...',ready:'Model: ready',busy:'Model: card busy'};chip.textContent=L[s]||('Model: '+s);chip.dataset.s=s;mount.hidden=(s==='ready'||s==='loading');}\nasync function refresh(){const r=await P('/api/model');if(r.s===401){bar.hidden=true;panel.hidden=true;return}bar.hidden=false;build.hidden=!r.j.build;myapps.hidden=!r.j.build;show(r.j.state);if(r.j.state==='loading'&&!poll)follow()}\nfunction follow(){clearInterval(poll);const t0=Date.now();poll=setInterval(async()=>{const r=await P('/api/model');if(r.s!==200)return;show(r.j.state);if(r.j.state==='ready'){clearInterval(poll);poll=null;say('Pin 0\\'s model is loaded and ready.',null)}else if(r.j.state==='off'||Date.now()-t0>300000){clearInterval(poll);poll=null;if(r.j.state!=='ready')doctor()}},3000)}\nfunction say(msg,extra){panel.hidden=false;panel.textContent='';panel.append(E('span',null,msg));if(extra)panel.append(extra);const x=E('button','p0x','Close');x.type='button';x.onclick=()=>{panel.hidden=true;clearInterval(tick)};panel.append(x)}\nfunction wait(secs){clearInterval(tick);const w=E('span','p0w');let n=secs;const f=()=>{w.textContent=' Checking again in '+Math.floor(n/60)+':'+String(n%60).padStart(2,'0')+'.';if(n--<=0){clearInterval(tick);doctor()}};f();tick=setInterval(f,1000);return w}\nasync function doctor(){clearInterval(tick);say('Checking the graphics card...',null);const r=await P('/api/gpu');if(r.s!==200){say('Could not check. Sign in again.',null);return}render(r.j)}\nfunction render(j){show(j.verdict==='stale'||j.verdict==='busy'?'busy':j.state);\n if(j.verdict==='stale'){const b=E('button','p0b p0go','Reset');b.type='button';b.onclick=async()=>{say('Resetting...',null);const r=await P('/api/gpu/reset');render(r.j);if(r.j.verdict==='free')doMount()};say(j.msg+' ',b);return}\n if(j.verdict==='free'){const b=E('button','p0b p0go','Mount model');b.type='button';b.onclick=doMount;say(j.msg+' ',b);return}\n if(j.verdict==='busy'){say(j.msg,wait(j.wait_s||60));return}\n if(j.verdict==='loading'){say(j.msg,null);follow();return}\n say(j.msg,null)}\nasync function doMount(){say('Loading Pin 0\\'s model. The first load takes 1 to 3 minutes...',null);const r=await P('/api/model/mount');if(r.j.state==='busy'){render(r.j);return}show(r.j.state);if(r.j.state==='ready')say('Pin 0\\'s model is loaded and ready.',null);else follow()}\nmount.onclick=doMount;doc.onclick=doctor;out.onclick=async()=>{await P('/api/logout');location.href='/'};\nasync function apps(){const box=document.getElementById('p0apps');if(!box)return;const r=await fetch('/api/build/state',{credentials:'same-origin'}).then(async x=>({s:x.status,j:await x.json().catch(()=>({}))}));\n if(r.s===401){location.href='/';return}box.textContent='';const ps=(r.j&&r.j.projects)||[];\n if(!ps.length){const p=E('p','p0muted','No apps yet. ');const a=E('a',null,'Build your first app');a.href='/build';p.append(a);box.append(p);return}\n for(const p of ps){const name=p.name||p;const row=E('div','p0app');const t=E('strong',null,name);row.append(t);\n  const on=!!(p.published||p.live);const url='https://'+name+'.apps.home.arpa';\n  const L=(c,t)=>{const a=E('a',c,t);a.href=url;a.target='_blank';a.rel='noopener';return a};\n  t.replaceChildren(L('p0name',name));\n  row.append(E('span','p0badge'+(on?' p0live':''),on?'LIVE':'stopped'));\n  row.append(L('p0b p0go','Open in new tab'),L('p0url',url));\n  if(!on){const a=E('a','p0b','Start it in Build');a.href='/build';row.append(a,E('span','p0muted','This app is not running right now. Press Publish next to it in Build, then Open.'))}\n  box.append(row)}}\nwindow.P0NAV={doctorLink:function(el){const b=E('button','p0b','Check status and reset');b.type='button';b.onclick=doctor;el.append(b)},refresh:refresh,doctor:doctor};\nfunction start(){document.body.prepend(panel);document.body.prepend(bar);refresh();apps();setInterval(apps,10000);setInterval(()=>{if(!poll)refresh()},20000);\n document.addEventListener('click',()=>setTimeout(refresh,1500),true);\n new MutationObserver(()=>{const m=document.querySelector('main');const t=m?m.innerText:'';if(/GPU busy|can't load right now/.test(t)&&panel.hidden&&!document.body.dataset.p0d){document.body.dataset.p0d='1';doctor();setTimeout(()=>{delete document.body.dataset.p0d},60000)}}).observe(document.body,{subtree:true,characterData:true,childList:true})}\nif(document.body)start();else document.addEventListener('DOMContentLoaded',start);\n})();\n"
NAV_CSS=b'.p0nav{position:sticky;top:0;z-index:50;display:flex;flex-wrap:wrap;align-items:center;gap:.4rem .6rem;padding:.5rem 1rem;background:#0F161D;border-bottom:1px solid #2B3A48;font:14px/1.3 system-ui,sans-serif;color:#F3F7F9}\n.p0nav[hidden],.p0panel[hidden]{display:none}\n.p0brand{color:#2DD4E8;font-weight:700;text-decoration:none;margin:0 .4rem}\n.p0l{color:#F3F7F9;text-decoration:none;padding:.3rem .5rem;border-radius:4px}.p0l:hover{background:#1B2733}.p0l[aria-current=page]{background:#1B2733;color:#2DD4E8}\n.p0sp{flex:1}\n.p0b{margin:0;padding:.35rem .7rem;background:#1B2733;color:#F3F7F9;border:1px solid #2B3A48;border-radius:4px;font:600 13px system-ui,sans-serif;cursor:pointer}\n.p0b:hover{border-color:#2DD4E8}.p0go{background:#F5A524;color:#0B1015;border-color:#F5A524}\n.p0chip{font-size:13px;padding:.2rem .55rem;border-radius:999px;border:1px solid #2B3A48}\n.p0chip[data-s=ready]{color:#4ADE80;border-color:#4ADE80}.p0chip[data-s=loading]{color:#2DD4E8;border-color:#2DD4E8}.p0chip[data-s=busy]{color:#F5A524;border-color:#F5A524}\n.p0panel{display:flex;flex-wrap:wrap;align-items:center;gap:.5rem;max-width:44rem;margin:.75rem auto 0;padding:.6rem .8rem;background:#15202A;border-left:3px solid #F5A524;color:#F3F7F9;font:14px/1.4 system-ui,sans-serif}\n.p0x{margin:0 0 0 auto;padding:.2rem .5rem;background:none;color:#9FB0BE;border:1px solid #2B3A48;border-radius:4px;cursor:pointer}\n#bl,#out{display:none!important}\n.p0app{display:flex;flex-wrap:wrap;align-items:center;gap:.5rem .75rem;padding:.7rem 0;border-bottom:1px solid #2B3A48}\n.p0badge{font-size:12px;padding:.1rem .5rem;border-radius:999px;border:1px solid #2B3A48;color:#9FB0BE}.p0live{color:#4ADE80;border-color:#4ADE80}\n.p0url{color:#2DD4E8;font-size:14px;word-break:break-all}.p0muted{color:#9FB0BE}.p0muted a{color:#2DD4E8}\n.p0name{color:#E6EDF3;text-decoration:underline}.p0name:hover{color:#2DD4E8}\n'
APPS_HTML=b'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>My Apps . Pin 0</title><link rel="stylesheet" href="/app.css"><link rel="stylesheet" href="/nav.css"></head><body><script src="/nav.js"></script><main><h1>My Apps</h1><p class="p0muted">Every app you have built on this machine. Published apps open at their own address.</p><div id="p0apps" aria-live="polite"><p class="p0muted">Loading...</p></div></main></body></html>'''   # 1.5.2
LOCK2=threading.Lock()
if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='set-passphrase':
        a=getpass.getpass('New passphrase (16+ characters): '); b=getpass.getpass('Again: ')
        if a!=b: raise SystemExit('does not match')
        store_pass(a); print('stored (hash only) in',PASSF()+'; any open sessions are now logged out'); sys.exit()
    os.makedirs(os.path.join(PG,'logs'),exist_ok=True); reset_leftovers('page_start'); threading.Thread(target=watcher,daemon=True).start()   # 1.5.1: an old page's model never outlives a switch
    if PLAIN and BIND not in ('127.0.0.1','::1'): raise SystemExit('PIN0_PLAIN=1 is only allowed with PIN0_BIND=127.0.0.1 (behind the front door)')
    srv=ThreadingHTTPServer((BIND,PORT),H)
    if not PLAIN:
        cert,key=os.path.join(PG,'tls','cert.pem'),os.path.join(PG,'tls','key.pem')
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.minimum_version=ssl.TLSVersion.TLSv1_2; ctx.load_cert_chain(cert,key)
        srv.socket=ctx.wrap_socket(srv.socket,server_side=True,do_handshake_on_connect=False)  # handshake runs in the handler thread, under its timeout
    log('start',BIND,f'port={PORT} allow={",".join(sorted(ALLOW))} idle={IDLE}s minfree={MINFREE}MiB'); srv.serve_forever()
