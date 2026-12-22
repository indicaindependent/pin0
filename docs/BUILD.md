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

## The build account (with Pin 0's front door)

When Pin 0's `scripts/frontdoor/install.sh` sets up the Build add-on, it creates a second account, `dogan-run`. Every build command (npm, npx, node, the sandbox Python) and every published app runs as `dogan-run`, and every file Calla saves into a project is written by it too. `dogan-run` can work only inside the sandbox's `projects/` folder. It cannot read the handoff key, Calla's home folder or Calla's config, so code that a build runs cannot sign requests to Calla or change Calla itself. It has no sudo.

The install adds one sudoers line, `dogan ALL=(dogan-run) NOPASSWD: /usr/local/libexec/pin0-run`. It lets Calla start the root-owned runner as the less privileged `dogan-run` account, and nothing else; no account gets root. In Calla's config this is `"run_as": "dogan-run"` and `"runner": "/usr/local/libexec/pin0-run"`. Without them (standalone Dogans) everything runs as `dogan`, as in 0.1.0.

Check it on the machine: `sudo scripts/frontdoor/check-box.sh` (it also runs a 200-write race test against the shared projects folder).

Before Calla's first start, run `dogan setpass` as the Build account: Calla 0.2.0 still needs its own passphrase (for its command line and for recovery) and exits with "Run dogan setpass first." without one. Test or side copies need their own throwaway passphrase.

## Three steps

1. **Describe it.** One box, for example "a ping pong game". Pin 0 drafts the files into the built-in kit (Vite plus a tiny Node server; no template to choose). The name is made from your description; you can change it.
2. **Build it.** One confirm with your passphrase: Build writes the files, installs the kit's dependencies offline from the pinned cache (`pin0-kit-cache-*.tgz`, checked against `KIT-CACHE.sha256` at install), builds, and checks the page answers 200.
3. **Publish.** One confirm: the app goes live at `https://<name>.apps.home.arpa`, with a working padlock on every connected PC, and Build shows an Open button.

The kit decides on its own whether the app has a server part: if the draft includes `api.js`, requests to `/api/*` go to it. Drafts may only write `index.html`, `api.js`, `src/` and `public/`.

