# Build an app (the Dogans add-on)

Pin 0 ships its Build add-on, **Calla**, in `addons/dogans/` (the same code as the `pin0-dogans` repository at v0.2.0). Calla builds and publishes web apps on this machine: Node.js LTS in its own folder (checked against the official SHA-256 list), templates for a static site, a Vite app and an Express API, install, build, publish and stop, and drafting with Pin 0's model. Every action is a ticket you confirm; installs, builds, publishing, deletes and anything the model drafted need your passphrase again.

## Set up

1. Create the dedicated account Calla runs as (never your own account, never root): see `addons/dogans/docs/INSTALL.md` (`useradd`, home mode 700, no sudo).
2. As that account: `python3 -m venv ~/venv && ~/venv/bin/pip install <pin0>/addons/dogans`, then `~/venv/bin/dogan doctor`.
3. Install the front door ([FRONT-DOOR.md](FRONT-DOOR.md)). It creates the handoff key that lets the Pin 0 page talk to Calla, and prints the config lines for both.
4. Restart Calla (`~/venv/bin/dogan serve`) and the Pin 0 page. **Build an app** now appears on the page after you sign in.

## One sign-in

The Pin 0 page signs every Build request with the handoff key (HMAC-SHA256 over a timestamp, a random nonce, the method, the path and the body hash). Calla accepts a signed request only within 30 seconds and only once, and only on loopback. When an action needs your passphrase again, the page checks **Pin 0's** passphrase (wrong tries count toward the sign-in lockout) and tells Calla it was re-confirmed. Calla's own sign-in stays for its command line and for recovery; it is not reachable through the page.

## From chat

Ask Pin 0 to build something ("build me a simple pong game") and it hands the request to Build instead of a chamber, with your words filled in. Nothing is created or run until you confirm. If Build is not set up, Pin 0 says so. Video and music prompts still go to the chambers.
