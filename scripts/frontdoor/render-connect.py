#!/usr/bin/env python3
"""Render 'Connect this PC' for one Pin 0 install: render-connect.py ROOT_CRT DNS_IP OUT_DIR [RETIRE_SHA1,...]
Writes Connect-Pin0.ps1, connect-pin0.sh and index.html (all public: a root certificate and an address, no secrets)."""
import base64, hashlib, html, ipaddress, os, re, sys

def render(root_crt, dns_ip, out, retire=()):
    ipaddress.IPv4Address(dns_ip)
    pem = open(root_crt).read().strip()
    m = re.search(r"-----BEGIN CERTIFICATE-----(.+?)-----END CERTIFICATE-----", pem, re.S)
    if not m: raise SystemExit("not a PEM certificate: %s" % root_crt)
    pem = "-----BEGIN CERTIFICATE-----" + m.group(1) + "-----END CERTIFICATE-----"
    sha = hashlib.sha256(base64.b64decode("".join(m.group(1).split()))).hexdigest().upper()
    ret = [r.upper() for r in retire if re.fullmatch(r"[0-9A-Fa-f]{40}", r)]
    here = os.path.dirname(os.path.abspath(__file__)); os.makedirs(out, exist_ok=True)
    sub = {"@DNS_IP@": dns_ip, "@ROOT_SHA256@": sha, "@ROOT_PEM@": pem, "@RETIRE@": ", ".join("'%s'" % r for r in ret)}
    for src, dst, nl in (("Connect-Pin0.ps1.in", "Connect-Pin0.ps1", "\r\n"), ("connect-pin0.sh.in", "connect-pin0.sh", "\n")):
        t = open(os.path.join(here, src)).read()
        for k, v in sub.items(): t = t.replace(k, v)
        assert "@" not in re.sub(r"@\(|@'|'@|@\{", "", t).replace("home.arpa", ""), "unrendered placeholder in " + dst
        open(os.path.join(out, dst), "w", newline="").write(t.replace("\r\n", "\n").replace("\n", nl))
    fp = ":".join(sha[i:i + 2] for i in range(0, 64, 2))
    open(os.path.join(out, "index.html"), "w").write(
        "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
        "<title>Connect this PC to Pin 0</title></head><body style=\"font:18px/1.5 system-ui,sans-serif;max-width:44rem;margin:2rem auto;padding:0 1rem\">"
        "<h1>Connect this PC to Pin 0</h1><p>One time per computer. After this, https://pin0.home.arpa and every app you publish open with a padlock.</p>"
        "<h2>Windows</h2><ol><li>Download <a href=\"Connect-Pin0.ps1\" download>Connect-Pin0.ps1</a>.</li>"
        "<li>Before running it, open PowerShell in that folder and run <code>Get-FileHash .\\Connect-Pin0.ps1</code>. The hash must match the <b>Connect-Pin0.ps1 SHA-256</b> printed on the Pin 0 machine (not this page). If not, delete it.</li>"
        "<li>Right-click it, choose <b>Run with PowerShell</b>, and allow the administrator prompt.</li>"
        "<li>When asked, type the first 16 characters of the root fingerprint printed on the Pin 0 machine. It opens Pin 0 when done.</li></ol>"
        "<h2>macOS or Linux</h2><p>Download <a href=\"connect-pin0.sh\" download>connect-pin0.sh</a> and run <code>sudo sh connect-pin0.sh</code>.</p>"
        "<p>Root certificate SHA-256:<br><code>%s</code></p><p>Undo: run the script again with <code>-Remove</code> (Windows) or <code>--remove</code>.</p></body></html>\n" % html.escape(fp))
    return sha

if __name__ == "__main__":
    print(render(sys.argv[1], sys.argv[2], sys.argv[3], (sys.argv[4].split(",") if len(sys.argv) > 4 and sys.argv[4] else ())))
