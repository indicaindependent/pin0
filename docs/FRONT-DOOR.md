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

## On your PC (Windows, once)

1. **Names.** Open Notepad **as administrator**, open `C:\Windows\System32\drivers\etc\hosts`, add this line and save:
   ```
   <PIN0-MACHINE-LAN-IP>  pin0.home.arpa
   ```
   For each app you publish, add one more line, for example `<PIN0-MACHINE-LAN-IP>  pong.apps.home.arpa` (after you publish, Build shows the exact line). The hosts file is used instead of router DNS because it works the same on every router.
2. **Trust the front door's certificate.** Open `https://pin0.home.arpa/frontdoor-root.crt` and accept the one-time warning to download it. Check that its SHA-256 fingerprint matches the one the installer printed. Then, in PowerShell **as administrator**:
   ```
   certutil -addstore -f Root "$env:USERPROFILE\Downloads\frontdoor-root.crt"
   ```
   Chrome and Edge use this Windows store. **Firefox** keeps its own: Settings, Privacy & Security, Certificates, View Certificates, Authorities, Import, then tick "Trust this CA to identify websites". (Or set `security.enterprise_roots.enabled` to `true` in `about:config` to use the Windows store.)
3. Open `https://pin0.home.arpa`, sign in once with your Pin 0 passphrase, and use **Build an app** from there.

Only trust a certificate whose fingerprint you checked. Anyone holding that CA's private key (it stays on the Pin 0 machine, readable by root and Caddy only) could impersonate sites to your PC.

## Switching or rolling back the Build add-on

`sudo scripts/frontdoor/switch.sh calla <venv>` stops the running Calla, starts the one installed in `<venv>` with its own timestamped log, and waits up to 30 seconds. To roll back, run it again with the previous venv. If Calla does not come up, the last 80 log lines and `dogan doctor` are saved to `/var/lib/pin0/evidence/switch-<time>.XXXX` (root-only, 0600) first, so the cause is never lost. `sudo scripts/frontdoor/switch.sh verify` checks the page and the front door; a 403 on the Pin 0 machine itself is expected, because only the addresses in `--allow` get in.
