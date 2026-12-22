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

TEMPLATES = {
    "static": {
        "index.html": "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\"><title>New Calla site</title><link rel=\"stylesheet\" href=\"style.css\"></head><body><main><h1>New Calla site</h1><p id=\"msg\">Edit index.html to begin.</p></main><script src=\"app.js\"></script></body></html>\n",
        "style.css": "body{font:18px/1.5 system-ui,sans-serif;margin:0;background:#0B1015;color:#E9EFF5}main{max-width:44rem;margin:0 auto;padding:2rem}\n",
        "app.js": "document.getElementById('msg').textContent += ' Built with Calla.';\n",
    },
    "vite": {
        "package.json": json.dumps({"name": "calla-app", "private": True, "type": "module",
                                    "scripts": {"dev": "vite", "build": "vite build", "preview": "vite preview"},
                                    "devDependencies": {"vite": "latest"}}, indent=2) + "\n",
        "index.html": "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\"><title>Calla app</title></head><body><div id=\"app\"></div><script type=\"module\" src=\"/main.js\"></script></body></html>\n",
        "main.js": "document.querySelector('#app').textContent = 'Hello from a Calla app.';\n",
    },
    "express": {
        "package.json": json.dumps({"name": "calla-api", "private": True, "type": "module",
                                    "scripts": {"start": "node server.js"}, "dependencies": {"express": "latest"}}, indent=2) + "\n",
        "server.js": "import express from 'express';\nconst app = express();\napp.get('/api/hello', (req, res) => res.json({ hello: 'from Calla' }));\nconst host = process.env.HOST || '127.0.0.1', port = Number(process.env.PORT || 8490);\napp.listen(port, host, () => console.log(`listening on ${host}:${port}`));\n",
    },
}
MAX_FILE = 512 * 1024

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
        if not (p / "package.json").exists():
            return 0, "nothing to install (no package.json)"
        return self.sb.run(["npm", "install", "--no-audit", "--no-fund"], p, ticket)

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
        host = "%s.apps.home.arpa" % name
        return "\nOpen: https://%s\nHosts line: %s  %s" % (host, bind, host)

    def publish(self, name, ticket=None):
        if self._live(name):
            return "already live at " + self._live(name) + self.frontdoor_lines(name)
        p = self.sb.project(name)
        m = self._meta(name)
        port = m.get("port") or self._port(name)
        bind = self.conf["publish_bind"]
        if self.conf.get("run_as"):   # F1: published apps run as the build account
            lp = str(self.sb.root / "run-logs" / ("site-%s.log" % name))
            if m.get("template") == "express":
                pid = int(self._as_run(["spawn", lp, str(p), "--env", "HOST=" + bind, "--env", "PORT=%d" % port, "--", str(self.sb.node_bin() / "node"), "server.js"]))
            else:
                root = p / "dist" if (p / "dist").is_dir() else p
                pid = int(self._as_run(["serve", lp, str(root), bind, str(port), ",".join(self.conf["allow"])]))
            class _P: pass
            proc = _P(); proc.pid = pid
        log = None if self.conf.get("run_as") else open(self.sb.root / "logs" / ("site-%s.log" % name), "a")
        if self.conf.get("run_as"):
            pass
        elif m.get("template") == "express":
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
        sysmsg = ("You write small web projects. Reply with JSON only: {\"files\":[{\"path\":\"relative/path\",\"content\":\"...\"}]}. "
                  "Relative paths only, no node_modules, at most 8 files.")
        body = json.dumps({"messages": [{"role": "system", "content": sysmsg}, {"role": "user", "content": prompt}],
                           "temperature": 0.2, "max_tokens": 4000}).encode()
        r = opener(urllib.request.Request(model_url, data=body, headers={"Content-Type": "application/json"}), timeout=300)
        txt = json.loads(r.read())["choices"][0]["message"]["content"]
        s, e = txt.find("{"), txt.rfind("}")
        files = json.loads(txt[s:e + 1])["files"][:8]
        clean = [{"path": str(f["path"]), "content": str(f["content"])} for f in files]
        for f in clean:
            self.sb.inside(f["path"], self.sb.project(name))
        return clean
