# Run

`bash scripts/start.sh` serves the page. Stop it with `Ctrl+C` in the same terminal: that also stops the model servers it started. If you run it in the background and kill the Python process instead, the llama-server processes it started keep running; stop them too (`pkill -f llama-server`, or by PID). The models start on the first message and unload after `PIN0_IDLE_SECS` (default 900 s) without use, which frees the GPU.

## Settings (environment variables)
| Variable | Default | Meaning |
|---|---|---|
| `PIN0_BIND` | `127.0.0.1` | Address the page listens on |
| `PIN0_PORT` | `8480` | Port |
| `PIN0_ALLOW` | `127.0.0.1` | Comma-separated client IPs allowed to connect. Everyone else gets refused |
| `PIN0_IDLE_SECS` | `900` | Unload the models after this many idle seconds |
| `PIN0_MIN_FREE_MIB` | `11222` | Refuse to load models when free VRAM is below this |
| `PIN0_WATCH` | `20` | Seconds between idle checks |
| `PIN0_DIR` | repo root | Where models, harness and logs live |
| `PIN0_WEB_DIR` | `$PIN0_DIR/web` | Where the page keeps its secret, TLS and logs |
| `PIN0_LLAMA_SERVER` | `src/llama.cpp/build/bin/llama-server` | Path to llama-server |

## Use it from another computer on your home network
Bind to the server's LAN address and allow only your computer:
```bash
PIN0_BIND=<server LAN IP> PIN0_ALLOW=<your computer's IP> bash scripts/start.sh
```
Then open `https://<server LAN IP>:8480` on that computer. Keep a firewall rule that only lets that computer reach the port. Never expose it to the internet ([SECURITY.md](../SECURITY.md)).

## Change the passphrase
`python3 web/setpass.py` again. Every open session is logged out.

## Sharing the GPU
If another app on the box uses the GPU, Pin 0 refuses to load rather than push it out, and shows "GPU busy". It also checks a local ComfyUI queue on port 8188 and unloads itself while ComfyUI is working.

## Troubleshooting
- **"Connection reset" or "This site can't be reached" in the browser:** type the address with `https://` in front, for example `https://<server LAN IP>:8480`. The page only speaks HTTPS, so a plain `http://` address, or one with no scheme, gets its connection dropped.
- **A certificate warning:** expected. The certificate is self-signed by `scripts/make-cert.sh`. Accept it once on the computer you use.
- **`{"error":"forbidden"}` (HTTP 403):** your computer's IP is not in `PIN0_ALLOW`. The page logs each refusal as `refused_ip` with the address it saw.
