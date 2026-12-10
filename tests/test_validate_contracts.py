"""Unit tests for scripts/validate_contracts.py."""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import validate_contracts  # noqa: E402


def _load_schema(filename: str) -> dict:
    return json.loads((REPO_ROOT / "docs" / "contracts" / filename).read_text(encoding="utf-8"))


def _sample_nginx_record(**overrides) -> dict:
    base = {
        "timestamp": "2026-12-10T10:00:00+00:00",
        "app": "nginx",
        "log_type": "nginx_access",
        "service": "nginx-gateway",
        "instance": "nginx-gateway-1",
        "role": "gateway",
        "level": "INFO",
        "status": 200,
        "status_class": "2xx",
        "method": "GET",
        "uri": "/api/orders/ok",
        "request_id": "req-abc123",
        "remote_addr": "172.20.0.1",
        "upstream_addr": "172.20.0.4:8001",
        "request_time": 0.012,
        "upstream_response_time": 0.01,
        "body_bytes_sent": 128,
        "http_user_agent": "pytest-client/1.0",
        "batch_id": "unit-test",
    }
    base.update(overrides)
    return base


def _sample_app_record(**overrides) -> dict:
    base = {
        "timestamp": "2026-12-10T10:00:00.123Z",
        "app": "app",
        "log_type": "app_json",
        "service": "order-service",
        "instance": "order-service-1",
        "level": "INFO",
        "status_class": "na",
        "request_id": "req-abc123",
        "batch_id": "unit-test",
        "event": "ORDER_CHECK_OK",
        "duration_ms": 1.25,
        "message": "Order read request completed successfully",
        "context": {"endpoint": "/api/orders/ok"},
    }
    base.update(overrides)
    return base


def test_valid_nginx_and_app_records_pass_schema() -> None:
    nginx_schema = _load_schema("nginx-access-log.v1.json")
    app_schema = _load_schema("app-log.v1.json")

    assert validate_contracts.validate_against_schema(_sample_nginx_record(), nginx_schema) == []
    for lvl in ("DEBUG", "INFO", "WARN", "ERROR", "CRITICAL"):
        assert validate_contracts.validate_against_schema(_sample_app_record(level=lvl), app_schema) == []


def test_invalid_records_and_batch_filtering() -> None:
    nginx_schema = _load_schema("nginx-access-log.v1.json")

    lines = "\n".join(
        [
            json.dumps(_sample_nginx_record(batch_id="keep-me")),
            json.dumps(_sample_nginx_record(batch_id="skip-me", status=999)),
            "{not-valid-json",
        ]
    )
    res_filtered = validate_contracts.validate_json_lines(
        "gateway.access.json.log",
        lines,
        nginx_schema,
        batch_filter="keep-me",
    )
    assert res_filtered["checked_records"] == 1
    assert res_filtered["invalid_records"] == 1  # invalid JSON line is always counted

    bad_extra = _sample_nginx_record(unexpected_field=True)
    assert validate_contracts.validate_against_schema(bad_extra, nginx_schema)
    bad_nan = _sample_nginx_record(request_time=float("nan"))
    assert validate_contracts.validate_against_schema(bad_nan, nginx_schema)


def test_validate_multiline_accepts_valid_and_rejects_short_or_orphan() -> None:
    valid_block = (
        "2026-12-10 10:00:00,123 [ERROR] [service=order-service] [instance=order-service-1] "
        "[request_id=req-1] [batch_id=b1] PaymentProcessingError: timeout\n"
        "Traceback (most recent call last):\n"
        "  File \"/app/server.py\", line 10, in handle_crash\n"
        "    raise TimeoutError(\"boom\")\n"
        "TimeoutError: boom\n"
    )
    ok = validate_contracts.validate_multiline("order-service.multiline.log", valid_block, batch_filter="b1")
    assert ok["events_detected"] == 1
    assert ok["multiline_events_valid"] == 1
    assert ok["invalid_records"] == 0

    orphan_and_short = "orphan line\n2026-12-10 10:00:01,000 [ERROR] [service=order-service] short\nonly two lines\n"
    bad = validate_contracts.validate_multiline("order-service.multiline.log", orphan_and_short)
    assert bad["invalid_records"] == 2
