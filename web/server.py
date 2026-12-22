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
        M['ui']=(b(CW.HTML).replace(b'/app.css',b'/build/app.css').replace(b'/app.js',b'/build/app.js'),b(CW.CSS),js)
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
MODEL_SUBS=('/api/draft','/api/revise','/api/confirm')
def model_up(ip,wait=240):
    """Load the language model for Build if it is off (same path as a chat: free-VRAM check first). '' when ready, else why not."""
    t=time.time()
    while True:
        st=ensure(ip)
        if st=='ready': return ''
        if st=='busy': return "Pin 0's model can't load right now: the GPU is busy (is ComfyUI running?). Try again when it's free."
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
HTML=b'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Pin 0</title><link rel="stylesheet" href="/app.css"></head><body><main><h1>Pin 0</h1><div id="login"><form id="lf"><label for="p">Passphrase</label><input id="p" type="password" autocomplete="current-password" required><button>Sign in</button></form><p id="lm" role="status"></p></div><div id="chat" hidden><div id="log" aria-live="polite"></div><form id="cf"><label for="m">Message</label><input id="m" autocomplete="off" required><button>Send</button></form><p id="st" role="status"></p><a id="bl" href="/build" hidden>Build an app</a> <button id="out" type="button">Sign out</button>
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
if(r.j.status==='busy'){$('st').textContent='GPU busy, try again soon.';return}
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
        if p=='/api/me': return self.send(200 if self.sess() else 401,json.dumps({'build':BUILD_ON,'connect':os.path.exists(os.environ.get('PIN0_CONNECT_DIR','/etc/caddy/pub/connect')+'/Connect-Pin0.ps1')}).encode())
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
LOCK2=threading.Lock()
if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='set-passphrase':
        a=getpass.getpass('New passphrase (16+ characters): '); b=getpass.getpass('Again: ')
        if a!=b: raise SystemExit('does not match')
        store_pass(a); print('stored (hash only) in',PASSF()+'; any open sessions are now logged out'); sys.exit()
    os.makedirs(os.path.join(PG,'logs'),exist_ok=True); threading.Thread(target=watcher,daemon=True).start()
    if PLAIN and BIND not in ('127.0.0.1','::1'): raise SystemExit('PIN0_PLAIN=1 is only allowed with PIN0_BIND=127.0.0.1 (behind the front door)')
    srv=ThreadingHTTPServer((BIND,PORT),H)
    if not PLAIN:
        cert,key=os.path.join(PG,'tls','cert.pem'),os.path.join(PG,'tls','key.pem')
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.minimum_version=ssl.TLSVersion.TLSv1_2; ctx.load_cert_chain(cert,key)
        srv.socket=ctx.wrap_socket(srv.socket,server_side=True,do_handshake_on_connect=False)  # handshake runs in the handler thread, under its timeout
    log('start',BIND,f'port={PORT} allow={",".join(sorted(ALLOW))} idle={IDLE}s minfree={MINFREE}MiB'); srv.serve_forever()
