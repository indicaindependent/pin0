"""dogan: the command line. Every action asks you to type yes first."""
import argparse, getpass, os, shutil, sys, urllib.request
from . import __version__, config, gate as G, web
from .calla import TEMPLATES
from .core import execute
from .sandbox import Refused, Sandbox

def confirm(what, assume=False):
    if assume: return True
    return input("%s\nType yes to run it: " % what).strip().lower() == "yes"

def main(argv=None):
    ap = argparse.ArgumentParser(prog="dogan", description="Pin 0 Dogans: Calla builds and publishes web apps on this machine.")
    ap.add_argument("--version", action="version", version=__version__)
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("setpass").add_argument("--stdin", action="store_true", help="read one line from standard input (for scripted installs)"); sp.add_parser("serve"); sp.add_parser("doctor"); sp.add_parser("list"); sp.add_parser("node-install")
    for c in ("install", "build", "publish", "stop", "delete"):
        sp.add_parser(c).add_argument("project")
    n = sp.add_parser("new"); n.add_argument("project"); n.add_argument("template", choices=sorted(TEMPLATES))
    o = ap.parse_args(argv)
    conf = config.load()
    if o.cmd == "setpass":
        if o.stdin:
            p1 = sys.stdin.readline().rstrip("\n"); p2 = p1
        else:
            p1 = getpass.getpass("New passphrase (12+ characters): "); p2 = getpass.getpass("Again: ")
        if len(p1) < 12 or p1 != p2: print("Not set."); return 1
        config.CONF_DIR.mkdir(parents=True, exist_ok=True); f = config.CONF_DIR / "passphrase"; f.write_text(G.hash_pass(p1)); os.chmod(f, 0o600); print("Set."); return 0
    if o.cmd == "serve":
        if not (config.CONF_DIR / "passphrase").exists(): print("Run dogan setpass first."); return 1
        web.serve(conf); return 0
    sb = Sandbox(conf["sandbox"], conf["cmd_timeout_s"])
    if o.cmd == "doctor":
        checks = [("python >= 3.10", sys.version_info >= (3, 10)), ("sandbox " + str(sb.root), os.access(sb.root, os.W_OK)),
                  ("passphrase set", (config.CONF_DIR / "passphrase").exists()), ("Node.js in sandbox", (sb.node_bin() / "node").exists()),
                  ("dedicated user (not root, no SSH keys)", web.unsafe_user() is None),
                  ("page bound to loopback or allow-listed", conf["bind"] == "127.0.0.1" or bool(conf["allow"])),
                  ("not running as root", os.geteuid() != 0)]
        for name, ok in checks: print(("OK   " if ok else "WARN ") + name)
        return 0
    if o.cmd == "list":
        from .calla import Calla
        for p in Calla(sb, conf).list(): print(p["name"], p["template"], p["published"] or "")
        return 0
    action = {"node-install": "node_install"}.get(o.cmd, o.cmd)
    args = {k: v for k, v in vars(o).items() if k in ("project", "template", "language", "script") and v}
    why = web.unsafe_user()
    if why: print(why); return 2
    if not confirm("dogan will run: %s %s" % (action, args)): print("Nothing ran."); return 1
    try:
        print(execute({"id": "cli", "action": action, "args": args}, sb, conf)); return 0
    except Refused as e:
        print("Refused:", e); return 2

if __name__ == "__main__":
    sys.exit(main())
