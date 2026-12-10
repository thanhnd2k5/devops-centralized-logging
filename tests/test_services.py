"""Unit and contract integration tests for order-service and alert-webhook."""

from __future__ import annotations

import importlib.util
import io
import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import validate_contracts  # noqa: E402


def _load_module(name: str, rel_path: str):
    spec = importlib.util.spec_from_file_location(name, REPO_ROOT / rel_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class _FakeSocket:
    """In-memory socket adapter for BaseHTTPRequestHandler (no TCP loopback flakiness)."""

    def __init__(self, raw_request: bytes) -> None:
        self._rfile = io.BytesIO(raw_request)
        self.out = io.BytesIO()

    def makefile(self, mode: str, *args, **kwargs):  # noqa: ANN002, ANN003
        if "r" in mode:
            return self._rfile
        return self.out

    def sendall(self, data: bytes) -> None:
        self.out.write(data)

    def close(self) -> None:
        return None


class _DummyServer:
    server_name = "127.0.0.1"
    server_port = 8001


def _dispatch(
    handler_cls,
    method: str,
    path: str,
    *,
    body: dict | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, str], dict | list]:
    hdrs = {"Host": "127.0.0.1", "Connection": "close"}
    if headers:
        hdrs.update(headers)
    payload = b""
    if body is not None:
        payload = json.dumps(body).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json")
        hdrs["Content-Length"] = str(len(payload))

    req_lines = [f"{method} {path} HTTP/1.1"] + [f"{k}: {v}" for k, v in hdrs.items()]
    raw_req = ("\r\n".join(req_lines) + "\r\n\r\n").encode("utf-8") + payload
    sock = _FakeSocket(raw_req)
    handler_cls(sock, ("127.0.0.1", 50000), _DummyServer())

    raw_resp = sock.out.getvalue()
    head, resp_body = raw_resp.split(b"\r\n\r\n", 1)
    head_lines = head.decode("utf-8").split("\r\n")
    status = int(head_lines[0].split(" ", 2)[1])
    resp_headers: dict[str, str] = {}
    for line in head_lines[1:]:
        k, v = line.split(":", 1)
        resp_headers[k.strip()] = v.strip()
    return status, resp_headers, json.loads(resp_body.decode("utf-8"))


def test_order_service_routes_and_log_contracts(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    order_mod = _load_module("order_service_server", "services/order-service/server.py")

    app_dir = tmp_path / "app"
    nginx_dir = tmp_path / "nginx"
    app_dir.mkdir(parents=True)
    nginx_dir.mkdir(parents=True)

    json_log = app_dir / "order-service.app.json.log"
    multi_log = app_dir / "order-service.multiline.log"

    monkeypatch.setattr(order_mod, "LOG_ROOT", tmp_path)
    monkeypatch.setattr(order_mod, "APP_LOG_DIR", app_dir)
    monkeypatch.setattr(order_mod, "NGINX_LOG_DIR", nginx_dir)
    monkeypatch.setattr(order_mod, "APP_JSON_LOG_PATH", json_log)
    monkeypatch.setattr(order_mod, "APP_MULTILINE_LOG_PATH", multi_log)
    order_mod._RECENT_ORDERS.clear()

    batch = "pytest-order-batch"
    H = order_mod.OrderRequestHandler

    st, _, data = _dispatch(H, "GET", "/health")
    assert st == 200 and data["status"] == "ok"

    st, _, data = _dispatch(H, "GET", "/api/products", headers={"X-Demo-Batch": batch})
    assert st == 200 and data["count"] == 6

    st, _, _ = _dispatch(H, "GET", "/api/products/missing-sku", headers={"X-Demo-Batch": batch})
    assert st == 404

    st, _, _ = _dispatch(H, "GET", "/api/orders/ok", headers={"X-Demo-Batch": batch, "X-Request-ID": "req-ok-1"})
    assert st == 200

    st, _, _ = _dispatch(H, "GET", "/api/orders/bad-request", headers={"X-Demo-Batch": batch})
    assert st == 400

    st, _, _ = _dispatch(H, "GET", "/api/orders/unauthorized", headers={"X-Demo-Batch": batch})
    assert st == 401

    st, _, _ = _dispatch(H, "GET", "/api/orders/rate-limit", headers={"X-Demo-Batch": batch})
    assert st == 429

    st, _, _ = _dispatch(H, "GET", "/api/orders/critical", headers={"X-Demo-Batch": batch})
    assert st == 500

    st, hdrs, _ = _dispatch(
        H,
        "GET",
        "/api/orders/crash",
        headers={
            "X-Demo-Batch": batch,
            "X-Request-ID": "req-crash-1",
            "X-Card-Number": "4532-1111-2222-3333",
        },
    )
    assert st == 500 and hdrs.get("X-Request-ID") == "req-crash-1"

    # Direct unit check on correlation header CRLF stripping
    fake_handler = H.__new__(H)
    fake_handler.headers = {"X-Request-ID": "req-1\r\nFAKE", "X-Demo-Batch": "b1\nFAKE"}
    rid, bid = fake_handler._get_correlation_headers()
    assert rid == "req-1FAKE" and bid == "b1FAKE"

    st, _, _ = _dispatch(H, "GET", "/api/orders/timeout", headers={"X-Demo-Batch": batch})
    assert st == 503

    # Checkout flows: invalid promo -> 400, wallet expired -> 401, NOVA10 valid -> 201, bank_gateway_b -> 500
    st, _, _ = _dispatch(
        H,
        "POST",
        "/api/orders",
        headers={"X-Demo-Batch": batch},
        body={"promo_code": "INVALID99", "amount": 100000},
    )
    assert st == 400

    st, _, _ = _dispatch(
        H,
        "POST",
        "/api/orders",
        headers={"X-Demo-Batch": batch, "Authorization": "Bearer expired-token"},
        body={"payment_method": "member_wallet", "amount": 100000},
    )
    assert st == 401

    st, _, created = _dispatch(
        H,
        "POST",
        "/api/orders",
        headers={"X-Demo-Batch": batch, "X-Request-ID": "req-checkout-1"},
        body={
            "customer_name": "Nguyen Van A",
            "email": "nguyenvana.test@example.com",
            "phone": "+84 987 654 321",
            "card_number": "4532-1111-2222-3333",
            "promo_code": "NOVA10",
            "amount": 1000000,
            "items": [{"id": "kb-keychron-k8", "qty": 1}],
        },
    )
    assert st == 201
    assert created["amount"] == 900000
    assert created["order"]["card_masked"] == "****-****-****-3333"

    st, _, orders_resp = _dispatch(H, "GET", "/api/orders", headers={"X-Demo-Batch": batch})
    assert st == 200 and orders_resp["count"] == 1

    st, _, _ = _dispatch(
        H,
        "POST",
        "/api/orders",
        headers={"X-Demo-Batch": batch},
        body={"payment_method": "bank_gateway_b", "amount": 500000},
    )
    assert st == 500

    app_schema = json.loads((REPO_ROOT / "docs" / "contracts" / "app-log.v1.json").read_text(encoding="utf-8"))
    app_res = validate_contracts.validate_json_lines(
        "order-service.app.json.log",
        json_log.read_text(encoding="utf-8"),
        app_schema,
    )
    assert app_res["checked_records"] >= 10
    assert app_res["invalid_records"] == 0, app_res["errors"]

    multi_res = validate_contracts.validate_multiline(
        "order-service.multiline.log",
        multi_log.read_text(encoding="utf-8"),
    )
    assert multi_res["events_detected"] == 3
    assert multi_res["multiline_events_valid"] == 3
    assert multi_res["invalid_records"] == 0, multi_res["errors"]


def test_alert_webhook_lifecycle(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    wh_mod = _load_module("alert_webhook_server", "services/alert-webhook/server.py")
    alerts_file = tmp_path / "alerts.jsonl"
    monkeypatch.setattr(wh_mod, "DATA_DIR", tmp_path)
    monkeypatch.setattr(wh_mod, "ALERTS_FILE", alerts_file)
    wh_mod.ensure_storage()

    H = wh_mod.WebhookHandler

    st, _, data = _dispatch(H, "GET", "/health")
    assert st == 200 and data["status"] == "ok"

    st, _, items = _dispatch(H, "GET", "/alerts")
    assert st == 200 and items == []

    st, _, ack = _dispatch(
        H,
        "POST",
        "/alerts",
        body={"status": "firing", "title": "[FIRING:1] NginxHigh5xxSpike", "alerts": [{"status": "firing"}]},
    )
    assert st == 200 and ack["status"] == "accepted"

    st, _, items = _dispatch(H, "GET", "/alerts")
    assert st == 200 and len(items) == 1 and items[0]["status"] == "firing"

    st, _, cleared = _dispatch(H, "DELETE", "/alerts")
    assert st == 200 and cleared["status"] == "cleared"

    st, _, items = _dispatch(H, "GET", "/alerts")
    assert st == 200 and items == []
