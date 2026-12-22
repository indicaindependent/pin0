# Security

## Keep it local
Pin 0 is built for one person on one machine or a home network. It has no user accounts beyond a single passphrase.
- The page binds to 127.0.0.1 by default. Bind to a LAN address only with `PIN0_ALLOW` listing the exact client IPs that may connect.
- Never port-forward it, never put it behind a public tunnel, never bind it to 0.0.0.0.
- The passphrase is stored only as an scrypt hash in `web/secret/pass.hash`. Five wrong tries in 15 minutes lock logins until the window clears.
- The page log records events only, never message text or the passphrase.

## What the gate does and does not do
Pin 0 never runs actions. Its chambers only write text. The action gate holds requests to delete, overwrite, publish, spend or change access, and "yes" only gets you an explanation of how to do it yourself. If you connect a chamber to real tools, the gate becomes a safety control and you must re-test it.

## Build add-on and front door (1.3.0)
- The Pin 0 page and Calla share one random key (`/etc/pin0/handoff.key`, root-owned, readable only by the page's account and the `dogan` account). Every Build call is HMAC-signed with a timestamp and a nonce; Calla accepts each signature once, within 30 seconds, on loopback only.
- Strong Build actions re-check Pin 0's passphrase in the page; wrong tries count toward the lockout.
- Build code and published apps run as a second account (`dogan-run`) through one root-owned runner (`/usr/local/libexec/pin0-run`). That account cannot read the handoff key, Calla's home or its config, so build code cannot sign requests. `dogan` may run only that runner, only as `dogan-run`; neither account gets root. `scripts/frontdoor/check-box.sh` measures this after install.
- Caddy's admin API is off; route changes apply by restarting Caddy.
- The front door answers only the addresses you allow; everyone else gets 403. App routes come from a list the `dogan` account writes; a root-owned unit validates it (names, ports 8500-8509, at most 10, no symlinks, owner check) before it reloads Caddy. `dogan` never gets sudo.
- Node.js archives are extracted only with Python's `data` filter; on a Python without it, nothing is extracted.

## Reporting a problem
Use GitHub's private vulnerability reporting on this repository (Security tab, "Report a vulnerability"). Please don't open a public issue for a security problem.
