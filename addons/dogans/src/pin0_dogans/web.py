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
<section class="card"><h2>1. Describe it</h2><form id="df"><label for="dq">What should it be?</label><textarea id="dq" rows="3" required placeholder="a ping pong game"></textarea><label for="dn">Name</label><input id="dn" pattern="[a-z0-9]([a-z0-9-]{0,38}[a-z0-9])?" placeholder="made from your description"><button>Draft it</button></form><p class="small">Pin 0 writes the whole app into the built-in kit (games, 3D, charts, physics, sound, live chat, saved data; everything installs offline). Nothing is written or run until you confirm step 2. Drafting can take a few minutes.</p></section>
<section class="card"><h2>2. Build and publish</h2><div id="tickets"></div></section>
<section class="card"><h2>3. Your apps</h2><p class="small">Open an app, or tell Pin 0 what to change. Changes come back to step 2 for your OK, then go live.</p><div id="projects"></div></section>
<section class="card"><h2>Result</h2><pre id="out" aria-live="polite"></pre><div id="open"></div></section>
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
pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#0F161D;padding:.7rem;border-radius:6px;min-height:2rem}.note{color:#F5A524}a.button{display:inline-block;font:700 1rem system-ui,sans-serif;margin:.5rem .4rem 0 0;padding:.6rem 1rem;background:#4ADE80;color:#0B1015;border-radius:6px;text-decoration:none}'''
JS = rb'''const $=i=>document.getElementById(i);function el(t,c,x){const e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e}
async function api(p,b){const r=await fetch(p,{method:b?'POST':'GET',headers:{'Content-Type':'application/json'},body:b?JSON.stringify(b):undefined,credentials:'same-origin'});let j={};try{j=await r.json()}catch(e){}return{s:r.status,j}}
const STOP=new Set('a an the me my i we make build create please simple small little for with and of to want need some that this can you'.split(' '));
function slug(t){const w=(t.toLowerCase().match(/[a-z0-9]+/g)||[]).filter(x=>!STOP.has(x)).slice(0,3);return(w.join('-')||'app').slice(0,36).replace(/-+$/,'')}
function show(on){$('login').hidden=on;$('app').hidden=!on;if(on)refresh()}
function say(t){$('out').textContent=t;$('open').replaceChildren()}
function openLinks(t){for(const l of(t||'').split('\n')){if(l.startsWith('Open: ')){const a=el('a','button','Open '+l.slice(6));a.href=l.slice(6);a.target='_blank';a.rel='noopener';$('open').append(a)}}}
async function propose(action,args){const r=await api('/api/propose',{action,args});say(r.j.error||'Waiting for your confirm in step 2.');refresh()}
async function confirmT(t,pw){say(t.action==='make'?'Installing, building, checking and publishing... (a minute or two; if the build fails, Pin 0 fixes it once by itself)':'Working on it...');const r=await api('/api/confirm',{id:t.id,p:pw});say(r.j.result||r.j.error||('HTTP '+r.s));openLinks(r.j.result);refresh()}
async function refresh(){const r=await api('/api/state');if(r.s===401){show(false);return}const s=r.j;
if(!$('dn').dataset.touched&&$('dq').value)$('dn').value=slug($('dq').value);
const T=$('tickets');T.replaceChildren();if(!s.tickets.length)T.append(el('p','small','Your draft shows up here for review.'));
for(const t of s.tickets){const d=el('div','item t');const nm=(t.args&&t.args.project)||'';d.append(el('strong',null,t.action==='make'?((t.args.change?'Change ':'Build ')+nm):(t.action+' '+nm).trim()));if(t.args&&t.args.prompt)d.append(el('p','small','"'+t.args.prompt+'"'));
if(t.files){const ul=el('ul');for(const f of t.files)ul.append(el('li',null,f.path+'  '+f.bytes+' bytes'));d.append(ul)}
if(t.args&&t.args.files){for(const f of t.args.files.slice(0,16)){const x=el('details');x.append(el('summary',null,f.path));x.append(el('pre',null,String(f.content).slice(0,20000)));d.append(x)}}
let pw=null;if(t.strong){pw=el('input');pw.type='password';pw.placeholder='Passphrase';pw.autocomplete='current-password';pw.setAttribute('aria-label','Passphrase');d.append(pw)}
const ok=el('button',null,t.action==='make'?'2. Build and publish':'Confirm');ok.type='button';ok.onclick=()=>confirmT(t,pw?pw.value:undefined);
const no=el('button','ghost','Cancel');no.type='button';no.onclick=async()=>{await api('/api/cancel',{id:t.id});refresh()};d.append(ok,no);T.append(d)}
const P=$('projects');P.replaceChildren();
if(!s.node){const b=el('button',null,'Install Node.js (LTS), once');b.type='button';b.onclick=()=>propose('node_install',{});P.append(el('p','small','Build needs Node.js in its sandbox first.'),b)}
if(!s.projects.length)P.append(el('p','small','Built apps show up here.'));
for(const p of s.projects){const name=p.name||p;const d=el('div','item');d.append(el('strong',null,name));if((p.published||p.live))d.append(el('span','badge','LIVE'));
const pb=el('button',(p.published||p.live)?'ghost':null,(p.published||p.live)?'Restart':'Publish');pb.type='button';pb.onclick=()=>propose('publish',{project:name});d.append(pb);
if((p.published||p.live)){if(s.frontdoor){const a=el('a','button','Open');a.href='https://'+name+'.apps.home.arpa';a.target='_blank';a.rel='noopener';d.append(a)}const sb=el('button','ghost','Stop');sb.type='button';sb.onclick=()=>propose('stop',{project:name});d.append(sb)}
const db=el('button','ghost','Delete');db.type='button';db.onclick=()=>propose('delete',{project:name});d.append(db);
const ca=el('textarea');ca.rows=2;ca.placeholder='Tell Pin 0 what to change, e.g. add a score and make the ball faster';ca.setAttribute('aria-label','Change '+name);
const cb=el('button',null,'Draft the change');cb.type='button';cb.onclick=async()=>{if(!ca.value.trim())return;say('Pin 0 is drafting the change to '+name+'...');const r=await api('/api/revise',{project:name,prompt:ca.value});say(r.j.error||'Change ready. Review it in step 2.');if(!r.j.error)ca.value='';refresh()};
d.append(ca,cb);P.append(d)}}
$('dq').addEventListener('input',()=>{if(!$('dn').dataset.touched)$('dn').value=slug($('dq').value)});
$('dn').addEventListener('input',()=>{$('dn').dataset.touched='1'});
$('df').onsubmit=async e=>{e.preventDefault();say('Pin 0 is drafting the files...');const r=await api('/api/draft',{prompt:$('dq').value,project:$('dn').value||undefined});say(r.j.error||'Draft ready. Review it in step 2, then build and publish it.');if(!r.j.error){$('dq').value='';$('dn').value='';delete $('dn').dataset.touched}refresh()};
$('lf').onsubmit=async e=>{e.preventDefault();const r=await api('/api/login',{p:$('p').value});$('p').value='';if(r.s===200){$('lm').textContent='';show(true)}else $('lm').textContent=r.s===429?'Too many tries. Wait ten minutes.':'That passphrase did not match.'};
$('out-btn').onclick=async()=>{await api('/api/logout',{});location.reload()};
api('/api/me').then(r=>show(r.s===200));'''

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
                return self.send(200, {"projects": calla.list(), "tickets": gate.pending(), "frontdoor": bool(calla.frontdoor_lines("x")),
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
                    name = (b.get("project") or "").strip() or calla.suggest_name(b["prompt"])
                    files = calla.draft(name, b["prompt"], conf["model_url"])
                    return self.send(200, gate.propose("make", {"project": name, "files": files, "prompt": b["prompt"][:2000]}, "model"))
                if p == "/api/revise":
                    name = (b.get("project") or "").strip()
                    if not sb.project(name).exists(): raise Refused("no such project: %s" % name)
                    files = calla.draft(name, b["prompt"], conf["model_url"], current=calla.project_files(name))
                    return self.send(200, gate.propose("make", {"project": name, "files": files, "prompt": b["prompt"][:2000], "change": True}, "model"))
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
