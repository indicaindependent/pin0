# Security

These Dogans run code on purpose, so the boundaries matter: one sandbox folder, an allow-listed set of tools with no shell, every action a ticket you confirm, the passphrase again for installs, publishing, consoles and deletes, and an audit log.

The sandbox is a dedicated unprivileged account (`dogan`) and its folder, not a container. Anything you confirm runs with that account's rights, so it must own nothing else: `dogan` refuses to run as root or as an account with SSH keys, and the page refuses a network address without TLS. Building, installing, publishing, deletes and any file the model drafted (or any change to package.json, a config file or server.js) need the passphrase again. Wrong passphrases count toward the sign-in lockout. A published app that listens anywhere but the configured address is stopped.

Report a vulnerability privately from this repository's Security tab ("Report a vulnerability"). Supported: the latest release.

Build account (0.2.0): with `run_as` set, every build command and published app runs as that second account through the root-owned runner from Pin 0's front door install, so build code cannot read the handoff key or Calla's config.

Signed handoff (0.2.0): when `handoff_key` is set, a request signed by the Pin 0 page counts as signed in. The key must be readable only by the page's account and the `dogan` account. Signatures are valid for 30 seconds and once only, and Calla must stay on loopback.

What the account check covers: `dogan` refuses to run as root or as an account whose `~/.ssh` holds keys. It does not check sudo rights, so never give the `dogan` account sudo (the install steps don't).
