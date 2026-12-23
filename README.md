# Pin 0

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/pin0-banner-dark.svg"><img src="docs/assets/pin0-banner-light.svg" alt="Pin 0: free, open-source, secure vibe coding on your own machine and local domain" width="1280"></picture>

[Latest release](https://github.com/indicaindependent/pin0/releases/latest) . [Windows client](docs/WINDOWS-CLIENT.md) . [Install](docs/INSTALL.md) . [Front door](docs/FRONT-DOOR.md) . [Build](docs/BUILD.md) . [Known limits](docs/KNOWN-LIMITS.md)

**Free, open-source, secure vibe coding on your own machine and your own local domain.** Describe an app in plain words, and Pin 0 writes it with an AI model running on your own GPU, builds it, and publishes it at `https://<name>.apps.home.arpa`, with a padlock, for every PC you allow. There's no cloud API and no account, and after setup it needs no internet: the model runs locally, app dependencies come from an offline kit, and the names and certificates are served by your own machine.

- **Describe > Build it > Publish.** Three steps, one built-in app kit (Vite plus a tiny Node server), nothing to choose or configure.
- **Your own local domain.** One front door (Caddy) with Pin 0's own certificate authority, limited to `home.arpa` names, and a small DNS that answers only those names. No hosts files, no certificate warnings.
- **Safe by default.** Nothing runs until you confirm. App code runs in a separate account that can't touch your keys, and anything that deletes, overwrites, publishes or spends is held for your explicit yes.
- **Ask it anything, too.** A local assistant with six swappable expert chambers answers from sourced briefs.
- **Your PCs join in one step.** Windows PCs install [Pin 0 Connect](docs/WINDOWS-CLIENT.md); macOS and Linux use a script.

Pin 0 runs on one Linux machine with an NVIDIA GPU. Setup downloads the models, Caddy and the app kit once; after that, everything stays on your network.

## Build an app

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/pin0-three-steps-dark.svg"><img src="docs/assets/pin0-three-steps-light.svg" alt="Build an app in three steps: 1 Describe it, 2 Build it, 3 Publish" width="1280"></picture>

Pin 0 now ships its Build add-on: make, build and publish small web apps on your own machine from the Pin 0 page, with one sign-in and a confirm on every step. Ask in chat ("build me a simple pong game") and Pin 0 hands it to Build. Optional front door: one secure entrance with home-network names for Pin 0 and your apps. See [docs/BUILD.md](docs/BUILD.md) and [docs/FRONT-DOOR.md](docs/FRONT-DOOR.md).

## How it fits together

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/pin0-how-it-fits-dark.svg"><img src="docs/assets/pin0-how-it-fits-light.svg" alt="Your Windows PC connects once with Pin 0 Connect, then reaches the Pin 0 machine through one front door that serves the Pin 0 page, Build and your apps" width="1280"></picture>


## The assistant: six expert chambers

You type a message into the Pin 0 page. Pin 0 reads the clock, decides which chamber should answer (or none), and holds anything that asks to delete, overwrite, publish or spend until you confirm it.

```
message ──► chamber-edit refusal ──► action gate ──► date / small talk ──► router ──► one chamber
                                     (regex first,                         (embeddings
                                      model can only                        + label check)
                                      add a hold)
```

### The six example chambers

| # | Chamber | Kind | What it does |
|---|---|---|---|
| 01 | Lyric writing | create | Writes and edits lyrics |
| 02 | Music generation prompting | create | Writes prompts for AI music models |
| 03 | Video generation prompting | create | Writes prompts for AI video models |
| 04 | Hosting and deploy | advise | Prints sourced lines from its Cloudflare Workers brief |
| 05 | Git and GitHub basics | advise | Prints sourced lines from its git brief |
| 06 | Security before you ship | advise | Prints sourced lines from its security brief |

They are **examples**. Swap any of them for your own in [docs/ADD-A-CHAMBER.md](docs/ADD-A-CHAMBER.md).

### Swap the six (chamber packs)
Chambers come as packs, six to a magazine. Two magazines ship with Pin 0: `original-six` and `gunslinger-six` (a software team: architect, designer, full-stack engineer, reverse engineering and interoperability, QA and performance, security and release).
```bash
python3 scripts/assemble.py install magazines/gunslinger-six --name gunslinger-six
python3 scripts/assemble.py selftest gunslinger-six      # its own test prompts, on your router
python3 scripts/assemble.py switch gunslinger-six        # then restart the page; undo with: rollback
```
Details and the pack format: [docs/CHAMBER-PACKS.md](docs/CHAMBER-PACKS.md).


## What you need

- Linux (tested on Ubuntu 26.04 LTS)
- An NVIDIA GPU with 12 GB VRAM or more (tested on an RTX 5070 12 GB, driver 595, CUDA 13.2)
- About 13 GB of disk for the models, plus a llama.cpp build
- Python 3 (tested on 3.14). The standard library only; no pip installs

## Quick start

```bash
git clone https://github.com/indicaindependent/pin0.git && cd pin0
bash scripts/install.sh        # builds llama.cpp, downloads and verifies both models
bash scripts/make-cert.sh      # self-signed TLS cert for the page
python3 web/setpass.py         # choose the page passphrase (stored as a hash only)
bash scripts/start.sh          # serves https://127.0.0.1:8480
```

Full steps: [docs/INSTALL.md](docs/INSTALL.md) and [docs/RUN.md](docs/RUN.md).

## Connect your Windows PC

Pin 0 runs on one Linux machine. Each Windows 10 or 11 PC you allow connects to it once, with **Pin 0 Connect**:

1. Download `Pin0-Connect-1.5.3.1.msi` from the [latest release](https://github.com/indicaindependent/pin0/releases/latest) and install it.
2. Start menu > **Pin 0** > **Connect this PC to Pin 0**. Type the Pin 0 machine's address and the first 16 characters of the fingerprint `install.sh` printed there.

That's it: Pin 0 opens at `https://pin0.home.arpa` with a padlock, and every app you publish opens at `https://<name>.apps.home.arpa`. No hosts file, no certificate wizard. Details and undo: [docs/WINDOWS-CLIENT.md](docs/WINDOWS-CLIENT.md).

## Docs

- [WINDOWS CLIENT](docs/WINDOWS-CLIENT.md): Pin 0 Connect, the one-time installer for each Windows PC
- [INSTALL](docs/INSTALL.md): build, models, first run
- [RUN](docs/RUN.md): start, stop, settings, reaching it from another computer on your network
- [BUILD](docs/BUILD.md): the Build add-on, its two accounts and the one sudo rule
- [FRONT DOOR](docs/FRONT-DOOR.md): one HTTPS address on your network, the two PC steps, switching and rollback
- [HOW IT WORKS](docs/HOW-IT-WORKS.md): the firing order, the gate, extract mode, repeatability
- [ADD A CHAMBER](docs/ADD-A-CHAMBER.md): write a brief, pin it, test it
- [TESTING](docs/TESTING.md): the 167-message regression set and the sealed blind sets
- [KNOWN LIMITS](docs/KNOWN-LIMITS.md): what it still gets wrong, measured
- [SECURITY](SECURITY.md): keep it local; how to report a problem

## Status

Current release: [1.5.3](https://github.com/indicaindependent/pin0/releases/tag/v1.5.3): Build makes the actual app you describe (games, 3D, charts, physics, sound, saved data and live chat libraries bundled offline, one confirm to build and publish, a Change it box), and every page now has one top bar with Back and Forward, Mount model, and Check status and reset for a busy graphics card, and My Apps lists every app you built and opens each one in a new tab.

v1.0.0 is the build that was promoted after blind testing (host v0.13.8). On its sealed tests it held 10 of 10 risky requests, wrongly held 6 of 14 harmless ones (questions that mention a risky action), and answered 13 of 14 chamber questions correctly. The numbers and the misses are in [docs/KNOWN-LIMITS.md](docs/KNOWN-LIMITS.md).

## License

Apache-2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE). The models are downloaded from their own pages under their own licences (gpt-oss: Apache-2.0; EmbeddingGemma: Gemma Terms of Use) and are not part of this repo.
