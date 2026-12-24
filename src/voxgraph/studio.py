"""Local studio: stdlib ThreadingHTTPServer and dark-mode SPA."""

from __future__ import annotations

import json
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from typing import Any
from urllib.parse import urlparse

from voxgraph import __version__
from voxgraph.data import DatasetError
from voxgraph.modes import MODES
from voxgraph.options import RenderOptions, cli_command, validate_options
from voxgraph.presets import PRESET_IDS, list_presets
from voxgraph.render import preview_png_bytes
from voxgraph.themes import THEME_IDS


def _static_html() -> bytes:
    resource = files("voxgraph").joinpath("studio_static", "index.html")
    return resource.read_bytes()


def options_from_payload(payload: dict[str, Any]) -> RenderOptions:
    options = RenderOptions()
    mapping = {
        "preset": "preset",
        "data": "data",
        "mode": "mode",
        "theme": "theme",
        "aspect": "aspect",
        "top_n": "top_n",
        "topN": "top_n",
        "fps": "fps",
        "duration": "duration",
        "font_scale": "font_scale",
        "fontScale": "font_scale",
        "grain": "grain",
        "year": "year",
        "output": "output",
        "width": "width",
        "height": "height",
    }
    for key, field in mapping.items():
        if key in payload and payload[key] is not None:
            setattr(options, field, payload[key])
    if options.data:
        options.preset = payload.get("preset")
    if "top_n" in payload or "topN" in payload:
        options.top_n = int(options.top_n)
    if options.font_scale is not None:
        options.font_scale = float(options.font_scale)
    if options.grain is not None:
        options.grain = float(options.grain)
    if options.year is not None:
        options.year = float(options.year)
    # Studio previews stay interactive.
    options.width = int(payload.get("width") or (960 if options.aspect == "16:9" else 540))
    options.height = int(payload.get("height") or (540 if options.aspect == "16:9" else 960))
    return validate_options(options)


class StudioHandler(BaseHTTPRequestHandler):
    server_version = f"voxgraph-studio/{__version__}"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
        return

    def _send(self, code: int, body: bytes, content_type: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self._send(code, body, "application/json; charset=utf-8")

    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path in {"/", "/index.html"}:
            self._send(200, _static_html(), "text/html; charset=utf-8")
            return
        if path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        if path == "/api/health":
            self._json(200, {"ok": True, "version": __version__})
            return
        if path == "/api/meta":
            self._json(
                200,
                {
                    "version": __version__,
                    "presets": list_presets(),
                    "preset_ids": list(PRESET_IDS),
                    "modes": list(MODES),
                    "themes": list(THEME_IDS),
                    "aspects": ["16:9", "9:16"],
                },
            )
            return
        self._json(404, {"error": "not found"})

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(raw.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            self._json(400, {"error": "invalid JSON"})
            return
        if not isinstance(payload, dict):
            self._json(400, {"error": "JSON object required"})
            return
        try:
            options = options_from_payload(payload)
        except (DatasetError, ValueError, KeyError) as exc:
            self._json(400, {"error": str(exc)})
            return
        if path == "/api/cli":
            self._json(200, {"command": cli_command(options)})
            return
        if path == "/api/preview":
            try:
                png = preview_png_bytes(options, year=options.year)
            except (DatasetError, ValueError, KeyError) as exc:
                self._json(400, {"error": str(exc)})
                return
            self._send(200, png, "image/png")
            return
        self._json(404, {"error": "not found"})


def make_server(host: str = "127.0.0.1", port: int = 8773) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer((host, port), StudioHandler)
    server.daemon_threads = True
    return server


def serve_studio(host: str = "127.0.0.1", port: int = 8773, open_browser: bool = True) -> None:
    server = make_server(host, port)
    url = f"http://{host}:{server.server_address[1]}/"
    print(f"voxgraph studio  {url}")
    if open_browser:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nvoxgraph studio stopped")
    finally:
        server.server_close()
