"""The Calla page: allow-listed, passphrase, same-origin POSTs, strict CSP. Every action is a ticket you confirm."""
import hashlib, hmac, http.cookies, json, secrets, ssl, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from . import gate as G
from .calla import Calla, TEMPLATES
from .config import CONF_DIR
from .core import execute
from .sandbox import Refused, Sandbox

HTML = b'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Calla . Pin 0 Dogans</title><link rel="stylesheet" href="/app.css"></head><body><main>
<header><p class="cat">PIN 0 . DOGAN</p><h1>Calla</h1><p class="tag">Build and publish web apps on this machine. Nothing runs until you confirm it.</p></header>
<section id="login" class="card"><h2>Sign in</h2><form id="lf"><label for="p">Passphrase</label><input id="p" type="password" autocomplete="current-password" required><button>Sign in</button></form><p id="lm" class="note" role="status"></p></section>
<div id="app" hidden>
<section class="card"><h2>Projects</h2><div id="projects"></div><form id="nf" class="row"><label for="nn" class="sr">New project name</label><input id="nn" placeholder="new-project-name" pattern="[a-z0-9][a-z0-9-]{0,39}" required><label for="nt" class="sr">Template</label><select id="nt"></select><button>Create</button></form><p class="small" id="node"></p></section>
<section class="card"><h2>Draft with Pin 0</h2><form id="df"><label for="dp">Project</label><select id="dp"></select><label for="dq">What should it do?</label><textarea id="dq" rows="4" required></textarea><button>Draft files</button></form><p class="small">The model only proposes files. You read them below and confirm before anything is written.</p></section>
<section class="card"><h2>Waiting for you</h2><div id="tickets"></div></section>
<section class="card"><h2>Result</h2><pre id="out" aria-live="polite"></pre></section>
<button id="out-btn" type="button" class="ghost">Sign out</button></div>
</main><script src="/app.js"></script></body></html>'''
CSS = b'''body{margin:0;background:#0B1015;color:#E9EFF5;font:18px/1.5 system-ui,sans-serif}main{max-width:52rem;margin:0 auto;padding:1.5rem}
.cat{margin:0;font:600 .8rem/1 ui-monospace,monospace;letter-spacing:.14em;color:#4ADE80}h1{margin:.2rem 0;font-size:2.2rem}.tag,.small{color:#9AA9B7}.small{font-size:.9rem}
.card{background:#152029;border:1px solid #1F2B36;border-radius:10px;padding:1rem 1.2rem;margin:1rem 0}h2{margin:0 0 .6rem;font-size:1.25rem}
label{display:block;font-weight:700;margin:.4rem 0 .2rem}input,select,textarea{font:inherit;width:100%;box-sizing:border-box;padding:.55rem;background:#0F161D;color:#E9EFF5;border:1px solid #2B3A48;border-radius:6px}
button{font:700 1rem system-ui,sans-serif;margin:.5rem .4rem 0 0;padding:.6rem 1rem;background:#F5A524;color:#0B1015;border:0;border-radius:6px;cursor:pointer}
button:focus-visible,input:focus,select:focus,textarea:focus{outline:3px solid #F5A524;outline-offset:2px}.ghost{background:transparent;color:#9AA9B7;border:1px solid #2B3A48}
.row{display:flex;flex-wrap:wrap;gap:.5rem;align-items:center}.row input,.row select{flex:1;min-width:10rem}.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}
.item{border-left:4px solid #4ADE80;padding:.4rem .7rem;margin:.5rem 0;background:#0F161D;border-radius:6px}.item.t{border-left-color:#F5A524}
.badge{font:600 .75rem ui-monospace,monospace;letter-spacing:.08em;padding:.1rem .4rem;border:1px solid #2B3A48;border-radius:4px;margin-left:.4rem}
pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#0F161D;padding:.7rem;border-radius:6px;min-height:2rem}.note{color:#F5A524}'''
JS = rb'''const $=i=>document.getElementById(i);function el(t,c,x){const e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e}
async function api(p,b){const r=await fetch(p,{method:b?'POST':'GET',headers:{'Content-Type':'application/json'},body:b?JSON.stringify(b):undefined,credentials:'same-origin'});let j={};try{j=await r.json()}catch(e){}return{s:r.status,j}}
function show(on){$('login').hidden=on;$('app').hidden=!on;if(on)refresh()}
async function refresh(){const r=await api('/api/state');if(r.s===401){show(false);return}const s=r.j;
$('node').textContent=s.node?('Node.js in the sandbox: '+s.node):'Node.js is not installed in the sandbox yet.';
const P=$('projects');P.replaceChildren();if(!s.node){const b=el('button',null,'Install Node.js (LTS)');b.type='button';b.onclick=()=>propose('node_install',{});P.append(b)}
for(const p of s.projects){const d=el('div','item');d.append(el('strong',null,p.name),el('span','badge',p.template||'?'));if(p.published)d.append(el('span','badge','LIVE '+p.published));const row=el('div','row');
for(const [a,l] of [['install','Install deps'],['build','Build'],['publish','Publish locally'],['stop','Stop'],['delete','Delete']]){const b=el('button',a==='delete'?'ghost':null,l);b.type='button';b.onclick=()=>propose(a,{project:p.name});row.append(b)}d.append(row);P.append(d)}
const T=$('nt');if(!T.options.length)for(const t of s.templates)T.append(el('option',null,t));const D=$('dp');D.replaceChildren();for(const p of s.projects)D.append(el('option',null,p.name));
const K=$('tickets');K.replaceChildren();if(!s.tickets.length)K.append(el('p','small','Nothing waiting.'));
for(const t of s.tickets){const d=el('div','item t');d.append(el('strong',null,t.action),el('span','badge',t.origin==='model'?'PROPOSED BY THE MODEL':'YOU ASKED'));
if(t.files){const ul=el('ul');for(const f of t.files)ul.append(el('li',null,f.path+'  '+f.bytes+' bytes  sha256 '+f.sha256.slice(0,16)));d.append(ul)}
const full=JSON.stringify(t.args,null,1);d.append(el('pre',null,full.slice(0,6000)));if(full.length>6000)d.append(el('p','note','TRUNCATED: showing 6,000 of '+full.length+' characters. Open the files list above; nothing is written until you confirm.'));const ok=el('button',null,t.strong?'Confirm (passphrase)':'Confirm');ok.type='button';ok.onclick=()=>confirmT(t);const no=el('button','ghost','Cancel');no.type='button';no.onclick=async()=>{await api('/api/cancel',{id:t.id});refresh()};d.append(ok,no);K.append(d)}}
async function propose(action,args){const r=await api('/api/propose',{action,args});$('out').textContent=r.j.error||('Waiting for your confirm: '+action);refresh()}
async function confirmT(t){let p=null;if(t.strong){p=prompt('Passphrase to confirm '+t.action);if(!p)return}$('out').textContent='Running '+t.action+'...';const r=await api('/api/confirm',{id:t.id,p});$('out').textContent=r.j.result||r.j.error||('HTTP '+r.s);const hl=(r.j.result||'').split('\\n').find(x=>x.startsWith('Hosts line: '));if(hl){const b=el('button','ghost','Copy hosts line');b.type='button';b.onclick=async()=>{try{await navigator.clipboard.writeText(hl.slice(12));b.textContent='Copied'}catch(e){b.textContent='Select the line above and copy it'}};$('out').append(document.createElement('br'),b)}refresh()}
$('lf').onsubmit=async e=>{e.preventDefault();const r=await api('/api/login',{p:$('p').value});$('p').value='';if(r.s===200){$('lm').textContent='';show(true)}else $('lm').textContent=r.s===429?'Too many tries. Wait ten minutes.':'Sign in failed.'};
$('nf').onsubmit=e=>{e.preventDefault();propose('new',{project:$('nn').value,template:$('nt').value});$('nn').value=''};
$('df').onsubmit=async e=>{e.preventDefault();$('out').textContent='Asking the model...';const r=await api('/api/draft',{project:$('dp').value,prompt:$('dq').value});$('out').textContent=r.j.error||'Draft ready below. Read it before you confirm.';refresh()};
$('out-btn').onclick=async()=>{await api('/api/logout',{});location.reload()};api('/api/me').then(r=>show(r.s===200));'''

def make_handler(conf, sb, gate):
    calla = Calla(sb, conf)
    sessions, fails, seen = {}, {}, {}
    hk = open(conf["handoff_key"], "rb").read().strip() if conf.get("handoff_key") else None   # shared with the Pin 0 page; root:pin0build 0640
    stored = (CONF_DIR / "passphrase").read_text().strip() if (CONF_DIR / "passphrase").exists() else None

    class H(BaseHTTPRequestHandler):
        server_version = "Calla"
        def log_message(self, *a): pass
        def ip(self): return self.client_address[0]
        def send(self, code, body, ctype="application/json", extra=()):
            if isinstance(body, (dict, list)): body = json.dumps(body).encode()
            self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store"); self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
            for k, v in extra: self.send_header(k, v)
            self.end_headers(); self.wfile.write(body)
        def allowed(self):
            if self.ip() not in conf["allow"]:
                self.send(403, {"error": "not allowed"}); return False
            return True
        def signed(self, raw):
            """Pin 0 page handoff: HMAC-SHA256 over ts, a random nonce, method, path and the body hash; 30 s window; each signature once."""
            if not hk: return False
            ts, nonce, sig = self.headers.get("X-Pin0-Ts", ""), self.headers.get("X-Pin0-Nonce", ""), self.headers.get("X-Pin0-Sig", "")
            if not ts.isdigit() or len(nonce) != 32 or len(sig) != 64 or abs(time.time() - int(ts)) > 30: return False
            msg = "%s\n%s\n%s\n%s\n%s" % (ts, nonce, self.command, self.path, hashlib.sha256(raw).hexdigest())
            if not hmac.compare_digest(hmac.new(hk, msg.encode(), hashlib.sha256).hexdigest(), sig): return False
            now = time.time()
            for k in [k for k, v in seen.items() if now - v > 60]: seen.pop(k, None)
            if sig in seen: return False
            seen[sig] = now; return True
        def sess(self):
            if getattr(self, "_signed", False): return True
            c = http.cookies.SimpleCookie(self.headers.get("Cookie", ""))
            s = c.get("calla"); return bool(s and sessions.get(s.value, 0) > time.time())
        def body(self):
            return json.loads(self._raw or b"{}")
        def do_GET(self):
            if not self.allowed(): return
            self._signed = self.signed(b"")
            p = self.path.split("?")[0]
            if p == "/": return self.send(200, HTML, "text/html; charset=utf-8")
            if p == "/app.css": return self.send(200, CSS, "text/css")
            if p == "/app.js": return self.send(200, JS, "application/javascript")
            if p == "/api/me": return self.send(200 if self.sess() else 401, {})
            if p == "/api/state":
                if not self.sess(): return self.send(401, {})
                nb = sb.node_bin() / "node"
                return self.send(200, {"projects": calla.list(), "tickets": gate.pending(), "templates": sorted(TEMPLATES),
                                       "node": "installed" if nb.exists() else None})
            self.send(404, {})
        def do_POST(self):
            if not self.allowed(): return
            n = int(self.headers.get("Content-Length") or 0)
            if n < 0 or n > 1_000_000: return self.send(400, {"error": "bad request size"})
            self._raw = self.rfile.read(n); self._signed = self.signed(self._raw)
            scheme = "https" if conf.get("tls_cert") else "http"
            if not self._signed and self.headers.get("Origin") != "%s://%s" % (scheme, self.headers.get("Host")): return self.send(403, {"error": "bad origin"})
            p = self.path.split("?")[0]
            try:
                b = self.body()
                if p == "/api/login":
                    f = [t for t in fails.get(self.ip(), []) if time.time() - t < 600]
                    if len(f) >= 5: return self.send(429, {})
                    if G.check_pass(b.get("p", ""), stored):
                        tok = secrets.token_urlsafe(32); sessions[tok] = time.time() + 8 * 3600
                        sec = "; Secure" if conf.get("tls_cert") else ""
                        return self.send(200, {}, extra=[("Set-Cookie", "calla=%s; HttpOnly; SameSite=Strict; Path=/%s" % (tok, sec))])
                    fails[self.ip()] = f + [time.time()]; sb.log(action="login_fail", ip=self.ip()); return self.send(401, {})
                if not self.sess(): return self.send(401, {})
                if p == "/api/logout":
                    c = http.cookies.SimpleCookie(self.headers.get("Cookie", ""))
                    if "calla" in c: sessions.pop(c["calla"].value, None)
                    return self.send(200, {})
                if p == "/api/propose":
                    return self.send(200, gate.propose(b["action"], b.get("args", {}), "operator"))
                if p == "/api/draft":
                    files = calla.draft(b["project"], b["prompt"], conf["model_url"])
                    return self.send(200, gate.propose("write_files", {"project": b["project"], "files": files}, "model"))
                if p == "/api/cancel":
                    gate.take(b["id"]); return self.send(200, {})
                if p == "/api/confirm":
                    f = [x for x in fails.get(self.ip(), []) if time.time() - x < 600]
                    if len(f) >= 5: return self.send(429, {"error": "too many wrong passphrases; wait ten minutes"})
                    t = gate.take(b["id"])
                    reconfirmed = self._signed and b.get("reconfirmed") is True   # the Pin 0 page re-checked ITS passphrase
                    if t["strong"] and not reconfirmed and not G.check_pass(b.get("p") or "", stored):
                        fails[self.ip()] = f + [time.time()]
                        sb.log(ticket=t["id"], action="confirm_refused"); return self.send(403, {"error": "passphrase did not match; nothing ran"})
                    return self.send(200, {"result": execute(t, sb, conf, calla)})
            except Refused as e:
                return self.send(400, {"error": str(e)})
            except Exception as e:
                sb.log(action="error", error=type(e).__name__); return self.send(500, {"error": "%s: %s" % (type(e).__name__, str(e)[:200])})
            self.send(404, {})
    return H

def unsafe_user():
    """Refuse root, and refuse an account that holds SSH keys: Dogans must run as a dedicated user."""
    import os
    from pathlib import Path
    if os.geteuid() == 0:
        return "refusing to run as root"
    ssh = Path.home() / ".ssh"
    if ssh.is_dir() and any(p.name.startswith("id_") or p.suffix in (".pem", ".key") for p in ssh.iterdir()):
        return "refusing to run as a user with SSH keys (%s); use the dedicated dogan account" % ssh
    return None

def serve(conf):
    why = unsafe_user()
    if why: raise SystemExit(why)
    if conf["bind"] not in ("127.0.0.1", "::1") and not conf.get("tls_cert"):
        raise SystemExit("refusing to serve on %s without TLS; set tls_cert and tls_key or bind 127.0.0.1" % conf["bind"])
    sb = Sandbox(conf["sandbox"], conf["cmd_timeout_s"])
    srv = ThreadingHTTPServer((conf["bind"], conf["port"]), make_handler(conf, sb, G.Gate(conf["ticket_ttl_s"])))
    if conf.get("tls_cert"):
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.load_cert_chain(conf["tls_cert"], conf["tls_key"])
        srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
    print("Calla on %s://%s:%s (allow %s)" % ("https" if conf.get("tls_cert") else "http", conf["bind"], conf["port"], ",".join(conf["allow"])))
    srv.serve_forever()
