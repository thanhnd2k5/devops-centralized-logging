"""Static config, PII regex, Kibana saved-objects, and dataset-20k tests."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import traffic_generator  # noqa: E402
import validate_contracts  # noqa: E402


def _extract_alloy_replace_stages(alloy_text: str) -> list[tuple[str, str]]:
    """Extract stage.replace (expression, replace) pairs from Alloy HCL config."""
    pattern = re.compile(
        r'stage\.replace\s*\{\s*expression\s*=\s*"((?:\\.|[^"\\])*)"\s*replace\s*=\s*"((?:\\.|[^"\\])*)"\s*\}',
        re.S,
    )
    stages: list[tuple[str, str]] = []
    for expr_raw, repl_raw in pattern.findall(alloy_text):
        expr = expr_raw.replace(r"\\", "\\").replace(r'\"', '"')
        repl = repl_raw.replace(r"\\", "\\").replace(r'\"', '"')
        stages.append((expr, repl))
    return stages


def _apply_alloy_pii(line: str, stages: list[tuple[str, str]]) -> str:
    """Emulate Grafana Alloy stage.replace capture-group pii replacement."""
    out = line
    for expr, repl in stages:
        compiled = re.compile(expr)
        while True:
            m = compiled.search(out)
            if not m or "pii" not in m.groupdict():
                break
            start, end = m.span("pii")
            out = out[:start] + repl + out[end:]
    return out


def test_yaml_and_json_configs_are_valid() -> None:
    yaml_files = [
        REPO_ROOT / "docker-compose.yml",
        REPO_ROOT / "infra" / "loki" / "loki-config.yaml",
        *sorted((REPO_ROOT / "infra" / "loki" / "grafana" / "provisioning").rglob("*.yaml")),
    ]
    ci_file = REPO_ROOT / ".github" / "workflows" / "ci.yml"
    if ci_file.exists():
        yaml_files.append(ci_file)

    for yf in yaml_files:
        parsed = yaml.safe_load(yf.read_text(encoding="utf-8"))
        assert isinstance(parsed, dict), f"Invalid YAML object in {yf}"

    json_files = [
        *sorted((REPO_ROOT / "docs" / "contracts").glob("*.json")),
        *sorted((REPO_ROOT / "infra" / "efk" / "elasticsearch").glob("*.json")),
        *sorted((REPO_ROOT / "infra" / "loki" / "grafana" / "provisioning").rglob("*.json")),
        REPO_ROOT / "frontend" / "package.json",
    ]
    for jf in json_files:
        json.loads(jf.read_text(encoding="utf-8"))


def test_kibana_saved_objects_and_fluent_bit_hardening() -> None:
    ndjson_path = REPO_ROOT / "infra" / "efk" / "kibana" / "saved-objects.ndjson"
    objs = [json.loads(line) for line in ndjson_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    ids = {o["id"] for o in objs}
    assert {"nginx-logs-dv", "app-logs-dv", "all-logs-dv", "app-pii-redacted", "cross-tier-trace"}.issubset(ids)

    dash = next(o for o in objs if o["type"] == "dashboard")
    panels = json.loads(dash["attributes"]["panelsJSON"])
    assert len(panels) >= 7
    for ref in dash["references"]:
        assert ref["id"] in ids

    flb_conf = (REPO_ROOT / "infra" / "efk" / "fluent-bit" / "fluent-bit.conf").read_text(encoding="utf-8")
    assert "Health_Check              On" in flb_conf
    assert "Generate_ID         On" in flb_conf
    assert "flb_tail_nginx.db" in flb_conf
    assert "flb_tail_app.db" in flb_conf
    assert "flb_tail_multiline.db" in flb_conf

    loki_conf = yaml.safe_load((REPO_ROOT / "infra" / "loki" / "loki-config.yaml").read_text(encoding="utf-8"))
    assert loki_conf["limits_config"]["discover_service_name"] == []


def test_alloy_pii_masking_variants_and_json_integrity() -> None:
    alloy_text = (REPO_ROOT / "infra" / "loki" / "alloy" / "config.alloy").read_text(encoding="utf-8")
    stages = _extract_alloy_replace_stages(alloy_text)
    assert len(stages) == 13
    json_stages = stages[:7]
    multiline_stages = stages[7:]

    sample = json.dumps(
        {
            "timestamp": "2026-12-10T23:40:14.123Z",
            "level": "DEBUG",
            "message": (
                "email=nguyenvana.test@example.com phone1=0987654321 "
                "phone2=0987-654-321 phone3=+84987654321 phone4=+84 987 654 321 "
                "card=4532-1111-2222-3333 auth=Bearer eyJhbGciOiJIUzI1NiJ9.secretDemoToken123"
            ),
            "context": {"amount": 4111111111111111},
        },
        separators=(",", ":"),
    )
    masked = _apply_alloy_pii(sample, json_stages)
    parsed = json.loads(masked)  # must remain valid JSON

    assert parsed["timestamp"] == "2026-12-10T23:40:14.123Z"
    assert parsed["context"]["amount"] == "[REDACTED_CARD]"
    for raw_pii in (
        "nguyenvana.test@example.com",
        "0987654321",
        "0987-654-321",
        "+84987654321",
        "+84 987 654 321",
        "4532-1111-2222-3333",
        "secretDemoToken123",
    ):
        assert raw_pii not in masked
    assert "[REDACTED_EMAIL]" in masked
    assert masked.count("[REDACTED_PHONE]") == 4
    assert "[REDACTED_CARD]" in masked
    assert "[REDACTED_TOKEN]" in masked

    multiline_sample = (
        "2026-12-10 23:40:14,123 [ERROR] [service=order-service] [instance=order-service-1] "
        "[request_id=req-1] [batch_id=b1] Payment failed card 4532-1111-2222-3333 phone +84-987-654-321"
    )
    masked_multi = _apply_alloy_pii(multiline_sample, multiline_stages)
    assert masked_multi.startswith("2026-12-10 23:40:14,123 [ERROR]")
    assert "4532-1111-2222-3333" not in masked_multi
    assert "+84-987-654-321" not in masked_multi
    assert "[REDACTED_CARD]" in masked_multi
    assert "[REDACTED_PHONE]" in masked_multi


def test_dataset_20k_distribution_and_schema_compliance(tmp_path: Path) -> None:
    summary = traffic_generator.generate_dataset_20k(tmp_path, batch_id="bench-test", seed=42)
    assert summary["total_lines"] == 20000
    assert summary["status_classes"] == {"2xx": 16000, "4xx": 2800, "5xx": 1200}

    nginx_schema = json.loads((REPO_ROOT / "docs" / "contracts" / "nginx-access-log.v1.json").read_text(encoding="utf-8"))
    for fname in ("bench-gateway.access.json.log", "bench-web-1.access.json.log", "bench-web-2.access.json.log"):
        res = validate_contracts.validate_json_lines(fname, (tmp_path / fname).read_text(encoding="utf-8"), nginx_schema)
        assert res["invalid_records"] == 0, res["errors"]
