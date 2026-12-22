"""Node.js LTS in user space: the official tarball, checked against the official SHASUMS256.txt."""
import hashlib, json, platform, shutil, tarfile, urllib.request
from pathlib import Path

DIST = "https://nodejs.org/dist/"

def safe_extract(tarpath, dest):
    """Extract with tarfile's "data" filter only. It refuses absolute paths and any member or link that would land
    outside dest, so relative links inside the tree (Node ships bin/npm -> ../lib/...) are fine. No filter, no extract."""
    if not hasattr(tarfile, "data_filter"):
        raise RuntimeError("this Python lacks safe tar extraction; use 3.10.12+, 3.11.4+ or 3.12+")
    with tarfile.open(tarpath) as t:
        for m in t.getmembers():
            if m.name.startswith("/") or ".." in Path(m.name).parts:
                raise RuntimeError("unsafe path in tarball")
        try:
            t.extractall(dest, filter="data")
        except tarfile.FilterError as e:
            raise RuntimeError("unsafe link in tarball: %s" % e)

def _arch():
    m = platform.machine().lower()
    return {"x86_64": "x64", "amd64": "x64", "aarch64": "arm64", "arm64": "arm64"}.get(m)

def latest_lts(index=None):
    index = index or json.loads(urllib.request.urlopen(DIST + "index.json", timeout=30).read())
    for r in index:
        if r.get("lts"):
            return r["version"]
    raise RuntimeError("no LTS release in the Node.js index")

def install(sandbox, version=None, opener=urllib.request.urlopen):
    arch = _arch()
    if not arch or platform.system() != "Linux":
        raise RuntimeError("only Linux x64/arm64 is supported")
    version = version or latest_lts()
    name = "node-%s-linux-%s.tar.xz" % (version, arch)
    sums = opener(DIST + version + "/SHASUMS256.txt", timeout=30).read().decode()
    want = next((l.split()[0] for l in sums.splitlines() if l.endswith("  " + name)), None)
    if not want:
        raise RuntimeError("tarball not listed in SHASUMS256.txt")
    data = opener(DIST + version + "/" + name, timeout=300).read()
    got = hashlib.sha256(data).hexdigest()
    if got != want:
        raise RuntimeError("sha256 mismatch: got %s want %s" % (got, want))
    tc = Path(sandbox.root) / "toolchain"
    tmp = tc / ("_" + name)
    tmp.write_bytes(data)
    dest = tc / "node"
    if dest.exists():
        shutil.rmtree(dest)
    try:
        safe_extract(tmp, tc)
    except RuntimeError:
        tmp.unlink(); raise
    (tc / name[:-7]).rename(dest)
    tmp.unlink()
    sandbox.log(action="node_install", version=version, sha256=got)
    return version, got
