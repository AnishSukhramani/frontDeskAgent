import json
import logging
import os
import secrets
import threading
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from livekit import api

logger = logging.getLogger(__name__)
PAGE = Path(__file__).resolve().parent / "web" / "index.html"
PORT = 8080


def start_local_client() -> None:
    try:
        server = ThreadingHTTPServer(("0.0.0.0", PORT), LocalClientHandler)
    except OSError as exc:
        logger.error("local call page failed to bind: %s", type(exc).__name__)
        return
    threading.Thread(target=server.serve_forever, name="local-client", daemon=True).start()
    logger.info("local call page at http://127.0.0.1:%s", PORT)


class LocalClientHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path.split("?", 1)[0] != "/":
            self._send(404, b"Not found", "text/plain; charset=utf-8")
            return
        if not PAGE.is_file():
            self._send(500, b"Call page is missing", "text/plain; charset=utf-8")
            return
        self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")

    def do_POST(self) -> None:
        if self.path.split("?", 1)[0] != "/session":
            self._send(404, b"Not found", "text/plain; charset=utf-8")
            return
        try:
            payload = json.dumps(_session()).encode()
        except RuntimeError:
            payload = json.dumps({"error": "LiveKit is not configured"}).encode()
            self._send(503, payload, "application/json")
            return
        self._send(200, payload, "application/json")

    def log_message(self, format: str, *args: object) -> None:
        logger.info("local call page %s", args[0] if args else "")

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


def _session() -> dict[str, str]:
    url = os.environ.get("LIVEKIT_URL", "").strip()
    api_key = os.environ.get("LIVEKIT_API_KEY", "").strip()
    api_secret = os.environ.get("LIVEKIT_API_SECRET", "").strip()
    if not url.startswith("ws") or not api_key or not api_secret or "changeme" in api_key.casefold():
        raise RuntimeError("missing livekit configuration")
    room = "frontdesk-" + secrets.token_hex(3)
    identity = "caller-" + secrets.token_hex(3)
    return {
        "url": url,
        "room": room,
        "token": _token(api_key, api_secret, room, identity),
    }


def _token(api_key: str, api_secret: str, room: str, identity: str) -> str:
    grants = api.VideoGrants(room_join=True, room=room)
    return (
        api.AccessToken(api_key, api_secret)
        .with_identity(identity)
        .with_name("Caller")
        .with_grants(grants)
        .with_ttl(timedelta(hours=1))
        .to_jwt()
    )
