#!/usr/bin/env python3
"""Pin 0 1.5.0 app builder offline tests: real apps from a description, the library shelf (games, 3D, physics, charts,
data viz, sound, markdown), saved data and live WebSockets, Change it, the one automatic fix, and model errors.
Run: PIN0_KIT_CACHE=pin0-kit-cache-1.5.0.tgz python3 tests/run_appbuilder.py   (needs node; no network is used)"""
import io, json, os, shutil, subprocess, sys, tarfile, tempfile, time, urllib.error, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "addons", "dogans", "src"))
from pin0_dogans.sandbox import Sandbox, Refused
from pin0_dogans.calla import Calla
from pin0_dogans import gate as G, core, config
ok = bad = skip = 0
def t(name, cond, info=""):
    global ok, bad
    if cond: ok += 1; print("PASS", name)
    else: bad += 1; print("FAIL", name, ("\n   " + str(info)[-1200:]) if info else "")

def reply(files):   # what Pin 0's model sends back, in the FILE-block format the builder asks for
    txt = "Sure, here it is.\n" + "".join("=== FILE: %s ===\n```js\n%s\n```\n=== END ===\n" % (p, c) for p, c in files)
    return io.BytesIO(json.dumps({"choices": [{"message": {"content": txt}}]}).encode())

# ---- parsing and model errors (no node needed) ----
c0 = Calla.__new__(Calla)
fs = Calla.parse_files("x\n=== FILE: /src/main.js ===\n```js\nconsole.log(1)\n```\n=== END ===\n=== FILE: index.html ===\n<p>a === b</p>\n=== END FILE ===\n")
t("Parse: FILE blocks, fences stripped, leading slash dropped, '===' inside code kept", fs == [{"path": "src/main.js", "content": "console.log(1)\n"}, {"path": "index.html", "content": "<p>a === b</p>\n"}], fs)
t("Parse: the older JSON form still works", Calla.parse_files('ok {"files":[{"path":"index.html","content":"<b>x</b>"}]}') == [{"path": "index.html", "content": "<b>x</b>"}])
calls = []
def small_ctx(req, timeout=0):
    mt = json.loads(req.data)["max_tokens"]; calls.append(mt)
    if mt > 3000: raise urllib.error.HTTPError(req.full_url, 400, "context", {}, None)
    return reply([("index.html", "<h1>ok</h1>")])
t("Model: a small context steps down 12000 > 6000 > 3000 instead of failing", Calla._ask(c0, "http://m", [], small_ctx) and calls == [12000, 6000, 3000], calls)
def down(req, timeout=0): raise urllib.error.URLError("Connection refused")
try: Calla._ask(c0, "http://127.0.0.1:9/v1/chat/completions", [], down); t("Model: unreachable is reported", False)
except Refused as e: t("Model: unreachable says so plainly", "did not answer" in str(e), e)

kc = os.environ.get("PIN0_KIT_CACHE")
if not (kc and os.path.exists(kc) and shutil.which("node")):
    print("SKIP builds (set PIN0_KIT_CACHE and have node)"); skip += 1
else:
    tmp = tempfile.mkdtemp(prefix="p0-appbuilder-"); sbr = os.path.join(tmp, "sb")
    sb = Sandbox(sbr, 600); nb = sb.node_bin(); os.makedirs(nb, exist_ok=True)
    for tool in ("node", "npm", "npx"): os.symlink(os.path.realpath(shutil.which(tool)), os.path.join(nb, tool))
    with tarfile.open(kc) as tf: tf.extractall(tmp, filter="data")
    shutil.move(os.path.join(tmp, "kitcache"), os.path.join(sbr, "kit-cache"))
    real_env = Sandbox.env
    def offline_env(self):
        e = real_env(self); e.update({"npm_config_registry": "http://127.0.0.1:9/", "HTTPS_PROXY": "http://127.0.0.1:9", "HTTP_PROXY": "http://127.0.0.1:9", "https_proxy": "http://127.0.0.1:9"}); return e
    Sandbox.env = offline_env
    fdc = os.path.join(tmp, "frontdoor.json"); open(fdc, "w").write(json.dumps({"bind": "192.0.2.53"}))
    conf = dict(config.DEFAULTS, sandbox=sbr, routes_file=os.path.join(sbr, "routes.json"), frontdoor_conf=fdc, publish_bind="127.0.0.1", publish_ports=[18700, 18709], model_url="http://model")
    c = Calla(sb, conf); gt = G.Gate()
    def get(port, path):
        return urllib.request.urlopen("http://127.0.0.1:%s%s" % (port, path), timeout=10).read().decode()
    def run(project, files, opener, change=False):
        tk = gt.propose("make", {"project": project, "files": files, "change": change}, "model")
        orig = c.make
        c.make = lambda n, f, tid, mu=None, pub=True: orig(n, f, tid, mu, pub, opener=opener or down)
        try: return core.execute(gt.take(tk["id"]), sb, conf, c)
        finally: c.make = orig

    # 1. the hardest kinds of app: every library on the shelf imports and builds offline
    main = """import Phaser from 'phaser'; import * as THREE from 'three'; import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import Matter from 'matter-js'; import Chart from 'chart.js/auto'; import * as d3 from 'd3'; import { Howl } from 'howler';
import { marked } from 'marked'; import DOMPurify from 'dompurify'; import confetti from 'canvas-confetti';
window.shelf = [typeof Phaser.Game, typeof THREE.Scene, typeof OrbitControls, typeof Matter.Engine, typeof Chart, typeof d3.select, typeof Howl, typeof marked, typeof DOMPurify.sanitize, typeof confetti];
document.getElementById('out').innerHTML = DOMPurify.sanitize(marked.parse('# Shelf ok'));"""
    api = """export default async function (req, res, url, ctx) {
  if (url.pathname === '/api/count') { const n = ctx.store.set('n', ctx.store.get('n', 0) + 1); return ctx.json(res, 200, { n }); }
  if (url.pathname === '/api/echo') { return ctx.json(res, 200, { got: await ctx.readBody(req) }); }
  ctx.json(res, 404, {});
}
export function socket(ws, req, ctx) { ws.on('message', m => ctx.broadcast(String(m), ws)); }"""
    files = c.draft("shelf", "every library", "http://model", opener=lambda r, timeout=0: reply([("index.html", '<!doctype html><title>Shelf</title><div id="out"></div><script type="module" src="/src/main.js"></script>'), ("src/main.js", main), ("api.js", api)]))
    t0 = time.time(); res = run("shelf", files, None)
    t("Build: Phaser, three.js (+OrbitControls), Matter, Chart.js, d3, Howler, marked, DOMPurify, confetti all build offline", "smoke check: HTTP 200" in res, res)
    t("Build: one confirm also publishes (Open link)", "Open: https://shelf.apps.home.arpa" in res, res)
    print("   build+publish took %.1f s" % (time.time() - t0))
    port = c._meta("shelf").get("port"); time.sleep(1.5)
    js = "".join(open(os.path.join(sbr, "projects", "shelf", "dist", "assets", f)).read() for f in os.listdir(os.path.join(sbr, "projects", "shelf", "dist", "assets")) if f.endswith(".js"))
    t("Build: the libraries are really bundled (Phaser + three.js code in dist)", "Phaser" in js and "WebGLRenderer" in js)
    try:
        a, b = json.loads(get(port, "/api/count")), json.loads(get(port, "/api/count"))
        t("Server: ctx.store keeps data between requests", (a["n"], b["n"]) == (1, 2), (a, b))
        rq = urllib.request.Request("http://127.0.0.1:%s/api/echo" % port, data=b'{"x":1}', headers={"Content-Type": "application/json"})
        t("Server: ctx.readBody parses JSON", json.loads(urllib.request.urlopen(rq, timeout=10).read()) == {"got": {"x": 1}})
    except Exception as e: t("Server: api answers", False, repr(e))
    wsjs = """const W = require(process.argv[2] + '/node_modules/ws'); const u = 'ws://127.0.0.1:' + process.argv[3] + '/ws';
const a = new W(u), b = new W(u); let open = 0; const go = () => { if (++open === 2) a.send('hello'); };
a.on('open', go); b.on('open', go); b.on('message', m => { console.log('got ' + m); process.exit(0); }); setTimeout(() => { console.log('timeout'); process.exit(1); }, 5000);"""
    r = subprocess.run(["node", "-e", wsjs, "x", os.path.join(sbr, "projects", "shelf"), str(port)], capture_output=True, text=True, timeout=20)
    t("Server: live WebSockets on /ws, broadcast reaches the other client", "got hello" in r.stdout, r.stdout + r.stderr)
    # restart keeps the saved data
    core.execute(gt.take(gt.propose("stop", {"project": "shelf"}, "operator")["id"]), sb, conf, c)
    core.execute(gt.take(gt.propose("publish", {"project": "shelf"}, "operator")["id"]), sb, conf, c); time.sleep(1.5)
    port = c._meta("shelf").get("port")
    try: t("Server: saved data survives a restart", json.loads(get(port, "/api/count"))["n"] == 3)
    except Exception as e: t("Server: saved data survives a restart", False, repr(e))

    # 2. Change it: the model sees the current files, the change goes live on the same address
    seen = {}
    def changer(req, timeout=0):
        seen["msgs"] = json.loads(req.data)["messages"]
        return reply([("index.html", '<!doctype html><title>Shelf v2</title><div id="out"></div><script type="module" src="/src/main.js"></script>')])
    cur = c.project_files("shelf")
    t("Change it: the app's own files are read back", {f["path"] for f in cur} >= {"index.html", "src/main.js", "api.js"}, [f["path"] for f in cur])
    files = c.draft("shelf", "rename it Shelf v2", "http://model", opener=changer, current=cur)
    t("Change it: the model gets the current files and the request", "The app's files now" in seen["msgs"][1]["content"] and "Change the app: rename it Shelf v2" in seen["msgs"][2]["content"])
    res = run("shelf", files, None, change=True); time.sleep(1.5); port = c._meta("shelf").get("port")
    try: t("Change it: one confirm rebuilds and restarts the live app with the change", "Shelf v2" in get(port, "/") and "Open:" in res, res)
    except Exception as e: t("Change it: live after change", False, repr(e) + res)
    try: t("Change it: data kept across the change", json.loads(get(port, "/api/count"))["n"] == 4)
    except Exception as e: t("Change it: data kept", False, repr(e))

    # 3. the one automatic fix: a broken import fails the build, the model gets the error once, the fix builds
    n = {"i": 0}
    def fixer(req, timeout=0):
        n["i"] += 1; m = json.loads(req.data)["messages"]
        n["err"] = "The build failed" in m[-1]["content"]
        return reply([("src/main.js", "document.body.append('fixed');")])
    broken = [{"path": "index.html", "content": '<!doctype html><title>Broken</title><script type="module" src="/src/main.js"></script>'},
              {"path": "src/main.js", "content": "import _ from 'lodash'; document.body.append(_.toUpper('x'));"}]
    res = run("broken", broken, fixer)
    t("Auto-fix: a failed build goes back to the model once with the error, then builds and publishes", n["i"] == 1 and n["err"] and "automatic fix" in res and "smoke check: HTTP 200" in res, res)
    def worse(req, timeout=0): return reply([("src/main.js", "import x from 'not-a-package';")])
    broken[0]["content"] = broken[0]["content"].replace("Broken", "Broken2")
    res = run("broken2", broken, worse)
    t("Auto-fix: only once; a second failure stops with nothing published", "failed" in res and "nothing published" in res and not c._live("broken2"), res)

    # 4. an older static project (1.3.0 'pong') moves onto the kit when changed
    c.new("pong", "static")
    res = run("pong", [{"path": "index.html", "content": '<!doctype html><title>Pong</title><canvas id="c"></canvas><script type="module" src="/src/main.js"></script>'},
                       {"path": "src/main.js", "content": "const g=document.getElementById('c').getContext('2d');g.fillRect(0,0,10,10);"}], None, change=True)
    t("Old projects: a 1.3.0 static project is moved onto the kit and builds", "smoke check: HTTP 200" in res and c._meta("pong").get("template") == "kit", res)
    for p in ("shelf", "broken", "pong"):
        try: core.execute(gt.take(gt.propose("stop", {"project": p}, "operator")["id"]), sb, conf, c)
        except Exception: pass
    Sandbox.env = real_env
    shutil.rmtree(tmp, ignore_errors=True)
print("%d/%d passed, %d skipped" % (ok, ok + bad, skip)); sys.exit(1 if bad else 0)
