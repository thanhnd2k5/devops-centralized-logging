#!/usr/bin/env python3
"""Traffic and dataset generator for the Centralized Logging Lab (EFK & Loki)."""

from __future__ import annotations

import argparse
import http.client
import json
import random
import sys
import time
import urllib.parse
import uuid
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

DEFAULT_BASE_URL = "http://127.0.0.1:8080"

DEMO_PII_EMAIL = "nguyenvana.test@example.com"
DEMO_PII_PHONE = "0987654321"
DEMO_PII_CARD = "4532-1111-2222-3333"
DEMO_PII_TOKEN = "Bearer eyJhbGciOiJIUzI1NiJ9.secretDemoToken123"


class GatewayClient:
    """Persistent HTTP/1.1 client reusing one keep-alive socket through nginx-gateway."""

    def __init__(self, base_url: str, timeout: float = 10.0) -> None:
        parsed = urllib.parse.urlsplit(base_url.rstrip("/"))
        self.scheme = parsed.scheme or "http"
        self.host = parsed.hostname or "127.0.0.1"
        self.port = parsed.port or (443 if self.scheme == "https" else 80)
        self.base_path = parsed.path.rstrip("/")
        self.timeout = timeout
        self._conn: http.client.HTTPConnection | None = None

    def _connect(self) -> http.client.HTTPConnection:
        if self._conn is None:
            if self.scheme == "https":
                self._conn = http.client.HTTPSConnection(self.host, self.port, timeout=self.timeout)
            else:
                self._conn = http.client.HTTPConnection(self.host, self.port, timeout=self.timeout)
        return self._conn

    def close(self) -> None:
        if self._conn is not None:
            try:
                self._conn.close()
            finally:
                self._conn = None

    def request(
        self,
        method: str,
        path: str,
        *,
        batch_id: str = "",
        request_id: str | None = None,
        headers: dict[str, str] | None = None,
        body: dict[str, Any] | None = None,
    ) -> tuple[int, str]:
        req_id = request_id or f"req-{uuid.uuid4().hex[:12]}"
        target = f"{self.base_path}{path}" or "/"
        req_headers: dict[str, str] = {
            "User-Agent": "centralized-logging-traffic-gen/1.0",
            "X-Request-ID": req_id,
            "Connection": "keep-alive",
        }
        if batch_id:
            req_headers["X-Demo-Batch"] = batch_id
        if headers:
            req_headers.update(headers)

        data_bytes: bytes | None = None
        if body is not None:
            data_bytes = json.dumps(body).encode("utf-8")
            req_headers["Content-Type"] = "application/json"

        # Retry at most once ONLY if a previously idle keep-alive socket closed before reading status
        for attempt in range(2):
            conn = self._connect()
            was_reused = conn.sock is not None
            try:
                conn.request(method, target, body=data_bytes, headers=req_headers)
                resp = conn.getresponse()
                resp.read()
                returned_id = resp.getheader("X-Request-ID") or req_id
                if (resp.getheader("Connection") or "").lower() == "close":
                    self.close()
                return resp.status, returned_id
            except (http.client.RemoteDisconnected, ConnectionResetError, BrokenPipeError):
                self.close()
                if was_reused and attempt == 0:
                    continue
                raise
        return 0, req_id


def send_request(
    base_url: str,
    method: str,
    path: str,
    *,
    batch_id: str = "",
    request_id: str | None = None,
    headers: dict[str, str] | None = None,
    body: dict[str, Any] | None = None,
    timeout: float = 10.0,
) -> tuple[int, str]:
    """Send a single HTTP request through nginx-gateway and return (status, request_id)."""
    client = GatewayClient(base_url, timeout=timeout)
    try:
        return client.request(
            method,
            path,
            batch_id=batch_id,
            request_id=request_id,
            headers=headers,
            body=body,
        )
    finally:
        client.close()


def status_class_of(code: int) -> str:
    if 200 <= code <= 299:
        return "2xx"
    if 300 <= code <= 399:
        return "3xx"
    if 400 <= code <= 499:
        return "4xx"
    if 500 <= code <= 599:
        return "5xx"
    return "other"


def run_mixed(base_url: str, count: int, batch_id: str, interval: float, duration: float, seed: int) -> dict[str, Any]:
    """Send mixed 2xx/4xx/5xx traffic across web pool and order-service."""
    rng = random.Random(seed)
    weighted_routes: list[tuple[str, str, dict[str, Any] | None, dict[str, str] | None, int]] = [
        ("GET", "/web/", None, None, 14),
        ("GET", "/web/products", None, None, 22),
        ("GET", "/api/orders/ok", None, None, 22),
        (
            "POST",
            "/api/orders",
            {
                "email": DEMO_PII_EMAIL,
                "phone": DEMO_PII_PHONE,
                "card_number": DEMO_PII_CARD,
                "amount": 299000,
            },
            {"Authorization": DEMO_PII_TOKEN},
            10,
        ),
        ("GET", "/api/orders/slow", None, None, 2),
        ("GET", "/web/not-found", None, None, 6),
        ("GET", "/api/orders/bad-request", None, None, 6),
        ("GET", "/api/orders/unauthorized", None, {"Authorization": DEMO_PII_TOKEN}, 4),
        ("GET", "/api/orders/rate-limit", None, None, 4),
        ("GET", "/api/orders/critical", None, None, 3),
        ("GET", "/api/orders/crash", None, {"X-Card-Number": DEMO_PII_CARD}, 3),
        ("GET", "/api/orders/timeout", None, None, 2),
        ("GET", "/api/bad-gateway", None, None, 2),
    ]
    weights = [item[4] for item in weighted_routes]
    pacing = (duration / count) if (duration > 0 and count > 0) else interval

    status_counts: Counter[str] = Counter()
    code_counts: Counter[int] = Counter()
    started = time.perf_counter()
    client = GatewayClient(base_url)
    try:
        for idx in range(count):
            method, path, body, extra_headers, _ = rng.choices(weighted_routes, weights=weights, k=1)[0]
            code, _ = client.request(
                method,
                path,
                batch_id=batch_id,
                headers=extra_headers,
                body=body,
            )
            code_counts[code] += 1
            status_counts[status_class_of(code)] += 1
            if pacing > 0 and idx + 1 < count:
                target = started + (idx + 1) * pacing
                sleep_s = target - time.perf_counter()
                if sleep_s > 0:
                    time.sleep(sleep_s)
    finally:
        client.close()

    return {
        "mode": "mixed",
        "batch_id": batch_id,
        "total": count,
        "elapsed_s": round(time.perf_counter() - started, 3),
        "status_classes": dict(sorted(status_counts.items())),
        "status_codes": {str(k): v for k, v in sorted(code_counts.items())},
    }


def run_deterministic(base_url: str, batch_id: str, interval: float) -> dict[str, Any]:
    """Send exact D02 distribution: 50 x 2xx, 30 x 4xx, 20 x 5xx (100 gateway requests)."""
    plan: list[tuple[str, str, dict[str, Any] | None, dict[str, str] | None]] = []
    # 50 x 2xx
    plan.extend([("GET", "/web/products", None, None)] * 20)
    plan.extend([("GET", "/api/orders/ok", None, None)] * 15)
    plan.extend(
        [
            (
                "POST",
                "/api/orders",
                {
                    "email": DEMO_PII_EMAIL,
                    "phone": DEMO_PII_PHONE,
                    "card_number": DEMO_PII_CARD,
                    "amount": 450000,
                },
                {"Authorization": DEMO_PII_TOKEN},
            )
        ]
        * 15
    )
    # 30 x 4xx
    plan.extend([("GET", "/web/not-found", None, None)] * 8)
    plan.extend([("GET", "/api/orders/bad-request", None, None)] * 8)
    plan.extend([("GET", "/api/orders/unauthorized", None, {"Authorization": DEMO_PII_TOKEN})] * 7)
    plan.extend([("GET", "/api/orders/rate-limit", None, None)] * 7)
    # 20 x 5xx
    plan.extend([("GET", "/api/orders/critical", None, None)] * 5)
    plan.extend([("GET", "/api/orders/crash", None, {"X-Card-Number": DEMO_PII_CARD})] * 5)
    plan.extend([("GET", "/api/orders/timeout", None, None)] * 5)
    plan.extend([("GET", "/api/bad-gateway", None, None)] * 5)

    status_counts: Counter[str] = Counter()
    code_counts: Counter[int] = Counter()
    started = time.perf_counter()
    client = GatewayClient(base_url)
    try:
        for idx, (method, path, body, extra_headers) in enumerate(plan):
            code, _ = client.request(
                method,
                path,
                batch_id=batch_id,
                headers=extra_headers,
                body=body,
            )
            code_counts[code] += 1
            status_counts[status_class_of(code)] += 1
            if interval > 0 and idx + 1 < len(plan):
                time.sleep(interval)
    finally:
        client.close()

    return {
        "mode": "deterministic",
        "batch_id": batch_id,
        "total": len(plan),
        "elapsed_s": round(time.perf_counter() - started, 3),
        "status_classes": dict(sorted(status_counts.items())),
        "status_codes": {str(k): v for k, v in sorted(code_counts.items())},
    }


def run_spike_5xx(base_url: str, count: int, batch_id: str, interval: float) -> dict[str, Any]:
    """Trigger a sustained 5xx error spike for Grafana Alerting scenario D07."""
    routes = [
        ("GET", "/api/orders/critical", None),
        ("GET", "/api/orders/crash", {"X-Card-Number": DEMO_PII_CARD}),
        ("GET", "/api/orders/timeout", None),
        ("GET", "/api/bad-gateway", None),
    ]
    code_counts: Counter[int] = Counter()
    started = time.perf_counter()
    client = GatewayClient(base_url)
    try:
        for idx in range(count):
            method, path, extra_headers = routes[idx % len(routes)]
            code, _ = client.request(method, path, batch_id=batch_id, headers=extra_headers)
            code_counts[code] += 1
            if interval > 0 and idx + 1 < count:
                time.sleep(interval)
    finally:
        client.close()

    return {
        "mode": "spike-5xx",
        "batch_id": batch_id,
        "total": count,
        "elapsed_s": round(time.perf_counter() - started, 3),
        "status_codes": {str(k): v for k, v in sorted(code_counts.items())},
    }


def run_d03(base_url: str, batch_id: str) -> dict[str, Any]:
    """Execute D03 trace & slow request probes with fixed X-Request-IDs."""
    results: list[dict[str, Any]] = []
    client = GatewayClient(base_url)
    try:
        code, rid = client.request(
            "GET",
            "/api/orders/critical",
            batch_id=batch_id,
            request_id="demo-trace-crit-01",
        )
        results.append({"path": "/api/orders/critical", "status": code, "request_id": rid})

        for idx in range(1, 4):
            req_id = f"demo-slow-{idx:02d}"
            t0 = time.perf_counter()
            code, rid = client.request(
                "GET",
                "/api/orders/slow",
                batch_id=batch_id,
                request_id=req_id,
            )
            results.append(
                {
                    "path": "/api/orders/slow",
                    "status": code,
                    "request_id": rid,
                    "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                }
            )
    finally:
        client.close()

    return {"mode": "d03", "batch_id": batch_id, "requests": results}


def run_d04(base_url: str, count: int, batch_id: str) -> dict[str, Any]:
    """Trigger exact crash requests generating multiline Python tracebacks for D04."""
    code_counts: Counter[int] = Counter()
    client = GatewayClient(base_url)
    try:
        for idx in range(count):
            code, _ = client.request(
                "GET",
                "/api/orders/crash",
                batch_id=batch_id,
                request_id=f"d04-crash-{idx + 1:02d}",
                headers={"X-Card-Number": DEMO_PII_CARD},
            )
            code_counts[code] += 1
    finally:
        client.close()
    return {
        "mode": "d04",
        "batch_id": batch_id,
        "total": count,
        "status_codes": {str(k): v for k, v in sorted(code_counts.items())},
    }


def run_pii(base_url: str, batch_id: str) -> dict[str, Any]:
    """Send 10 deterministic requests containing sample PII payloads for D06."""
    plan: list[tuple[str, str, dict[str, Any] | None, dict[str, str] | None]] = [
        (
            "POST",
            "/api/orders",
            {
                "email": DEMO_PII_EMAIL,
                "phone": DEMO_PII_PHONE,
                "card_number": DEMO_PII_CARD,
                "amount": 520000,
            },
            {"Authorization": DEMO_PII_TOKEN},
        )
    ] * 4
    plan.extend([("GET", "/api/orders/unauthorized", None, {"Authorization": DEMO_PII_TOKEN})] * 3)
    plan.extend([("GET", "/api/orders/crash", None, {"X-Card-Number": DEMO_PII_CARD})] * 3)

    code_counts: Counter[int] = Counter()
    client = GatewayClient(base_url)
    try:
        for idx, (method, path, body, extra_headers) in enumerate(plan):
            code, _ = client.request(
                method,
                path,
                batch_id=batch_id,
                request_id=f"d06-pii-{idx + 1:02d}",
                headers=extra_headers,
                body=body,
            )
            code_counts[code] += 1
    finally:
        client.close()

    return {
        "mode": "pii",
        "batch_id": batch_id,
        "total": len(plan),
        "status_codes": {str(k): v for k, v in sorted(code_counts.items())},
    }


def run_ok_burst(base_url: str, count: int, batch_id: str, interval: float) -> dict[str, Any]:
    """Send exact count of GET /api/orders/ok (1 gateway + 1 app log per request) for D05."""
    code_counts: Counter[int] = Counter()
    started = time.perf_counter()
    client = GatewayClient(base_url)
    try:
        for idx in range(count):
            code, _ = client.request(
                "GET",
                "/api/orders/ok",
                batch_id=batch_id,
                request_id=f"d05-ok-{idx + 1:04d}",
            )
            code_counts[code] += 1
            if interval > 0 and idx + 1 < count:
                time.sleep(interval)
    finally:
        client.close()
    return {
        "mode": "ok-burst",
        "batch_id": batch_id,
        "total": count,
        "expected_log_lines": count * 2,
        "elapsed_s": round(time.perf_counter() - started, 3),
        "status_codes": {str(k): v for k, v in sorted(code_counts.items())},
    }


def generate_dataset_20k(output_dir: Path, batch_id: str, seed: int) -> dict[str, Any]:
    """Generate standardized 20,000-line Nginx JSON dataset across 3 files for D08."""
    output_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    now = datetime.now(timezone.utc)
    start_ts = now - timedelta(seconds=300)

    specs = [
        ("bench-gateway.access.json.log", "nginx-gateway", "nginx-gateway-1", "gateway", 10000),
        ("bench-web-1.access.json.log", "nginx-web", "nginx-web-1", "upstream", 5000),
        ("bench-web-2.access.json.log", "nginx-web", "nginx-web-2", "upstream", 5000),
    ]

    routes_2xx_gateway = [
        ("GET", "/web/products", 200, "172.20.0.2:80"),
        ("GET", "/web/", 200, "172.20.0.3:80"),
        ("GET", "/api/orders/ok", 200, "172.20.0.4:8001"),
        ("POST", "/api/orders", 201, "172.20.0.4:8001"),
    ]
    routes_4xx_gateway = [
        ("GET", "/web/not-found", 404, "172.20.0.2:80"),
        ("GET", "/api/orders/bad-request", 400, "172.20.0.4:8001"),
        ("GET", "/api/orders/unauthorized", 401, "172.20.0.4:8001"),
        ("GET", "/api/orders/rate-limit", 429, "172.20.0.4:8001"),
    ]
    routes_5xx_gateway = [
        ("GET", "/api/orders/crash", 500, "172.20.0.4:8001"),
        ("GET", "/api/orders/critical", 500, "172.20.0.4:8001"),
        ("GET", "/api/orders/timeout", 503, "172.20.0.4:8001"),
        ("GET", "/api/bad-gateway", 502, "127.0.0.1:59999"),
    ]

    user_agents = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0",
        "curl/8.7.1",
        "centralized-logging-bench/1.0",
    ]

    total_bytes = 0
    total_lines = 0
    class_totals: Counter[str] = Counter()
    file_stats: dict[str, dict[str, Any]] = {}

    for filename, service, instance, role, line_count in specs:
        n_2xx = int(line_count * 0.80)
        n_4xx = int(line_count * 0.14)
        n_5xx = line_count - n_2xx - n_4xx
        classes = (["2xx"] * n_2xx) + (["4xx"] * n_4xx) + (["5xx"] * n_5xx)
        rng.shuffle(classes)

        target_positions: dict[int, str] = {}
        if role == "gateway":
            five_xx_indices = [i for i, c in enumerate(classes) if c == "5xx"]
            step = max(1, len(five_xx_indices) // 10)
            for t_idx in range(10):
                pos = five_xx_indices[min(t_idx * step, len(five_xx_indices) - 1)]
                target_positions[pos] = f"bench-target-{t_idx + 1:04d}"

        file_path = output_dir / filename
        with file_path.open("w", encoding="utf-8", newline="\n") as fp:
            for idx, s_class in enumerate(classes):
                ts = start_ts + timedelta(seconds=(300.0 * idx) / max(1, line_count - 1))
                ts_iso = ts.isoformat(timespec="seconds")

                if role == "gateway":
                    if s_class == "2xx":
                        method, uri, status, upstream_addr = routes_2xx_gateway[idx % len(routes_2xx_gateway)]
                        level = "INFO"
                    elif s_class == "4xx":
                        method, uri, status, upstream_addr = routes_4xx_gateway[idx % len(routes_4xx_gateway)]
                        level = "WARN"
                    else:
                        method, uri, status, upstream_addr = routes_5xx_gateway[idx % len(routes_5xx_gateway)]
                        level = "ERROR"
                    req_time = round(rng.uniform(0.002, 0.085), 3)
                    upstream_rt = 0.0 if status == 502 else round(max(0.001, req_time - 0.001), 3)
                else:
                    if s_class == "2xx":
                        method, uri, status, level = "GET", "/web/products" if idx % 2 == 0 else "/web/", 200, "INFO"
                    elif s_class == "4xx":
                        method, uri, status, level = "GET", "/web/not-found", 404, "WARN"
                    else:
                        method, uri, status, level = "GET", "/web/error", 500, "ERROR"
                    upstream_addr = ""
                    req_time = round(rng.uniform(0.001, 0.025), 3)
                    upstream_rt = 0.0

                req_id = target_positions.get(idx, f"bench-{instance}-{idx:06d}")
                if idx in target_positions:
                    method, uri, status, level = "GET", "/api/orders/crash", 500, "ERROR"
                    upstream_addr = "172.20.0.4:8001"

                record = {
                    "timestamp": ts_iso,
                    "app": "nginx",
                    "log_type": "nginx_access",
                    "service": service,
                    "instance": instance,
                    "role": role,
                    "level": level,
                    "status": status,
                    "status_class": s_class,
                    "method": method,
                    "uri": uri,
                    "request_id": req_id,
                    "remote_addr": f"172.20.0.{(idx % 20) + 10}",
                    "upstream_addr": upstream_addr,
                    "request_time": req_time,
                    "upstream_response_time": upstream_rt,
                    "body_bytes_sent": rng.randint(64, 2048),
                    "http_user_agent": user_agents[idx % len(user_agents)],
                    "batch_id": batch_id,
                }
                line = json.dumps(record, separators=(",", ":")) + "\n"
                fp.write(line)
                class_totals[s_class] += 1

        size_bytes = file_path.stat().st_size
        total_bytes += size_bytes
        total_lines += line_count
        file_stats[filename] = {"lines": line_count, "bytes": size_bytes}

    return {
        "mode": "dataset-20k",
        "batch_id": batch_id,
        "output_dir": str(output_dir),
        "total_lines": total_lines,
        "total_bytes": total_bytes,
        "total_mb": round(total_bytes / (1024 * 1024), 3),
        "status_classes": dict(sorted(class_totals.items())),
        "files": file_stats,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Traffic & dataset generator for Centralized Logging Lab.")
    parser.add_argument(
        "--mode",
        choices=["mixed", "deterministic", "spike-5xx", "d03", "d04", "pii", "ok-burst", "dataset-20k"],
        default="mixed",
        help="Traffic generation profile.",
    )
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help="Gateway base URL.")
    parser.add_argument("--count", type=int, default=None, help="Number of requests for counted modes.")
    parser.add_argument("--batch", default="", help="Value for X-Demo-Batch header / batch_id field.")
    parser.add_argument("--interval", type=float, default=0.0, help="Fixed sleep between requests in seconds.")
    parser.add_argument("--duration", type=float, default=0.0, help="Target total duration in seconds (mixed mode).")
    parser.add_argument("--seed", type=int, default=42, help="Deterministic RNG seed.")
    parser.add_argument("--output-dir", default="tmp/bench-20k", help="Output directory for dataset-20k.")
    args = parser.parse_args()

    batch = args.batch
    if not batch:
        default_batches = {
            "mixed": "mixed-run",
            "deterministic": "d02-filter",
            "spike-5xx": "d07-spike",
            "d03": "d03-trace",
            "d04": "d04-multi-01",
            "pii": "d06-pii-01",
            "ok-burst": "d05-outage-001",
            "dataset-20k": "bench-20k",
        }
        batch = default_batches[args.mode]

    default_counts = {
        "mixed": 100,
        "deterministic": 100,
        "spike-5xx": 40,
        "d03": 4,
        "d04": 5,
        "pii": 10,
        "ok-burst": 200,
        "dataset-20k": 20000,
    }
    count = args.count if args.count is not None else default_counts[args.mode]

    if args.mode == "mixed":
        result = run_mixed(args.base_url, count, batch, args.interval, args.duration, args.seed)
    elif args.mode == "deterministic":
        result = run_deterministic(args.base_url, batch, args.interval)
    elif args.mode == "spike-5xx":
        result = run_spike_5xx(args.base_url, count, batch, args.interval)
    elif args.mode == "d03":
        result = run_d03(args.base_url, batch)
    elif args.mode == "d04":
        result = run_d04(args.base_url, count, batch)
    elif args.mode == "pii":
        result = run_pii(args.base_url, batch)
    elif args.mode == "ok-burst":
        result = run_ok_burst(args.base_url, count, batch, args.interval)
    else:
        result = generate_dataset_20k(Path(args.output_dir), batch, args.seed)

    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
