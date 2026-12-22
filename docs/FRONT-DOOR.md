# Front door (optional)

One secure entrance for Pin 0, its Build panel and the apps you publish, on your own network. Caddy runs on the Pin 0 machine with its own local certificate authority, listens on one LAN address, and answers only the computers you allow (everyone else gets 403). Pin 0 and Calla move behind it onto loopback.

| Name | Goes to |
|---|---|
| `pin0.home.arpa` | the Pin 0 page (chat, Assemble, **Build an app**) |
| `<app>.apps.home.arpa` | an app you published from Build (ports 8500-8509, at most 10 at a time) |

`home.arpa` is the name space reserved for home networks (RFC 8375), so these names never clash with real websites.

## On the Pin 0 machine (once)

```sh
sudo scripts/frontdoor/install.sh --bind <THIS-MACHINE-LAN-IP> --allow <YOUR-PC-IP> --routes <DOGAN-SANDBOX>/routes.json
```

It installs Caddy from Caddy's official apt repository (Debian or Ubuntu with systemd), writes the config, the Build handoff key and a small root-owned unit that turns published apps into routes, opens port 443 to your PC only (ufw), and prints the root certificate's SHA-256 fingerprint plus the two restart lines for Pin 0 and Calla. The `dogan` account never gets sudo: it only writes a list of published apps, which the root unit checks (name `a-z 0-9 -`, 1-40 characters, ports 8500-8509, at most 10) before it restarts Caddy (its admin API is off, so there is no live reload).

**Undo, one line:** `sudo scripts/frontdoor/uninstall.sh`, then start Pin 0 and Calla the old way.

## On each PC (once): Connect this PC

No hosts file and no certificate wizard. On the PC (it must be one of the `--allow` addresses):

1. Open `http://<PIN0-MACHINE-LAN-IP>/` (the address you gave `--bind`). It shows **Connect this PC** and the root fingerprint.
2. Download **Connect-Pin0.ps1**. Before running it, check the file itself: in PowerShell run `Get-FileHash .\Connect-Pin0.ps1` and compare it with the **Connect-Pin0.ps1 SHA-256** that `install.sh` printed on the Pin 0 machine. This page is plain HTTP, so only the Pin 0 machine's own screen is a trustworthy reference; a script that has been tampered with could print the genuine fingerprint and still do anything as Administrator.
3. Right-click it, choose **Run with PowerShell**, allow the administrator prompt, and type the first 16 characters of the root fingerprint `install.sh` printed. `-Yes` skips that question and is for scripted re-runs only; never use it for first contact.

The script trusts Pin 0's own root (limited to home.arpa names, so it cannot vouch for any other site), sends only `*.home.arpa` lookups to the Pin 0 machine through one Windows NRPT rule, lets Firefox use the Windows certificate store, and opens https://pin0.home.arpa. Every app you publish then works at `https://<name>.apps.home.arpa` with no further step. It is safe to run again; `-Remove` undoes it. If the PC trusted the 1.3.0 front door's root, the script removes that one.

macOS and Linux: `sudo sh connect-pin0.sh` from the same page (best effort; on Linux it trusts the root and prints the lookup rule for you to apply).

Once connected, the Pin 0 page says "This PC is connected" (it checks that the name resolves and the padlock holds).

## Switching or rolling back the Build add-on

`sudo scripts/frontdoor/switch.sh calla <venv>` stops the running Calla, starts the one installed in `<venv>` with its own timestamped log, and waits up to 30 seconds. To roll back, run it again with the previous venv. If Calla does not come up, the last 80 log lines and `dogan doctor` are saved to `/var/lib/pin0/evidence/switch-<time>.XXXX` (root-only, 0600) first, so the cause is never lost. `sudo scripts/frontdoor/switch.sh verify` checks the page and the front door; a 403 on the Pin 0 machine itself is expected, because only the addresses in `--allow` get in.
