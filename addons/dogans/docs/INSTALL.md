# Install and settings

1. Create a dedicated, unprivileged account and use it only for Dogans. Never run Dogans as your own desktop user, as root, or on a machine that holds keys you can't afford to expose:
```sh
sudo useradd -m -s /bin/bash dogan        # not in sudo/wheel
sudo chmod 700 /home/dogan
sudo -iu dogan
python3 -m venv ~/venv && ~/venv/bin/pip install git+https://github.com/indicaindependent/pin0-dogans
```
Everything you confirm runs with this account's rights, which is why it must own nothing else. `dogan` refuses to run as root or as an account with SSH keys.
2. As `dogan`: `~/venv/bin/dogan setpass`, then `~/venv/bin/dogan doctor`. Fix anything marked WARN.
3. Optional settings in `~/.config/pin0-dogans/config.json` (only the keys you change):
```json
{
  "sandbox": "~/pin0-dogans",
  "bind": "127.0.0.1", "port": 8481, "allow": ["127.0.0.1"],
  "tls_cert": "/path/to/pin0/web/tls/cert.pem", "tls_key": "/path/to/pin0/web/tls/key.pem",
  "model_url": "http://127.0.0.1:<PIN0_VOICE_PORT>/v1/chat/completions",
  "publish_bind": "127.0.0.1", "publish_ports": [8490, 8499]
}
```
To use the page from another computer on your network, set `bind` to the machine's LAN address, put that computer's address in `allow`, set `tls_cert` and `tls_key` (Pin 0's certificate works; copy it somewhere the `dogan` account can read), and allow the port in your firewall for that address only. `dogan serve` refuses any non-loopback address without TLS.
4. `dogan node-install` (or the button on the page) puts Node.js LTS in the sandbox.
5. `dogan serve`.


Remove: `sudo userdel -r dogan` removes the account, its sandbox and settings.

## The build account (with Pin 0's front door)

When Pin 0's `scripts/frontdoor/install.sh` sets up the Build add-on, it creates a second account, `dogan-run`. Every build command (npm, npx, node, the sandbox Python) and every published app runs as `dogan-run`, and every file Calla saves into a project is written by it too. `dogan-run` can work only inside the sandbox's `projects/` folder. It cannot read the handoff key, Calla's home folder or Calla's config, so code that a build runs cannot sign requests to Calla or change Calla itself. It has no sudo.

The install adds one sudoers line, `dogan ALL=(dogan-run) NOPASSWD: /usr/local/libexec/pin0-run`. It lets Calla start the root-owned runner as the less privileged `dogan-run` account, and nothing else; no account gets root. In Calla's config this is `"run_as": "dogan-run"` and `"runner": "/usr/local/libexec/pin0-run"`. Without them (standalone Dogans) everything runs as `dogan`, as in 0.1.0.
