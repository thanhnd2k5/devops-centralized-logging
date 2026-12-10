#!/usr/bin/env python3
"""Lightweight order-service HTTP server emitting structured JSON and multiline logs."""

from __future__ import annotations

import json
import os
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
import uuid
from collections import deque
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

ALERT_WEBHOOK_URL = os.environ.get("ALERT_WEBHOOK_URL", "http://alert-webhook:9099")

DEFAULT_EMAIL = "nguyenvana.test@example.com"
DEFAULT_PHONE = "0987654321"
DEFAULT_CARD = "4532-1111-2222-3333"
DEFAULT_BEARER = "Bearer eyJhbGciOiJIUzI1NiJ9.secretDemoToken123"

PRODUCTS: list[dict[str, Any]] = [
    {
        "id": "kb-keychron-k8",
        "name": "Bàn phím cơ Keychron K8 Pro",
        "category": "Bàn phím",
        "price": 2490000,
        "stock": 18,
        "badge": "Bán chạy",
        "partner_warehouse": False,
        "specs": "QMK/VIA · Bluetooth 5.1 · Hot-swap Gateron G Pro",
    },
    {
        "id": "hp-sony-xm5",
        "name": "Tai nghe Sony WH-1000XM5",
        "category": "Âm thanh",
        "price": 7990000,
        "stock": 9,
        "badge": "Chống ồn ANC",
        "partner_warehouse": False,
        "specs": "LDAC Hi-Res · 30 giờ pin · 8 Micro lọc ồn AI",
    },
    {
        "id": "ssd-samsung-990",
        "name": "SSD Samsung 990 PRO 1TB NVMe",
        "category": "Lưu trữ",
        "price": 3150000,
        "stock": 24,
        "badge": "PCIe 4.0",
        "partner_warehouse": False,
        "specs": "Đọc 7.450 MB/s · Ghi 6.900 MB/s · Bảo hành 5 năm",
    },
    {
        "id": "mouse-mx-master-3s",
        "name": "Chuột Logitech MX Master 3S",
        "category": "Phụ kiện",
        "price": 2290000,
        "stock": 15,
        "badge": "Văn phòng Pro",
        "partner_warehouse": False,
        "specs": "8.000 DPI · Silent Click · Sạc nhanh USB-C",
    },
    {
        "id": "mon-dell-u2723qe",
        "name": "Màn hình Dell UltraSharp 27 4K",
        "category": "Màn hình",
        "price": 13490000,
        "stock": 6,
        "badge": "IPS Black",
        "partner_warehouse": False,
        "specs": "4K UHD · USB-C Hub 90W · 98% DCI-P3",
    },
    {
        "id": "net-asus-ax57",
        "name": "Router Wi-Fi 6 ASUS RT-AX57",
        "category": "Mạng",
        "price": 1890000,
        "stock": 4,
        "badge": "Kho đối tác",
        "partner_warehouse": True,
        "specs": "AX3000 Dual-Band · AiMesh · Kiểm tồn từ kho ngoài",
    },
]
PRODUCTS_BY_ID = {item["id"]: item for item in PRODUCTS}
VALID_PROMO_CODES = {
    "": 0.0,
    "NOVA10": 0.10,
    "TECH15": 0.15,
    "DEVOPS10": 0.10,
    "PTIT2026": 0.15,
}

_LOG_LOCK = threading.Lock()
_ORDERS_LOCK = threading.Lock()
_RECENT_ORDERS: deque[dict[str, Any]] = deque(maxlen=50)


def mask_card_display(card_number: str) -> str:
    """Return last-4 masked card string for UI order history."""
    digits = "".join(ch for ch in card_number if ch.isdigit())
    if len(digits) < 4:
        return "****"
    return f"****-****-****-{digits[-4:]}"


def record_order_summary(
    *,
    order_id: str,
    request_id: str,
    customer_name: str,
    amount: int,
    status: str,
    payment_method: str,
    card_number: str,
    items: list[dict[str, Any]] | None = None,
    error_detail: str = "",
) -> dict[str, Any]:
    """Save bounded in-memory order summary for UI inspection."""
    entry = {
        "order_id": order_id,
        "request_id": request_id,
        "customer_name": customer_name or "Khách lẻ",
        "amount": amount,
        "status": status,
        "payment_method": payment_method,
        "card_masked": mask_card_display(card_number),
        "items": items or [],
        "error_detail": error_detail,
        "created_at": utc_iso_timestamp(),
    }
    with _ORDERS_LOCK:
        _RECENT_ORDERS.appendleft(entry)
    return entry


def fetch_webhook_alerts() -> tuple[bool, list[dict[str, Any]]]:
    """Fetch recent Grafana webhook alerts from alert-webhook without failing when efk-only."""
    req = urllib.request.Request(f"{ALERT_WEBHOOK_URL}/alerts", headers={"Connection": "close"})
    try:
        with urllib.request.urlopen(req, timeout=1.2) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return True, data if isinstance(data, list) else []
    except (OSError, urllib.error.URLError, json.JSONDecodeError):
        return False, []


def clear_webhook_alerts() -> bool:
    """Clear stored alerts on alert-webhook if running."""
    req = urllib.request.Request(
        f"{ALERT_WEBHOOK_URL}/alerts",
        headers={"Connection": "close"},
        method="DELETE",
    )
    try:
        with urllib.request.urlopen(req, timeout=1.2) as resp:
            return resp.status == 200
    except (OSError, urllib.error.URLError):
        return False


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
        raw_rid = (self.headers.get("X-Request-ID") or "").replace("\r", "").replace("\n", "").strip()
        raw_bid = (self.headers.get("X-Demo-Batch") or "").replace("\r", "").replace("\n", "").strip()
        return raw_rid or f"req-{uuid.uuid4().hex[:12]}", raw_bid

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
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)
        request_id, batch_id = self._get_correlation_headers()

        if path == "/health":
            self._send_json(
                HTTPStatus.OK,
                {"status": "ok", "service": SERVICE_NAME, "instance": INSTANCE_NAME},
                request_id,
            )
            return

        if path in ("/api/ops/overview", "/api/ops/overview/"):
            webhook_ok, alerts = fetch_webhook_alerts()
            with _ORDERS_LOCK:
                recent = list(_RECENT_ORDERS)[:15]
            self._send_json(
                HTTPStatus.OK,
                {
                    "order_service": "ok",
                    "instance": INSTANCE_NAME,
                    "webhook_available": webhook_ok,
                    "alerts": list(reversed(alerts))[:20],
                    "recent_orders": recent,
                    "request_id": request_id,
                },
                request_id,
            )
            return

        if path in ("/api/products", "/api/products/"):
            keyword = (query.get("q", [""])[0] or "").strip().lower()
            category = (query.get("category", [""])[0] or "").strip()
            items = [
                p
                for p in PRODUCTS
                if (not category or category == "Tất cả" or p["category"] == category)
                and (not keyword or keyword in p["name"].lower() or keyword in p["specs"].lower())
            ]
            elapsed_ms = (time.perf_counter() - started) * 1000.0 + 1.1
            if keyword and not items and query.get("strict", [""])[0] == "1":
                write_json_log(
                    level="WARN",
                    request_id=request_id,
                    batch_id=batch_id,
                    event="PRODUCT_NOT_FOUND",
                    duration_ms=elapsed_ms,
                    message=f"Catalog search returned no matches for query={keyword!r}",
                    context={"endpoint": path, "query": keyword, "category": category},
                )
                self._send_json(
                    HTTPStatus.NOT_FOUND,
                    {"error": "Không tìm thấy sản phẩm phù hợp", "products": [], "request_id": request_id},
                    request_id,
                )
                return

            write_json_log(
                level="INFO",
                request_id=request_id,
                batch_id=batch_id,
                event="CATALOG_VIEWED",
                duration_ms=elapsed_ms,
                message=f"Served {len(items)} catalog products",
                context={"endpoint": path, "count": len(items), "category": category or "all"},
            )
            self._send_json(
                HTTPStatus.OK,
                {"products": items, "count": len(items), "request_id": request_id},
                request_id,
            )
            return

        if path.startswith("/api/products/"):
            slug = path.removeprefix("/api/products/").strip("/")
            product = PRODUCTS_BY_ID.get(slug)
            if not product:
                elapsed_ms = (time.perf_counter() - started) * 1000.0 + 0.6
                write_json_log(
                    level="WARN",
                    request_id=request_id,
                    batch_id=batch_id,
                    event="PRODUCT_NOT_FOUND",
                    duration_ms=elapsed_ms,
                    message=f"Requested unknown product id={slug!r}",
                    context={"endpoint": path, "product_id": slug},
                )
                self._send_json(
                    HTTPStatus.NOT_FOUND,
                    {"error": "Sản phẩm không tồn tại", "request_id": request_id},
                    request_id,
                )
                return

            if query.get("stock_check", [""])[0] == "partner" or product.get("partner_warehouse"):
                time.sleep(0.72)
                elapsed_ms = (time.perf_counter() - started) * 1000.0
                write_json_log(
                    level="WARN",
                    request_id=request_id,
                    batch_id=batch_id,
                    event="SLOW_PARTNER_STOCK_CHECK",
                    duration_ms=elapsed_ms,
                    message=f"Partner warehouse stock verification exceeded 500ms for {slug}",
                    context={"endpoint": path, "product_id": slug, "elapsed_ms": round(elapsed_ms, 2)},
                )
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "product": product,
                        "partner_verified": True,
                        "latency_ms": round(elapsed_ms, 2),
                        "request_id": request_id,
                    },
                    request_id,
                )
                return

            elapsed_ms = (time.perf_counter() - started) * 1000.0 + 0.9
            write_json_log(
                level="INFO",
                request_id=request_id,
                batch_id=batch_id,
                event="PRODUCT_DETAIL_VIEWED",
                duration_ms=elapsed_ms,
                message=f"Viewed product detail {slug}",
                context={"endpoint": path, "product_id": slug},
            )
            self._send_json(
                HTTPStatus.OK,
                {"product": product, "partner_verified": False, "request_id": request_id},
                request_id,
            )
            return

        if path in ("/api/orders", "/api/orders/"):
            with _ORDERS_LOCK:
                orders = list(_RECENT_ORDERS)
            elapsed_ms = (time.perf_counter() - started) * 1000.0 + 0.9
            write_json_log(
                level="INFO",
                request_id=request_id,
                batch_id=batch_id,
                event="ORDER_HISTORY_VIEWED",
                duration_ms=elapsed_ms,
                message=f"Fetched {len(orders)} recent orders",
                context={"endpoint": path, "count": len(orders)},
            )
            self._send_json(
                HTTPStatus.OK,
                {"orders": orders, "count": len(orders), "request_id": request_id},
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
            email = str(payload.get("email") or DEFAULT_EMAIL).strip()
            phone = str(payload.get("phone") or DEFAULT_PHONE).strip()
            card_number = str(payload.get("card_number") or DEFAULT_CARD).strip()
            customer_name = str(payload.get("customer_name") or "").strip()
            payment_method = str(payload.get("payment_method") or "card_main").strip()
            promo_code = str(payload.get("promo_code") or "").strip().upper()
            raw_items = payload.get("items")
            items = raw_items if isinstance(raw_items, list) else []
            strict_validation = bool(payload.get("strict_validation", False))
            partner_check = bool(payload.get("partner_check", False))

            try:
                amount = int(payload.get("amount", 299000))
            except (TypeError, ValueError):
                amount = 0

            order_id = str(payload.get("order_id") or f"ord-{uuid.uuid4().hex[:8]}")

            if promo_code not in VALID_PROMO_CODES:
                elapsed_ms = (time.perf_counter() - started) * 1000.0 + 0.9
                write_json_log(
                    level="WARN",
                    request_id=request_id,
                    batch_id=batch_id,
                    event="INVALID_PROMO_CODE",
                    duration_ms=elapsed_ms,
                    message=f"Rejected checkout due to invalid promo_code={promo_code!r}",
                    context={"endpoint": path, "promo_code": promo_code, "order_id": order_id},
                )
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {
                        "error": f"Mã giảm giá '{promo_code}' không hợp lệ hoặc đã hết hạn",
                        "request_id": request_id,
                    },
                    request_id,
                )
                return

            if strict_validation and (
                not items
                or "@" not in email
                or "." not in email.split("@")[-1]
                or len("".join(ch for ch in phone if ch.isdigit())) < 9
                or amount <= 0
            ):
                elapsed_ms = (time.perf_counter() - started) * 1000.0 + 0.8
                write_json_log(
                    level="WARN",
                    request_id=request_id,
                    batch_id=batch_id,
                    event="INVALID_ORDER_REQUEST",
                    duration_ms=elapsed_ms,
                    message="Checkout payload failed customer or cart validation",
                    context={"endpoint": path, "order_id": order_id, "items_count": len(items)},
                )
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {
                        "error": "Vui lòng kiểm tra lại giỏ hàng, email và số điện thoại hợp lệ",
                        "request_id": request_id,
                    },
                    request_id,
                )
                return

            auth_header = (self.headers.get("Authorization") or "").strip()

            if payment_method == "member_wallet" and (
                not auth_header or "expired" in auth_header.lower()
            ):
                token_for_log = auth_header or DEFAULT_BEARER
                elapsed_ms = (time.perf_counter() - started) * 1000.0 + 1.1
                write_json_log(
                    level="WARN",
                    request_id=request_id,
                    batch_id=batch_id,
                    event="UNAUTHORIZED_ACCESS",
                    duration_ms=elapsed_ms,
                    message=f"Rejected member wallet checkout with token {token_for_log}",
                    context={
                        "endpoint": path,
                        "auth_header": token_for_log,
                        "reason": "wallet_session_expired",
                    },
                )
                self._send_json(
                    HTTPStatus.UNAUTHORIZED,
                    {
                        "error": "Phiên ví thành viên đã hết hạn hoặc chưa xác thực",
                        "request_id": request_id,
                    },
                    request_id,
                )
                return

            debug_msg = f"Validating order payload email={email} phone={phone} card={card_number}"
            if auth_header:
                debug_msg += f" auth={auth_header}"

            debug_ms = (time.perf_counter() - started) * 1000.0 + 0.6
            debug_context: dict[str, Any] = {
                "order_id": order_id,
                "amount": amount,
                "payment_method": payment_method,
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

            if payment_method == "bank_gateway_b":
                tb_text = handle_crash(card_number, amount)
                elapsed_ms = (time.perf_counter() - started) * 1000.0 + 3.4
                summary = f"PaymentProcessingError: Upstream bank timeout for card {card_number}"
                write_json_log(
                    level="ERROR",
                    request_id=request_id,
                    batch_id=batch_id,
                    event="PAYMENT_CRASH",
                    duration_ms=elapsed_ms,
                    message=summary,
                    context={"endpoint": path, "order_id": order_id, "exception": "TimeoutError", "card_number": card_number},
                )
                write_multiline_log(
                    level="ERROR",
                    request_id=request_id,
                    batch_id=batch_id,
                    summary=summary,
                    tb_text=tb_text,
                )
                record_order_summary(
                    order_id=order_id,
                    request_id=request_id,
                    customer_name=customer_name,
                    amount=amount,
                    status="failed",
                    payment_method=payment_method,
                    card_number=card_number,
                    items=items,
                    error_detail="Upstream bank gateway timeout",
                )
                self._send_json(
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    {
                        "error": "Cổng thanh toán liên ngân hàng B tạm thời không phản hồi (Timeout)",
                        "order_id": order_id,
                        "request_id": request_id,
                    },
                    request_id,
                )
                return

            if partner_check:
                time.sleep(0.65)
                slow_ms = (time.perf_counter() - started) * 1000.0
                write_json_log(
                    level="WARN",
                    request_id=request_id,
                    batch_id=batch_id,
                    event="SLOW_ORDER_PROCESSING",
                    duration_ms=slow_ms,
                    message=f"Partner fulfillment check took {round(slow_ms, 1)}ms for order {order_id}",
                    context={"endpoint": path, "order_id": order_id, "threshold_ms": 500},
                )

            discount_rate = VALID_PROMO_CODES[promo_code]
            final_amount = int(round(amount * (1.0 - discount_rate)))
            created_ms = (time.perf_counter() - started) * 1000.0 + 2.4
            write_json_log(
                level="INFO",
                request_id=request_id,
                batch_id=batch_id,
                event="ORDER_CREATED",
                duration_ms=created_ms,
                message=f"Created order {order_id} for customer {email} phone={phone}",
                context={"order_id": order_id, "amount": final_amount, "status": "created"},
            )
            summary_entry = record_order_summary(
                order_id=order_id,
                request_id=request_id,
                customer_name=customer_name,
                amount=final_amount,
                status="created",
                payment_method=payment_method,
                card_number=card_number,
                items=items,
            )
            self._send_json(
                HTTPStatus.CREATED,
                {
                    "status": "created",
                    "order_id": order_id,
                    "amount": final_amount,
                    "discount_rate": discount_rate,
                    "order": summary_entry,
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

    def do_DELETE(self) -> None:  # noqa: N802
        path = urllib.parse.urlsplit(self.path).path
        request_id, _ = self._get_correlation_headers()
        if path in ("/api/ops/alerts", "/api/ops/alerts/"):
            ok = clear_webhook_alerts()
            self._send_json(
                HTTPStatus.OK if ok else HTTPStatus.BAD_GATEWAY,
                {"cleared": ok, "request_id": request_id},
                request_id,
            )
            return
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
