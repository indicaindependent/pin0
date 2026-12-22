"""Static file server for a published Calla site: allow-listed, no directory listing, no writes."""
import argparse, functools
from pathlib import Path
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

class H(SimpleHTTPRequestHandler):
    allow = ()
    def list_directory(self, path):
        self.send_error(404); return None
    def do_GET(self):
        if self.client_address[0] not in self.allow:
            self.send_error(403); return
        super().do_GET()
    def do_HEAD(self):
        if self.client_address[0] not in self.allow:
            self.send_error(403); return
        super().do_HEAD()
    def translate_path(self, path):
        p = Path(super().translate_path(path)).resolve()
        root = Path(self.directory).resolve()
        return str(p) if (p == root or root in p.parents) else str(root / "__refused__")
    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

def main():
    a = argparse.ArgumentParser()
    a.add_argument("--root"); a.add_argument("--bind"); a.add_argument("--port", type=int); a.add_argument("--allow")
    o = a.parse_args()
    H.allow = tuple(x for x in o.allow.split(",") if x)
    ThreadingHTTPServer((o.bind, o.port), functools.partial(H, directory=o.root)).serve_forever()

if __name__ == "__main__":
    main()
