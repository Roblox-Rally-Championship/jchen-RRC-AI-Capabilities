"""File server for the RRC revamp kit (Python standard library only, no Blender needed).

Serves this kit folder to Roblox Studio at  http://127.0.0.1:8765/kit/<path>
and the old test-stage folder at          http://127.0.0.1:8765/rrc/<path>   (ROBLOXDEV\\rrc_stages, for the Preprod Init payload)
  GET  /kit/<path>               -> the file
  POST /kit/<path>               -> writes the body to the file (folders are created)
  POST /kit/<path>?append=1      -> appends the body
Run on the PC:  python fileserver.py      (or paste into Blender's Python console: exec(open(r"...\\fileserver.py").read()))
Studio reaches 127.0.0.1, not localhost; 127.0.0.1:8765 is already on the Studio MCP HTTP allowlist.
The server answers one request at a time: start several places a few seconds apart."""
import os, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs, unquote

KIT = os.path.dirname(os.path.abspath(__file__))
ROOTS = {"kit": KIT, "rrc": os.path.join(os.path.dirname(KIT), "rrc_stages")}


def _resolve(path):
    parts = unquote(urlparse(path).path).lstrip("/").split("/", 1)
    if len(parts) != 2 or parts[0] not in ROOTS: return None
    root = os.path.realpath(ROOTS[parts[0]]); full = os.path.realpath(os.path.join(root, parts[1]))
    return full if full.startswith(root + os.sep) else None


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def _send(self, code, body=b"", ctype="text/plain"):
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

    def do_GET(self):
        f = _resolve(self.path)
        if not f or not os.path.isfile(f): return self._send(404, b"not found")
        with open(f, "rb") as fh: self._send(200, fh.read(), "application/octet-stream")

    def do_POST(self):
        f = _resolve(self.path)
        if not f: return self._send(400, b"bad path")
        n = int(self.headers.get("Content-Length", 0)); body = self.rfile.read(n)
        os.makedirs(os.path.dirname(f), exist_ok=True)
        mode = "ab" if parse_qs(urlparse(self.path).query).get("append") == ["1"] else "wb"
        with open(f, mode) as fh: fh.write(body)
        self._send(200, b"ok")


def start(port=8765, background=False):
    srv = HTTPServer(("127.0.0.1", port), H)
    if background:
        threading.Thread(target=srv.serve_forever, daemon=True).start(); return srv
    print(f"RRC kit file server on http://127.0.0.1:{port}/kit/ -> {KIT}"); srv.serve_forever()


if __name__ == "__main__":
    start()
else:
    try:
        import bpy  # noqa: F401  (inside Blender: run in the background so Blender stays usable)
        _srv = start(background=True); print("RRC kit file server running in Blender on 127.0.0.1:8765")
    except ImportError:
        pass
