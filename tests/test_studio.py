from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request

from voxgraph.studio import make_server


def _start():
    server = make_server("127.0.0.1", 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    return server, f"http://{host}:{port}"


def test_studio_get_root_and_meta() -> None:
    server, base = _start()
    try:
        with urllib.request.urlopen(base + "/", timeout=10) as resp:
            html = resp.read().decode("utf-8")
            assert resp.status == 200
            assert "VOXGRAPH STUDIO" in html
            assert "Copy CLI Command" in html
        with urllib.request.urlopen(base + "/api/meta", timeout=10) as resp:
            meta = json.loads(resp.read().decode("utf-8"))
            assert "empires-area" in meta["preset_ids"]
            assert "bar-race" in meta["modes"]
        with urllib.request.urlopen(base + "/api/health", timeout=10) as resp:
            health = json.loads(resp.read().decode("utf-8"))
            assert health["ok"] is True
    finally:
        server.shutdown()
        server.server_close()


def test_studio_preview_png() -> None:
    server, base = _start()
    try:
        payload = json.dumps(
            {
                "preset": "empires-area",
                "mode": "bar-race",
                "theme": "parchment-atlas",
                "aspect": "16:9",
                "year": 1914,
                "top_n": 6,
                "font_scale": 1.0,
                "grain": 0.08,
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            base + "/api/preview",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read()
            assert resp.status == 200
            assert resp.headers.get_content_type() == "image/png"
            assert body.startswith(b"\x89PNG")
            assert len(body) > 1000
    finally:
        server.shutdown()
        server.server_close()


def test_studio_preview_rejects_bad_mode() -> None:
    server, base = _start()
    try:
        payload = json.dumps({"preset": "empires-area", "mode": "spin"}).encode("utf-8")
        req = urllib.request.Request(
            base + "/api/preview",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            urllib.request.urlopen(req, timeout=10)
            raise AssertionError("expected HTTP 400")
        except urllib.error.HTTPError as exc:
            assert exc.code == 400
    finally:
        server.shutdown()
        server.server_close()
