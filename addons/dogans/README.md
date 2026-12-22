# Pin 0 Dogans

> Dogans now also ships inside [Pin 0](https://github.com/indicaindependent/pin0) 1.3.0 as its **Build an app** panel, with one sign-in. This repository stays the standalone package.

Add-ons for [Pin 0](https://github.com/indicaindependent/pin0), the private local assistant. A **Dogan** is an add-on you install on the same machine. This package ships one:

- **Calla** builds real web apps on your machine and publishes them locally. It puts Node.js and npm in its own folder (the official tarball, checked against the official SHA-256 list), creates projects from templates (a static site, a Vite app, an Express API), installs, builds and serves them on a port only your allow-listed computers can reach. It can also ask Pin 0's local model to draft the files.

Pin 0 itself never runs actions. These Dogans do, so they're off until you install them, and **every action waits for your click**. The model can only propose. Installing packages, building, publishing or deleting a project also asks for your passphrase again.

```
you ─► Calla page or `dogan` ─► ticket ─► you confirm ─► sandbox runs it ─► audit log
             ▲
 Pin 0's model drafts files ─┘ (a proposal, never its own yes)
```

## Install
Needs Linux (x64 or arm64) and Python 3.10 or newer.
```sh
pip install git+https://github.com/indicaindependent/pin0-dogans
dogan setpass          # 12+ characters
dogan doctor           # checks the account, the sandbox and the settings
dogan serve            # the Calla page, on 127.0.0.1:8481 by default
```
Settings live in `~/.config/pin0-dogans/config.json` (see [docs/INSTALL.md](docs/INSTALL.md)): the sandbox folder, the page address and allow-list, TLS files (reuse Pin 0's), the local model address, and the publish port range.

## Command line
`dogan node-install`, `dogan new NAME static|vite|express`, `dogan install|build|publish|stop|delete NAME`, `dogan list`. Each one prints what it will do and waits for you to type `yes`.

## What stays true
- One sandbox folder: commands are an allow-list (`node`, `npm`, `npx`, `python`), run without a shell, with a minimal environment and a time limit. File writes can't leave the project folder.
- Published sites serve files only (no directory listing) and answer only allow-listed addresses. Express apps bind to the configured address.
- The page is same-origin only, with a strict Content-Security-Policy and no inline script. Sign-in locks out after 5 failures for 10 minutes.
- Everything that runs goes to `logs/audit.jsonl` in the sandbox.

Run it as an ordinary user, never as root. See [SECURITY.md](SECURITY.md), [CLAIMS.md](CLAIMS.md) and [CHANGELOG.md](CHANGELOG.md). Licence Apache-2.0. Names: [ATTRIBUTION.md](ATTRIBUTION.md).
