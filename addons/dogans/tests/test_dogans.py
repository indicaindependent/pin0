import http.client, json, os, tempfile, threading, time, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
T = tempfile.mkdtemp(); os.environ["DOGANS_CONF"] = os.path.join(T, "conf")
from pin0_dogans import config, gate as G, web
from pin0_dogans.calla import Calla
from pin0_dogans.sandbox import Refused, Sandbox

class Base(unittest.TestCase):
    def setUp(self):
        self.conf = dict(config.DEFAULTS, sandbox=tempfile.mkdtemp(dir=T))
        self.sb = Sandbox(self.conf["sandbox"]); self.c = Calla(self.sb, self.conf)

class TestSandbox(Base):
    def test_confinement(self):
        for bad in ["../x", "/etc/passwd", "a/../../b"]:
            with self.assertRaises(Refused): self.sb.inside(bad, self.sb.root / "projects")
    def test_names(self):
        for bad in ["", "A", "../x", "a b", "x" * 41]:
            with self.assertRaises(Refused): self.sb.project(bad)
    def test_only_allowed_tools(self):
        with self.assertRaises(Refused): self.sb.run(["bash", "-c", "id"], self.sb.root)
        with self.assertRaises(Refused): self.sb.run(["sh"], self.sb.root)

class TestCalla(Base):
    def test_new_and_write(self):
        self.c.new("site", "static"); self.assertTrue((self.sb.project("site") / "index.html").exists())
        self.c.write_files("site", [{"path": "pages/a.html", "content": "<p>a</p>"}])
        with self.assertRaises(Refused): self.c.write_files("site", [{"path": "../../evil", "content": "x"}])
        with self.assertRaises(Refused): self.c.write_files("site", [{"path": "node_modules/x.js", "content": "x"}])
        with self.assertRaises(Refused): self.c.new("site", "static")
    def test_static_build_is_noop(self):
        self.c.new("s2", "static"); self.assertEqual(self.c.build("s2")[0], 0)

class TestGate(Base):
    def test_tickets(self):
        g = G.Gate(ttl=1); t = g.propose("publish", {"project": "x"}, "model"); self.assertTrue(t["strong"])
        self.assertEqual(g.take(t["id"])["action"], "publish")
        with self.assertRaises(Refused): g.take(t["id"])
        with self.assertRaises(Refused): g.propose("rm -rf", {}, "model")
        t2 = g.propose("build", {}, "operator"); time.sleep(1.1)
        with self.assertRaises(Refused): g.take(t2["id"])
    def test_pass(self):
        h = G.hash_pass("correct horse battery"); self.assertTrue(G.check_pass("correct horse battery", h)); self.assertFalse(G.check_pass("nope", h))

class FakeModel(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        out = {"choices": [{"message": {"content": "Here: " + json.dumps({"files": [{"path": "index.html", "content": "<h1>drafted</h1>"}]})}}]}
        b = json.dumps(out).encode(); self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

class TestWeb(Base):
    def test_flow(self):
        m = ThreadingHTTPServer(("127.0.0.1", 0), FakeModel); threading.Thread(target=m.serve_forever, daemon=True).start()
        self.conf["model_url"] = "http://127.0.0.1:%d/v1/chat/completions" % m.server_port
        config.CONF_DIR.mkdir(parents=True, exist_ok=True); (config.CONF_DIR / "passphrase").write_text(G.hash_pass("a long passphrase"))
        s = ThreadingHTTPServer(("127.0.0.1", 0), web.make_handler(self.conf, self.sb, G.Gate())); threading.Thread(target=s.serve_forever, daemon=True).start()
        host = "127.0.0.1:%d" % s.server_port; ck = {}
        def req(method, path, body=None, origin=True):
            c = http.client.HTTPConnection(host); h = {"Content-Type": "application/json"}
            if origin: h["Origin"] = "http://" + host
            if ck: h["Cookie"] = "calla=" + ck["v"]
            c.request(method, path, json.dumps(body) if body is not None else None, h); r = c.getresponse(); d = r.read()
            sc = r.getheader("Set-Cookie")
            if sc: ck["v"] = sc.split("calla=")[1].split(";")[0]
            return r.status, (json.loads(d) if d[:1] in (b"{", b"[") else d), r.getheader("Content-Security-Policy")
        st, _, csp = req("GET", "/"); self.assertEqual(st, 200); self.assertIn("default-src 'none'", csp)
        self.assertEqual(req("GET", "/api/state")[0], 401)
        self.assertEqual(req("POST", "/api/login", {"p": "wrong"})[0], 401)
        self.assertEqual(req("POST", "/api/login", {"p": "a long passphrase"}, origin=False)[0], 403)
        self.assertEqual(req("POST", "/api/login", {"p": "a long passphrase"})[0], 200)
        st, t, _ = req("POST", "/api/propose", {"action": "new", "args": {"project": "demo", "template": "static"}}); self.assertEqual(st, 200)
        self.assertFalse((self.sb.root / "projects" / "demo").exists())   # nothing ran yet
        st, r, _ = req("POST", "/api/confirm", {"id": t["id"]}); self.assertEqual(st, 200); self.assertIn("created", r["result"])
        st, d, _ = req("POST", "/api/draft", {"project": "demo", "prompt": "a heading"}); self.assertEqual(d["origin"], "model")
        self.assertNotIn("drafted", (self.sb.project("demo") / "index.html").read_text())   # draft wrote nothing
        self.assertTrue(d["strong"])
        st, r, _ = req("POST", "/api/confirm", {"id": d["id"]}); self.assertEqual(st, 403)   # model draft needs the passphrase
        st, d, _ = req("POST", "/api/draft", {"project": "demo", "prompt": "a heading"})
        st, r, _ = req("POST", "/api/confirm", {"id": d["id"], "p": "a long passphrase"})   # 1.5: an old static project moves onto the kit, so it needs npm
        self.assertIn("drafted", (self.sb.project("demo") / "index.html").read_text()); self.assertIn("npm is not installed", r.get("error", "") + r.get("result", ""))
        st, t, _ = req("POST", "/api/propose", {"action": "delete", "args": {"project": "demo"}})
        st, r, _ = req("POST", "/api/confirm", {"id": t["id"], "p": "bad"}); self.assertEqual(st, 403); self.assertTrue(self.sb.project("demo").exists())
        st, t, _ = req("POST", "/api/propose", {"action": "delete", "args": {"project": "demo"}})
        st, r, _ = req("POST", "/api/confirm", {"id": t["id"], "p": "a long passphrase"}); self.assertEqual(r["result"], "deleted")
        s.shutdown(); m.shutdown()

class TestRc2(Base):
    def test_strong(self):
        g = G.Gate()
        self.assertTrue(g.propose("build", {"project": "x"}, "operator")["strong"])
        self.assertTrue(g.propose("write_files", {"project": "x", "files": [{"path": "a.html", "content": "x"}]}, "model")["strong"])
        self.assertTrue(g.propose("write_files", {"project": "x", "files": [{"path": "vite.config.js", "content": "x"}]}, "operator")["strong"])
        self.assertTrue(g.propose("write_files", {"project": "x", "files": [{"path": "package.json", "content": "{}"}]}, "operator")["strong"])
        t = g.propose("write_files", {"project": "x", "files": [{"path": "a.html", "content": "hi"}]}, "operator")
        self.assertFalse(t["strong"]); self.assertEqual(t["files"][0]["bytes"], 2); self.assertEqual(len(t["files"][0]["sha256"]), 64)
    def test_serve_refuses_lan_without_tls(self):
        c = dict(self.conf, bind="192.0.2.10", tls_cert=None)
        import unittest.mock as um
        with um.patch.object(web, "unsafe_user", return_value=None):
            with self.assertRaises(SystemExit): web.serve(c)
    def test_symlink_refused(self):
        import functools
        from pin0_dogans import serve as S
        root = Path(tempfile.mkdtemp(dir=T)); (root / "ok.txt").write_text("ok"); os.symlink("/etc/hostname", root / "leak.txt")
        S.H.allow = ("127.0.0.1",); s = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(S.H, directory=str(root)))
        threading.Thread(target=s.serve_forever, daemon=True).start()
        def get(p):
            c = http.client.HTTPConnection("127.0.0.1", s.server_port); c.request("GET", p); r = c.getresponse(); r.read(); return r.status
        self.assertEqual(get("/ok.txt"), 200); self.assertEqual(get("/leak.txt"), 404); s.shutdown()
    def test_listen_addrs(self):
        from pin0_dogans.calla import listen_addrs
        s = ThreadingHTTPServer(("127.0.0.1", 0), BaseHTTPRequestHandler)
        self.assertIn("127.0.0.1", listen_addrs(s.server_port)); s.server_close()

class TestV020(Base):
    def _tar(self, members):
        import tarfile, io
        p = Path(tempfile.mkdtemp(dir=T)) / "t.tar.gz"
        with tarfile.open(p, "w:gz") as tf:
            for name, kind, target in members:
                ti = tarfile.TarInfo(name)
                if kind == "file": ti.size = 1; tf.addfile(ti, io.BytesIO(b"x"))
                else: ti.type = tarfile.SYMTYPE; ti.linkname = target; tf.addfile(ti)
        return p
    def test_inside_link_ok(self):
        from pin0_dogans.toolchain import safe_extract
        d = Path(tempfile.mkdtemp(dir=T))
        safe_extract(self._tar([("n/lib/npm-cli.js", "file", ""), ("n/bin/npm", "link", "../lib/npm-cli.js")]), d)
        self.assertTrue((d / "n/bin/npm").is_symlink())
    def test_escaping_link_refused(self):
        from pin0_dogans.toolchain import safe_extract
        with self.assertRaises(RuntimeError): safe_extract(self._tar([("n/bin/x", "link", "../../../etc/passwd")]), Path(tempfile.mkdtemp(dir=T)))
        with self.assertRaises(RuntimeError): safe_extract(self._tar([("n/bin/y", "link", "/etc/passwd")]), Path(tempfile.mkdtemp(dir=T)))
    def test_no_filter_refused(self):
        import tarfile
        from pin0_dogans import toolchain
        p = self._tar([("n/a", "file", "")]); saved = tarfile.data_filter
        try:
            del tarfile.data_filter
            with self.assertRaises(RuntimeError): toolchain.safe_extract(p, Path(tempfile.mkdtemp(dir=T)))
        finally:
            tarfile.data_filter = saved
    def test_handoff(self):
        import hashlib, hmac
        kf = Path(T) / "hk"; kf.write_bytes(b"k" * 32)
        conf = dict(self.conf, handoff_key=str(kf))
        s = ThreadingHTTPServer(("127.0.0.1", 0), web.make_handler(conf, self.sb, G.Gate())); threading.Thread(target=s.serve_forever, daemon=True).start()
        NONCE = "0" * 32
        def sign(method, path, body, ts, key=b"k" * 32, nonce=NONCE):
            return hmac.new(key, ("%s\n%s\n%s\n%s\n%s" % (ts, nonce, method, path, hashlib.sha256(body).hexdigest())).encode(), hashlib.sha256).hexdigest()
        def call(path, body=b"", method="POST", ts=None, sig=None, key=b"k" * 32):
            ts = str(int(time.time()) if ts is None else ts)
            nonce = NONCE if sig else os.urandom(16).hex()
            sg = sig or sign(method, path, body, ts, key, nonce)
            c = http.client.HTTPConnection("127.0.0.1", s.server_port)
            c.request(method, path, body=body if method == "POST" else None, headers={"X-Pin0-Ts": ts, "X-Pin0-Nonce": nonce, "X-Pin0-Sig": sg, "Content-Type": "application/json"})
            r = c.getresponse(); return r.status, r.read()
        self.assertEqual(call("/api/me", method="GET")[0], 200)
        self.assertEqual(call("/api/me", method="GET", key=b"x" * 32)[0], 401)
        self.assertEqual(call("/api/me", method="GET", ts=int(time.time()) - 120)[0], 401)
        b = json.dumps({"action": "new", "args": {"name": "hy", "template": "static"}}).encode(); ts = str(int(time.time()))
        sg = sign("POST", "/api/propose", b, ts)
        self.assertEqual(call("/api/propose", b, ts=ts, sig=sg)[0], 200)
        self.assertIn(call("/api/propose", b, ts=ts, sig=sg)[0], (401, 403))   # replay: treated as unsigned, refused
        st, raw = call("/api/propose", json.dumps({"action": "build", "args": {"project": "hy"}}).encode()); tid = json.loads(raw)["id"]
        self.assertEqual(call("/api/confirm", json.dumps({"id": tid}).encode())[0], 403)
        c = http.client.HTTPConnection("127.0.0.1", s.server_port); c.request("POST", "/api/propose", body=b, headers={"Content-Type": "application/json"})
        self.assertEqual(c.getresponse().status, 403)
        s.shutdown()
    def test_routes_file(self):
        rf = Path(T) / "routes.json"; c = Calla(self.sb, dict(self.conf, routes_file=str(rf)))
        c._write_routes(); self.assertEqual(json.loads(rf.read_text()), {})

class TestRunAs(Base):
    def test_run_as_wraps_commands(self):
        import unittest.mock as um
        from pin0_dogans import sandbox as S
        sb = self.sb; sb.run_as = "dogan-run"; sb.runner = "/usr/local/libexec/pin0-run"
        nb = sb.node_bin(); nb.mkdir(parents=True, exist_ok=True); (nb / "npm").write_text(""); (nb / "npm").chmod(0o755)
        pr = sb.root / "projects" / "rx"; pr.mkdir(parents=True, exist_ok=True)
        with um.patch.object(S.subprocess, "run") as r:
            r.return_value = um.Mock(returncode=0, stdout="", stderr="")
            sb.run(["npm", "run", "build"], pr, extra_env={"NODE_ENV": "production"})
            cmd = r.call_args[0][0]; env = r.call_args[1]["env"]
        sb.run_as = None
        self.assertEqual(cmd[:5], ["sudo", "-n", "-u", "dogan-run", "/usr/local/libexec/pin0-run"])
        self.assertIn("NODE_ENV=production", cmd); self.assertEqual(cmd[cmd.index("--") + 1], str(nb / "npm"))
        self.assertNotIn("HOME", env)
    def test_live_counts_other_account(self):
        import unittest.mock as um
        c = Calla(self.sb, self.conf); (self.sb.root / "projects" / "lv").mkdir(parents=True, exist_ok=True); c._save_meta("lv", {"pid": 4242, "port": 8500})
        with um.patch("os.kill", side_effect=PermissionError): self.assertTrue(c._live("lv"))
        with um.patch("os.kill", side_effect=ProcessLookupError): self.assertIsNone(c._live("lv"))

class TestF1b(Base):
    def test_writes_go_through_runner(self):
        import unittest.mock as um
        from pin0_dogans import calla as CM
        c = Calla(self.sb, dict(self.conf, run_as="dogan-run", runner="/usr/local/libexec/pin0-run"))
        calls = []
        def fake(cmd, **kw):
            calls.append((cmd, kw.get("input"))); return um.Mock(returncode=0, stdout=b"", stderr=b"")
        real_wt = Path.write_text
        def guard(self_, *a, **k):
            raise AssertionError("Calla wrote into the shared tree itself: %s" % self_)
        with um.patch.object(CM.subprocess, "run", side_effect=fake), um.patch.object(Path, "write_text", guard):
            c.new("fx", "static")
            (self.sb.project("fx")).mkdir(parents=True, exist_ok=True)
            c.write_files("fx", [{"path": "src/a.js", "content": "x"}])
        writes = [cmd for cmd, _ in calls if cmd[5:6] == ["write"]]
        self.assertTrue(writes and all(cmd[:6] == ["sudo", "-n", "-u", "dogan-run", "/usr/local/libexec/pin0-run", "write"] for cmd in writes))
        self.assertTrue(any(cmd[6].endswith("src/a.js") for cmd in writes))

class TestP1(Base):
    def test_frontdoor_lines(self):
        fd = Path(T) / "frontdoor.json"; fd.write_text('{"bind": "192.0.2.10", "allow": "192.0.2.20"}')
        c = Calla(self.sb, dict(self.conf, routes_file=str(Path(T) / "r.json"), frontdoor_conf=str(fd)))
        self.assertEqual(c.frontdoor_lines("pong"), "\nOpen: https://pong.apps.home.arpa")
        self.assertEqual(c.frontdoor_lines("Bad_Name"), "")
        self.assertEqual(Calla(self.sb, self.conf).frontdoor_lines("pong"), "")   # no front door, no lines
        fd.write_text('{"bind": "not an address"}'); self.assertEqual(c.frontdoor_lines("pong"), "")
    def test_routes_skip_names_the_front_door_refuses(self):
        import unittest.mock as um
        rf = Path(T) / "r2.json"; c = Calla(self.sb, dict(self.conf, routes_file=str(rf)))
        for n in ("good", "bad-"): (self.sb.root / "projects" / n).mkdir(parents=True, exist_ok=True); c._save_meta(n, {"pid": 1, "port": 8500 if n == "good" else 8501})
        with um.patch.object(Calla, "_live", return_value="x"): c._write_routes()
        self.assertEqual(json.loads(rf.read_text()), {"good": 8500})
    def test_three_steps_no_template_choice(self):
        js = web.JS if isinstance(web.JS, str) else web.JS.decode(); html = web.HTML.decode()
        self.assertIn("1. Describe it", html); self.assertIn("2. Build and publish", html); self.assertIn("3. Your apps", html); self.assertIn("/api/revise", js)
        self.assertNotIn('id="nt"', html); self.assertNotIn("Install deps", js); self.assertNotIn("Hosts line", js)

class TestReadOp(Base):
    def test_reads_go_through_runner(self):
        import unittest.mock as um
        from pin0_dogans import calla as CM
        c = Calla(self.sb, dict(self.conf, run_as="dogan-run", runner="/usr/local/libexec/pin0-run"))
        def fake(cmd, **kw):
            if cmd[5] == "read": return um.Mock(returncode=0, stdout=b'{"template": "static"}', stderr=b"")
            return um.Mock(returncode=0, stdout=b"", stderr=b"")
        def guard(self_, *a, **k): raise AssertionError("Calla read the shared tree itself: %s" % self_)
        with um.patch.object(CM.subprocess, "run", side_effect=fake) as r, um.patch.object(Path, "read_text", guard):
            self.assertEqual(c._meta("any"), {"template": "static"})
            self.assertEqual(r.call_args[0][0][:6], ["sudo", "-n", "-u", "dogan-run", "/usr/local/libexec/pin0-run", "read"])
        with um.patch.object(CM.subprocess, "run", return_value=um.Mock(returncode=3, stdout=b"", stderr=b"")):
            self.assertEqual(c._meta("missing"), {})

class TestKit(Base):
    def test_kit_and_names(self):
        from pin0_dogans.kit import KIT
        self.assertIn("vite", json.loads(KIT["package.json"])["devDependencies"])
        self.assertEqual(json.loads(KIT["package-lock.json"])["packages"][""]["devDependencies"], json.loads(KIT["package.json"])["devDependencies"])
        self.assertEqual(self.c.suggest_name("make me a simple ping pong game"), "ping-pong-game")
        self.assertEqual(self.c.suggest_name("!!!"), "app")
    def test_make_refuses_files_outside_the_kit(self):
        with self.assertRaises(Refused): self.c.make("k1", [{"path": "package.json", "content": "{}"}])
        with self.assertRaises(Refused): self.c.make("k1", [{"path": "src/../x.js", "content": ""}])
        with self.assertRaises(Refused): self.c.make("Bad", [{"path": "src/a.js", "content": ""}])
        self.assertFalse(self.sb.project("k1").exists())
    def test_make_is_strong_and_draft_filters(self):
        from pin0_dogans.gate import Gate
        t = Gate().propose("make", {"project": "x", "files": [{"path": "src/a.js", "content": "1"}]}, "operator")
        self.assertTrue(t["strong"]); self.assertEqual(t["files"][0]["path"], "src/a.js")
        import io
        fake = lambda req, timeout=0: io.BytesIO(json.dumps({"choices": [{"message": {"content": json.dumps({"files": [
            {"path": "package.json", "content": "{}"}, {"path": "src/main.js", "content": "x"}, {"path": "vite.config.js", "content": ""}]})}}]}).encode())
        self.assertEqual([f["path"] for f in self.c.draft("x", "p", "http://m", opener=fake)], ["src/main.js"])

if __name__ == "__main__":
    unittest.main()
