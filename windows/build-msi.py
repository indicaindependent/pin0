#!/usr/bin/env python3
"""Build Pin 0 Connect for Windows (the client-side installer) on Linux with msitools' wixl.
   python3 windows/build-msi.py [VERSION]   ->   windows/dist/Pin0-Connect-<VERSION>.msi and its .sha256
The trust and lookup code is shared with scripts/frontdoor/Connect-Pin0.ps1.in, so there is one copy of it."""
import hashlib, os, re, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
VERSION = sys.argv[1] if len(sys.argv) > 1 else "1.5.3.1"
assert re.fullmatch(r"\d+\.\d+\.\d+(\.\d+)?", VERSION)
UPGRADE = "5B0E6C1D-6E5A-4F1B-9C2A-0F1D2E3C4B5A"   # fixed forever: lets a newer MSI replace an older one
SHARED = ("Get-P0RootDer", "Get-P0Sha256", "Get-P0Thumbprint", "Get-P0Store", "Test-P0Trusted", "Add-P0Trusted", "Remove-P0Trusted",
          "Get-P0Rules", "Add-P0Rule", "Remove-P0Rule", "Clear-P0DnsCache", "Get-P0FirefoxDirs", "Set-P0FirefoxPref", "Remove-P0FirefoxPref")

def render_script():
    tpl = open(os.path.join(ROOT, "scripts", "frontdoor", "Connect-Pin0.ps1.in")).read().split("\n")
    funcs = []
    for name in SHARED:
        hit = [l for l in tpl if l.startswith("function %s " % name) or l.startswith("function %s(" % name) or l.startswith("function %s{" % name)]
        assert len(hit) == 1, name
        funcs.append(hit[0])
    s = open(os.path.join(HERE, "Pin0-Connect.ps1.in")).read().replace("#@SHARED@", "\n".join(funcs))
    assert all(ord(c) < 128 for c in s)
    return s.replace("\r\n", "\n").replace("\n", "\r\n")

WXS = """<?xml version="1.0" encoding="utf-8"?>
<Wix xmlns="http://schemas.microsoft.com/wix/2006/wi">
  <Product Id="*" Name="Pin 0 Connect" Language="1033" Version="{v}" Manufacturer="Indica Independent Media" UpgradeCode="{up}">
    <Package InstallerVersion="500" Compressed="yes" InstallScope="perMachine" Description="Pin 0 Connect {v}" Comments="Connects this PC to a Pin 0 machine on your network."/>
    <Media Id="1" Cabinet="pin0connect.cab" EmbedCab="yes"/>
    <Property Id="ARPCOMMENTS" Value="Run Disconnect this PC from Pin 0 before uninstalling to remove the trusted root and the lookup rule."/>
    <Property Id="ARPURLINFOABOUT" Value="https://github.com/indicaindependent/pin0"/>
    <Directory Id="TARGETDIR" Name="SourceDir">
      <Directory Id="ProgramFiles64Folder">
        <Directory Id="INSTALLDIR" Name="Pin 0 Connect">
          <Component Id="Main" Guid="7A1C3E5B-2D4F-4E6A-8B9C-1D2E3F4A5B6C" Win64="yes">
            <File Id="Pin0ConnectPs1" Name="Pin0-Connect.ps1" Source="Pin0-Connect.ps1" KeyPath="yes"/>
            <File Id="ReadmeTxt" Name="README.txt" Source="README.txt"/>
          </Component>
        </Directory>
      </Directory>
      <Directory Id="ProgramMenuFolder">
        <Directory Id="MenuDir" Name="Pin 0">
          <Component Id="Shortcuts" Guid="8B2D4F6A-3E5A-4F7B-9C0D-2E3F4A5B6C7D" Win64="yes">
            <Shortcut Id="ConnectShortcut" Name="Connect this PC to Pin 0" Description="Trust this Pin 0 and send home.arpa lookups to it"
                      Target="[System64Folder]WindowsPowerShell\\v1.0\\powershell.exe" Arguments="-NoProfile -ExecutionPolicy Bypass -File &quot;[INSTALLDIR]Pin0-Connect.ps1&quot;" WorkingDirectory="INSTALLDIR"/>
            <Shortcut Id="DisconnectShortcut" Name="Disconnect this PC from Pin 0" Description="Remove the Pin 0 root and the home.arpa lookup rule"
                      Target="[System64Folder]WindowsPowerShell\\v1.0\\powershell.exe" Arguments="-NoProfile -ExecutionPolicy Bypass -File &quot;[INSTALLDIR]Pin0-Connect.ps1&quot; -Remove" WorkingDirectory="INSTALLDIR"/>
            <RemoveFolder Id="RemoveMenuDir" On="uninstall"/>
            <RegistryValue Root="HKLM" Key="Software\\Indica Independent Media\\Pin 0 Connect" Name="Version" Type="string" Value="{v}" KeyPath="yes"/>
          </Component>
        </Directory>
      </Directory>
    </Directory>
    <Feature Id="Complete" Level="1">
      <ComponentRef Id="Main"/>
      <ComponentRef Id="Shortcuts"/>
    </Feature>
  </Product>
</Wix>
"""

README = """Pin 0 Connect {v}
==================
The Windows client for Pin 0. Pin 0 itself runs on a Linux machine on your network; this connects a Windows PC to it.

1. On the Pin 0 machine, note two things install.sh printed: its address (--bind) and the root certificate SHA-256.
2. Start menu > Pin 0 > Connect this PC to Pin 0. Allow the administrator prompt.
3. Type the Pin 0 machine's address (its --bind), then the first 16 characters of that fingerprint.

Pin 0 opens at https://pin0.home.arpa, and every app you publish opens at https://<name>.apps.home.arpa.
This PC must be one of the addresses the Pin 0 machine allows (--allow).

Undo: Start menu > Pin 0 > Disconnect this PC from Pin 0, then uninstall from Settings > Apps.
"""

def main():
    wixl = shutil.which("wixl") or sys.exit("needs wixl (apt install wixl)")
    out = os.path.join(HERE, "dist"); os.makedirs(out, exist_ok=True)
    work = os.path.join(out, "work"); shutil.rmtree(work, ignore_errors=True); os.makedirs(work)
    open(os.path.join(work, "Pin0-Connect.ps1"), "w", newline="").write(render_script())
    open(os.path.join(work, "README.txt"), "w", newline="").write(README.format(v=VERSION).replace("\n", "\r\n"))
    open(os.path.join(work, "Pin0-Connect.wxs"), "w").write(WXS.format(v=VERSION, up=UPGRADE))
    msi = os.path.join(out, "Pin0-Connect-%s.msi" % VERSION)
    subprocess.run([wixl, "-a", "x64", "-o", msi, "Pin0-Connect.wxs"], cwd=work, check=True)
    h = hashlib.sha256(open(msi, "rb").read()).hexdigest()
    open(msi + ".sha256", "w").write("%s  %s\n" % (h, os.path.basename(msi)))
    shutil.copy(os.path.join(work, "Pin0-Connect.ps1"), os.path.join(out, "Pin0-Connect.ps1"))
    print(msi, os.path.getsize(msi), h)

if __name__ == "__main__":
    main()
