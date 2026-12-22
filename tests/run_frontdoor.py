#!/usr/bin/env python3
"""Offline tests for Pin 0 1.3.0: the front door's route validator and the Build handoff through the page.
Usage: python3 tests/run_frontdoor.py   (needs the Build add-on importable: pip install ./addons/dogans)"""
import hashlib, http.client, http.cookiejar, importlib.machinery, importlib.util, json, os, pwd, shutil, ssl, subprocess, sys, tempfile, threading, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = fail = 0
def t(name, cond):
    global ok, fail
    ok += bool(cond); fail += not cond; print(("PASS " if cond else "FAIL ") + name)
tmp = tempfile.mkdtemp()

# 1) pin0-routes validator
ld = importlib.machinery.SourceFileLoader("pin0routes", os.path.join(ROOT, "scripts", "frontdoor", "pin0-routes"))
spec = importlib.util.spec_from_loader("pin0routes", ld); PR = importlib.util.module_from_spec(spec); ld.exec_module(PR)
t("routes: two apps render", "pong.apps.home.arpa" in PR.render({"pong": 8500, "todo": 8501}) and "127.0.0.1:8501" in PR.render({"pong": 8500, "todo": 8501}))
for bad, why in [({"Pong": 8500}, "upper case"), ({"a.b": 8500}, "dot"), ({"x" * 41: 8500}, "41 chars"), ({"-x": 8500}, "leading dash"),
                 ({"a": 8510}, "port 8510"), ({"a": 22}, "port 22"), ({"a": "8500"}, "port as text"), ({"a": True}, "port as bool"),
                 ({"a": 8500, "b": 8500}, "port twice"), ({("a%d" % i): 8500 + i for i in range(11)}, "11 apps"), (["a"], "not an object"),
                 ({"a\n}\nevil.home.arpa {": 8500}, "newline injection")]:
    try: PR.render(bad); t("routes: refuses " + why, False)
    except ValueError: t("routes: refuses " + why, True)
me = pwd.getpwuid(os.getuid()).pw_name
rf = os.path.join(tmp, "routes.json"); open(rf, "w").write('{"pong": 8500}')
t("routes: reads a file owned by the build user", PR.read_routes({"routes_file": rf, "dogan_user": me}) == {"pong": 8500})
ln = os.path.join(tmp, "link.json"); os.symlink(rf, ln)
try: PR.read_routes({"routes_file": ln, "dogan_user": me}); t("routes: refuses a symlink", False)
except OSError: t("routes: refuses a symlink", True)
other = next((p.pw_name for p in pwd.getpwall() if p.pw_uid != os.getuid()), None)
try: PR.read_routes({"routes_file": rf, "dogan_user": other}); t("routes: refuses a file owned by someone else", False)
except ValueError: t("routes: refuses a file owned by someone else", True)
import grp as _grp
os.environ.update(PIN0_ROUTES_DRYRUN="1", PIN0_CADDY_GROUP=_grp.getgrgid(os.getgid()).gr_name)
cf = os.path.join(tmp, "frontdoor.json"); json.dump({"routes_file": rf, "dogan_user": me}, open(cf, "w"))
PR.CONF, PR.OUT, PR.DRY, PR.CADDY_GROUP = cf, os.path.join(tmp, "apps.caddy"), True, os.environ["PIN0_CADDY_GROUP"]
os.umask(0o077); PR.main(); st_ = os.stat(PR.OUT)
t("F4: routes file is written group-readable (0640, caddy group) even under umask 077", oct(st_.st_mode & 0o777) == "0o640" and st_.st_gid == os.getgid())
caddy = open(os.path.join(ROOT, "scripts", "frontdoor", "Caddyfile.in")).read()
t("Caddyfile: gate runs before the CA file and the proxy", caddy.index("import pin0_gate") < caddy.index("file_server") < caddy.index("reverse_proxy"))
t("Caddyfile: no literal addresses (filled in at install)", "@BIND@" in caddy and "@ALLOW@" in caddy and "@PAGEPORT@" in caddy)

# 1b) runner (F1) and admin API (F2), offline
t("Caddyfile: admin API off (F2)", "admin off" in caddy)
t("pin0-routes: applies by restart, never reload (F2)", 'systemctl", "restart"' in open(os.path.join(ROOT, "scripts", "frontdoor", "pin0-routes")).read())
rc = os.path.join(tmp, "run.json"); sbx = os.path.join(tmp, "sbx"); os.makedirs(os.path.join(sbx, "projects", "pong")); os.makedirs(os.path.join(sbx, "toolchain", "node", "bin"))
json.dump({"sandbox": sbx, "run_uid": os.getuid()}, open(rc, "w"))
ld2 = importlib.machinery.SourceFileLoader("pin0run", os.path.join(ROOT, "scripts", "frontdoor", "pin0-run")); sp2 = importlib.util.spec_from_loader("pin0run", ld2); RN = importlib.util.module_from_spec(sp2); ld2.exec_module(RN); RN.CONF = rc
def refused(args):
    try: RN.main(args); return False
    except RN.Refused: return True
npm = os.path.join(sbx, "toolchain", "node", "bin", "npm")
t("runner: refuses a cwd outside the projects folder", refused(["exec", tmp, "--", npm]))
t("runner: refuses a tool that is not node/npm/npx/python", refused(["exec", os.path.join(sbx, "projects", "pong"), "--", "/bin/sh", "-c", "id"]))
t("runner: refuses environment keys outside the list", refused(["exec", os.path.join(sbx, "projects", "pong"), "--env", "LD_PRELOAD=/x", "--", npm]))
t("runner: refuses a non-loopback static bind", refused(["serve", os.path.join(sbx, "run-logs", "l"), os.path.join(sbx, "projects", "pong"), "0.0.0.0", "8500", "127.0.0.1"]))
t("runner: refuses to stop a process of another account", refused(["kill", "1"]) if os.getuid() != 0 else True)
json.dump({"sandbox": sbx, "run_uid": os.getuid() + 1}, open(rc, "w"))
import io as _io
json.dump({"sandbox": sbx, "run_uid": os.getuid()}, open(rc, "w"))
outside = os.path.join(tmp, "outside"); os.makedirs(outside); os.symlink(outside, os.path.join(sbx, "projects", "pong", "lnk"))
_old = sys.stdin; sys.stdin = type("S", (), {"buffer": _io.BytesIO(b"x")})()
t("runner write: refuses a path that resolves outside projects/ through a symlinked folder", refused(["write", os.path.join(sbx, "projects", "pong", "lnk", "f.txt")]) and not os.listdir(outside))
os.symlink(os.path.join(outside, "t.txt"), os.path.join(sbx, "projects", "pong", "last"))
sys.stdin = type("S", (), {"buffer": _io.BytesIO(b"x")})()
try: RN.main(["write", os.path.join(sbx, "projects", "pong", "last")]); lw = False
except (RN.Refused, OSError): lw = True
t("runner write: refuses a symlink as the final name", lw and not os.path.exists(os.path.join(outside, "t.txt")))
sys.stdin = type("S", (), {"buffer": _io.BytesIO(b"hello")})()
RN.main(["write", os.path.join(sbx, "projects", "pong", "src", "a.js")]); sys.stdin = _old
t("runner write: writes inside projects/", open(os.path.join(sbx, "projects", "pong", "src", "a.js")).read() == "hello")
import contextlib as _cl
def rd(path):
    buf = _io.BytesIO(); out = type("O", (), {"buffer": buf})()
    with _cl.redirect_stdout(out):
        try: rc_ = RN.main(["read", path])
        except RN.Refused: return "REFUSED", b""
    return rc_, buf.getvalue()
open(os.path.join(outside, "secret.txt"), "w").write("s")
os.symlink(os.path.join(outside, "secret.txt"), os.path.join(sbx, "projects", "pong", "sym.txt"))
t("runner read: normal file in projects/ reads", rd(os.path.join(sbx, "projects", "pong", "src", "a.js")) == (0, b"hello"))
r1 = rd(os.path.join(sbx, "projects", "pong", "sym.txt"))
t("runner read: a symlink as the final name is refused", r1[1] == b"" and r1[0] != 0)
t("runner read: a symlinked parent folder is refused", rd(os.path.join(sbx, "projects", "pong", "lnk", "secret.txt"))[0] == "REFUSED")
t("runner read: a missing file exits 3", rd(os.path.join(sbx, "projects", "pong", "nope.json"))[0] == 3)
t("runner: config path is hard-coded, isolated python", open(os.path.join(ROOT, "scripts", "frontdoor", "pin0-run")).readline().strip() == "#!/usr/bin/python3 -I" and "PIN0_RUN_CONF" not in open(os.path.join(ROOT, "scripts", "frontdoor", "pin0-run")).read())
json.dump({"sandbox": sbx, "run_uid": os.getuid() + 1}, open(rc, "w"))
t("runner: refuses to run as any account but the build account", refused(["kill", "1"]))
srv = open(os.path.join(ROOT, "web", "server.py")).read()
t("page: self-test that cannot start still answers (127)", "except OSError: out='Self-test could not start.'; code=127; eb=0" in srv)

# 2) handoff through the page: Pin 0 page (plain, loopback) -> Calla (loopback) with the shared key
key = os.path.join(tmp, "handoff.key"); open(key, "w").write(os.urandom(32).hex())
dconf = os.path.join(tmp, "dconf"); os.makedirs(dconf)
json.dump({"sandbox": os.path.join(tmp, "sb"), "port": 18481, "handoff_key": key, "routes_file": os.path.join(tmp, "routes2.json")}, open(os.path.join(dconf, "config.json"), "w"))
env = dict(os.environ, DOGANS_CONF=dconf)
calla = subprocess.Popen([sys.executable, "-c", "from pin0_dogans import config, web; web.unsafe_user=lambda: None; web.serve(config.load())"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
page = None
try:
    pd = os.path.join(tmp, "page"); shutil.copytree(os.path.join(ROOT, "web"), os.path.join(pd, "web")); os.symlink(os.path.join(ROOT, "addons"), os.path.join(pd, "addons"))
    os.symlink(os.path.join(ROOT, "harness"), os.path.join(pd, "harness"))
    os.symlink(os.path.join(ROOT, "scripts"), os.path.join(pd, "scripts"))
    penv = dict(os.environ, PIN0_DIR=pd, PIN0_PLAIN="1", PIN0_BIND="127.0.0.1", PIN0_PORT="18480", PIN0_HANDOFF_KEY=key, PIN0_CALLA="127.0.0.1:18481")
    sp = importlib.util.spec_from_file_location("srv", os.path.join(pd, "web", "server.py")); m = importlib.util.module_from_spec(sp)
    os.environ.update({k: v for k, v in penv.items()}); sys.argv = ["x"]; sp.loader.exec_module(m); m.store_pass("a long enough passphrase")
    page = subprocess.Popen([sys.executable, os.path.join(pd, "web", "server.py")], env=penv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2.5)
    jar = {}
    def req(method, path, body=None, origin=True):
        h = {"Content-Type": "application/json", "Host": "127.0.0.1:18480"}
        if origin: h["Origin"] = "https://127.0.0.1:18480"   
        if jar: h["Cookie"] = "; ".join("%s=%s" % kv for kv in jar.items())
        c = http.client.HTTPConnection("127.0.0.1", 18480, timeout=30); c.request(method, path, body=json.dumps(body).encode() if body is not None else None, headers=h)
        r = c.getresponse(); raw = r.read()
        for v in r.headers.get_all("Set-Cookie") or []:
            k, _, rest = v.partition("="); jar[k] = rest.split(";")[0]
        try: return r.status, json.loads(raw or b"{}")
        except ValueError: return r.status, raw
    t("build page needs sign-in", req("GET", "/build")[0] == 302)
    t("build API needs sign-in", req("GET", "/api/build/state")[0] == 401)
    st, _ = req("POST", "/api/login", {"p": "a long enough passphrase"})
    st2, me_ = req("GET", "/api/me")
    t("sign in once; page reports Build is on", st == 200 and st2 == 200 and me_.get("build") is True)
    st, html = req("GET", "/build"); st3, js = req("GET", "/build/app.js")
    t("Build panel served from the vendored add-on, API paths rewritten", st == 200 and b"/build/app.js" in html and b"'/api/build/state'" in js and b"'/api/state'" not in js)
    st, s_ = req("GET", "/api/build/state"); t("signed state call reaches Calla", st == 200 and "projects" in s_)
    st, tk = req("POST", "/api/build/propose", {"action": "new", "args": {"project": "pong", "template": "static"}})
    st, r_ = req("POST", "/api/build/confirm", {"id": tk.get("id")}); t("plain action confirms with one sign-in", st == 200 and "result" in r_)
    if not (st == 200 and "result" in r_): print("   debug:", st, str(tk)[:200], str(r_)[:300])
    def tid(tk_, st_, what):
        if isinstance(tk_, dict) and "id" in tk_: return tk_["id"]
        print("   debug: propose %s returned HTTP %s, no ticket id: %s" % (what, st_, str(tk_)[:300])); return None
    st, tk = req("POST", "/api/build/propose", {"action": "build", "args": {"project": "pong"}})
    t("build is a strong ticket", tk.get("strong") is True)
    st, _ = req("POST", "/api/build/confirm", {"id": tid(tk, st, "build")}); t("strong action without the passphrase is refused", st == 403)
    st, tk = req("POST", "/api/build/propose", {"action": "build", "args": {"project": "pong"}})
    tk_id = tid(tk, st, "build (second)")
    st, _ = req("POST", "/api/build/confirm", {"id": tk_id, "p": "wrong passphrase here"}); t("wrong Pin 0 passphrase is refused before Calla", st == 403)
    st, r_ = req("POST", "/api/build/confirm", {"id": tk_id, "p": "a long enough passphrase"}); t("right Pin 0 passphrase re-confirms the strong action", st == 200 and "result" in r_)
    st, _ = req("POST", "/api/build/login", {"p": "x"}); t("Calla's own login is not reachable through the page", st == 404)
    st, _ = req("POST", "/api/build/propose", {"action": "new", "args": {}}, origin=False); t("page still checks Origin on Build calls", st == 403)
    c = http.client.HTTPConnection("127.0.0.1", 18481, timeout=10); c.request("GET", "/api/state"); t("Calla refuses unsigned direct calls", c.getresponse().status == 401)
    bad = subprocess.run([sys.executable, os.path.join(pd, "web", "server.py")], env=dict(penv, PIN0_BIND="0.0.0.0"), capture_output=True, timeout=20)
    t("plain HTTP refused on a non-loopback address", bad.returncode != 0 and b"PIN0_PLAIN" in bad.stderr)
finally:
    for p in (page, calla):
        if p: p.terminate()
print("%d/%d passed" % (ok, ok + fail)); sys.exit(1 if fail else 0)
