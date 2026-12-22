"""Calla: real projects in the sandbox. Create, write, install, build, publish locally, stop."""
import ipaddress, json, re, os, signal, socket, struct, subprocess, sys, time, urllib.error, urllib.request

def listen_addrs(port):
    """Addresses with a LISTEN socket on this port, read from /proc/net/tcp and tcp6."""
    out = set()
    for fn, fam in (("/proc/net/tcp", 4), ("/proc/net/tcp6", 6)):
        try: lines = open(fn).read().splitlines()[1:]
        except OSError: continue
        for l in lines:
            p = l.split()
            if len(p) < 4 or p[3] != "0A": continue
            a, prt = p[1].split(":")
            if int(prt, 16) != port: continue
            raw = bytes.fromhex(a)
            if fam == 4: out.add(socket.inet_ntop(socket.AF_INET, raw[::-1]))
            else: out.add(str(ipaddress.IPv6Address(b"".join(raw[i:i + 4][::-1] for i in range(0, 16, 4)))))
    return out
from pathlib import Path
from .sandbox import Refused

from .kit import KIT
TEMPLATES = {
    "kit": KIT,
    "static": {
        "index.html": "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\"><title>New Calla site</title><link rel=\"stylesheet\" href=\"style.css\"></head><body><main><h1>New Calla site</h1><p id=\"msg\">Edit index.html to begin.</p></main><script src=\"app.js\"></script></body></html>\n",
        "style.css": "body{font:18px/1.5 system-ui,sans-serif;margin:0;background:#0B1015;color:#E9EFF5}main{max-width:44rem;margin:0 auto;padding:2rem}\n",
        "app.js": "document.getElementById('msg').textContent += ' Built with Calla.';\n",
    },
}
MAX_FILE = 512 * 1024

KIT_PATH = re.compile(r"(index\.html|api\.js|src/[A-Za-z0-9._/-]+|public/[A-Za-z0-9._/-]+)")   # what a draft may write into the kit
STOP = set("a an the me my i we make build create please simple small little for with and of to want need some that this can you".split())
ROUTE_NAME = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,38}[a-z0-9])?")   # what the front door accepts; other names are skipped, never break all routes

SYSMSG = """You are Pin 0's app builder. You write complete, working web apps into a fixed kit. Never a placeholder, never "edit this to begin".
THE KIT (already there, never write these): package.json, package-lock.json, server.js, vite.config.js. Vite 5 builds it; Node serves it.
YOU WRITE: index.html (must load <script type="module" src="/src/main.js">), src/main.js, src/style.css, more files under src/ or public/, and optionally api.js. At most 16 files.
LIBRARIES, already installed offline. Import ONLY these by bare name, plus browser built-ins. No CDNs, no other packages, no TypeScript, no JSX:
- phaser (3.90): 2D games. import Phaser from 'phaser'
- three (0.180): 3D. import * as THREE from 'three'; addons: import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
- matter-js (0.20): 2D physics. import Matter from 'matter-js'
- chart.js (4.5): charts. import Chart from 'chart.js/auto'
- d3 (7.9): data viz. import * as d3 from 'd3'
- howler (2.2): sound. import { Howl } from 'howler'
- marked (16) + dompurify (3): markdown. import { marked } from 'marked'; import DOMPurify from 'dompurify'
- canvas-confetti: import confetti from 'canvas-confetti'
Plain canvas/DOM/Web Audio is fine for simple things (a pong game needs no library).
SERVER (optional api.js), runs in Node 18+ with the same libraries:
  export default async function (req, res, url, ctx) { ... }  answers every /api/* request with Node's http objects.
  ctx.store.get(key, default) / ctx.store.set(key, value) / ctx.store.all(): saved JSON that survives restarts.
  ctx.readBody(req) -> parsed JSON body; ctx.json(res, status, obj) sends JSON.
  export function socket(ws, req, ctx) { ... }  handles live WebSocket clients on /ws (chat, multiplayer). ctx.broadcast(msg, exceptWs) sends to everyone.
  In the browser connect with: new WebSocket((location.protocol==='https:'?'wss://':'ws://')+location.host+'/ws')
Keep everything in the app; no external services or API keys. Make it look good: dark theme, readable, works with keyboard and touch where it makes sense.
REPLY FORMAT, nothing else (no JSON, no explanations):
=== FILE: index.html ===
...complete file...
=== END ===
=== FILE: src/main.js ===
...complete file...
=== END ===
"""

class Calla:
    def __init__(self, sb, conf):
        self.sb, self.conf = sb, conf
        sb.run_as, sb.runner = conf.get("run_as"), conf.get("runner")   # F1

    def list(self):
        out = []
        for p in sorted((self.sb.root / "projects").iterdir()):
            if p.is_dir():
                meta = self._meta(p.name)
                out.append({"name": p.name, "template": meta.get("template"), "published": self._live(p.name)})
        return out

    def _get(self, path):
        """Read a project file; with run_as set, through the runner AS the build account (it can't read the key).
        Returns None when the file is missing."""
        if self.conf.get("run_as"):
            r = subprocess.run(["sudo", "-n", "-u", self.conf["run_as"], self.conf["runner"], "read", str(path)], capture_output=True,
                               env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"}, timeout=30)
            if r.returncode == 3: return None
            if r.returncode != 0: raise Refused("runner refused read: %s" % r.stderr.decode("utf-8", "replace").strip()[-200:])
            return r.stdout.decode("utf-8", "replace")
        return path.read_text() if path.exists() else None

    def _meta(self, name):
        t = self._get(self.sb.project(name) / ".calla.json")
        return json.loads(t) if t else {}

    def _put(self, path, text):
        """F1b: with run_as set, every write into projects/ goes through the runner AS the build account, so a symlink
        swapped in by build code can never redirect a write into this account's own files."""
        if self.conf.get("run_as"):
            r = subprocess.run(["sudo", "-n", "-u", self.conf["run_as"], self.conf["runner"], "write", str(path)], input=text.encode(),
                               capture_output=True, env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"}, timeout=60)
            if r.returncode != 0: raise Refused("runner refused write: %s" % r.stderr.decode("utf-8", "replace").strip()[-200:])
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def _save_meta(self, name, m):
        self._put(self.sb.project(name) / ".calla.json", json.dumps(m))

    def new(self, name, template):
        if template not in TEMPLATES:
            raise Refused("unknown template: %s" % template)
        p = self.sb.project(name)
        if p.exists():
            raise Refused("project exists: %s" % name)
        for rel, txt in TEMPLATES[template].items():
            self._put(p / rel, txt)
        self._save_meta(name, {"template": template})
        self.sb.log(action="new", project=name, template=template)
        return "created %s from %s" % (name, template)

    def write_files(self, name, files):
        p = self.sb.project(name)
        if not p.exists():
            raise Refused("no such project: %s" % name)
        done = []
        for f in files:
            rel, txt = f["path"], f["content"]
            if len(txt.encode()) > MAX_FILE or rel.startswith(".calla") or "node_modules" in Path(rel).parts:
                raise Refused("refused file: %s" % rel)
            dest = self.sb.inside(rel, p)
            self._put(dest, txt)
            done.append(rel)
        self.sb.log(action="write_files", project=name, files=done)
        return "wrote %d file(s): %s" % (len(done), ", ".join(done))

    def install(self, name, ticket=None):
        p = self.sb.project(name)
        if not self._get(p / "package.json"):
            return 0, "nothing to install (no package.json)"
        kc = self.sb.root / "kit-cache"
        if kc.is_dir() and self._get(p / "package-lock.json"):   # the kit: pinned deps from the offline cache, never the network
            return self.sb.run(["npm", "ci", "--offline", "--no-audit", "--no-fund"], p, ticket,
                               extra_env={"npm_config_cache": str(kc), "npm_config_offline": "true"})
        return self.sb.run(["npm", "install", "--no-audit", "--no-fund"], p, ticket)

    def suggest_name(self, prompt):
        words = [w for w in re.findall(r"[a-z0-9]+", prompt.lower()) if w not in STOP][:3] or ["app"]
        base = "-".join(words)[:36].strip("-") or "app"
        name, n = base, 2
        while self.sb.project(name).exists():
            name, n = "%s-%d" % (base, n), n + 1
        return name

    def make(self, name, files, ticket=None, model_url=None, publish=True, opener=urllib.request.urlopen):
        """Step 2, one confirm: kit + drafted files, offline install, build, smoke check (HTTP 200), then publish
        (or restart the live app with the change). One automatic fix: a failed build goes back to the model once."""
        if not ROUTE_NAME.fullmatch(name or ""):
            raise Refused("name must be lowercase letters, digits and dashes: %s" % name)
        bad = [f["path"] for f in files if not KIT_PATH.fullmatch(f["path"]) or ".." in f["path"]]
        if bad:
            raise Refused("the kit only takes index.html, api.js, src/ and public/ files: %s" % ", ".join(bad))
        if not self.sb.project(name).exists():
            self.new(name, "kit")
        elif self._meta(name).get("template") != "kit":   # an older static/vite/express project: move it onto the kit
            for rel, txt in TEMPLATES["kit"].items():
                if rel not in ("index.html", "src/main.js", "src/style.css"): self._put(self.sb.project(name) / rel, txt)
            m = self._meta(name); m["template"] = "kit"; self._save_meta(name, m)
        wrote, notes = self.write_files(name, files), []
        for attempt in (1, 2):
            failed = self._check(name, ticket)
            if not failed: break
            label, rc, out = failed
            if attempt == 2 or not model_url:
                return "%s failed (rc=%s), nothing published:\n%s" % (label, rc, out[-1500:])
            try:
                fix = self.draft(name, "", model_url, opener, current=self.project_files(name), error="%s failed:\n%s" % (label, out))
            except Refused as e:
                return "%s failed (rc=%s) and the automatic fix failed (%s), nothing published:\n%s" % (label, rc, e, out[-1500:])
            notes.append("automatic fix: " + self.write_files(name, fix)); files = files + fix
        m = self._meta(name); m["files"] = sorted(set((m.get("files") or []) + [f["path"] for f in files])); self._save_meta(name, m)
        self.sb.log(ticket=ticket, action="make", project=name, files=[f["path"] for f in files])
        head = "built %s: %s; dependencies from the offline kit cache, build ok, smoke check: HTTP 200." % (name, wrote)
        if notes: head += "\n" + "\n".join(notes)
        if not publish:
            return head + "\nNext: 3. Publish."
        if self._live(name):
            self.stop(name, ticket)
        return head + "\n" + self.publish(name, ticket)

    def _check(self, name, ticket):
        p = self.sb.project(name)
        checks = [("install", lambda: self.install(name, ticket)), ("build", lambda: self.build(name, ticket))]
        if self._get(p / "server.js"):
            checks.append(("smoke check", lambda: self.sb.run(["node", "server.js"], p, ticket, extra_env={"NODE_ENV": "smoke"})))
        for label, fn in checks:
            rc, out = fn()
            if rc != 0: return label, rc, out
        return None

    def build(self, name, ticket=None):
        p = self.sb.project(name)
        pj = self._get(p / "package.json")
        if pj and "build" in json.loads(pj).get("scripts", {}):
            return self.sb.run(["npm", "run", "build"], p, ticket)
        return 0, "nothing to build (static site)"

    def _port(self, name):
        used = {self._meta(q.name).get("port") for q in (self.sb.root / "projects").iterdir() if q.is_dir() and q.name != name}
        lo, hi = self.conf["publish_ports"]
        for port in range(lo, hi + 1):
            if port not in used:
                return port
        raise Refused("no free publish port")

    def _live(self, name):
        pid = self._meta(name).get("pid")
        if not pid:
            return None
        try:
            os.kill(pid, 0)
        except PermissionError:
            pass   # alive, owned by the build account (F1)
        except OSError:
            return None
        return "%s:%s" % (self.conf["publish_bind"], self._meta(name).get("port"))

    def _as_run(self, args):
        r = subprocess.run(["sudo", "-n", "-u", self.conf["run_as"], self.conf["runner"]] + args, capture_output=True, text=True,
                           env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"}, stdin=subprocess.DEVNULL, timeout=30)
        if r.returncode != 0: raise Refused("runner refused: %s" % r.stderr.strip()[-200:])
        return r.stdout.strip()

    def frontdoor_lines(self, name):
        """With Pin 0's front door installed, the app's address and the one hosts line the user's PC needs.
        Reads only the public values (bind address) from the front door's config; empty when there is none."""
        if not self.conf.get("routes_file"):
            return ""
        try:
            with open(self.conf.get("frontdoor_conf") or "/etc/pin0/frontdoor.json") as f:
                bind = json.load(f).get("bind", "")
        except (OSError, ValueError):
            return ""
        if not re.fullmatch(r"(\d{1,3}\.){3}\d{1,3}", bind or "") or not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,38}[a-z0-9])?", name):
            return ""
        return "\nOpen: https://%s.apps.home.arpa" % name

    def publish(self, name, ticket=None):
        if self._live(name):
            return "already live at " + self._live(name) + self.frontdoor_lines(name)
        p = self.sb.project(name)
        m = self._meta(name)
        port = m.get("port") or self._port(name)
        bind = self.conf["publish_bind"]
        if self.conf.get("run_as"):   # F1: published apps run as the build account
            lp = str(self.sb.root / "run-logs" / ("site-%s.log" % name))
            if m.get("template") in ("express", "kit"):
                pid = int(self._as_run(["spawn", lp, str(p), "--env", "HOST=" + bind, "--env", "PORT=%d" % port, "--", str(self.sb.node_bin() / "node"), "server.js"]))
            else:
                root = p / "dist" if (p / "dist").is_dir() else p
                pid = int(self._as_run(["serve", lp, str(root), bind, str(port), ",".join(self.conf["allow"])]))
            class _P: pass
            proc = _P(); proc.pid = pid
        log = None if self.conf.get("run_as") else open(self.sb.root / "logs" / ("site-%s.log" % name), "a")
        if self.conf.get("run_as"):
            pass
        elif m.get("template") in ("express", "kit"):
            node = str(self.sb.node_bin() / "node")
            env = self.sb.env(); env.update({"HOST": bind, "PORT": str(port)})
            proc = subprocess.Popen([node, "server.js"], cwd=p, env=env, stdout=log, stderr=log, stdin=subprocess.DEVNULL, start_new_session=True)
        else:
            root = p / "dist" if (p / "dist").is_dir() else p
            proc = subprocess.Popen([sys.executable, "-m", "pin0_dogans.serve", "--root", str(root), "--bind", bind, "--port", str(port),
                                     "--allow", ",".join(self.conf["allow"])], stdout=log, stderr=log, stdin=subprocess.DEVNULL, start_new_session=True,
                                    env={**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1])})
        m.update({"pid": proc.pid, "port": port}); self._save_meta(name, m); self._write_routes()
        time.sleep(1.5)
        wrong = [a for a in listen_addrs(port) if a != bind]
        if wrong:
            self.stop(name, ticket)
            raise Refused("stopped: the app listened on %s, not %s" % (", ".join(wrong), bind))
        self.sb.log(ticket=ticket, action="publish", project=name, bind=bind, port=port, pid=proc.pid)
        return "live at http://%s:%s (pid %s)" % (bind, port, proc.pid) + self.frontdoor_lines(name)

    def _write_routes(self):
        """Front door: {name: port} for every live app, written atomically. A root unit validates it; dogan never runs Caddy."""
        f = self.conf.get("routes_file")
        if not f: return
        pr = self.sb.root / "projects"
        live = {q.name: self._meta(q.name).get("port") for q in sorted(pr.iterdir()) if q.is_dir() and ROUTE_NAME.fullmatch(q.name) and self._live(q.name)} if pr.exists() else {}
        tmp = f + ".tmp"
        with open(tmp, "w") as fh: json.dump(live, fh)
        os.chmod(tmp, 0o644); os.replace(tmp, f)

    def stop(self, name, ticket=None):
        r = self._stop(name, ticket); self._write_routes(); return r

    def _stop(self, name, ticket=None):
        m = self._meta(name)
        pid = m.pop("pid", None)
        if pid and self.conf.get("run_as"):
            try: self._as_run(["kill", str(pid)])
            except Refused: pass
        elif pid:
            try: os.killpg(pid, signal.SIGTERM)
            except OSError: pass
        self._save_meta(name, m)
        self.sb.log(ticket=ticket, action="stop", project=name)
        return "stopped" if pid else "was not running"

    def project_files(self, name):
        """The app's own files (what a draft may change), read as the build account. Used by Change it."""
        p, out = self.sb.project(name), []
        paths = self._meta(name).get("files") or []
        for rel in list(dict.fromkeys(paths + ["index.html", "src/main.js", "src/style.css", "api.js"])):
            if not KIT_PATH.fullmatch(rel) or ".." in rel: continue
            t = self._get(p / rel)
            if t is not None and len(t) <= 60000: out.append({"path": rel, "content": t})
        return out

    def _ask(self, model_url, messages, opener):
        last = None
        for mt in (6000, 4000, 2500):   # Pin 0 runs the model with an 8192-token context: answer budget steps down instead of failing
            body = json.dumps({"messages": messages, "temperature": 0.2, "max_tokens": mt,
                               "chat_template_kwargs": {"reasoning_effort": "low"}}).encode()
            try:
                r = opener(urllib.request.Request(model_url, data=body, headers={"Content-Type": "application/json"}), timeout=600)
                return json.loads(r.read())["choices"][0]["message"]["content"] or ""
            except urllib.error.HTTPError as e:
                last = "HTTP %s" % e.code
            except (urllib.error.URLError, OSError) as e:
                raise Refused("Pin 0's model did not answer at %s (%s). Open Build from the Pin 0 page (it loads the model), or send one chat on Pin 0 first." % (model_url, getattr(e, "reason", e)))
        raise Refused("Pin 0's model refused the request (%s); try a shorter description" % last)

    @staticmethod
    def parse_files(txt):
        """Files from a model reply: FILE blocks (preferred, safe for code) or the older JSON form."""
        files = []
        for m in re.finditer(r"^=== FILE: *([^\n=]+?) *===[ \t]*\n(.*?)^=== END(?: FILE)? *===", txt, re.S | re.M):
            body = re.sub(r"\A```[A-Za-z0-9]*\n", "", m.group(2)); body = re.sub(r"\n```[ \t]*\n?\Z", "\n", body)
            files.append({"path": m.group(1).strip().lstrip("/").removeprefix("./"), "content": body})
        if not files:
            s, e = txt.find("{"), txt.rfind("}")
            try: files = [{"path": str(f["path"]).lstrip("/"), "content": str(f["content"])} for f in json.loads(txt[s:e + 1])["files"]]
            except (ValueError, KeyError, TypeError): files = []
        return files

    def draft(self, name, prompt, model_url, opener=urllib.request.urlopen, current=None, error=None):
        """Ask Pin 0's model for files. Returns a proposal only; nothing is written here.
        current: the app's files now (Change it); error: a failed build's output (one automatic fix)."""
        msgs = [{"role": "system", "content": SYSMSG}]
        if current:
            have = "\n".join("=== FILE: %s ===\n%s\n=== END ===" % (f["path"], f["content"]) for f in current)
            msgs.append({"role": "user", "content": "The app's files now:\n" + have})
        if error:
            ask = "The build failed with this output. Fix it and return every file you change, complete:\n" + error[-3000:]
        elif current:
            ask = "Change the app: " + prompt + "\nReturn only the files you change or add, each one complete."
        else:
            ask = "Build this app: " + prompt + "\nMake it complete and working, not a placeholder."
        msgs.append({"role": "user", "content": ask})
        files = self.parse_files(self._ask(model_url, msgs, opener))[:16]
        clean = [f for f in files if KIT_PATH.fullmatch(f["path"]) and ".." not in f["path"]]
        if not clean:
            raise Refused("the model returned no files the kit can use; try describing it again")
        for f in clean:
            self.sb.inside(f["path"], self.sb.project(name))
        return clean
