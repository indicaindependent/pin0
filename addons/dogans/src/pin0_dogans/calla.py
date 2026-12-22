"""Calla: real projects in the sandbox. Create, write, install, build, publish locally, stop."""
import ipaddress, json, re, os, signal, socket, struct, subprocess, sys, time, urllib.request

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

    def make(self, name, files, ticket=None):
        """Step 2, one confirm: kit + drafted files, offline install, build, smoke check (the page must answer 200)."""
        if not ROUTE_NAME.fullmatch(name or ""):
            raise Refused("name must be lowercase letters, digits and dashes: %s" % name)
        bad = [f["path"] for f in files if not KIT_PATH.fullmatch(f["path"]) or ".." in f["path"]]
        if bad:
            raise Refused("the kit only takes index.html, api.js, src/ and public/ files: %s" % ", ".join(bad))
        if not self.sb.project(name).exists():
            self.new(name, "kit")
        wrote = self.write_files(name, files)
        p, steps = self.sb.project(name), []
        checks = [("install", lambda: self.install(name, ticket)), ("build", lambda: self.build(name, ticket))]
        if self._get(p / "server.js"):
            checks.append(("smoke check", lambda: self.sb.run(["node", "server.js"], p, ticket, extra_env={"NODE_ENV": "smoke"})))
        for label, fn in checks:
            rc, out = fn()
            if rc != 0:
                return "%s failed (rc=%s), nothing published:\n%s" % (label, rc, out[-1500:])
            steps.append(label)
        self.sb.log(action="make", project=name, files=[f["path"] for f in files])
        tail = "dependencies from the offline kit cache, build ok, smoke check: HTTP 200" if "smoke check" in steps else "static site, nothing to install or check"
        return "built %s: %s; %s.\nNext: 3. Publish." % (name, wrote, tail)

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

    def draft(self, name, prompt, model_url, opener=urllib.request.urlopen):
        """Ask the local model for files. Returns a proposal only; nothing is written here."""
        sysmsg = ("You fill in a small web app kit: Vite, plain JavaScript and CSS, no frameworks, no packages. "
                  "Reply with JSON only: {\"files\":[{\"path\":\"relative/path\",\"content\":\"...\"}]}. "
                  "Allowed paths: index.html (it must load /src/main.js with type=module), src/main.js, src/style.css, other files under src/ or public/, "
                  "and optionally api.js for server endpoints: export default async function (req, res, url) answering /api/* with Node's http objects only. "
                  "Never write package.json or any config file. At most 8 files.")
        body = json.dumps({"messages": [{"role": "system", "content": sysmsg}, {"role": "user", "content": prompt}],
                           "temperature": 0.2, "max_tokens": 4000}).encode()
        r = opener(urllib.request.Request(model_url, data=body, headers={"Content-Type": "application/json"}), timeout=300)
        txt = json.loads(r.read())["choices"][0]["message"]["content"]
        s, e = txt.find("{"), txt.rfind("}")
        files = json.loads(txt[s:e + 1])["files"][:8]
        clean = [{"path": str(f["path"]), "content": str(f["content"])} for f in files if KIT_PATH.fullmatch(str(f["path"])) and ".." not in str(f["path"])]
        if not clean:
            raise Refused("the model returned no files the kit can use; try describing it again")
        for f in clean:
            self.sb.inside(f["path"], self.sb.project(name))
        return clean
