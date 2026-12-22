"""One folder, one user, no shell. Every command is an argv list, confined to the sandbox, logged."""
import json, os, re, shutil, subprocess, time
from pathlib import Path

NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")
ALLOWED = {"node", "npm", "npx", "python"}

class Refused(Exception):
    pass

class Sandbox:
    def __init__(self, root, timeout=900):
        self.root = Path(root).resolve()
        self.timeout = timeout
        for d in ("projects", "toolchain", "logs", "venv"):
            (self.root / d).mkdir(parents=True, exist_ok=True)

    def project(self, name):
        if not NAME_RE.match(name or ""):
            raise Refused("project names are lowercase letters, digits and dashes (max 40)")
        return self.root / "projects" / name

    def inside(self, path, base=None):
        base = Path(base or self.root).resolve()
        p = (base / path).resolve() if not Path(path).is_absolute() else Path(path).resolve()
        if p != base and base not in p.parents:
            raise Refused("path leaves the sandbox: %s" % path)
        return p

    run_as = None; runner = None   # set from config by Calla (F1)

    def node_bin(self):
        return self.root / "toolchain" / "node" / "bin"

    def env(self):
        e = {"PATH": "%s:%s:/usr/bin:/bin" % (self.node_bin(), self.root / "venv" / "bin"),
             "HOME": str(self.root), "LANG": "C.UTF-8", "npm_config_update_notifier": "false",
             "npm_config_fund": "false", "npm_config_audit": "false"}
        return e

    def log(self, **rec):
        rec["t"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        with open(self.root / "logs" / "audit.jsonl", "a") as f:
            f.write(json.dumps(rec) + "\n")

    def run(self, argv, cwd, ticket=None, extra_env=None):
        tool = argv[0]
        if tool not in ALLOWED:
            raise Refused("not an allowed tool: %s" % tool)
        cwd = self.inside(cwd)
        exe = {"python": str(self.root / "venv" / "bin" / "python")}.get(tool) or str(self.node_bin() / tool)
        if not Path(exe).exists():
            raise Refused("%s is not installed in the sandbox yet" % tool)
        env = self.env()
        env.update(extra_env or {})
        t0 = time.time()
        if self.run_as:   # F1: build code never runs as the account that can read the handoff key
            cmd = ["sudo", "-n", "-u", self.run_as, self.runner, "exec", str(cwd)]
            for k, v in (extra_env or {}).items(): cmd += ["--env", "%s=%s" % (k, v)]
            cmd += ["--", exe] + list(argv[1:]); env = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"}
        else:
            cmd = [exe] + list(argv[1:])
        p = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True,
                           timeout=self.timeout, stdin=subprocess.DEVNULL)
        self.log(ticket=ticket, argv=argv, cwd=str(cwd.relative_to(self.root)), rc=p.returncode,
                 secs=round(time.time() - t0, 1))
        return p.returncode, (p.stdout[-4000:] + p.stderr[-4000:])

    def ensure_venv(self):
        py = self.root / "venv" / "bin" / "python"
        if not py.exists():
            import sys
            subprocess.run([sys.executable, "-m", "venv", str(self.root / "venv")], check=True)
        return py

    def remove_project(self, name):
        p = self.project(name)
        if p.exists():
            shutil.rmtree(p)
