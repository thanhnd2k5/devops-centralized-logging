#!/usr/bin/env python3
"""Stdlib-only JSON Schema & Multiline Contract Validator for Centralized Logging Lab."""

from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
NGINX_SCHEMA_PATH = REPO_ROOT / "docs" / "contracts" / "nginx-access-log.v1.json"
APP_SCHEMA_PATH = REPO_ROOT / "docs" / "contracts" / "app-log.v1.json"

MULTILINE_FIRST_LINE_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3} \[(DEBUG|INFO|WARN|ERROR|CRITICAL)\]"
)


def is_valid_iso_datetime(value: str) -> bool:
    """Validate RFC 3339 / ISO-8601 date-time strings including Z and +HH:MM offsets."""
    if not isinstance(value, str) or "T" not in value:
        return False
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError:
        return False
    return dt.tzinfo is not None


def validate_against_schema(record: Any, schema: dict[str, Any], path: str = "$") -> list[str]:
    """Validate a JSON object against the Draft 2020-12 subset used in docs/contracts/*.json."""
    errors: list[str] = []
    expected_type = schema.get("type")

    if expected_type == "object":
        if not isinstance(record, dict):
            return [f"{path}: expected object, got {type(record).__name__}"]
        required = schema.get("required", [])
        for key in required:
            if key not in record:
                errors.append(f"{path}.{key}: missing required field")
        properties = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            extra = sorted(set(record.keys()) - set(properties.keys()))
            if extra:
                errors.append(f"{path}: unexpected additional properties {extra}")
        for key, prop_schema in properties.items():
            if key in record:
                errors.extend(validate_against_schema(record[key], prop_schema, f"{path}.{key}"))
        return errors

    if expected_type == "string":
        if not isinstance(record, str):
            return [f"{path}: expected string, got {type(record).__name__}"]
        if "const" in schema and record != schema["const"]:
            errors.append(f"{path}: expected const {schema['const']!r}, got {record!r}")
        if "enum" in schema and record not in schema["enum"]:
            errors.append(f"{path}: value {record!r} not in enum {schema['enum']}")
        if "minLength" in schema and len(record) < schema["minLength"]:
            errors.append(f"{path}: length {len(record)} < minLength {schema['minLength']}")
        if "pattern" in schema and re.search(schema["pattern"], record) is None:
            errors.append(f"{path}: value {record!r} does not match pattern {schema['pattern']!r}")
        if schema.get("format") == "date-time" and not is_valid_iso_datetime(record):
            errors.append(f"{path}: invalid ISO-8601 date-time {record!r}")
        return errors

    if expected_type == "integer":
        if isinstance(record, bool) or not isinstance(record, int):
            return [f"{path}: expected integer, got {type(record).__name__} ({record!r})"]
        if "minimum" in schema and record < schema["minimum"]:
            errors.append(f"{path}: value {record} < minimum {schema['minimum']}")
        if "maximum" in schema and record > schema["maximum"]:
            errors.append(f"{path}: value {record} > maximum {schema['maximum']}")
        return errors

    if expected_type == "number":
        if isinstance(record, bool) or not isinstance(record, (int, float)):
            return [f"{path}: expected number, got {type(record).__name__} ({record!r})"]
        if math.isnan(record) or math.isinf(record):
            return [f"{path}: non-finite number {record!r}"]
        if "minimum" in schema and record < schema["minimum"]:
            errors.append(f"{path}: value {record} < minimum {schema['minimum']}")
        if "maximum" in schema and record > schema["maximum"]:
            errors.append(f"{path}: value {record} > maximum {schema['maximum']}")
        return errors

    return errors


def read_docker_file(container: str, container_path: str) -> str:
    """Read a file from a running container via docker exec."""
    proc = subprocess.run(
        ["docker", "exec", container, "sh", "-c", f"test -f '{container_path}' && cat '{container_path}' || true"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"Failed reading {container}:{container_path}: {proc.stderr.strip()}")
    return proc.stdout


def validate_json_lines(
    name: str,
    content: str,
    schema: dict[str, Any],
    *,
    batch_filter: str = "",
    max_errors: int = 20,
) -> dict[str, Any]:
    """Validate NDJSON log lines against a schema."""
    lines = [line for line in content.splitlines() if line.strip()]
    checked = 0
    invalid = 0
    samples: list[str] = []

    for lineno, raw in enumerate(lines, start=1):
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError as exc:
            invalid += 1
            if len(samples) < max_errors:
                samples.append(f"{name}:{lineno}: JSONDecodeError: {exc}")
            continue

        if batch_filter and isinstance(obj, dict) and obj.get("batch_id") != batch_filter:
            continue

        checked += 1
        errs = validate_against_schema(obj, schema)
        if errs:
            invalid += 1
            if len(samples) < max_errors:
                samples.append(f"{name}:{lineno}: {'; '.join(errs)}")

    return {
        "source": name,
        "total_lines": len(lines),
        "checked_records": checked,
        "invalid_records": invalid,
        "errors": samples,
    }


def validate_multiline(name: str, content: str, *, batch_filter: str = "") -> dict[str, Any]:
    """Validate multiline traceback log structure against the Mục 4.3 first-line regex."""
    lines = [line for line in content.splitlines() if line.strip()]
    events: list[list[str]] = []
    orphan_lines: list[str] = []

    for lineno, line in enumerate(lines, start=1):
        if MULTILINE_FIRST_LINE_RE.match(line):
            events.append([line])
        elif events:
            events[-1].append(line)
        else:
            orphan_lines.append(f"{name}:{lineno}: line before any valid event header: {line[:80]}")

    if batch_filter:
        token = f"[batch_id={batch_filter}]"
        events = [ev for ev in events if token in ev[0]]

    multi_events = [ev for ev in events if len(ev) >= 4]
    invalid_events = [ev[0][:100] for ev in events if len(ev) < 4]

    errors = list(orphan_lines[:10])
    for bad in invalid_events[:10]:
        errors.append(f"{name}: event has fewer than 4 lines (expected traceback): {bad}")

    return {
        "source": name,
        "total_physical_lines": len(lines),
        "events_detected": len(events),
        "multiline_events_valid": len(multi_events),
        "invalid_records": len(orphan_lines) + len(invalid_events),
        "errors": errors,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate Nginx JSON, App JSON, and Multiline log contracts.")
    parser.add_argument(
        "--container",
        default="order-service",
        help="Running container mounting shared-logs at /var/log/shared (ignored if --local-dir is set).",
    )
    parser.add_argument(
        "--local-dir",
        default="",
        help="Validate log files from a local directory instead of Docker container (expects nginx/ and app/ or *.log).",
    )
    parser.add_argument("--batch", default="", help="Optional batch_id filter.")
    parser.add_argument("--allow-empty", action="store_true", help="Do not fail when a log source has 0 records.")
    parser.add_argument("--skip-multiline", action="store_true", help="Skip multiline log check (e.g. nginx-only dataset).")
    parser.add_argument("--skip-app", action="store_true", help="Skip app JSON log check (e.g. nginx-only dataset).")
    args = parser.parse_args()

    nginx_schema = json.loads(NGINX_SCHEMA_PATH.read_text(encoding="utf-8"))
    app_schema = json.loads(APP_SCHEMA_PATH.read_text(encoding="utf-8"))

    nginx_sources = [
        ("gateway.access.json.log", "/var/log/shared/nginx/gateway.access.json.log"),
        ("web-1.access.json.log", "/var/log/shared/nginx/web-1.access.json.log"),
        ("web-2.access.json.log", "/var/log/shared/nginx/web-2.access.json.log"),
    ]
    app_source = ("order-service.app.json.log", "/var/log/shared/app/order-service.app.json.log")
    multi_source = ("order-service.multiline.log", "/var/log/shared/app/order-service.multiline.log")

    def load_text(filename: str, container_path: str, subdir: str) -> str:
        if args.local_dir:
            base = Path(args.local_dir)
            for candidate in (base / subdir / filename, base / filename):
                if candidate.exists():
                    return candidate.read_text(encoding="utf-8")
            return ""
        return read_docker_file(args.container, container_path)

    results: list[dict[str, Any]] = []
    failed = False

    for fname, cpath in nginx_sources:
        content = load_text(fname, cpath, "nginx")
        res = validate_json_lines(fname, content, nginx_schema, batch_filter=args.batch)
        results.append(res)
        if res["invalid_records"] > 0 or (not args.allow_empty and res["checked_records"] == 0):
            failed = True

    if not args.skip_app:
        fname, cpath = app_source
        content = load_text(fname, cpath, "app")
        res = validate_json_lines(fname, content, app_schema, batch_filter=args.batch)
        results.append(res)
        if res["invalid_records"] > 0 or (not args.allow_empty and res["checked_records"] == 0):
            failed = True

    if not args.skip_multiline:
        fname, cpath = multi_source
        content = load_text(fname, cpath, "app")
        res = validate_multiline(fname, content, batch_filter=args.batch)
        results.append(res)
        if res["invalid_records"] > 0 or (not args.allow_empty and res["multiline_events_valid"] == 0):
            failed = True

    summary = {
        "status": "FAIL" if failed else "PASS",
        "batch_filter": args.batch or None,
        "results": results,
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
