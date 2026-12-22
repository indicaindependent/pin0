# Changelog

## 0.4.0 "Real apps"
- **Drafts are real apps, not a starter page.** Pin 0's model gets a full builder brief and writes the whole app (up to 16 files) in a code-safe FILE-block format; the older JSON form still parses. A model with a small context steps down 12000 > 6000 > 3000 tokens instead of failing, and an unreachable model is reported plainly.
- **A library shelf, installed offline:** Phaser 3.90 (2D games), three.js 0.180 with its addons (3D), Matter.js (physics), Chart.js, d3, Howler (sound), marked + DOMPurify (markdown), canvas-confetti, and ws. All pinned in the kit and installed with `npm ci --offline` from the 1.5.0 kit cache.
- **Saved data and live apps:** `api.js` gets `ctx.store` (JSON that survives restarts), `ctx.readBody` and `ctx.json`; exporting `socket(ws, req, ctx)` turns on WebSockets at `/ws` with `ctx.broadcast` (chat, multiplayer).
- **Two steps:** Describe it, then one passphrase confirm installs, builds, smoke-checks and publishes (or restarts the live app). If the build fails, the error goes back to the model once for a fix; a second failure stops with nothing published.
- **Change it:** every app has a box to tell Pin 0 what to change. The model sees the app's current files, the change comes back for your OK, and one confirm puts it live at the same address with its saved data.
- Older static, vite or express projects move onto the kit the first time you change them.

## 0.3.0
- **One built-in kit** replaces the static, vite and express templates in Build: Vite plus a tiny Node server (`server.js` serves the build and, only if `api.js` exists, `/api/*`). Its dependencies install with `npm ci --offline` from a pinned, hash-checked cache; nothing is fetched at build time.
- **Three steps**: describe it (the model drafts kit files, name made from the description), build it (one passphrase confirm: write, offline install, build, smoke check that the page answers 200), publish.
- Drafts may only write `index.html`, `api.js`, `src/` and `public/`; package.json and config files are refused.
- After publishing behind Pin 0's front door, Build shows the address; no hosts line any more (Pin 0 1.4.0 answers home.arpa names itself).
## 0.2.0
- **Fix: Install Node.js works.** The official Node.js archive ships relative links (`bin/npm -> ../lib/...`); an extra check in 0.1.0 refused them, so the install could never finish. Extraction now relies on Python's `data` filter, which refuses absolute paths and links that leave the folder; on a Python without that filter nothing is extracted.
- **Signed handoff from the Pin 0 page** (`handoff_key` in config): the page can drive Calla with one Pin 0 sign-in. Each call is HMAC-SHA256 signed over a timestamp, a nonce, the method, the path and the body hash; Calla accepts it within 30 seconds, once. Strong actions need the page to re-check its own passphrase.
- **Published apps list** (`routes_file` in config): Calla writes `{name: port}` for live apps, for Pin 0's optional front door.
- **Build account** (`run_as`, `runner` in config): with Pin 0's front door, builds, apps and project writes run as `dogan-run`, which cannot read the handoff key or Calla's files. See docs/INSTALL.md.
- After publishing behind the front door, Build shows the app's address and the exact hosts line, with a copy button.
- Calla now also ships inside Pin 0 1.3.0 (`addons/dogans/`).

## 0.1.0 (unreleased)
First version. Calla: Node.js LTS in user space (official tarball, SHA-256 checked), static, Vite and Express templates, install, build, local publish and stop, drafting with Pin 0's local model. The ticket gate, passphrase re-check, sandbox and audit log. `dogan` command line and the Calla page. Runs only as a dedicated account (refuses root or SSH keys); TLS required off loopback; build and model-drafted or risky file changes need the passphrase; drafted files listed with size and SHA-256; the doctor probes the screen.
