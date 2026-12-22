#!/usr/bin/env python3
"""Offline tests for scripts/assemble.py (no model servers). Usage: python3 tests/run_assemble.py"""
import json, os, shutil, subprocess, sys, tempfile, glob, hashlib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = fail = 0
def t(name, cond):
    global ok, fail
    ok += bool(cond); fail += not cond; print(("PASS " if cond else "FAIL ") + name)
def run(root, *a):
    p = subprocess.run([sys.executable, os.path.join(root, "scripts", "assemble.py"), *a], capture_output=True, text=True); return p.returncode, p.stdout + p.stderr
tmp = tempfile.mkdtemp()
for d in ("harness", "scripts", "magazines"): shutil.copytree(os.path.join(ROOT, d), os.path.join(tmp, d), ignore=shutil.ignore_patterns("__pycache__", "sets"))
for m in ("original-six", "gunslinger-six"):
    rc, out = run(tmp, "check", os.path.join(tmp, "magazines", m)); t("check %s" % m, rc == 0)
bad = os.path.join(tmp, "bad"); shutil.copytree(os.path.join(tmp, "magazines", "gunslinger-six"), bad)
f = sorted(glob.glob(bad + "/*.pack.json"))[0]; p = json.load(open(f)); p["brief_md"] += "x"; json.dump(p, open(f, "w"))
t("tampered brief is refused", run(tmp, "check", bad)[0] == 1)
p["brief_md"] = p["brief_md"][:-1]; p["risk"] = "HIGH"; p["answer_kind"] = "create"; json.dump(p, open(f, "w"))
t("HIGH-risk create chamber is refused", run(tmp, "check", bad)[0] == 1)
os.remove(f); t("five packs are refused", run(tmp, "check", bad)[0] == 1)
active = os.path.join(tmp, "harness", "registry-v11.json"); before = open(active, "rb").read()
rc, out = run(tmp, "install", os.path.join(tmp, "magazines", "original-six"), "--name", "original-six"); t("install original-six", rc == 0)
a = json.loads(before)["chambers"]; b = json.load(open(os.path.join(tmp, "harness", "sets", "original-six", "registry.json")))["chambers"]
strip = lambda c: {k: v for k, v in c.items() if k != "brief_path"}
t("original-six round-trips to the shipped registry (all fields but brief_path)", [strip(x) for x in a] == [strip(x) for x in b])
t("install refuses to overwrite a set", run(tmp, "install", os.path.join(tmp, "magazines", "original-six"), "--name", "original-six")[0] != 0)
rc, out = run(tmp, "install", os.path.join(tmp, "magazines", "gunslinger-six"), "--name", "gunslinger-six"); t("install gunslinger-six", rc == 0)
t("switch refuses without a passing selftest", run(tmp, "switch", "gunslinger-six")[0] != 0)
rc, out = run(tmp, "switch", "gunslinger-six", "--force"); g = json.load(open(active))["chambers"]
t("switch (forced, offline) puts the six in place", rc == 0 and [c["title"] for c in g][0] == "Software Architect")
t("every switched brief matches its hash", all(hashlib.sha256(open(os.path.join(tmp, "harness", c["brief_path"]), "rb").read()).hexdigest() == c["brief_sha256"] for c in g))
t("answer_kind drives advise (04 and 06 advise, 05 create)", [c["answer_kind"] for c in g] == ["create", "create", "create", "advise", "create", "advise"])
rc, out = run(tmp, "rollback"); t("rollback restores the original bytes", rc == 0 and open(active, "rb").read() == before)
rc, out = run(tmp, "rollback"); t("rollback again swaps back", rc == 0 and json.load(open(active))["chambers"][0]["title"] == "Software Architect")
src = open(os.path.join(ROOT, "harness", "host-v0.15.0.py")).read()
t("host: no slot-number caution or extract left", "slot=='06'" not in src and "c['slot'] in EXTRACT_SLOTS: return" not in src)
shutil.rmtree(tmp)
print("%d/%d passed" % (ok, ok + fail)); sys.exit(1 if fail else 0)
