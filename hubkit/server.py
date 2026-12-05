"""
Local web server for the hub.

Plain `python -m http.server` isn't enough: programs that call input() need
the page to be cross-origin isolated, which takes two response headers. This
server also disables caching (edits to projects show up immediately) and
rebuilds projects.json on every request for it, so newly cloned projects and
roster edits appear on refresh.
"""
from __future__ import annotations

import functools
import http.server
import json
import socket
import threading
import webbrowser

from . import paths
from .manifest import write_manifest

ISOLATION_HEADERS = {
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Embedder-Policy": "require-corp",
    "Cross-Origin-Resource-Policy": "cross-origin",   # lets other sites embed the board
}

_manifest_lock = threading.Lock()


class HubRequestHandler(http.server.SimpleHTTPRequestHandler):
    # Windows' registry sometimes maps .js to text/plain, which breaks ES modules.
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".js": "text/javascript; charset=utf-8",
        ".mjs": "text/javascript; charset=utf-8",
        ".css": "text/css; charset=utf-8",
        ".html": "text/html; charset=utf-8",
        ".json": "application/json; charset=utf-8",
        ".svg": "image/svg+xml",
        ".wasm": "application/wasm",
        ".py": "text/plain; charset=utf-8",
        ".md": "text/plain; charset=utf-8",
        ".txt": "text/plain; charset=utf-8",
        ".csv": "text/plain; charset=utf-8",
    }

    def end_headers(self):
        for name, value in ISOLATION_HEADERS.items():
            self.send_header(name, value)
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_GET(self):
        if self.path.split("?", 1)[0] == "/projects.json":
            self._send_manifest()
        else:
            super().do_GET()

    def _send_manifest(self):
        try:
            with _manifest_lock:
                body = json.dumps(write_manifest(), ensure_ascii=False).encode("utf-8")
        except Exception as err:  # noqa: BLE001 - show the problem in the page
            self.send_error(500, "Couldn't build projects.json: %s" % err)
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass        # the browser navigated away mid-response

    def log_request(self, code="-", size="-"):
        try:
            if int(getattr(code, "value", code)) < 400:      # only log failures
                return
        except (TypeError, ValueError):
            pass
        super().log_request(code, size)


def _free_port(host: str, preferred: int) -> int:
    for port in range(preferred, preferred + 50):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind((host, port))
                return port
            except OSError:
                continue
    raise SystemExit("No free port found near %d" % preferred)


def serve(host: str = "127.0.0.1", port: int = 8000, open_browser: bool = True) -> None:
    port = _free_port(host, port)
    handler = functools.partial(HubRequestHandler, directory=paths.ROOT)
    server = http.server.ThreadingHTTPServer((host, port), handler)
    url = "http://localhost:%d/" % port
    print("\nProject hub running at %s  (Ctrl+C to stop)" % url)
    if open_browser:
        threading.Timer(0.6, webbrowser.open, [url]).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
