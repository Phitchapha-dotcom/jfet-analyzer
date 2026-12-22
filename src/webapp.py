"""HTTP server for the Lab 06 FET Bias & Q-Point Analyzer web UI.

Run:
    python -m src.webapp
    python -m src.webapp --port 8080 --no-open

Routes:
    GET  /              -> web/index.html
    GET  /styles.css    -> web/styles.css
    GET  /app.js        -> web/app.js
    GET  /favicon.svg   -> web/favicon.svg
    GET  /api/cases     -> EE01-EE09 presets and metadata
    POST /api/analyze   -> JSON {device, bias, params} => analysis result
"""

from __future__ import annotations

import argparse
import json
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from src.fet_engine import (
    ParameterError,
    analyze,
    bias_metadata,
    device_metadata,
    list_cases,
)

WEB_DIR = Path(__file__).resolve().parent.parent / "web"

STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "application/javascript; charset=utf-8"),
    "/charts.js": ("charts.js", "application/javascript; charset=utf-8"),
    "/schematic.js": ("schematic.js", "application/javascript; charset=utf-8"),
    "/favicon.svg": ("favicon.svg", "image/svg+xml"),
}

MAX_BODY_BYTES = 100_000


class AnalyzerHandler(BaseHTTPRequestHandler):
    server_version = "FetAnalyzerLab06/1.0"

    def log_message(self, fmt, *args):  # keep console output focused
        if getattr(self.server, "verbose", False):
            super().log_message(fmt, *args)

    # -- helpers ---------------------------------------------------------
    def _send(self, status: int, body: bytes, content_type: str,
              extra_headers: dict | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if extra_headers:
            for key, value in extra_headers.items():
                self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8")

    def _serve_static(self, path: str) -> None:
        entry = STATIC_FILES.get(path)
        if not entry:
            self._json(404, {"ok": False, "error": "Not found"})
            return
        filename, content_type = entry
        file_path = WEB_DIR / filename
        try:
            body = file_path.read_bytes()
        except OSError:
            self._json(404, {"ok": False, "error": f"Missing static file: {filename}"})
            return
        self._send(200, body, content_type)

    # -- HTTP verbs ------------------------------------------------------
    def do_GET(self):  # noqa: N802
        path = urlparse(self.path).path
        if path == "/api/cases":
            self._json(200, {
                "ok": True,
                "cases": list_cases(),
                "devices": device_metadata(),
                "biases": bias_metadata(),
            })
            return
        if path == "/api/health":
            self._json(200, {"ok": True, "service": "fet-bias-analyzer-lab06"})
            return
        self._serve_static(path)

    def do_HEAD(self):  # noqa: N802
        self.do_GET()

    def do_POST(self):  # noqa: N802
        path = urlparse(self.path).path
        if path != "/api/analyze":
            self._json(404, {"ok": False, "error": "Not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._json(400, {"ok": False, "error": "Invalid Content-Length header"})
            return
        if length <= 0:
            self._json(400, {"ok": False, "error": "Request body is empty"})
            return
        if length > MAX_BODY_BYTES:
            self._json(413, {"ok": False, "error": "Request body too large"})
            return
        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            self._json(400, {"ok": False, "error": f"Invalid JSON body: {exc}"})
            return
        if not isinstance(payload, dict):
            self._json(400, {"ok": False, "error": "JSON body must be an object"})
            return
        device = payload.get("device")
        bias = payload.get("bias")
        params = payload.get("params")
        if not isinstance(device, str) or not isinstance(bias, str):
            self._json(400, {"ok": False, "error": "device and bias must be strings"})
            return
        if not isinstance(params, dict):
            self._json(400, {"ok": False, "error": "params must be an object"})
            return
        try:
            result = analyze(device, bias, params)
        except ParameterError as exc:
            self._json(400, {"ok": False, "error": str(exc)})
            return
        except Exception as exc:  # pragma: no cover - defensive
            self._json(500, {"ok": False, "error": f"Internal analysis error: {exc}"})
            return
        self._json(200, result)


class AnalyzerHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, server_address, handler=AnalyzerHandler, verbose: bool = False):
        super().__init__(server_address, handler)
        self.verbose = verbose


def create_server(host: str = "127.0.0.1", port: int = 8000,
                  verbose: bool = False) -> AnalyzerHTTPServer:
    """Create (but do not start) the HTTP server. port=0 picks a free port."""
    return AnalyzerHTTPServer((host, port), AnalyzerHandler, verbose=verbose)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Lab 06 FET Bias & Q-Point Analyzer web server"
    )
    parser.add_argument("--host", default="127.0.0.1", help="bind address (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="port (default: 8000)")
    parser.add_argument("--no-open", action="store_true", help="do not open a browser window")
    parser.add_argument("--verbose", action="store_true", help="log each HTTP request")
    args = parser.parse_args(argv)

    server = create_server(args.host, args.port, verbose=args.verbose)
    host, port = server.server_address[:2]
    display_host = "localhost" if host in ("127.0.0.1", "0.0.0.0") else host
    url = f"http://{display_host}:{port}/"
    print("Lab 06 - FET Bias & Q-Point Analyzer")
    print(f"Serving {WEB_DIR}")
    print(f"Open: {url}")
    print("Press Ctrl+C to stop.")

    if not args.no_open:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
