# Pin 0 Connect for Windows

Pin 0 runs on one Linux machine with a GPU. You don't install Pin 0 on your Windows PC; you **connect** the PC to it, once. Pin 0 Connect is a small Windows installer (MSI) that does that.

## What you need

- Windows 10 or 11 (64-bit), and an administrator account for the one-time setup.
- The PC's address in the Pin 0 machine's `--allow` list (see [FRONT-DOOR.md](FRONT-DOOR.md)).
- Two things `install.sh` printed on the Pin 0 machine: its address (`--bind`) and the **root certificate SHA-256**.

## Install and connect

1. Download `Pin0-Connect-1.5.3.1.msi` and `Pin0-Connect-1.5.3.1.msi.sha256` from the [latest release](https://github.com/indicaindependent/pin0/releases/latest).
2. Check the download: in PowerShell, `Get-FileHash .\Pin0-Connect-1.5.3.1.msi` must match the `.sha256` file and the hash in the release notes.
3. Run the MSI. It isn't code-signed yet, so Windows SmartScreen may say "Windows protected your PC": choose **More info** > **Run anyway**.
4. Start menu > **Pin 0** > **Connect this PC to Pin 0**. Allow the administrator prompt.
5. Type the Pin 0 machine's address, then the first 16 characters of its root fingerprint, as printed on the Pin 0 machine's screen.

Pin 0 opens at `https://pin0.home.arpa`. Every app you publish from Build opens at `https://<name>.apps.home.arpa`, with no further step.

## What it changes on the PC

- **Trusts one root certificate**, the one your Pin 0 made. Connect refuses any certificate whose critical name constraint isn't exactly the one Pin 0 issues (home.arpa only, no IP addresses), so the root it trusts can only vouch for `home.arpa` names, never for any other site.
- **Adds one name rule (NRPT)**: only `*.home.arpa` lookups go to the Pin 0 machine. Every other lookup is untouched.
- **Firefox**, if installed, is told to use the Windows certificate store.
- It remembers the address and the root in `C:\ProgramData\Pin0Connect\state.json`, so a re-run asks only for the fingerprint check.

The certificate is fetched from `http://<address>/connect/` as data and checked; nothing downloaded is ever run.

## Undo

Start menu > **Pin 0** > **Disconnect this PC from Pin 0** removes the root, the name rule and the Firefox setting. Then uninstall **Pin 0 Connect** from Settings > Apps. Uninstalling alone leaves the PC connected, so disconnect first.

## Without the installer

The Pin 0 machine also serves a per-install `Connect-Pin0.ps1` at `http://<address>/`. Check it with `Get-FileHash` against the hash `install.sh` printed before you run it (see [FRONT-DOOR.md](FRONT-DOOR.md)). macOS and Linux PCs use `connect-pin0.sh` from the same page.

## Build it yourself

On Linux with `msitools` (wixl): `python3 windows/build-msi.py 1.5.3.1`, which writes `windows/dist/Pin0-Connect-1.5.3.1.msi` and its `.sha256`. Tests: `PWSH=<pwsh> python3 windows/test_client.py`. The trust and lookup code is shared with `scripts/frontdoor/Connect-Pin0.ps1.in`, so there's one copy of it.
