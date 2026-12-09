#!/usr/bin/env python3
"""Lightweight alert-webhook receiver storing Grafana alert payloads in /data/alerts.jsonl."""

from __future__ import annotations

import json
import os
import threading
import urllib.parse
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

DATA_DIR = Path(os.environ.get("WEBHOOK_DATA_DIR", "/data"))
ALERTS_FILE = DATA_DIR / "alerts.jsonl"
HOST = "0.0.0.0"
PORT = int(os.environ.get("PORT", "9099"))

_FILE_LOCK = threading.Lock()


def ensure_storage() -> None:
    os.umask(0o022)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not ALERTS_FILE.exists():
        ALERTS_FILE.touch(mode=0o644, exist_ok=True)


def read_all_alerts() -> list[dict[str, Any]]:
    with _FILE_LOCK:
        if not ALERTS_FILE.exists():
            return []
        lines = ALERTS_FILE.read_text(encoding="utf-8").splitlines()
    items: list[dict[str, Any]] = []
    for line in lines:
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
            if isinstance(obj, dict):
                items.append(obj)
        except json.JSONDecodeError:
            continue
    return items


def append_alert(payload: dict[str, Any]) -> dict[str, Any]:
    record = {
        "received_at": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        "status": payload.get("status", "unknown"),
        "title": payload.get("title", ""),
        "state": payload.get("state", ""),
        "alerts": payload.get("alerts", []),
        "raw": payload,
    }
    line = json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n"
    with _FILE_LOCK:
        with ALERTS_FILE.open("a", encoding="utf-8") as fp:
            fp.write(line)
            fp.flush()
    return record


def clear_alerts() -> None:
    with _FILE_LOCK:
        ALERTS_FILE.write_text("", encoding="utf-8")


class WebhookHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def _send_json(self, status: int, data: Any) -> None:
        body = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def _read_body_json(self) -> dict[str, Any]:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return {}
        if length <= 0:
            return {}
        raw = self.rfile.read(min(length, 1024 * 1024))
        try:
            parsed = json.loads(raw.decode("utf-8"))
            return parsed if isinstance(parsed, dict) else {"payload": parsed}
        except (UnicodeDecodeError, json.JSONDecodeError):
            return {"raw_text": raw.decode("utf-8", errors="replace")}

    def do_GET(self) -> None:  # noqa: N802
        path = urllib.parse.urlsplit(self.path).path
        if path == "/health":
            self._send_json(HTTPStatus.OK, {"status": "ok", "service": "alert-webhook"})
            return
        if path == "/alerts":
            self._send_json(HTTPStatus.OK, read_all_alerts())
            return
        self._send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})

    def do_POST(self) -> None:  # noqa: N802
        path = urllib.parse.urlsplit(self.path).path
        if path == "/alerts":
            payload = self._read_body_json()
            saved = append_alert(payload)
            print(
                f"[alert-webhook] received status={saved['status']} alerts={len(saved['alerts'])} title={saved['title']!r}",
                flush=True,
            )
            self._send_json(HTTPStatus.OK, {"status": "accepted", "received_at": saved["received_at"]})
            return
        self._send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})

    def do_DELETE(self) -> None:  # noqa: N802
        path = urllib.parse.urlsplit(self.path).path
        if path == "/alerts":
            clear_alerts()
            print("[alert-webhook] cleared /data/alerts.jsonl", flush=True)
            self._send_json(HTTPStatus.OK, {"status": "cleared"})
            return
        self._send_json(HTTPStatus.NOT_FOUND, {"error": "not_found"})


def main() -> None:
    ensure_storage()
    server = ThreadingHTTPServer((HOST, PORT), WebhookHandler)
    print(f"alert-webhook listening on {HOST}:{PORT}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
