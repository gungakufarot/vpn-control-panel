#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import socket
import sys
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socketserver import ThreadingMixIn, UnixStreamServer


BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
RELAY_TOKEN = os.environ.get("TELEGRAM_RELAY_TOKEN", "")
BIND = os.environ.get("TELEGRAM_RELAY_BIND", "127.0.0.1")
PORT = int(os.environ.get("TELEGRAM_RELAY_PORT", "18765"))
SOCKET_PATH = os.environ.get("TELEGRAM_RELAY_SOCKET", "")


class ThreadingUnixHTTPServer(ThreadingMixIn, UnixStreamServer):
    daemon_threads = True
    allow_reuse_address = True


class Handler(BaseHTTPRequestHandler):
    def log_message(self, _format: str, *_args: object) -> None:
        return

    def _json(self, status: int, body: dict[str, object]) -> None:
        data = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        if self.path != "/health":
            self._json(404, {"status": "not_found"})
            return
        self._json(200, {"status": "ok", "telegram_configured": bool(BOT_TOKEN and CHAT_ID)})

    def do_POST(self) -> None:
        if self.path != "/send":
            self._json(404, {"status": "not_found"})
            return
        if RELAY_TOKEN and self.headers.get("X-Telegram-Relay-Token") != RELAY_TOKEN:
            self._json(403, {"status": "forbidden"})
            return
        if not BOT_TOKEN or not CHAT_ID:
            self._json(400, {"status": "telegram_not_configured"})
            return
        try:
            length = int(self.headers.get("Content-Length") or "0")
            payload = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
            text = str(payload.get("text") or "").strip()
        except (ValueError, json.JSONDecodeError):
            self._json(400, {"status": "invalid_json"})
            return
        if not text:
            self._json(400, {"status": "text_required"})
            return
        body = json.dumps({"chat_id": CHAT_ID, "text": text, "disable_web_page_preview": True}).encode("utf-8")
        request = urllib.request.Request(
            f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                ok = 200 <= response.status < 300
        except urllib.error.URLError:
            self._json(502, {"status": "telegram_send_failed"})
            return
        self._json(200 if ok else 502, {"status": "sent" if ok else "telegram_send_failed"})


def _healthcheck_socket(path: str) -> None:
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        client.settimeout(5)
        client.connect(path)
        client.sendall(b"GET /health HTTP/1.1\r\nHost: telegram-relay\r\nConnection: close\r\n\r\n")
        status_line = client.recv(128).splitlines()[0]
    if b" 200 " not in status_line:
        raise SystemExit(1)


def healthcheck() -> None:
    if SOCKET_PATH:
        _healthcheck_socket(SOCKET_PATH)
        return
    urllib.request.urlopen(f"http://{BIND}:{PORT}/health", timeout=5).read()


def serve_socket(path: str) -> None:
    socket_file = Path(path)
    socket_file.parent.mkdir(parents=True, exist_ok=True)
    try:
        socket_file.unlink()
    except FileNotFoundError:
        pass
    server = ThreadingUnixHTTPServer(path, Handler)
    os.chmod(path, 0o660)
    try:
        server.serve_forever()
    finally:
        try:
            socket_file.unlink()
        except FileNotFoundError:
            pass


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--healthcheck":
        healthcheck()
    elif SOCKET_PATH:
        serve_socket(SOCKET_PATH)
    else:
        ThreadingHTTPServer((BIND, PORT), Handler).serve_forever()
