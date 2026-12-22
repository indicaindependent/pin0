#!/usr/bin/env python3
"""Offline tests for Pin 0 Connect (Windows client): pwsh lint plus a harness that stubs only the Windows store,
NRPT, Firefox and network calls and runs the real connect/remove logic. PWSH=<path to pwsh>."""
import importlib.util, json, os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); FD = os.path.join(ROOT, "scripts", "frontdoor")
pwsh = os.environ.get("PWSH") or shutil.which("pwsh") or sys.exit("needs pwsh")
ok = bad = 0
def t(n, c, i=""):
    global ok, bad
    if c: ok += 1; print("PASS", n)
    else: bad += 1; print("FAIL", n, i)
tmp = tempfile.mkdtemp(prefix="p0win-")
spec = importlib.util.spec_from_file_location("b", os.path.join(HERE, "build-msi.py")); B = importlib.util.module_from_spec(spec); spec.loader.exec_module(B)
ps1 = os.path.join(tmp, "Pin0-Connect.ps1"); open(ps1, "w", newline="").write(B.render_script())
raw = open(ps1, "rb").read(); t("script: ASCII with CRLF, shared functions inlined", all(b < 128 for b in raw) and b"function Add-P0Trusted" in raw and b"#@SHARED@" not in raw)
lint = subprocess.run([pwsh, "-NoProfile", "-Command", "$e=$null;$t=$null;[void][System.Management.Automation.Language.Parser]::ParseFile('%s',[ref]$t,[ref]$e);$e.Count" % ps1], capture_output=True, text=True)
t("script: pwsh parses it with 0 errors", lint.stdout.strip() == "0", lint.stdout + lint.stderr)
ca = os.path.join(tmp, "ca"); subprocess.run([os.path.join(FD, "make-ca.sh"), ca], capture_output=True, check=True)
spec = importlib.util.spec_from_file_location("rc", os.path.join(FD, "render-connect.py")); RC = importlib.util.module_from_spec(spec); spec.loader.exec_module(RC)
sha = RC.render(os.path.join(ca, "root.crt"), "192.0.2.53", os.path.join(tmp, "good"), [])
served = os.path.join(tmp, "good", "Connect-Pin0.ps1")
k = os.path.join(tmp, "bad.key"); bc = os.path.join(tmp, "bad.crt")   # same name, NO name constraint: must be refused
subprocess.run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-keyout", k, "-days", "2", "-subj", "/CN=Pin 0 Local Root (home.arpa only)",
                "-addext", "basicConstraints=critical,CA:TRUE", "-out", bc], capture_output=True, check=True)
RC.render(bc, "192.0.2.53", os.path.join(tmp, "bad"), []); unconstrained = os.path.join(tmp, "bad", "Connect-Pin0.ps1")
cc = os.path.join(tmp, "com.crt")   # critical name constraint, CA, Pin 0 name, but permitted DNS:com: must be refused
subprocess.run(["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-keyout", k, "-days", "2", "-subj", "/CN=Pin 0 Local Root (home.arpa only)",
                "-addext", "basicConstraints=critical,CA:TRUE", "-addext", "nameConstraints=critical,permitted;DNS:com", "-out", cc], capture_output=True, check=True)
RC.render(cc, "192.0.2.53", os.path.join(tmp, "com"), []); dnscom = os.path.join(tmp, "com", "Connect-Pin0.ps1")
H = r"""
$ErrorActionPreference='Stop'
$env:ProgramData = '%(tmp)s'
. '%(ps1)s'
$global:S = @{ certs = [System.Collections.ArrayList]@(); rules = [System.Collections.ArrayList]@(); ff = @{}; asked = 0; served = '%(served)s'; answers = [System.Collections.Queue]::new() }
function Read-P0Line([string]$Prompt) { $global:S.asked++; $global:S.answers.Dequeue() }
function Get-P0RemoteText([string]$Url) { if ($Url -ne 'http://192.0.2.53/connect/Connect-Pin0.ps1') { throw "unexpected url $Url" }; Get-Content -Raw -LiteralPath $global:S.served }
function Test-P0Trusted([string]$Thumb) { $global:S.certs -contains $Thumb }
function Add-P0Trusted([byte[]]$Der) { [void]$global:S.certs.Add((Get-P0Thumbprint $Der)) }
function Remove-P0Trusted([string]$Thumb) { while ($global:S.certs -contains $Thumb) { $global:S.certs.Remove($Thumb) } }
function Get-P0Rules { @($global:S.rules) }
function Add-P0Rule { [void]$global:S.rules.Add([pscustomobject]@{ Name = '{' + [guid]::NewGuid() + '}'; Namespace = @($Pin0Namespace); NameServers = @($Pin0Dns) }) }
function Remove-P0Rule([string]$Name) { @($global:S.rules | Where-Object Name -eq $Name) | ForEach-Object { $global:S.rules.Remove($_) } }
function Clear-P0DnsCache { }
function Get-P0FirefoxDirs { @('C:\FF') }
function Set-P0FirefoxPref([string]$Dir) { $global:S.ff[$Dir] = $true }
function Remove-P0FirefoxPref([string]$Dir) { $global:S.ff.Remove($Dir) }
function Snap { '{0}|{1}|{2}|{3}' -f $global:S.certs.Count, $global:S.rules.Count, (@($global:S.rules | ForEach-Object { $_.NameServers }) -join ','), $global:S.ff.Count }
$R = [ordered]@{}
foreach ($a in @('192.0.2.53', '%(wrong)s')) { $global:S.answers.Enqueue($a) }
try { Invoke-P0ClientConnect | Out-Null; $R.wrong = 'ran' } catch { $R.wrong = $_.Exception.Message }
$R.wrong_state = Snap
$global:S.answers.Clear(); foreach ($a in @('not-an-ip')) { $global:S.answers.Enqueue($a) }
try { Invoke-P0ClientConnect | Out-Null; $R.badip = 'ran' } catch { $R.badip = $_.Exception.Message }
$global:S.served = '%(unconstrained)s'; $global:S.answers.Clear(); foreach ($a in @('192.0.2.53', '%(prefix)s')) { $global:S.answers.Enqueue($a) }
try { Invoke-P0ClientConnect | Out-Null; $R.unconstrained = 'ran' } catch { $R.unconstrained = $_.Exception.Message }
$global:S.served = '%(dnscom)s'; $global:S.answers.Clear(); foreach ($a in @('192.0.2.53', '%(prefix)s')) { $global:S.answers.Enqueue($a) }
try { Invoke-P0ClientConnect | Out-Null; $R.dnscom = 'ran' } catch { $R.dnscom = $_.Exception.Message }
$global:S.served = '%(served)s'; $global:S.answers.Clear(); foreach ($a in @('192.0.2.53', '%(short)s')) { $global:S.answers.Enqueue($a) }
try { Invoke-P0ClientConnect | Out-Null; $R.short = 'ran' } catch { $R.short = $_.Exception.Message }
$R.after_refusals = Snap
$global:S.served = '%(served)s'; $global:S.answers.Clear(); foreach ($a in @('192.0.2.53', '%(prefix)s')) { $global:S.answers.Enqueue($a) }
$R.o1 = (Invoke-P0ClientConnect) -join ';'; $R.s1 = Snap; $R.asked1 = $global:S.asked
$global:S.answers.Clear(); $global:S.answers.Enqueue('%(prefix_colons)s'); $before = $global:S.asked
$R.o2 = (Invoke-P0ClientConnect) -join ';'; $R.s2 = Snap; $R.asked2 = $global:S.asked - $before
$R.state = (Get-P0State).server
$R.o3 = (Invoke-P0ClientRemove) -join ';'; $R.s3 = Snap; $R.state_after = [string](Get-P0State)
$R | ConvertTo-Json -Compress
""" % {"tmp": tmp, "ps1": ps1, "served": served, "unconstrained": unconstrained, "prefix": sha[:16].lower(), "short": sha[:8], "dnscom": dnscom, "wrong": "0" * 16 if not sha.startswith("0" * 16) else "1" * 16,
       "prefix_colons": ":".join(sha[i:i + 2] for i in range(0, 16, 2))}
hp = os.path.join(tmp, "h.ps1"); open(hp, "w").write(H)
r = subprocess.run([pwsh, "-NoProfile", "-File", hp], capture_output=True, text=True)
try:
    J = json.loads(r.stdout.strip().splitlines()[-1])
except Exception as e:
    J = {}; t("harness ran", False, (r.stdout[-400:], r.stderr[-900:]))
if J:
    t("a wrong fingerprint prefix stops before any change", "does not match" in J["wrong"] and J["wrong_state"] == "0|0||0", J)
    t("a bad address is refused", "Not an IPv4 address" in J["badip"], J)
    t("an unconstrained root (even named Pin 0) is refused", "name constraint" in J["unconstrained"] and J["wrong_state"] == "0|0||0", J)
    t("a critical name constraint of permitted DNS:com (CA, Pin 0 name) is refused", "not exactly home.arpa only" in J["dnscom"], J.get("dnscom"))
    t("an 8-character prefix is no longer enough", "does not match" in J["short"] and J["after_refusals"] == "0|0||0", (J.get("short"), J.get("after_refusals")))
    t("connect trusts the root, adds one home.arpa rule to the Pin 0 address, sets Firefox", J["s1"] == "1|1|192.0.2.53|1" and J["asked1"] >= 2, J)
    t("re-run reuses the saved address, accepts the prefix with colons, changes nothing", J["s2"] == J["s1"] and J["asked2"] == 1 and "already trusted" in J["o2"] and "already sent" in J["o2"], J)
    t("state remembers the server", J["state"] == "192.0.2.53", J)
    t("disconnect removes root, rule, Firefox setting and state", J["s3"] == "0|0||0" and J["state_after"] in ("", None), {k: J[k] for k in ("o3", "s3", "state_after")})
shutil.rmtree(tmp, ignore_errors=True)
print("%d/%d passed" % (ok, ok + bad)); sys.exit(1 if bad else 0)
