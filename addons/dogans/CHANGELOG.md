# Changelog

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
