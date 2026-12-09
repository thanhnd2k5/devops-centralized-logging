#!/usr/bin/env python3
"""Lightweight order-service HTTP server emitting structured JSON and multiline logs."""

from __future__ import annotations

import json
import os
import threading
import time
import traceback
import urllib.parse
import uuid
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

LOG_ROOT = Path(os.environ.get("SHARED_LOG_ROOT", "/var/log/shared"))
APP_LOG_DIR = LOG_ROOT / "app"
NGINX_LOG_DIR = LOG_ROOT / "nginx"
APP_JSON_LOG_PATH = APP_LOG_DIR / "order-service.app.json.log"
APP_MULTILINE_LOG_PATH = APP_LOG_DIR / "order-service.multiline.log"

SERVICE_NAME = "order-service"
INSTANCE_NAME = os.environ.get("SERVICE_INSTANCE", "order-service-1")
HOST = "0.0.0.0"
PORT = int(os.environ.get("PORT", "8001"))

DEFAULT_EMAIL = "nguyenvana.test@example.com"
DEFAULT_PHONE = "0987654321"
DEFAULT_CARD = "4532-1111-2222-3333"
DEFAULT_BEARER = "Bearer eyJhbGciOiJIUzI1NiJ9.secretDemoToken123"

_LOG_LOCK = threading.Lock()


def ensure_log_dirs() -> None:
    """Create shared log directories with world-readable 0755 permissions."""
    os.umask(0o022)
    for directory in (LOG_ROOT, APP_LOG_DIR, NGINX_LOG_DIR):
        directory.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(directory, 0o755)
        except OSError:
            pass
    for logfile in (APP_JSON_LOG_PATH, APP_MULTILINE_LOG_PATH):
        if not logfile.exists():
            logfile.touch(mode=0o644, exist_ok=True)
        try:
            os.chmod(logfile, 0o644)
        except OSError:
            pass


def utc_iso_timestamp() -> str:
    """Return ISO-8601 UTC timestamp with millisecond precision."""
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def utc_multiline_timestamp() -> str:
    """Return Python logging-style timestamp YYYY-MM-DD HH:MM:SS,mmm."""
    now = datetime.now(timezone.utc)
    return f"{now.strftime('%Y-%m-%d %H:%M:%S')},{now.microsecond // 1000:03d}"


def write_json_log(
    *,
    level: str,
    request_id: str,
    batch_id: str,
    event: str,
    duration_ms: float,
    message: str,
    context: dict[str, Any],
) -> None:
    """Append one schema-compliant JSON record to order-service.app.json.log."""
    record = {
        "timestamp": utc_iso_timestamp(),
        "app": "app",
        "log_type": "app_json",
        "service": SERVICE_NAME,
        "instance": INSTANCE_NAME,
        "level": level,
        "status_class": "na",
        "request_id": request_id,
        "batch_id": batch_id,
        "event": event,
        "duration_ms": round(max(0.0, duration_ms), 3),
        "message": message,
        "context": context,
    }
    line = json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n"
    with _LOG_LOCK:
        with APP_JSON_LOG_PATH.open("a", encoding="utf-8") as fp:
            fp.write(line)
            fp.flush()


def write_multiline_log(
    *,
    level: str,
    request_id: str,
    batch_id: str,
    summary: str,
    tb_text: str,
) -> None:
    """Append one atomic multiline traceback event to order-service.multiline.log."""
    header = (
        f"{utc_multiline_timestamp()} [{level}] "
        f"[service={SERVICE_NAME}] [instance={INSTANCE_NAME}] "
        f"[request_id={request_id}] [batch_id={batch_id}] {summary}"
    )
    block = f"{header}\n{tb_text.rstrip()}\n"
    with _LOG_LOCK:
        with APP_MULTILINE_LOG_PATH.open("a", encoding="utf-8") as fp:
            fp.write(block)
            fp.flush()


def charge_remote_gateway(card_number: str, amount: int) -> None:
    """Simulate a failing downstream payment gateway call."""
    if card_number and amount >= 0:
        raise TimeoutError("Bank gateway did not respond within 3000ms")


def handle_crash(card_number: str, amount: int) -> str:
    """Trigger and capture a realistic nested Python traceback for payment crash."""
    try:
        charge_remote_gateway(card_number, amount)
    except TimeoutError:
        return traceback.format_exc()
    return ""


def call_inventory_service() -> None:
    """Simulate an upstream dependency timeout."""
    raise TimeoutError("Inventory service timed out after 5000ms")


def handle_timeout() -> str:
    """Trigger and capture a realistic nested Python traceback for upstream timeout."""
    try:
        call_inventory_service()
    except TimeoutError:
        return traceback.format_exc()
    return ""


class OrderRequestHandler(BaseHTTPRequestHandler):
    """HTTP handler implementing all order-service routes from architecture spec."""

    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        """Suppress default stderr access logging; structured logs go to shared volume."""
        return

    def _get_correlation_headers(self) -> tuple[str, str]:
        request_id = (self.headers.get("X-Request-ID") or "").strip() or f"req-{uuid.uuid4().hex[:12]}"
        batch_id = (self.headers.get("X-Demo-Batch") or "").strip()
        return request_id, batch_id

    def _read_json_body(self) -> dict[str, Any]:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return {}
        if length <= 0:
            return {}
        raw = self.rfile.read(min(length, 65536))
        try:
            data = json.loads(raw.decode("utf-8"))
            return data if isinstance(data, dict) else {}
        except (UnicodeDecodeError, json.JSONDecodeError):
            return {}

    def _send_json(self, status: int, payload: dict[str, Any], request_id: str) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Request-ID", request_id)
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        started = time.perf_counter()
        path = urllib.parse.urlsplit(self.path).path
        request_id, batch_id = self._get_correlation_headers()

        if path == "/health":
            self._send_json(
                HTTPStatus.OK,
                {"status": "ok", "service": SERVICE_NAME, "instance": INSTANCE_NAME},
                request_id,
            )
            return

        if path == "/api/orders/ok":
            elapsed_ms = (time.perf_counter() - started) * 1000.0 + 1.2
            write_json_log(
                level="INFO",
                request_id=request_id,
                batch_id=batch_id,
                event="ORDER_CHECK_OK",
                duration_ms=elapsed_ms,
                message="Order read request completed successfully",
                context={"endpoint": path, "result": "ok"},
            )
            self._send_json(
                HTTPStatus.OK,
                {"status": "ok", "order_status": "confirmed", "request_id": request_id},
                request_id,
            )
            return

        if path == "/api/orders/bad-request":
            elapsed_ms = (time.perf_counter() - started) * 1000.0 + 0.8
            write_json_log(
                level="WARN",
                request_id=request_id,
                batch_id=batch_id,
                event="INVALID_ORDER_REQUEST",
                duration_ms=elapsed_ms,
                message="Invalid order query parameters supplied by client",
                context={"endpoint": path, "reason": "missing_required_field"},
            )
            self._send_json(
                HTTPStatus.BAD_REQUEST,
                {"error": "invalid_request", "request_id": request_id},
                request_id,
            )
            return

        if path == "/api/orders/unauthorized":
            auth_header = (self.headers.get("Authorization") or "").strip() or DEFAULT_BEARER
            elapsed_ms = (time.perf_counter() - started) * 1000.0 + 1.0
            write_json_log(
                level="WARN",
                request_id=request_id,
                batch_id=batch_id,
                event="UNAUTHORIZED_ACCESS",
                duration_ms=elapsed_ms,
                message=f"Rejected unauthorized order access with token {auth_header}",
                context={
                    "endpoint": path,
                    "auth_header": auth_header,
                    "reason": "invalid_signature",
                },
            )
            self._send_json(
                HTTPStatus.UNAUTHORIZED,
                {"error": "unauthorized", "request_id": request_id},
                request_id,
            )
            return

        if path == "/api/orders/rate-limit":
            elapsed_ms = (time.perf_counter() - started) * 1000.0 + 0.7
            write_json_log(
                level="WARN",
                request_id=request_id,
                batch_id=batch_id,
                event="RATE_LIMIT_EXCEEDED",
                duration_ms=elapsed_ms,
                message="Client exceeded order API rate limit threshold",
                context={"endpoint": path, "limit_rpm": 60},
            )
            self._send_json(
                HTTPStatus.TOO_MANY_REQUESTS,
                {"error": "rate_limit_exceeded", "request_id": request_id},
                request_id,
            )
            return

        if path == "/api/orders/slow":
            time.sleep(0.8)
            elapsed_ms = (time.perf_counter() - started) * 1000.0
            write_json_log(
                level="WARN",
                request_id=request_id,
                batch_id=batch_id,
                event="SLOW_ORDER_PROCESSING",
                duration_ms=elapsed_ms,
                message="Slow database aggregation detected on /api/orders/slow",
                context={"endpoint": path, "threshold_ms": 500, "elapsed_ms": round(elapsed_ms, 2)},
            )
            self._send_json(
                HTTPStatus.OK,
                {"status": "ok", "slow": True, "duration_ms": round(elapsed_ms, 2), "request_id": request_id},
                request_id,
            )
            return

        if path == "/api/orders/critical":
            elapsed_ms = (time.perf_counter() - started) * 1000.0 + 4.5
            write_json_log(
                level="CRITICAL",
                request_id=request_id,
                batch_id=batch_id,
                event="DB_CONNECTION_LOST",
                duration_ms=elapsed_ms,
                message="Critical database failure: DB_CONNECTION_LOST while querying orders",
                context={"endpoint": path, "error_code": "DB_CONNECTION_LOST", "pool": "orders_primary"},
            )
            self._send_json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"error": "DB_CONNECTION_LOST", "request_id": request_id},
                request_id,
            )
            return

        if path == "/api/orders/crash":
            card_number = (self.headers.get("X-Card-Number") or "").strip() or DEFAULT_CARD
            tb_text = handle_crash(card_number, 150000)
            elapsed_ms = (time.perf_counter() - started) * 1000.0 + 3.2
            summary = f"PaymentProcessingError: Upstream bank timeout for card {card_number}"
            write_json_log(
                level="ERROR",
                request_id=request_id,
                batch_id=batch_id,
                event="PAYMENT_CRASH",
                duration_ms=elapsed_ms,
                message=summary,
                context={"endpoint": path, "exception": "TimeoutError", "card_number": card_number},
            )
            write_multiline_log(
                level="ERROR",
                request_id=request_id,
                batch_id=batch_id,
                summary=summary,
                tb_text=tb_text,
            )
            self._send_json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"error": "payment_processing_error", "request_id": request_id},
                request_id,
            )
            return

        if path == "/api/orders/timeout":
            tb_text = handle_timeout()
            elapsed_ms = (time.perf_counter() - started) * 1000.0 + 5.0
            summary = "UpstreamServiceTimeout: Inventory service timed out after 5000ms"
            write_json_log(
                level="ERROR",
                request_id=request_id,
                batch_id=batch_id,
                event="UPSTREAM_TIMEOUT",
                duration_ms=elapsed_ms,
                message=summary,
                context={"endpoint": path, "dependency": "inventory-grpc", "timeout_ms": 5000},
            )
            write_multiline_log(
                level="ERROR",
                request_id=request_id,
                batch_id=batch_id,
                summary=summary,
                tb_text=tb_text,
            )
            self._send_json(
                HTTPStatus.SERVICE_UNAVAILABLE,
                {"error": "upstream_timeout", "request_id": request_id},
                request_id,
            )
            return

        elapsed_ms = (time.perf_counter() - started) * 1000.0 + 0.5
        write_json_log(
            level="WARN",
            request_id=request_id,
            batch_id=batch_id,
            event="ROUTE_NOT_FOUND",
            duration_ms=elapsed_ms,
            message=f"Unknown GET path requested: {path}",
            context={"endpoint": path},
        )
        self._send_json(
            HTTPStatus.NOT_FOUND,
            {"error": "not_found", "request_id": request_id},
            request_id,
        )

    def do_POST(self) -> None:  # noqa: N802
        started = time.perf_counter()
        path = urllib.parse.urlsplit(self.path).path
        request_id, batch_id = self._get_correlation_headers()

        if path in ("/api/orders", "/api/orders/"):
            payload = self._read_json_body()
            email = str(payload.get("email") or DEFAULT_EMAIL)
            phone = str(payload.get("phone") or DEFAULT_PHONE)
            card_number = str(payload.get("card_number") or DEFAULT_CARD)
            amount = payload.get("amount", 299000)
            order_id = str(payload.get("order_id") or f"ord-{uuid.uuid4().hex[:8]}")

            auth_header = (self.headers.get("Authorization") or "").strip()
            debug_msg = f"Validating order payload email={email} phone={phone} card={card_number}"
            if auth_header:
                debug_msg += f" auth={auth_header}"

            debug_ms = (time.perf_counter() - started) * 1000.0 + 0.6
            debug_context: dict[str, Any] = {
                "order_id": order_id,
                "amount": amount,
                "customer": {"email": email, "phone": phone},
                "payment": {"card_number": card_number},
            }
            if auth_header:
                debug_context["auth_header"] = auth_header

            write_json_log(
                level="DEBUG",
                request_id=request_id,
                batch_id=batch_id,
                event="ORDER_PAYLOAD_RECEIVED",
                duration_ms=debug_ms,
                message=debug_msg,
                context=debug_context,
            )

            created_ms = (time.perf_counter() - started) * 1000.0 + 2.4
            write_json_log(
                level="INFO",
                request_id=request_id,
                batch_id=batch_id,
                event="ORDER_CREATED",
                duration_ms=created_ms,
                message=f"Created order {order_id} for customer {email} phone={phone}",
                context={"order_id": order_id, "amount": amount, "status": "created"},
            )
            self._send_json(
                HTTPStatus.CREATED,
                {
                    "status": "created",
                    "order_id": order_id,
                    "amount": amount,
                    "request_id": request_id,
                },
                request_id,
            )
            return

        elapsed_ms = (time.perf_counter() - started) * 1000.0 + 0.5
        write_json_log(
            level="WARN",
            request_id=request_id,
            batch_id=batch_id,
            event="ROUTE_NOT_FOUND",
            duration_ms=elapsed_ms,
            message=f"Unknown POST path requested: {path}",
            context={"endpoint": path},
        )
        self._send_json(
            HTTPStatus.NOT_FOUND,
            {"error": "not_found", "request_id": request_id},
            request_id,
        )


def main() -> None:
    ensure_log_dirs()
    server = ThreadingHTTPServer((HOST, PORT), OrderRequestHandler)
    print(f"{SERVICE_NAME} ({INSTANCE_NAME}) listening on {HOST}:{PORT}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
