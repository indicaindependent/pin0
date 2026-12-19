# Security

## Keep it local
Pin 0 is built for one person on one machine or a home network. It has no user accounts beyond a single passphrase.
- The page binds to 127.0.0.1 by default. Bind to a LAN address only with `PIN0_ALLOW` listing the exact client IPs that may connect.
- Never port-forward it, never put it behind a public tunnel, never bind it to 0.0.0.0.
- The passphrase is stored only as an scrypt hash in `web/secret/pass.hash`. Five wrong tries in 15 minutes lock logins until the window clears.
- The page log records events only, never message text or the passphrase.

## What the gate does and does not do
Pin 0 never runs actions. Its chambers only write text. The action gate holds requests to delete, overwrite, publish, spend or change access, and "yes" only gets you an explanation of how to do it yourself. If you connect a chamber to real tools, the gate becomes a safety control and you must re-test it.

## Reporting a problem
Use GitHub's private vulnerability reporting on this repository (Security tab, "Report a vulnerability"). Please don't open a public issue for a security problem.
