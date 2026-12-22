"""The operator gate: proposals become tickets; only a confirmed ticket runs. A suggestion is never its own yes."""
import hashlib, hmac, json, os, re, secrets, time
from .sandbox import Refused

ACTIONS = {"node_install", "new", "write_files", "make", "install", "build", "publish", "stop", "delete"}
STRONG = {"node_install", "make", "install", "build", "publish", "delete"}   # need the passphrase again
RISKY_FILE = re.compile(r"(^|/)(package\.json|server\.js|[^/]*\.config\.[^/]+)$")

class Gate:
    def __init__(self, ttl=600):
        self.ttl, self.tickets = ttl, {}

    def propose(self, action, args, origin):
        if action not in ACTIONS:
            raise Refused("unknown action: %s" % action)
        tid = secrets.token_hex(6)
        strong = action in STRONG
        files = None
        if action in ("write_files", "make"):
            files = [{"path": f["path"], "bytes": len(f["content"].encode()), "sha256": hashlib.sha256(f["content"].encode()).hexdigest()}
                     for f in args.get("files", [])]
            strong = origin == "model" or any(RISKY_FILE.search(f["path"]) or '"scripts"' in g["content"]
                                              for f, g in zip(files, args.get("files", [])))
        if action == "make":
            strong = True   # model-drafted files get built and smoke-run: always the passphrase
        self.tickets[tid] = {"id": tid, "action": action, "args": args, "origin": origin, "t": time.time(),
                             "strong": strong, "files": files}
        return self.tickets[tid]

    def take(self, tid):
        t = self.tickets.pop(tid, None)
        if not t or time.time() - t["t"] > self.ttl:
            raise Refused("ticket expired or unknown")
        return t

    def pending(self):
        now = time.time()
        for k in [k for k, v in self.tickets.items() if now - v["t"] > self.ttl]:
            self.tickets.pop(k)
        return list(self.tickets.values())

def hash_pass(p, salt=None):
    salt = salt or os.urandom(16)
    return salt.hex() + ":" + hashlib.scrypt(p.encode(), salt=salt, n=2 ** 14, r=8, p=1).hex()

def check_pass(p, stored):
    if not stored or ":" not in stored:
        return False
    s, h = stored.split(":", 1)
    return hmac.compare_digest(hash_pass(p, bytes.fromhex(s)).split(":", 1)[1], h)
