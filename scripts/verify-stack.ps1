[CmdletBinding()]
param(
    [switch]$CleanStart,
    [string]$EvidenceDir = ''
)

$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot

function Resolve-PythonInvocation {
    foreach ($candidate in @('python', 'py')) {
        $cmd = Get-Command $candidate -ErrorAction SilentlyContinue
        if ($null -eq $cmd) { continue }
        try {
            $ver = & $candidate --version 2>&1
            if ($LASTEXITCODE -eq 0 -and $ver -match 'Python 3\.') {
                return $candidate
            }
        }
        catch {
            continue
        }
    }
    throw 'Python 3 not found on PATH (checked python and py).'
}

$PyCmd = Resolve-PythonInvocation
$TotalSw = [System.Diagnostics.Stopwatch]::StartNew()

Push-Location $RepoRoot
try {
    if ($CleanStart) {
        Write-Host '[verify-stack] CleanStart enabled: resetting environment and starting --profile all...' -ForegroundColor Cyan
        & powershell -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'reset-env.ps1') -PurgeVolumes
        if ($LASTEXITCODE -ne 0) { throw 'reset-env.ps1 failed.' }

        $BootSw = [System.Diagnostics.Stopwatch]::StartNew()
        & docker compose --profile all up -d --wait
        if ($LASTEXITCODE -ne 0) { throw 'docker compose --profile all up failed.' }

        & powershell -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'init-efk.ps1')
        if ($LASTEXITCODE -ne 0) { throw 'init-efk.ps1 failed.' }
        $BootSw.Stop()
        $bootSeconds = [math]::Round($BootSw.Elapsed.TotalSeconds, 2)
        Write-Host "[verify-stack] Cold-start readiness completed in ${bootSeconds}s (NFR-04 <= 90s)." -ForegroundColor Green
    }
    else {
        $running = & docker compose --profile all ps --services --filter 'status=running'
        if (($running | Measure-Object).Count -lt 11) {
            Write-Host '[verify-stack] Starting --profile all and running init-efk.ps1...' -ForegroundColor Cyan
            & docker compose --profile all up -d --wait
            if ($LASTEXITCODE -ne 0) { throw 'docker compose --profile all up failed.' }
            & powershell -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'init-efk.ps1')
            if ($LASTEXITCODE -ne 0) { throw 'init-efk.ps1 failed.' }
        }
        $bootSeconds = $null
    }

    $batchPrefix = "verify-$((Get-Date).ToString('yyyyMMddHHmmss'))"
    Write-Host "[verify-stack] Pumping verification traffic (prefix=$batchPrefix)..." -ForegroundColor Cyan

    & $PyCmd (Join-Path $PSScriptRoot 'traffic_generator.py') --mode deterministic --batch "${batchPrefix}-det" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'traffic_generator deterministic failed.' }
    & $PyCmd (Join-Path $PSScriptRoot 'traffic_generator.py') --mode d03 --batch "${batchPrefix}-d03" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'traffic_generator d03 failed.' }
    & $PyCmd (Join-Path $PSScriptRoot 'traffic_generator.py') --mode d04 --count 5 --batch "${batchPrefix}-d04" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'traffic_generator d04 failed.' }
    & $PyCmd (Join-Path $PSScriptRoot 'traffic_generator.py') --mode pii --batch "${batchPrefix}-pii" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'traffic_generator pii failed.' }

    Write-Host '[verify-stack] Running JSON Schema & Multiline Contract validation (D09)...' -ForegroundColor Cyan
    $contractJson = & $PyCmd (Join-Path $PSScriptRoot 'validate_contracts.py')
    if ($LASTEXITCODE -ne 0) {
        Write-Host $contractJson
        throw 'validate_contracts.py failed!'
    }

    if ($EvidenceDir) {
        New-Item -ItemType Directory -Path $EvidenceDir -Force | Out-Null
        [System.IO.File]::WriteAllText((Join-Path (Resolve-Path $EvidenceDir).Path 'validate-contracts.json'), ($contractJson -join "`n") + "`n", [System.Text.UTF8Encoding]::new($false))
    }

    Write-Host '[verify-stack] Waiting up to 20s for EFK and Loki ingestion, then asserting D01-D04, D06, NFR-05...' -ForegroundColor Cyan

    $pyAssertScript = @'
import base64, http.client, json, os, sys, time, urllib.error, urllib.parse, urllib.request

batch_prefix = sys.argv[1]
# Grafana anonymous role is Viewer (docker-compose.yml); datasource & provisioning APIs need admin.
GF_AUTH = {"Authorization": "Basic " + base64.b64encode(b"admin:admin").decode("ascii")}
evidence_dir = sys.argv[2] if len(sys.argv) > 2 else ""

def http_json(url, method="GET", body=None, headers=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    hdrs = dict(headers or {})
    hdrs.setdefault("Connection", "close")
    if body is not None:
        hdrs.setdefault("Content-Type", "application/json")
    for attempt in range(3):
        req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read().decode("utf-8"))
        except (ConnectionResetError, http.client.RemoteDisconnected, urllib.error.URLError):
            if attempt < 2:
                time.sleep(0.05)
                continue
            raise
    raise RuntimeError(f"http_json failed for {url}")

def es_search(index_pat, query_body):
    _, data = http_json(f"http://127.0.0.1:9200/{index_pat}/_search", method="POST", body=query_body)
    return data

def es_count(index_pat, query_body):
    _, data = http_json(f"http://127.0.0.1:9200/{index_pat}/_count", method="POST", body=query_body)
    return int(data["count"])

def loki_instant(expr):
    qs = urllib.parse.urlencode({"query": expr})
    _, data = http_json(f"http://127.0.0.1:3100/loki/api/v1/query?{qs}")
    return data["data"]["result"]

def loki_range(expr, limit=200):
    now_ns = int(time.time() * 1e9)
    start_ns = now_ns - 900 * 10**9
    qs = urllib.parse.urlencode({"query": expr, "start": str(start_ns), "end": str(now_ns), "limit": str(limit)})
    _, data = http_json(f"http://127.0.0.1:3100/loki/api/v1/query_range?{qs}")
    return data["data"]["result"]

# Wait until both ES and Loki finish ingesting deterministic (100 gateway), d04 (5 multiline), and pii (3 multiline)
det_batch = f"{batch_prefix}-det"
d04_batch = f"{batch_prefix}-d04"
pii_batch = f"{batch_prefix}-pii"

deadline = time.time() + 20
ingested = False
while time.time() < deadline:
    try:
        es_det = es_count("nginx-logs-*", {"query": {"bool": {"must": [{"term": {"instance": "nginx-gateway-1"}}, {"term": {"batch_id": det_batch}}]}}})
        es_mul = es_count("app-logs-*", {"query": {"bool": {"must": [{"term": {"log_type": "app_multiline"}}, {"term": {"batch_id": d04_batch}}]}}})
        es_pii_mul = es_count("app-logs-*", {"query": {"bool": {"must": [{"term": {"log_type": "app_multiline"}}, {"term": {"batch_id": pii_batch}}]}}})
        lk_det_r = loki_instant(f'sum(count_over_time({{app="nginx", instance="nginx-gateway-1"}} | json | batch_id="{det_batch}" [15m]))')
        lk_det = int(float(lk_det_r[0]["value"][1])) if lk_det_r else 0
        lk_mul_r = loki_instant(f'sum(count_over_time({{log_type="app_multiline"}} |= "[batch_id={d04_batch}]" [15m]))')
        lk_mul = int(float(lk_mul_r[0]["value"][1])) if lk_mul_r else 0
        lk_pii_r = loki_instant(f'sum(count_over_time({{log_type="app_multiline"}} |= "[batch_id={pii_batch}]" [15m]))')
        lk_pii_mul = int(float(lk_pii_r[0]["value"][1])) if lk_pii_r else 0
        if es_det == 100 and es_mul == 5 and es_pii_mul == 3 and lk_det == 100 and lk_mul == 5 and lk_pii_mul == 3:
            ingested = True
            break
    except Exception:
        pass
    time.sleep(1)

if not ingested:
    raise RuntimeError(
        f"Ingestion incomplete before timeout: es_det={locals().get('es_det')} es_mul={locals().get('es_mul')} "
        f"es_pii_mul={locals().get('es_pii_mul')} lk_det={locals().get('lk_det')} lk_mul={locals().get('lk_mul')} lk_pii_mul={locals().get('lk_pii_mul')}"
    )

checks = []
def record(cid, ok, detail):
    checks.append({"check": cid, "status": "PASS" if ok else "FAIL", "detail": detail})
    if not ok:
        raise AssertionError(f"{cid} FAILED: {detail}")

# 1. Endpoint & provisioning checks
# Fluent Bit Health_Check On: plain-text "ok" (HTTP 200) or "error" (HTTP 500), not JSON
try:
    with urllib.request.urlopen("http://127.0.0.1:2020/api/v1/health", timeout=10) as r:
        flb_status, flb_body = r.status, r.read().decode("utf-8").strip()
except urllib.error.HTTPError as e:
    flb_status, flb_body = e.code, e.read().decode("utf-8", "replace").strip()
_, gf_ds = http_json("http://127.0.0.1:3000/api/datasources", headers=GF_AUTH)
_, gf_dash = http_json("http://127.0.0.1:3000/api/search?type=dash-db", headers=GF_AUTH)
_, gf_rules = http_json("http://127.0.0.1:3000/api/v1/provisioning/alert-rules", headers=GF_AUTH)
_, kbn_dv = http_json("http://127.0.0.1:5601/api/data_views", headers={"kbn-xsrf": "true"})
_, wh_alerts = http_json("http://127.0.0.1:9099/alerts")
flb_ok = flb_status == 200 and flb_body == "ok"
record(
    "HEALTH_PROVISIONING",
    flb_ok and len(gf_dash) >= 2 and any(r.get("title") == "NginxHigh5xxSpike" for r in gf_rules) and len(kbn_dv.get("data_view", [])) >= 3 and isinstance(wh_alerts, list),
    f"flb_ok={flb_ok} gf_ds={len(gf_ds)} gf_dash={len(gf_dash)} gf_rules={len(gf_rules)} kbn_dv={len(kbn_dv.get('data_view', []))}",
)

# 2. D01 - 4 source instances on both EFK & Loki
es_inst = {b["key"]: b["doc_count"] for b in es_search("nginx-logs-*,app-logs-*", {"size": 0, "aggs": {"inst": {"terms": {"field": "instance", "size": 10}}}})["aggregations"]["inst"]["buckets"]}
lk_inst = {r["metric"]["instance"]: int(float(r["value"][1])) for r in loki_instant('sum by (instance) (count_over_time({app=~"nginx|app"}[15m]))')}
expected_inst = {"nginx-gateway-1", "nginx-web-1", "nginx-web-2", "order-service-1"}
record("D01_MULTI_INSTANCE", expected_inst.issubset(es_inst.keys()) and expected_inst.issubset(lk_inst.keys()), f"es={es_inst} loki={lk_inst}")

# 3. D02 - exact 50/30/20 on gateway + 5 app levels on both EFK & Loki (scoped to det_batch)
es_cls = {b["key"]: b["doc_count"] for b in es_search("nginx-logs-*", {"size": 0, "query": {"bool": {"must": [{"term": {"instance": "nginx-gateway-1"}}, {"term": {"batch_id": det_batch}}]}}, "aggs": {"cls": {"terms": {"field": "status_class"}}}})["aggregations"]["cls"]["buckets"]}
lk_cls = {r["metric"]["status_class"]: int(float(r["value"][1])) for r in loki_instant(f'sum by (status_class) (count_over_time({{app="nginx", instance="nginx-gateway-1"}} | json | batch_id="{det_batch}" [15m]))')}
expected_cls = {"2xx": 50, "4xx": 30, "5xx": 20}

es_lvl = {b["key"]: b["doc_count"] for b in es_search("app-logs-*", {"size": 0, "query": {"bool": {"must": [{"term": {"log_type": "app_json"}}, {"term": {"batch_id": det_batch}}]}}, "aggs": {"lvl": {"terms": {"field": "level", "size": 10}}}})["aggregations"]["lvl"]["buckets"]}
lk_lvl = {r["metric"]["level"]: int(float(r["value"][1])) for r in loki_instant(f'sum by (level) (count_over_time({{app="app", log_type="app_json"}} | json | batch_id="{det_batch}" [15m]))')}
expected_lvls = {"DEBUG", "INFO", "WARN", "ERROR", "CRITICAL"}
record(
    "D02_FILTER_AND_LEVELS",
    es_cls == expected_cls and lk_cls == expected_cls and expected_lvls.issubset(es_lvl.keys()) and expected_lvls.issubset(lk_lvl.keys()),
    f"es_cls={es_cls} lk_cls={lk_cls} es_lvl={es_lvl} lk_lvl={lk_lvl}",
)

# 4. D03 - X-Request-ID correlation & slow >= 0.5s
d03_batch = f"{batch_prefix}-d03"
es_trace = es_count("nginx-logs-*,app-logs-*", {"query": {"bool": {"must": [{"term": {"request_id": "demo-trace-crit-01"}}, {"term": {"batch_id": d03_batch}}]}}})
lk_trace = sum(len(s["values"]) for s in loki_range(f'{{log_type=~"nginx_access|app_json"}} |= "{d03_batch}" | json | request_id="demo-trace-crit-01" | batch_id="{d03_batch}"'))
es_slow = es_count("nginx-logs-*", {"query": {"bool": {"must": [{"term": {"instance": "nginx-gateway-1"}}, {"term": {"batch_id": d03_batch}}, {"range": {"request_time": {"gte": 0.5}}}]}}})
lk_slow = sum(len(s["values"]) for s in loki_range(f'{{app="nginx", instance="nginx-gateway-1"}} |= "{d03_batch}" | json | batch_id="{d03_batch}" | request_time >= 0.5'))
record("D03_TRACE_AND_SLOW", es_trace >= 2 and lk_trace >= 2 and es_slow >= 3 and lk_slow >= 3, f"es_trace={es_trace} lk_trace={lk_trace} es_slow={es_slow} lk_slow={lk_slow}")

# 5. D04 - Multiline grouping count == 5 on both EFK & Loki
record("D04_MULTILINE_GROUPING", es_mul == 5 and lk_mul == 5, f"es_multiline={es_mul} loki_multiline={lk_mul}")

# 6. D06 - PII masking 0 raw hits + redacted tags present on both EFK & Loki
raw_pii = ["nguyenvana.test@example.com", "0987654321", "4532-1111-2222-3333", "secretDemoToken123"]
es_raw_hits = {v: es_count("nginx-logs-*,app-logs-*", {"query": {"query_string": {"query": f'"{v}"'}}}) for v in raw_pii}
lk_raw_hits = {v: sum(len(s["values"]) for s in loki_range(f'{{app=~"nginx|app"}} |= "{v}"')) for v in raw_pii}
redacted_tags = ["[REDACTED_EMAIL]", "[REDACTED_PHONE]", "[REDACTED_CARD]", "[REDACTED_TOKEN]"]
lk_redacted = {t: sum(len(s["values"]) for s in loki_range(f'{{app="app"}} |= "{pii_batch}" |= "{t}"')) for t in redacted_tags}
es_redacted = {t: es_count("app-logs-*", {"query": {"bool": {"must": [{"term": {"batch_id": pii_batch}}, {"query_string": {"query": f'"{t}"'}}]}}}) for t in redacted_tags}
record(
    "D06_PII_MASKING",
    all(v == 0 for v in es_raw_hits.values())
    and all(v == 0 for v in lk_raw_hits.values())
    and all(v > 0 for v in lk_redacted.values())
    and all(v > 0 for v in es_redacted.values()),
    f"es_raw={es_raw_hits} lk_raw={lk_raw_hits} es_redacted={es_redacted} lk_redacted={lk_redacted}",
)

# 7. NFR-05 - Loki label cardinality hygiene
_, lk_labels_resp = http_json("http://127.0.0.1:3100/loki/api/v1/labels")
lk_labels = set(lk_labels_resp.get("data", []))
forbidden = {"request_id", "uri", "remote_addr", "batch_id", "filename"}
allowed_labels = {"app", "log_type", "service", "instance", "level", "status_class"}
# Exactly the 6 contracted labels: catches forbidden high-cardinality labels AND auto-added ones (e.g. Loki 3 service_name)
record("NFR05_LOKI_LABELS", lk_labels.isdisjoint(forbidden) and lk_labels == allowed_labels, f"labels={sorted(lk_labels)} extra={sorted(lk_labels - allowed_labels)}")

out = {"status": "PASS", "batch_prefix": batch_prefix, "checks": checks}
print(json.dumps(out, indent=2, ensure_ascii=False))
if evidence_dir:
    with open(os.path.join(evidence_dir, "verify-assertions.json"), "w", encoding="utf-8") as fp:
        json.dump(out, fp, indent=2, ensure_ascii=False)
'@

    $tmpPy = Join-Path ([System.IO.Path]::GetTempPath()) "verify-stack-$([guid]::NewGuid().ToString('N')).py"
    [System.IO.File]::WriteAllText($tmpPy, $pyAssertScript, [System.Text.UTF8Encoding]::new($false))
    try {
        $assertOut = & $PyCmd $tmpPy $batchPrefix $EvidenceDir
        if ($LASTEXITCODE -ne 0) {
            Write-Host $assertOut
            throw 'Stack verification assertions failed.'
        }
        Write-Host $assertOut
    }
    finally {
        Remove-Item -Path $tmpPy -Force -ErrorAction SilentlyContinue
    }

    $TotalSw.Stop()
    if ($null -ne $bootSeconds -and $bootSeconds -gt 90) {
        throw "Cold-start readiness took ${bootSeconds}s (> 90s NFR-04 threshold)."
    }

    Write-Host "[verify-stack] ALL CHECKS PASSED in $([math]::Round($TotalSw.Elapsed.TotalSeconds, 2))s." -ForegroundColor Green
}
finally {
    Pop-Location
}
