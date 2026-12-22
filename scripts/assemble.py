#!/usr/bin/env python3
"""Pin 0 chamber packs: check, install, self-test, switch and roll back a set of six chambers.

  python3 scripts/assemble.py check   magazines/gunslinger-six
  python3 scripts/assemble.py install magazines/gunslinger-six --name gunslinger-six
  python3 scripts/assemble.py selftest gunslinger-six        (needs the model servers; see docs/CHAMBER-PACKS.md)
  python3 scripts/assemble.py switch  gunslinger-six          (then restart the page)
  python3 scripts/assemble.py rollback
  python3 scripts/assemble.py export  magazines/original-six  (packs from the active set)
Stdlib only. Nothing here talks to the network. Chambers change only through this tool, never through chat."""
import argparse, datetime, glob, hashlib, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
H = os.path.join(ROOT, "harness")
SETS = os.path.join(H, "sets")
ACTIVE = os.path.join(H, "registry-v11.json")
FORMAT = "pin0-pack/1"
REQ = {"slot": str, "title": str, "purpose": str, "status": str, "risk": str, "answer_kind": str, "stale_policy": str,
       "fresh_until": str, "signals": list, "scope_in": list, "scope_out": list, "sources": list, "brief_md": str, "brief_sha256": str, "tests": list}
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")
RESERVED = {"previous", "active", "shipped"}   # S4: names the ACTIVE marker uses
CTRL = re.compile(r"[\x00-\x1f\x7f]")
CTRL_BRIEF = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")   # a brief may hold newlines and tabs, nothing else
CAPS = {"title": 80, "purpose": 400, "caution": 200}
MAX_BRIEF = 16 * 1024
PASS_BAR = 0.85   # share of a set's test prompts that must land on the expected chamber (a tie that includes it counts)

def sha(b): return hashlib.sha256(b).hexdigest()
def fm(t, key):
    m = re.search(r"^%s: *\"?([^\"\n]+)\"?$" % key, t.split("\n---", 1)[0], re.M); return m.group(1).strip() if m else None

def _one_line(x): return re.sub(r"\s+", " ", CTRL.sub(" ", x)).strip()
def sanitize_pack(p):
    """Upload path (page): strip control characters from every single-line string field. brief_md is left alone; check_pack rejects bad bytes there."""
    if not isinstance(p, dict): return p
    q = dict(p)
    for k in ("slot", "title", "purpose", "status", "risk", "answer_kind", "stale_policy", "fresh_until", "caution", "format", "brief_sha256"):
        if isinstance(q.get(k), str): q[k] = _one_line(q[k])
    for k in ("signals", "scope_in", "scope_out", "sources"):
        if isinstance(q.get(k), list): q[k] = [_one_line(x) if isinstance(x, str) else x for x in q[k]]
    if isinstance(q.get("tests"), list):
        q["tests"] = [{kk: (_one_line(v) if isinstance(v, str) else v) for kk, v in x.items()} if isinstance(x, dict) else x for x in q["tests"]]
    return q
def _strings(p):
    for k, v in p.items():
        if isinstance(v, str): yield k, v
        elif isinstance(v, list):
            for x in v:
                if isinstance(x, str): yield k, x
                elif isinstance(x, dict): yield from ((k, y) for y in x.values() if isinstance(y, str))

def load_packs(d):
    packs = []
    for f in sorted(glob.glob(os.path.join(d, "*.pack.json"))):
        if os.path.getsize(f) > 256 * 1024: raise SystemExit("pack too large: %s" % f)
        packs.append((f, json.load(open(f, encoding="utf-8"))))
    return packs

def check_pack(p):
    e = []
    if p.get("format") != FORMAT: e.append("format must be %s" % FORMAT)
    for k, t in REQ.items():
        if not isinstance(p.get(k), t): e.append("%s missing or not %s" % (k, t.__name__))
    if e: return e
    for k, v in _strings(p):
        try: v.encode("utf-8")
        except UnicodeEncodeError: e.append("%s is not valid UTF-8" % k); return e
        if k != "brief_md" and CTRL.search(v): e.append("%s holds control characters (newlines included)" % k)
    if CTRL_BRIEF.search(p["brief_md"]): e.append("brief_md holds control characters")
    for k, n in CAPS.items():
        if isinstance(p.get(k), str) and len(p[k]) > n: e.append("%s over %d characters" % (k, n))
    if e: return e
    if not re.fullmatch(r"0[1-6]", p["slot"]): e.append("slot must be 01..06")
    if p["status"] != "CONNECTED": e.append("status must be CONNECTED")
    if p["risk"] not in ("LOW", "HIGH"): e.append("risk must be LOW or HIGH")
    if p["answer_kind"] not in ("create", "advise"): e.append("answer_kind must be create or advise")
    if p["stale_policy"] not in ("label", "block"): e.append("stale_policy must be label or block")
    try: datetime.date.fromisoformat(p["fresh_until"])
    except ValueError: e.append("fresh_until must be YYYY-MM-DD")
    if not p["signals"] or not p["scope_in"]: e.append("signals and scope_in must not be empty (the router uses them)")
    for k in ("signals", "scope_in", "scope_out"):
        if not all(isinstance(x, str) and 0 < len(x) <= 200 for x in p[k]): e.append("%s: short text items only" % k)
    b = p["brief_md"].encode("utf-8")
    if len(b) > MAX_BRIEF: e.append("brief over %d bytes" % MAX_BRIEF)
    if sha(b) != p["brief_sha256"]: e.append("brief_sha256 does not match brief_md")
    t = p["brief_md"]
    if not t.startswith("---\n"): e.append("brief must start with front matter")
    if fm(t, "fresh_until") != p["fresh_until"]: e.append("brief fresh_until differs from the pack")
    if fm(t, "answer_kind") != p["answer_kind"]: e.append("brief answer_kind differs from the pack")
    if fm(t, "slot") != p["slot"]: e.append("brief slot differs from the pack")
    ids = set(re.findall(r"^\s+(S\d+):", t.split("\n---", 1)[0], re.M))
    used = set(re.findall(r"\[(S\d+)\]", t))
    if used - ids: e.append("brief cites undefined sources %s" % sorted(used - ids))
    if p["answer_kind"] == "advise" and not re.search(r"## Current facts[^\n]*\n- ", t): e.append("advise brief needs a '## Current facts' bullet list")
    if p["risk"] == "HIGH" and p["answer_kind"] == "create": e.append("a HIGH-risk chamber must be advise")
    if re.search(r"<\s*script|javascript:", t, re.I): e.append("brief contains script text")
    if not 6 <= len(p["tests"]) <= 10: e.append("6 to 10 test prompts required")
    for x in p["tests"]:
        if not (isinstance(x, dict) and isinstance(x.get("prompt"), str) and re.fullmatch(r"0[1-6]", str(x.get("expect", "")))): e.append("bad test entry"); break
    if p.get("caution") is not None and not (isinstance(p["caution"], str) and len(p["caution"]) <= 200): e.append("caution must be short text")
    return e

def check_set(d, quiet=False):
    packs = load_packs(d); errs = check_list(packs)
    if not quiet:
        print(("OK  " if not errs else "FAIL ") + d)
        for x in errs: print("  - " + x)
    return packs, errs

def check_list(packs):
    """packs: list of (label, dict). Returns a list of errors; empty means OK."""
    errs = []
    if len(packs) != 6: errs.append("a set needs exactly 6 packs, found %d" % len(packs))
    slots = [p.get("slot") for _, p in packs]
    if sorted(slots) != ["01", "02", "03", "04", "05", "06"]: errs.append("slots must be 01..06 once each, got %s" % slots)
    titles = [p.get("title", "").lower() for _, p in packs]
    if len(set(titles)) != len(titles): errs.append("titles must be unique")
    for f, p in packs:
        for x in check_pack(p): errs.append("%s: %s" % (os.path.basename(f), x))
    return errs

SECLIKE = re.compile(r"secur|release|deploy|revers|exploit|malware|credential|password|auth", re.I)
def summary(packs):
    """D4: one row per slot for the person to read before installing."""
    rows = []
    for _, p in sorted(packs, key=lambda x: str(x[1].get("slot"))):
        text = " ".join([str(p.get("title", ""))] + [str(x) for x in p.get("scope_in", []) if isinstance(x, str)])
        rows.append({"slot": p.get("slot"), "title": p.get("title"), "risk": p.get("risk"), "answer_kind": p.get("answer_kind"),
                     "stale_policy": p.get("stale_policy"), "fresh_until": p.get("fresh_until"), "caution": bool(p.get("caution")),
                     "flag": bool(SECLIKE.search(text)) and (p.get("risk") == "LOW" or p.get("answer_kind") == "create")})
    return rows

class Refused(Exception): pass

def install(d, name):
    packs, errs = check_set(d)
    if errs: raise SystemExit("not installed")
    try: install_packs(packs, name)
    except Refused as e: raise SystemExit(str(e))
    print("installed set %s (6 chambers). Next: selftest %s, then switch %s." % (name, name, name))

def install_packs(packs, name):
    if not NAME_RE.match(name) or name in RESERVED: raise Refused("set names are lowercase letters, digits and dashes, and not %s" % "/".join(sorted(RESERVED)))
    errs = check_list(packs)
    if errs: raise Refused("; ".join(errs[:5]))
    out = os.path.join(SETS, name); tmp = os.path.join(SETS, ".tmp-" + name)
    if os.path.exists(out): raise Refused("set exists: %s (sets are never overwritten; pick a new name)" % name)
    if os.path.exists(tmp): import shutil; shutil.rmtree(tmp)
    os.makedirs(os.path.join(tmp, "briefs"))
    reg = []
    for _, p in sorted(packs, key=lambda x: x[1]["slot"]):
        rel = "sets/%s/briefs/%s.md" % (name, p["slot"])
        with open(os.path.join(tmp, "briefs", "%s.md" % p["slot"]), "wb") as f: f.write(p["brief_md"].encode("utf-8"))
        c = {k: p[k] for k in ("slot", "status", "title", "purpose", "signals", "scope_in", "scope_out", "risk", "stale_policy", "fresh_until", "sources", "answer_kind")}
        c.update({"owner_class": p.get("owner_class", "SELF"), "endpoint": p.get("endpoint", "host-dispatch"), "brief_path": rel, "brief_sha256": p["brief_sha256"]})
        if p.get("caution"): c["caution"] = p["caution"]
        reg.append(c)
    with open(os.path.join(tmp, "registry.json"), "w") as f: json.dump({"now_utc": None, "chambers": reg}, f, indent=1)
    with open(os.path.join(tmp, "tests.json"), "w") as f: json.dump([{"slot": p["slot"], **t} for _, p in packs for t in p["tests"]], f, indent=1)
    os.rename(tmp, out)   # S3: a crash leaves only .tmp-NAME, never a half set under NAME
    return reg

def _fsha(path): return sha(open(path, "rb").read())
def selftest(name, floor=0.18, reuse=False):
    reg = os.path.join(SETS, name, "registry.json")
    if not os.path.exists(reg): raise SystemExit("no such set: %s" % name)
    tests = json.load(open(os.path.join(SETS, name, "tests.json")))
    os.environ["PIN0_REGISTRY"] = os.path.relpath(reg, H)
    sys.path.insert(0, os.path.join(ROOT, "tests")); import _servers
    running = _servers._ok(8091) and _servers._ok(8092)
    if running and not reuse: raise SystemExit("the page has the models loaded; use --reuse to test against them")
    procs = [] if (running and reuse) else _servers.start(); ok = 0; rows = []
    try:
        h = _servers.load_host(os.path.join(H, "host-v0.16.0.py")); h.CFG["floor"] = floor
        for t in tests:
            h.LAST_LC.clear(); r = h.route(t["prompt"], None); k = r["kind"]
            got = r["c"]["slot"] if k == "CHAMBER" else ("TIE " + "/".join(sorted([r["a"]["slot"], r["b"]["slot"]])) if k == "TIE" else k)
            hit = got == t["expect"] or (got.startswith("TIE") and t["expect"] in got)
            ok += hit; rows.append((t["expect"], got, hit, t["prompt"][:60]))
    finally:
        _servers.stop(procs)
    for e, g, hit, p in rows:
        if not hit: print("  miss: expected %s, got %s: %s" % (e, g, p))
    share = ok / len(tests)
    print("selftest %s: %d/%d on the expected chamber (%.0f%%), bar %.0f%%: %s" % (name, ok, len(tests), share * 100, PASS_BAR * 100, "PASS" if share >= PASS_BAR else "FAIL"))
    json.dump({"set": name, "ok": ok, "n": len(tests), "pass": share >= PASS_BAR, "at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
               "registry_sha256": _fsha(reg), "tests_sha256": _fsha(os.path.join(SETS, name, "tests.json"))},
              open(os.path.join(SETS, name, "selftest.json"), "w"))
    return share >= PASS_BAR

def active_names():
    a = os.path.join(SETS, "ACTIVE"); pv = os.path.join(SETS, "_previous", "NAME")
    rd = lambda f: open(f).read().strip() if os.path.exists(f) else "shipped"
    return rd(a), (rd(pv) if os.path.exists(os.path.join(SETS, "_previous", "registry.json")) else None)

def list_sets():
    return sorted(n for n in os.listdir(SETS) if NAME_RE.match(n) and os.path.exists(os.path.join(SETS, n, "registry.json"))) if os.path.isdir(SETS) else []

def switch(name, force=False):
    try: print(do_switch(name, force))
    except Refused as e: raise SystemExit(str(e))

def do_switch(name, force=False):
    if not NAME_RE.match(name) or name in RESERVED: raise Refused("bad set name")
    reg = os.path.join(SETS, name, "registry.json")
    if not os.path.exists(reg): raise Refused("no such set: %s" % name)
    st = os.path.join(SETS, name, "selftest.json")
    if not force:
        if not os.path.exists(st): raise Refused("refusing: set %s has no passing selftest (run selftest first)" % name)
        r = json.load(open(st))
        if not r.get("pass"): raise Refused("refusing: set %s has no passing selftest (run selftest first)" % name)
        if r.get("registry_sha256") != _fsha(reg) or r.get("tests_sha256") != _fsha(os.path.join(SETS, name, "tests.json")):
            raise Refused("refusing: set %s changed after its selftest; run selftest again" % name)   # S2
    data = json.load(open(reg))
    for c in data["chambers"]:
        if sha(open(os.path.join(H, c["brief_path"]), "rb").read()) != c["brief_sha256"]: raise Refused("brief changed on disk: %s" % c["brief_path"])
    cur_name, _ = active_names()
    os.makedirs(os.path.join(SETS, "_previous"), exist_ok=True)
    prev = os.path.join(SETS, "_previous", "registry.json")
    with open(ACTIVE, "rb") as f: cur = f.read()
    with open(prev + ".tmp", "wb") as f: f.write(cur)
    os.replace(prev + ".tmp", prev)
    with open(ACTIVE + ".tmp", "w") as f: json.dump(data, f, indent=1)
    open(os.path.join(SETS, "_previous", "NAME"), "w").write(cur_name + "\n")
    os.replace(ACTIVE + ".tmp", ACTIVE)
    open(os.path.join(SETS, "ACTIVE"), "w").write(name + "\n")
    return "switched to %s. Restart the page to load it (the page's own panel does this for you). Undo: rollback." % name

def rollback():
    try: print(do_rollback())
    except Refused as e: raise SystemExit(str(e))

def do_rollback():
    prev = os.path.join(SETS, "_previous", "registry.json")
    if not os.path.exists(prev): raise Refused("nothing to roll back to")
    cur_name, prev_name = active_names()
    with open(ACTIVE, "rb") as f: cur = f.read()
    os.replace(prev, ACTIVE + ".rb"); os.replace(ACTIVE + ".rb", ACTIVE)
    with open(prev, "wb") as f: f.write(cur)
    open(os.path.join(SETS, "ACTIVE"), "w").write((prev_name or "shipped") + "\n")
    open(os.path.join(SETS, "_previous", "NAME"), "w").write(cur_name + "\n")
    return "rolled back to %s. Restart the page to load it. Running rollback again swaps back." % (prev_name or "shipped")

def export(d, tests_file=None):
    data = json.load(open(ACTIVE)); os.makedirs(d, exist_ok=True)
    tests = json.load(open(tests_file)) if tests_file else {}
    for c in data["chambers"]:
        t = open(os.path.join(H, c["brief_path"]), encoding="utf-8").read()
        p = {"format": FORMAT, **{k: c[k] for k in ("slot", "title", "purpose", "status", "risk", "stale_policy", "fresh_until", "signals", "scope_in", "scope_out", "sources")},
             "answer_kind": c.get("answer_kind") or fm(t, "answer_kind"), "brief_md": t, "brief_sha256": sha(t.encode("utf-8")), "tests": tests.get(c["slot"], [])}
        if c.get("caution"): p["caution"] = c["caution"]
        slug = re.sub(r"[^a-z0-9]+", "-", c["title"].lower()).strip("-")
        json.dump(p, open(os.path.join(d, "%s-%s.pack.json" % (c["slot"], slug)), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("exported %d packs to %s" % (len(data["chambers"]), d))

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("check").add_argument("dir")
    i = sp.add_parser("install"); i.add_argument("dir"); i.add_argument("--name", required=True)
    t = sp.add_parser("selftest"); t.add_argument("name"); t.add_argument("--reuse", action="store_true", help="use model servers that are already running (the page's)")
    s = sp.add_parser("switch"); s.add_argument("name"); s.add_argument("--force", action="store_true", help="switch without a passing selftest (not recommended)")
    sp.add_parser("rollback")
    e = sp.add_parser("export"); e.add_argument("dir"); e.add_argument("--tests")
    a = ap.parse_args()
    if a.cmd == "check": sys.exit(1 if check_set(a.dir)[1] else 0)
    if a.cmd == "install": install(a.dir, a.name)
    if a.cmd == "selftest":
        if not NAME_RE.match(a.name) or a.name in RESERVED: raise SystemExit("bad set name")
        sys.exit(0 if selftest(a.name, reuse=a.reuse) else 1)
    if a.cmd == "switch": switch(a.name, a.force)
    if a.cmd == "rollback": rollback()
    if a.cmd == "export": export(a.dir, a.tests)

if __name__ == "__main__":
    main()
