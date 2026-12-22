#!/usr/bin/env python3
"""Pin 0 1.4.0 "One Touch" offline tests: the name-constrained CA, the answer-only DNS, Connect-Pin0 (PowerShell),
the offline kit install and the three Build steps end to end. Needs openssl and node; dnsmasq, pwsh and caddy are used
when present (set PWSH / CADDY to their paths) and reported as SKIP when not. Kit cache: PIN0_KIT_CACHE=<tgz>."""
import json, os, shutil, socket, subprocess, sys, tarfile, tempfile, time, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); FD = os.path.join(ROOT, "scripts", "frontdoor")
sys.path.insert(0, FD); sys.path.insert(0, os.path.join(ROOT, "addons", "dogans", "src"))
ok = bad = skip = 0
def t(name, cond, info=""):
    global ok, bad
    if cond: ok += 1; print("PASS", name)
    else: bad += 1; print("FAIL", name, info)
def sk(name, why):
    global skip
    skip += 1; print("SKIP", name, "(%s)" % why)
def sh(cmd, **kw): return subprocess.run(cmd, capture_output=True, text=True, **kw)
tmp = tempfile.mkdtemp(prefix="p0-onetouch-")

# ---- B: the CA ----
ca = os.path.join(tmp, "ca"); r = sh([os.path.join(FD, "make-ca.sh"), ca]); fp1 = r.stdout.strip()
t("CA: make-ca.sh creates a root and an intermediate", r.returncode == 0 and len(fp1) == 95, r.stderr[-300:])
ext = sh(["openssl", "x509", "-in", os.path.join(ca, "root.crt"), "-noout", "-ext", "nameConstraints"]).stdout
t("CA: root carries a CRITICAL name constraint permitting only DNS:home.arpa", "critical" in ext and "Permitted:" in ext and "DNS:home.arpa" in ext, ext)
t("CA: root excludes every IP address", ext.count("IP:0.0.0.0/0.0.0.0") == 1 and "Excluded:" in ext, ext)
t("CA: keys are 0600", all(oct(os.stat(os.path.join(ca, k)).st_mode & 0o777) == "0o600" for k in ("root.key", "intermediate.key")))
def leaf(san, name):
    k, csr, crt, ex = (os.path.join(tmp, name + x) for x in (".key", ".csr", ".crt", ".ext"))
    sh(["openssl", "ecparam", "-name", "prime256v1", "-genkey", "-noout", "-out", k])
    sh(["openssl", "req", "-new", "-key", k, "-subj", "/CN=" + name, "-out", csr])
    open(ex, "w").write("subjectAltName=%s\nextendedKeyUsage=serverAuth\n" % san)
    sh(["openssl", "x509", "-req", "-in", csr, "-CA", os.path.join(ca, "intermediate.crt"), "-CAkey", os.path.join(ca, "intermediate.key"),
        "-CAcreateserial", "-days", "2", "-sha256", "-extfile", ex, "-out", crt])
    v = sh(["openssl", "verify", "-CAfile", os.path.join(ca, "root.crt"), "-untrusted", os.path.join(ca, "intermediate.crt"), crt])
    return v.returncode, (v.stdout + v.stderr).strip()
rc, out = leaf("DNS:example.com", "evil"); t("CA: a leaf for example.com signed by it is REJECTED", rc != 0 and ("subtree" in out or "name constraint" in out.lower()), out)
rc, out = leaf("DNS:pong.apps.home.arpa", "pong"); t("CA: a leaf for pong.apps.home.arpa passes", rc == 0 and out.endswith("OK"), out)
rc, out = leaf("DNS:pin0.home.arpa", "pin0"); t("CA: a leaf for pin0.home.arpa passes", rc == 0, out)
rc, out = leaf("DNS:evilhome.arpa", "evilhome"); t("CA: a leaf for evilhome.arpa (no dot boundary) is REJECTED", rc != 0, out)
rc, out = leaf("IP:192.0.2.10", "ipleaf"); t("CA: a leaf for an IP address is REJECTED", rc != 0, out)
t("CA: a re-run keeps the same root (PCs stay connected)", sh([os.path.join(FD, "make-ca.sh"), ca]).stdout.strip() == fp1)

# ---- A: the answer-only DNS ----
import dnsq
dnsmasq = shutil.which("dnsmasq") or ("/usr/sbin/dnsmasq" if os.path.exists("/usr/sbin/dnsmasq") else None)
if dnsmasq:
    conf = open(os.path.join(FD, "pin0-dns.conf.in")).read().replace("@BIND@", "127.0.0.1").replace("@PORT@", "53530")
    cf = os.path.join(tmp, "dns.conf"); open(cf, "w").write(conf)
    d = subprocess.Popen([dnsmasq, "--keep-in-foreground", "--conf-file=" + cf, "--pid-file=", "--user=" + ("nobody" if os.geteuid() == 0 else os.environ.get("USER", "nobody"))],
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE); time.sleep(1)
    try:
        def q(n):
            try: return dnsq.query("127.0.0.1", 53530, n)
            except Exception as e: return ("ERR", str(e), [])
        rc_, ra, ips = q("pong.apps.home.arpa"); t("DNS: pong.apps.home.arpa answers with this machine", rc_ == 0 and ips == ["127.0.0.1"], (rc_, ips))
        rc_, ra, ips = q("home.arpa"); t("DNS: home.arpa itself answers", rc_ == 0 and ips == ["127.0.0.1"], (rc_, ips))
        rc_, ra, ips = q("a.b.c.apps.home.arpa"); t("DNS: any depth under home.arpa answers (wildcard, no per-app step)", ips == ["127.0.0.1"], (rc_, ips))
        for n in ("example.com", "evilhome.arpa", "home.arpa.example.com"):
            rc_, ra, ips = q(n); t("DNS: %s is refused, no answer (not a resolver)" % n, rc_ in (2, 3, 5) and not ips, (rc_, ra, ips))
        rc_, ra, ips = q("example.com"); t("DNS: no recursion offered (refused, nothing forwarded)", rc_ == 5 or (rc_ != 0 and not ips), (rc_, ra))
    finally:
        d.terminate(); d.wait(5)
    t("DNS: the config has no upstream and reads no hosts file", all(x in conf for x in ("no-resolv", "no-hosts", "bind-interfaces")) and "server=" not in conf)
else:
    sk("DNS: live dnsmasq answers", "dnsmasq not installed")
unit = open(os.path.join(FD, "pin0-dns.service")).read()
t("DNS: the unit drops to nobody and runs only our config", "--user=nobody" in unit and "--conf-file=/etc/pin0/pin0-dns.conf" in unit and "NoNewPrivileges=yes" in unit)

# ---- C: Connect this PC ----
import importlib.util
spec = importlib.util.spec_from_file_location("rc", os.path.join(FD, "render-connect.py")); RC = importlib.util.module_from_spec(spec); spec.loader.exec_module(RC)
cdir = os.path.join(tmp, "connect"); OLD = "AB" * 20
sha = RC.render(os.path.join(ca, "root.crt"), "192.0.2.53", cdir, [OLD])
ps1 = open(os.path.join(cdir, "Connect-Pin0.ps1"), "rb").read()
t("Connect: rendered for this install (fingerprint, address, retire list), no placeholders left", sha.encode() in ps1 and b"192.0.2.53" in ps1 and OLD.encode() in ps1 and b"@DNS_IP@" not in ps1 and b"@ROOT_PEM@" not in ps1)
t("Connect: the PowerShell file is plain ASCII with Windows line endings", all(b < 128 for b in ps1) and b"\r\n" in ps1 and b"\n" not in ps1.replace(b"\r\n", b""))
t("Connect: the fingerprint matches the root", sha == sh(["openssl", "x509", "-in", os.path.join(ca, "root.crt"), "-noout", "-fingerprint", "-sha256"]).stdout.split("=")[1].strip().replace(":", ""))
shs = open(os.path.join(cdir, "connect-pin0.sh")).read(); t("Connect: the shell version parses", sh(["sh", "-n", os.path.join(cdir, "connect-pin0.sh")]).returncode == 0 and sha in shs)
t("Connect: the first-contact page shows the fingerprint", sha[:2] + ":" + sha[2:4] in open(os.path.join(cdir, "index.html")).read())
pwsh = os.environ.get("PWSH") or shutil.which("pwsh")
if pwsh:
    p = os.path.join(cdir, "Connect-Pin0.ps1")
    lint = sh([pwsh, "-NoProfile", "-Command", "$e=$null;$t=$null;[void][System.Management.Automation.Language.Parser]::ParseFile('%s',[ref]$t,[ref]$e);$e.Count;$e|%%{$_.Message}" % p])
    t("Connect: PowerShell parses it with 0 errors (pwsh lint)", lint.returncode == 0 and lint.stdout.strip().splitlines()[:1] == ["0"], lint.stdout + lint.stderr)
    harness = r"""
$ErrorActionPreference='Stop'
. '%s'
$Yes = $true
$global:S = @{ certs = [System.Collections.ArrayList]@('%s'); rules = [System.Collections.ArrayList]@(); ff = @{}; flushes = 0 }
function Test-P0Trusted([string]$Thumb) { $global:S.certs -contains $Thumb }
function Add-P0Trusted([byte[]]$Der) { [void]$global:S.certs.Add((Get-P0Thumbprint $Der)) }
function Remove-P0Trusted([string]$Thumb) { while ($global:S.certs -contains $Thumb) { $global:S.certs.Remove($Thumb) } }
function Get-P0Rules { @($global:S.rules) }
function Add-P0Rule { [void]$global:S.rules.Add([pscustomobject]@{ Name = '{' + [guid]::NewGuid() + '}'; Namespace = @($Pin0Namespace); NameServers = @($Pin0Dns) }) }
function Remove-P0Rule([string]$Name) { @($global:S.rules | Where-Object Name -eq $Name) | ForEach-Object { $global:S.rules.Remove($_) } }
function Clear-P0DnsCache { $global:S.flushes++ }
function Get-P0FirefoxDirs { @('C:\FF') }
function Set-P0FirefoxPref([string]$Dir) { $global:S.ff[$Dir] = $true }
function Remove-P0FirefoxPref([string]$Dir) { $global:S.ff.Remove($Dir) }
$me = Get-P0Thumbprint (Get-P0RootDer)
[void]$global:S.rules.Add([pscustomobject]@{ Name = '{stale}'; Namespace = @('.home.arpa'); NameServers = @('10.9.9.9') })
$o1 = Invoke-P0Connect
$s1 = '{0}|{1}|{2}|{3}' -f ($global:S.certs -join ','), $global:S.rules.Count, (@($global:S.rules)[0].NameServers -join ','), $global:S.ff.Count
$o2 = Invoke-P0Connect
$s2 = '{0}|{1}|{2}|{3}' -f ($global:S.certs -join ','), $global:S.rules.Count, (@($global:S.rules)[0].NameServers -join ','), $global:S.ff.Count
$r = Invoke-P0Remove
$s3 = '{0}|{1}|{2}' -f $global:S.certs.Count, $global:S.rules.Count, $global:S.ff.Count
$Pin0RootSha256 = '00' * 32
$tamper = 'no'; try { Invoke-P0Connect | Out-Null } catch { $tamper = $_.Exception.Message }
[pscustomobject]@{ me = $me; s1 = $s1; s2 = $s2; o2 = ($o2 -join ';'); s3 = $s3; tamper = $tamper; flushes = $global:S.flushes } | ConvertTo-Json -Compress
""" % (p, OLD)
    hp = os.path.join(tmp, "h.ps1"); open(hp, "w").write(harness)
    hr = sh([pwsh, "-NoProfile", "-File", hp])
    try:
        H = json.loads(hr.stdout.strip().splitlines()[-1])
        t("Connect: first run trusts the root, retires the old 1.3.0 root, replaces a stale rule with one Pin 0 rule, sets Firefox", H["s1"] == "%s|1|192.0.2.53|1" % H["me"], H)
        t("Connect: second run changes nothing (idempotent) and says so", H["s2"] == H["s1"] and "already trusted" in H["o2"] and "already sent" in H["o2"], H)
        t("Connect: -Remove undoes root, rule and Firefox setting", H["s3"] == "0|0|0", H)
        t("Connect: a tampered fingerprint stops it before any change", "does not match" in H["tamper"], H)
        t("Connect: DNS cache flushed on each run", H["flushes"] == 3, H)
    except Exception as e:
        t("Connect: PowerShell harness ran", False, (str(e), hr.stdout[-500:], hr.stderr[-800:]))
else:
    sk("Connect: pwsh lint and idempotency harness", "pwsh not installed")

# ---- Caddy config with the Pin 0 CA ----
caddy = os.environ.get("CADDY") or shutil.which("caddy")
cfin = open(os.path.join(FD, "Caddyfile.in")).read()
t("Caddy: uses the Pin 0 CA (root + intermediate) and never installs trust on this machine", "skip_install_trust" in cfin and "/etc/pin0/ca/root.crt" in cfin and "/etc/pin0/ca/intermediate.key" in cfin)
t("Caddy: first-contact HTTP site and connect check are behind the allow-list gate", cfin.count("import pin0_gate") >= 3)
if caddy:
    cf = cfin.replace("@BIND@", "127.0.0.1").replace("@ALLOW@", "127.0.0.1").replace("@PAGEPORT@", "18480").replace("/etc/pin0/ca", ca).replace("/etc/caddy/pin0-apps.caddy", os.path.join(tmp, "apps.caddy"))
    open(os.path.join(tmp, "apps.caddy"), "w").write(""); open(os.path.join(tmp, "Caddyfile"), "w").write(cf)
    v = sh([caddy, "validate", "--config", os.path.join(tmp, "Caddyfile"), "--adapter", "caddyfile"], env=dict(os.environ, HOME=tmp, XDG_DATA_HOME=tmp, XDG_CONFIG_HOME=tmp))
    t("Caddy: caddy validate accepts the config and loads the Pin 0 CA", v.returncode == 0, (v.stdout + v.stderr)[-600:])
else:
    sk("Caddy: caddy validate", "caddy not installed")

# ---- D + E: offline kit and the three Build steps ----
kc = os.environ.get("PIN0_KIT_CACHE")
want = open(os.path.join(ROOT, "KIT-CACHE.sha256")).read().split()[0]
if kc and os.path.exists(kc) and shutil.which("node"):
    import hashlib
    t("Kit: the cache tarball matches KIT-CACHE.sha256", hashlib.sha256(open(kc, "rb").read()).hexdigest() == want)
    sbr = os.path.join(tmp, "sb")
    from pin0_dogans.sandbox import Sandbox
    from pin0_dogans.calla import Calla
    from pin0_dogans import gate as G, core, config
    sb = Sandbox(sbr, 300); nb = sb.node_bin(); os.makedirs(nb, exist_ok=True)
    for tool in ("node", "npm", "npx"): os.symlink(os.path.realpath(shutil.which(tool)), os.path.join(nb, tool))
    with tarfile.open(kc) as tf: tf.extractall(tmp, filter="data")
    shutil.move(os.path.join(tmp, "kitcache"), os.path.join(sbr, "kit-cache"))
    real_env = Sandbox.env
    def offline_env(self):   # no network: any registry or proxy fetch would fail
        e = real_env(self); e.update({"npm_config_registry": "http://127.0.0.1:9/", "HTTPS_PROXY": "http://127.0.0.1:9", "HTTP_PROXY": "http://127.0.0.1:9", "https_proxy": "http://127.0.0.1:9"}); return e
    Sandbox.env = offline_env
    fdc = os.path.join(tmp, "frontdoor.json"); open(fdc, "w").write(json.dumps({"bind": "192.0.2.53"}))
    conf = dict(config.DEFAULTS, sandbox=sbr, routes_file=os.path.join(sbr, "routes.json"), frontdoor_conf=fdc, publish_bind="127.0.0.1", publish_ports=[18600, 18609]) if hasattr(config, "DEFAULTS") else None
    if conf is None:
        conf = json.loads(json.dumps(config.load() if hasattr(config, "load") else {}))
        conf.update(sandbox=sbr, routes_file=os.path.join(sbr, "routes.json"), frontdoor_conf=fdc, publish_bind="127.0.0.1", publish_ports=[18600, 18609])
    c = Calla(sb, conf); gt = G.Gate()
    import io
    drafted = {"files": [
        {"path": "index.html", "content": '<!doctype html><html><head><meta charset="utf-8"><title>Ping Pong</title><link rel="stylesheet" href="/src/style.css"></head><body><canvas id="c" width="400" height="300"></canvas><p id="score">0</p><script type="module" src="/src/main.js"></script></body></html>'},
        {"path": "src/main.js", "content": "const c=document.getElementById('c').getContext('2d');let x=10;function f(){c.clearRect(0,0,400,300);c.fillRect(x%400,150,8,8);x+=3;requestAnimationFrame(f)}f();fetch('/api/hello').then(r=>r.json()).then(j=>document.getElementById('score').textContent=j.hello);"},
        {"path": "src/style.css", "content": "body{background:#111;color:#eee}"},
        {"path": "api.js", "content": "export default async function (req, res, url) { res.writeHead(200, {'Content-Type': 'application/json'}); res.end(JSON.stringify({hello: 'pong'})); }"},
        {"path": "package.json", "content": "{\"dependencies\":{\"left-pad\":\"*\"}}"}]}
    fake = lambda req, timeout=0: io.BytesIO(json.dumps({"choices": [{"message": {"content": json.dumps(drafted)}}]}).encode())
    name = c.suggest_name("make me a ping pong game"); t("Steps: name made from the description", name == "ping-pong-game", name)
    files = c.draft(name, "make me a ping pong game", "http://model", opener=fake)
    t("Step 1: draft keeps kit files only (package.json from the model is dropped)", [f["path"] for f in files] == ["index.html", "src/main.js", "src/style.css", "api.js"])
    tk = gt.propose("make", {"project": name, "files": files}, "model")
    t("Step 1: nothing written before confirm; the build ticket is strong", not sb.project(name).exists() and tk["strong"])
    t0 = time.time(); res = core.execute(gt.take(tk["id"]), sb, conf, c)
    t("Step 2: one confirm writes, installs OFFLINE from the kit cache, builds and smoke-checks HTTP 200", "smoke check: HTTP 200" in res, res[-900:])
    t("Step 2: vite build produced dist/index.html", os.path.exists(os.path.join(sbr, "projects", name, "dist", "index.html")))
    t("Step 2: kit dependencies came from the cache (node_modules/vite present, registry unreachable)", os.path.isdir(os.path.join(sbr, "projects", name, "node_modules", "vite")))
    print("   step 2 took %.1f s" % (time.time() - t0))
    pt = gt.propose("publish", {"project": name}, "operator"); t("Step 3: publish is a strong ticket", pt["strong"])
    res3 = core.execute(gt.take(pt["id"]), sb, conf, c)
    t("Step 3: publish names the real local address", "Open: https://ping-pong-game.apps.home.arpa" in res3, res3)
    port = c._meta(name).get("port"); time.sleep(1.5)
    try:
        body = urllib.request.urlopen("http://127.0.0.1:%s/" % port, timeout=10).read().decode()
        api_ = json.loads(urllib.request.urlopen("http://127.0.0.1:%s/api/hello" % port, timeout=10).read())
        t("Step 3: the published app serves the built page and its /api", "Ping Pong" in body and api_ == {"hello": "pong"}, (body[:120], api_))
    except Exception as e:
        t("Step 3: the published app answers", False, repr(e))
    t("Step 3: the route is written for the front door", json.load(open(conf["routes_file"])).get(name) == port)
    try: core.execute(gt.take(gt.propose("stop", {"project": name}, "operator")["id"]), sb, conf, c)
    except Exception as e: print("   stop:", e)
    Sandbox.env = real_env
else:
    sk("Kit and the three steps", "set PIN0_KIT_CACHE to pin0-kit-cache-*.tgz (and have node)")

shutil.rmtree(tmp, ignore_errors=True)
print("%d/%d passed, %d skipped" % (ok, ok + bad, skip)); sys.exit(1 if bad else 0)
