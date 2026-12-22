import json, os
from pathlib import Path

CONF_DIR = Path(os.environ.get("DOGANS_CONF", Path.home() / ".config" / "pin0-dogans"))
DEFAULTS = {
    "sandbox": str(Path.home() / "pin0-dogans"),
    "bind": "127.0.0.1", "port": 8481, "allow": ["127.0.0.1"],
    "tls_cert": None, "tls_key": None,
    "model_url": "http://127.0.0.1:8080/v1/chat/completions",
    "publish_bind": "127.0.0.1", "publish_ports": [8490, 8499],
    "handoff_key": None, "routes_file": None, "run_as": None, "frontdoor_conf": "/etc/pin0/frontdoor.json", "runner": "/usr/local/libexec/pin0-run",
    "ticket_ttl_s": 600, "cmd_timeout_s": 900,
}

def load():
    c = dict(DEFAULTS)
    p = CONF_DIR / "config.json"
    if p.exists():
        c.update(json.loads(p.read_text()))
    c["sandbox"] = str(Path(c["sandbox"]).expanduser().resolve())
    return c

def save(c):
    CONF_DIR.mkdir(parents=True, exist_ok=True)
    p = CONF_DIR / "config.json"
    p.write_text(json.dumps(c, indent=1))
    os.chmod(p, 0o600)
