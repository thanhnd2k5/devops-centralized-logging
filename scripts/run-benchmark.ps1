[CmdletBinding()]
param(
    [string]$OutputDir = 'docs/evidence/D08-benchmark',
    [int]$IdleWaitSeconds = 30,
    [int]$QueryIterations = 3
)

$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot
$ResolvedOutputDir = Join-Path $RepoRoot $OutputDir
New-Item -ItemType Directory -Path $ResolvedOutputDir -Force | Out-Null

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

function Parse-SizeToMiB {
    param([string]$Val)
    $v = $Val.Trim()
    if ($v -match '^([0-9]+(?:\.[0-9]+)?)\s*(B|KiB|MiB|GiB|kB|MB|GB)$') {
        $num = [double]$Matches[1]
        switch ($Matches[2]) {
            'B'   { return $num / (1024 * 1024) }
            'KiB' { return $num / 1024 }
            'MiB' { return $num }
            'GiB' { return $num * 1024 }
            'kB'  { return ($num * 1000) / (1024 * 1024) }
            'MB'  { return ($num * 1000000) / (1024 * 1024) }
            'GB'  { return ($num * 1000000000) / (1024 * 1024) }
        }
    }
    return 0.0
}

function Sample-ProfileStats {
    param([string[]]$Containers)
    $rawLines = & docker stats --no-stream --format '{{.Name}}|{{.CPUPerc}}|{{.MemUsage}}' @Containers
    $totalMemMiB = 0.0
    $totalCpu = 0.0
    $perContainer = @{}
    foreach ($line in $rawLines) {
        if (-not $line -or -not ($line -match '\|')) { continue }
        $parts = $line -split '\|'
        $name = $parts[0].Trim()
        $cpu = [double](($parts[1] -replace '%', '').Trim())
        $memUsedStr = ($parts[2] -split '/')[0].Trim()
        $memMiB = Parse-SizeToMiB $memUsedStr
        $totalMemMiB += $memMiB
        $totalCpu += $cpu
        $perContainer[$name] = @{ cpu = $cpu; mem_mib = [math]::Round($memMiB, 2) }
    }
    return @{
        total_mem_mib = [math]::Round($totalMemMiB, 2)
        total_cpu_pct = [math]::Round($totalCpu, 2)
        containers    = $perContainer
    }
}

$PyCmd = Resolve-PythonInvocation
$ProfileContainers = @{
    efk  = @('elasticsearch', 'kibana', 'fluent-bit', 'nginx-gateway', 'nginx-web-1', 'nginx-web-2', 'order-service')
    loki = @('loki', 'alloy', 'grafana', 'alert-webhook', 'nginx-gateway', 'nginx-web-1', 'nginx-web-2', 'order-service')
}

$QueryHelperPy = @'
import http.client, json, statistics, sys, time, urllib.error, urllib.parse, urllib.request

def fetch_json(url, method="GET", body=None, timeout=30):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Connection": "close"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    for attempt in range(3):
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read().decode()
        except (ConnectionResetError, http.client.RemoteDisconnected, urllib.error.URLError):
            if attempt < 2:
                time.sleep(0.05)
                continue
            raise
    raise RuntimeError(f"fetch_json failed for {url}")

mode = sys.argv[1]
if mode == "count_es":
    _, txt = fetch_json("http://127.0.0.1:9200/nginx-logs-*/_count", method="POST", body={"query": {"term": {"batch_id": "bench-20k"}}}, timeout=5)
    print(json.loads(txt)["count"])
elif mode == "count_loki":
    qs = urllib.parse.urlencode({"query": 'sum(count_over_time({app="nginx"} |= "bench-20k" | json | batch_id="bench-20k" [30m]))'})
    _, txt = fetch_json(f"http://127.0.0.1:3100/loki/api/v1/query?{qs}", timeout=5)
    res = json.loads(txt)["data"]["result"]
    print(int(float(res[0]["value"][1])) if res else 0)
elif mode == "flush_es":
    for path in ("/nginx-logs-*/_refresh", "/nginx-logs-*/_forcemerge?max_num_segments=1"):
        fetch_json(f"http://127.0.0.1:9200{path}", method="POST", timeout=60)
    _, txt = fetch_json("http://127.0.0.1:9200/_cat/indices/nginx-logs-*?bytes=b&format=json", timeout=10)
    print(txt)
elif mode == "flush_loki":
    st, _ = fetch_json("http://127.0.0.1:3100/flush", method="POST", timeout=30)
    print("flush_status:", st)
elif mode == "queries":
    stack = sys.argv[2]
    iters = int(sys.argv[3])
    out = {}
    if stack == "efk":
        queries = {
            "Q1": ("POST", "http://127.0.0.1:9200/nginx-logs-*/_search", {"size": 100, "sort": [{"@timestamp": "desc"}], "query": {"term": {"status_class": "5xx"}}}),
            "Q2": ("POST", "http://127.0.0.1:9200/nginx-logs-*/_search", {"size": 0, "aggs": {"by_instance": {"terms": {"field": "instance", "size": 10}}}}),
            "Q3": ("POST", "http://127.0.0.1:9200/nginx-logs-*/_search", {"size": 100, "query": {"term": {"uri.keyword": "/api/orders/crash"}}}),
            "Q4": ("POST", "http://127.0.0.1:9200/nginx-logs-*/_search", {"size": 10, "query": {"term": {"request_id": "bench-target-0001"}}}),
        }
        for qid, (method, url, body) in queries.items():
            times = []
            hits = 0
            for _ in range(iters):
                t0 = time.perf_counter()
                _, txt = fetch_json(url, method=method, body=body, timeout=30)
                res = json.loads(txt)
                times.append(round((time.perf_counter() - t0) * 1000.0, 2))
                if qid == "Q2":
                    hits = sum(b["doc_count"] for b in res["aggregations"]["by_instance"]["buckets"])
                else:
                    hits = res["hits"]["total"]["value"]
            out[qid] = {"runs_ms": times, "median_ms": round(statistics.median(times), 2), "hits": hits}
    else:
        now_ns = int(time.time() * 1e9)
        start_ns = now_ns - 1800 * 10**9
        queries = {
            "Q1": ("range", '{app="nginx",status_class="5xx"}', 100),
            "Q2": ("instant", 'sum by (instance) (count_over_time({app="nginx"}[30m]))', 0),
            "Q3": ("range", '{app="nginx"} |= "/api/orders/crash"', 100),
            "Q4": ("range", '{app="nginx"} |= "bench-target-0001" | json | request_id="bench-target-0001"', 10),
        }
        for qid, (qtype, expr, lim) in queries.items():
            times = []
            hits = 0
            for _ in range(iters):
                t0 = time.perf_counter()
                if qtype == "instant":
                    qs = urllib.parse.urlencode({"query": expr})
                    url = f"http://127.0.0.1:3100/loki/api/v1/query?{qs}"
                else:
                    qs = urllib.parse.urlencode({"query": expr, "start": str(start_ns), "end": str(now_ns), "limit": str(lim)})
                    url = f"http://127.0.0.1:3100/loki/api/v1/query_range?{qs}"
                _, txt = fetch_json(url, timeout=30)
                res = json.loads(txt)
                times.append(round((time.perf_counter() - t0) * 1000.0, 2))
                if qtype == "instant":
                    hits = sum(int(float(item["value"][1])) for item in res["data"]["result"])
                else:
                    hits = sum(len(s["values"]) for s in res["data"]["result"])
            out[qid] = {"runs_ms": times, "median_ms": round(statistics.median(times), 2), "hits": hits}
    print(json.dumps(out))
'@

$TmpQueryPy = Join-Path ([System.IO.Path]::GetTempPath()) "bench-query-$([guid]::NewGuid().ToString('N')).py"
[System.IO.File]::WriteAllText($TmpQueryPy, $QueryHelperPy, [System.Text.UTF8Encoding]::new($false))

Push-Location $RepoRoot
try {
    $allResults = @{}

    foreach ($prof in @('efk', 'loki')) {
        Write-Host "`n============================================================" -ForegroundColor Magenta
        Write-Host "[benchmark] Running isolated D08 benchmark for profile: $prof" -ForegroundColor Magenta
        Write-Host "============================================================" -ForegroundColor Magenta

        & powershell -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'reset-env.ps1') -PurgeVolumes
        if ($LASTEXITCODE -ne 0) { throw "reset-env failed before $prof" }

        & docker compose --profile $prof up -d --wait
        if ($LASTEXITCODE -ne 0) { throw "docker compose --profile $prof up failed" }

        if ($prof -eq 'efk') {
            & powershell -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'init-efk.ps1')
            if ($LASTEXITCODE -ne 0) { throw 'init-efk.ps1 failed' }
        }

        Write-Host "[benchmark:$prof] Waiting ${IdleWaitSeconds}s to measure stable RAM Idle..." -ForegroundColor Cyan
        Start-Sleep -Seconds $IdleWaitSeconds
        $idleStats = Sample-ProfileStats -Containers $ProfileContainers[$prof]
        Write-Host "[benchmark:$prof] Idle RAM=$($idleStats.total_mem_mib) MiB, Idle CPU=$($idleStats.total_cpu_pct)%" -ForegroundColor Green

        $benchDir = Join-Path $RepoRoot 'tmp\bench-20k'
        if (Test-Path $benchDir) { Remove-Item -Path $benchDir -Recurse -Force }
        $dsJson = & $PyCmd (Join-Path $PSScriptRoot 'traffic_generator.py') --mode dataset-20k --output-dir 'tmp/bench-20k' --batch 'bench-20k'
        if ($LASTEXITCODE -ne 0) { throw 'dataset-20k generation failed' }
        $dsMeta = $dsJson | ConvertFrom-Json
        $rawBytes = [int64]$dsMeta.total_bytes
        $rawMiB = [math]::Round($rawBytes / (1024 * 1024), 3)

        # Stage into shared-logs/.bench-staging then atomic mv into /var/log/shared/nginx/
        # Distinct bench-*.access.json.log names: still match both collectors' globs but never replace the files nginx holds open
        & docker exec nginx-gateway sh -c 'rm -rf /var/log/shared/.bench-staging && mkdir -p /var/log/shared/.bench-staging'
        & docker cp "$benchDir/bench-gateway.access.json.log" 'nginx-gateway:/var/log/shared/.bench-staging/bench-gateway.access.json.log'
        & docker cp "$benchDir/bench-web-1.access.json.log" 'nginx-gateway:/var/log/shared/.bench-staging/bench-web-1.access.json.log'
        & docker cp "$benchDir/bench-web-2.access.json.log" 'nginx-gateway:/var/log/shared/.bench-staging/bench-web-2.access.json.log'

        Write-Host "[benchmark:$prof] Executing atomic mv of 20,000 log lines ($rawMiB MiB)..." -ForegroundColor Cyan
        $ingestSw = [System.Diagnostics.Stopwatch]::StartNew()
        & docker exec nginx-gateway sh -c 'chmod 0644 /var/log/shared/.bench-staging/*.log && mv /var/log/shared/.bench-staging/*.log /var/log/shared/nginx/ && rmdir /var/log/shared/.bench-staging'
        if ($LASTEXITCODE -ne 0) { throw 'atomic mv failed' }

        $peakRamMiB = $idleStats.total_mem_mib
        $peakCpuPct = $idleStats.total_cpu_pct
        $cpuSamples = @()
        $countMode = if ($prof -eq 'efk') { 'count_es' } else { 'count_loki' }
        $currentCount = 0
        $deadline = (Get-Date).AddSeconds(180)

        while ((Get-Date) -lt $deadline) {
            $sample = Sample-ProfileStats -Containers $ProfileContainers[$prof]
            if ($sample.total_mem_mib -gt $peakRamMiB) { $peakRamMiB = $sample.total_mem_mib }
            if ($sample.total_cpu_pct -gt $peakCpuPct) { $peakCpuPct = $sample.total_cpu_pct }
            $cpuSamples += $sample.total_cpu_pct

            try {
                $cntOut = & $PyCmd $TmpQueryPy $countMode
                $currentCount = [int]$cntOut.Trim()
            }
            catch {
                $currentCount = 0
            }
            Write-Host ("[benchmark:$prof] t+{0:N1}s count={1}/20000 ram={2} MiB cpu={3}%" -f $ingestSw.Elapsed.TotalSeconds, $currentCount, $sample.total_mem_mib, $sample.total_cpu_pct)
            if ($currentCount -ge 20000) {
                break
            }
            Start-Sleep -Seconds 1
        }
        $ingestSw.Stop()

        if ($currentCount -ne 20000) {
            throw "Benchmark ingestion for $prof did not reach 20,000 (got $currentCount)"
        }

        $ingestSec = [math]::Round($ingestSw.Elapsed.TotalSeconds, 3)
        $throughput = [math]::Round(20000.0 / [math]::Max(0.1, $ingestSec), 1)
        $avgCpuPct = [math]::Round(($cpuSamples | Measure-Object -Average).Average, 2)

        Write-Host "[benchmark:$prof] Flushing storage to disk before measuring volume size..." -ForegroundColor Cyan
        $indexStoreBytes = 0
        $walkPy = 'import os,sys; seen=set(); tot=0; root=sys.argv[1];
for dp,_,fs in os.walk(root):
    for f in fs:
        p=os.path.join(dp,f); st=os.lstat(p); k=(st.st_dev,st.st_ino);
        if k not in seen: seen.add(k); tot+=st.st_size
print(tot)'
        if ($prof -eq 'efk') {
            $esIdxJson = (& $PyCmd $TmpQueryPy 'flush_es') | ConvertFrom-Json
            foreach ($row in $esIdxJson) {
                $indexStoreBytes += [int64]$row.'store.size'
            }
            Start-Sleep -Seconds 2
            $esMounts = (& docker inspect elasticsearch --format '{{json .Mounts}}') | ConvertFrom-Json
            $esVolName = ($esMounts | Where-Object { $_.Destination -eq '/usr/share/elasticsearch/data' } | Select-Object -First 1).Name
            if (-not $esVolName) { throw 'Could not resolve Elasticsearch data volume name.' }
            $diskBytes = [int64]((& docker run --rm -v "${esVolName}:/esdata:ro" python:3.12-alpine python -c $walkPy /esdata).Trim())
            $storageNote = "es-data walk bytes (volume=$esVolName, index store.size=$indexStoreBytes B after forcemerge=1)"
        }
        else {
            & $PyCmd $TmpQueryPy 'flush_loki' | Out-Null
            Start-Sleep -Seconds 3
            $lokiMounts = (& docker inspect loki --format '{{json .Mounts}}') | ConvertFrom-Json
            $lokiVolName = ($lokiMounts | Where-Object { $_.Destination -eq '/loki' } | Select-Object -First 1).Name
            if (-not $lokiVolName) { throw 'Could not resolve Loki data volume name.' }
            $diskBytes = [int64]((& docker run --rm -v "${lokiVolName}:/loki:ro" python:3.12-alpine python -c $walkPy /loki).Trim())
            $chunksBytes = [int64]((& docker run --rm -v "${lokiVolName}:/loki:ro" python:3.12-alpine python -c $walkPy /loki/chunks).Trim())
            $indexStoreBytes = $chunksBytes
            $storageNote = "loki-data walk bytes (volume=$lokiVolName, chunks=$chunksBytes B after POST /flush)"
        }

        $diskMiB = [math]::Round($diskBytes / (1024 * 1024), 3)
        $diskRatio = [math]::Round($diskBytes / [double]$rawBytes, 3)
        $storeMiB = [math]::Round($indexStoreBytes / (1024 * 1024), 3)
        $storeRatio = [math]::Round($indexStoreBytes / [double]$rawBytes, 3)

        Write-Host "[benchmark:$prof] Running Q1-Q4 x $QueryIterations iterations..." -ForegroundColor Cyan
        $queryResults = (& $PyCmd $TmpQueryPy 'queries' $prof $QueryIterations) | ConvertFrom-Json

        $allResults[$prof] = @{
            idle_ram_mib    = $idleStats.total_mem_mib
            idle_cpu_pct    = $idleStats.total_cpu_pct
            idle_containers = $idleStats.containers
            peak_ram_mib    = $peakRamMiB
            peak_cpu_pct    = $peakCpuPct
            avg_cpu_pct     = $avgCpuPct
            raw_bytes       = $rawBytes
            raw_mib         = $rawMiB
            ingest_sec      = $ingestSec
            throughput_lps  = $throughput
            disk_bytes      = $diskBytes
            disk_mib        = $diskMiB
            disk_ratio      = $diskRatio
            store_bytes     = $indexStoreBytes
            store_mib       = $storeMiB
            store_ratio     = $storeRatio
            storage_note    = $storageNote
            queries         = $queryResults
        }
    }

    # Write JSON, CSV, Markdown summary, run-info.txt, and PNG charts via Python
    $resultsJsonPath = Join-Path $ResolvedOutputDir 'd08-results.json'
    [System.IO.File]::WriteAllText($resultsJsonPath, ($allResults | ConvertTo-Json -Depth 10), [System.Text.UTF8Encoding]::new($false))

    $ReportGenPy = @'
import csv, json, pathlib, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

out_dir = pathlib.Path(sys.argv[1])
data = json.loads((out_dir / "d08-results.json").read_text(encoding="utf-8-sig"))
efk, loki = data["efk"], data["loki"]

# 1. Write d08-raw-metrics.csv
csv_path = out_dir / "d08-raw-metrics.csv"
rows = [
    ["metric", "unit", "efk", "loki", "notes"],
    ["raw_dataset_lines", "lines", 20000, 20000, "10000 gateway + 5000 web-1 + 5000 web-2 (80% 2xx / 14% 4xx / 6% 5xx)"],
    ["raw_dataset_size_mib", "MiB", efk["raw_mib"], loki["raw_mib"], "Generated fresh within 5m UTC window before each run"],
    ["ram_idle_mib", "MiB", efk["idle_ram_mib"], loki["idle_ram_mib"], "Sum of container MemUsage after 30s stabilization"],
    ["ram_peak_mib", "MiB", efk["peak_ram_mib"], loki["peak_ram_mib"], "Peak stack MemUsage during 20k ingestion"],
    ["cpu_avg_pct", "%", efk["avg_cpu_pct"], loki["avg_cpu_pct"], "Average aggregate stack CPU% during ingestion"],
    ["cpu_peak_pct", "%", efk["peak_cpu_pct"], loki["peak_cpu_pct"], "Peak aggregate stack CPU% during ingestion"],
    ["ingest_duration_sec", "s", efk["ingest_sec"], loki["ingest_sec"], "Time from atomic mv to 20,000 indexed/queryable records"],
    ["ingest_throughput_lps", "lines/s", efk["throughput_lps"], loki["throughput_lps"], "20000 / ingest_duration_sec"],
    ["disk_volume_mib", "MiB", efk["disk_mib"], loki["disk_mib"], "Total data volume size after ES forcemerge / Loki flush"],
    ["disk_volume_ratio_vs_raw", "x", efk["disk_ratio"], loki["disk_ratio"], "disk_volume_mib / raw_dataset_size_mib"],
    ["index_or_chunks_mib", "MiB", efk["store_mib"], loki["store_mib"], "ES nginx-logs-* store.size vs Loki /loki/chunks"],
    ["index_or_chunks_ratio_vs_raw", "x", efk["store_ratio"], loki["store_ratio"], "index_or_chunks_mib / raw_dataset_size_mib"],
]
for qid in ("Q1", "Q2", "Q3", "Q4"):
    eq, lq = efk["queries"][qid], loki["queries"][qid]
    rows.append([f"{qid}_median_ms", "ms", eq["median_ms"], lq["median_ms"], f"runs_efk={eq['runs_ms']} hits={eq['hits']} | runs_loki={lq['runs_ms']} hits={lq['hits']}"])

with csv_path.open("w", encoding="utf-8", newline="") as fp:
    writer = csv.writer(fp)
    writer.writerows(rows)

# 2. Write benchmark-summary.md
md = f"""# D08 — Kết quả Benchmark Định lượng 20.000 dòng log: EFK vs Grafana Loki

- **Dataset chuẩn hóa:** `20.000` dòng Nginx JSON (`16.000` `2xx`, `2.800` `4xx`, `1.200` `5xx`), kích thước thô **{efk['raw_mib']} MiB** (EFK run) / **{loki['raw_mib']} MiB** (Loki run).
- **Môi trường đo:** Single-node Docker Desktop (WSL2), mỗi profile chạy cô lập từ volume sạch sau `reset-env.ps1 -PurgeVolumes`, nạp bằng atomic `mv`, flush đĩa trước khi đo dung lượng (`_refresh` + `_forcemerge?max_num_segments=1` cho ES; `POST /flush` cho Loki).

## 1. Tài nguyên, Tốc độ Ingest & Dung lượng Lưu trữ

| Chỉ số | Stack A — EFK | Stack B — Grafana Loki | Nhận xét đối chứng |
|---|---|---|---|
| **RAM Idle (MiB)** | `{efk['idle_ram_mib']}` | `{loki['idle_ram_mib']}` | Loki nhẹ hơn `{round(efk['idle_ram_mib'] / max(1, loki['idle_ram_mib']), 2)}x` khi nhàn rỗi |
| **RAM Peak khi ingest 20k (MiB)** | `{efk['peak_ram_mib']}` | `{loki['peak_ram_mib']}` | EFK cần heap JVM (ES) + Node.js (Kibana) |
| **CPU Avg / Peak (%)** | `{efk['avg_cpu_pct']}%` / `{efk['peak_cpu_pct']}%` | `{loki['avg_cpu_pct']}%` / `{loki['peak_cpu_pct']}%` | Tổng %CPU cộng dồn các container trong profile |
| **Thời gian Ingest 20k (s)** | `{efk['ingest_sec']}s` | `{loki['ingest_sec']}s` | Thời gian đến khi API đếm đủ `20.000/20.000` |
| **Throughput Ingest (dòng/giây)** | `{efk['throughput_lps']}` | `{loki['throughput_lps']}` | Tốc độ đọc + parse + mask + ghi kho lưu trữ |
| **Dung lượng Volume sau flush (MiB)** | `{efk['disk_mib']}` (`{efk['disk_ratio']}x` thô) | `{loki['disk_mib']}` (`{loki['disk_ratio']}x` thô) | Tổng kích thước `es-data` vs `loki-data` |
| **Chỉ phần Index / Chunks (MiB)** | `{efk['store_mib']}` (`{efk['store_ratio']}x` thô) | `{loki['store_mib']}` (`{loki['store_ratio']}x` thô) | `nginx-logs-*` store.size vs `/loki/chunks` |

## 2. Độ trễ Truy vấn Q1–Q4 (Trung vị 3 lượt, ms)

> *Lưu ý cột Hits:* Elasticsearch báo tổng số document khớp (`hits.total.value`) bất kể `size=100`, còn Loki `query_range` báo số dòng trả về theo `limit=100` (`Q1`, `Q3`).

| Query | Mô tả | EFK Median (ms) | EFK Runs (ms) | Total Matched (EFK) | Loki Median (ms) | Loki Runs (ms) | Returned (Loki) |
|---|---|---|---|---|---|---|---|
| `Q1` | 100 lỗi `5xx` mới nhất | `{efk['queries']['Q1']['median_ms']}` | `{efk['queries']['Q1']['runs_ms']}` | `{efk['queries']['Q1']['hits']}` | `{loki['queries']['Q1']['median_ms']}` | `{loki['queries']['Q1']['runs_ms']}` | `{loki['queries']['Q1']['hits']}` |
| `Q2` | Tổng hợp theo `instance` | `{efk['queries']['Q2']['median_ms']}` | `{efk['queries']['Q2']['runs_ms']}` | `{efk['queries']['Q2']['hits']}` | `{loki['queries']['Q2']['median_ms']}` | `{loki['queries']['Q2']['runs_ms']}` | `{loki['queries']['Q2']['hits']}` |
| `Q3` | Tìm URI `/api/orders/crash` | `{efk['queries']['Q3']['median_ms']}` | `{efk['queries']['Q3']['runs_ms']}` | `{efk['queries']['Q3']['hits']}` | `{loki['queries']['Q3']['median_ms']}` | `{loki['queries']['Q3']['runs_ms']}` | `{loki['queries']['Q3']['hits']}` |
| `Q4` | Tìm `request_id=bench-target-0001` | `{efk['queries']['Q4']['median_ms']}` | `{efk['queries']['Q4']['runs_ms']}` | `{efk['queries']['Q4']['hits']}` | `{loki['queries']['Q4']['median_ms']}` | `{loki['queries']['Q4']['runs_ms']}` | `{loki['queries']['Q4']['hits']}` |
"""
(out_dir / "benchmark-summary.md").write_text(md, encoding="utf-8")

# 3. Generate clean high-DPI PNG charts (Light background, readable labels)
plt.rcParams.update({"font.size": 10, "axes.edgecolor": "#cbd5e1", "axes.linewidth": 0.8})

def add_bar_labels(ax, rects, suffix=""):
    for r in rects:
        h = r.get_height()
        ax.annotate(f"{h}{suffix}", xy=(r.get_x() + r.get_width() / 2, h),
                    xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=9)

# Chart 1: RAM Idle & Peak + Disk Comparison (2 subplots)
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.5), dpi=180)
labels_ram = ["RAM Idle", "RAM Peak (20k)"]
x = [0, 1]
w = 0.34
r1 = ax1.bar([i - w/2 for i in x], [efk["idle_ram_mib"], efk["peak_ram_mib"]], width=w, label="EFK Stack", color="#2563eb")
r2 = ax1.bar([i + w/2 for i in x], [loki["idle_ram_mib"], loki["peak_ram_mib"]], width=w, label="Loki Stack", color="#16a34a")
ax1.set_xticks(x)
ax1.set_xticklabels(labels_ram)
ax1.set_ylabel("Memory Usage (MiB)")
ax1.set_title("Stack RAM Usage: EFK vs Grafana Loki")
ax1.grid(axis="y", linestyle="--", alpha=0.4)
ax1.set_ylim(0, max(efk["peak_ram_mib"], loki["peak_ram_mib"]) * 1.18)
ax1.legend()
add_bar_labels(ax1, r1, " MiB")
add_bar_labels(ax1, r2, " MiB")

labels_disk = ["Raw JSON (20k)", "Volume Total", "Index / Chunks"]
x2 = [0, 1, 2]
r3 = ax2.bar([i - w/2 for i in x2], [efk["raw_mib"], efk["disk_mib"], efk["store_mib"]], width=w, label="EFK Stack", color="#2563eb")
r4 = ax2.bar([i + w/2 for i in x2], [loki["raw_mib"], loki["disk_mib"], loki["store_mib"]], width=w, label="Loki Stack", color="#16a34a")
ax2.set_xticks(x2)
ax2.set_xticklabels(labels_disk)
ax2.set_ylabel("Size (MiB)")
ax2.set_title("Disk Footprint After Flush (20,000 JSON Logs)")
ax2.grid(axis="y", linestyle="--", alpha=0.4)
ax2.set_ylim(0, max(efk["raw_mib"], efk["disk_mib"], loki["disk_mib"], loki["raw_mib"]) * 1.2)
ax2.legend()
add_bar_labels(ax2, r3)
add_bar_labels(ax2, r4)
plt.tight_layout()
fig.savefig(out_dir / "d08-ram-and-disk.png", facecolor="white")
plt.close(fig)

# Chart 2: Query Latency Q1-Q4 (Median ms)
fig, ax = plt.subplots(figsize=(8.5, 4.5), dpi=180)
q_names = ["Q1\n(Latest 100 5xx)", "Q2\n(Agg by instance)", "Q3\n(URI Filter)", "Q4\n(Exact request_id)"]
qx = list(range(len(q_names)))
efk_q = [efk["queries"][q]["median_ms"] for q in ("Q1", "Q2", "Q3", "Q4")]
loki_q = [loki["queries"][q]["median_ms"] for q in ("Q1", "Q2", "Q3", "Q4")]
rq1 = ax.bar([i - w/2 for i in qx], efk_q, width=w, label="EFK (Elasticsearch)", color="#2563eb")
rq2 = ax.bar([i + w/2 for i in qx], loki_q, width=w, label="Grafana Loki", color="#16a34a")
ax.set_xticks(qx)
ax.set_xticklabels(q_names)
ax.set_ylabel("Median Latency (ms)")
ax.set_title("Query Latency Comparison on 20,000 Logs (Median of 3 Runs)")
ax.grid(axis="y", linestyle="--", alpha=0.4)
ax.set_ylim(0, max(efk_q + loki_q) * 1.22)
ax.legend()
add_bar_labels(ax, rq1, " ms")
add_bar_labels(ax, rq2, " ms")
plt.tight_layout()
fig.savefig(out_dir / "d08-query-latency.png", facecolor="white")
plt.close(fig)
print("Generated CSV, summary Markdown, and 2 PNG charts cleanly.")
'@

    $TmpReportPy = Join-Path ([System.IO.Path]::GetTempPath()) "bench-report-$([guid]::NewGuid().ToString('N')).py"
    [System.IO.File]::WriteAllText($TmpReportPy, $ReportGenPy, [System.Text.UTF8Encoding]::new($false))
    try {
        & $PyCmd $TmpReportPy $ResolvedOutputDir
        if ($LASTEXITCODE -ne 0) { throw 'Failed generating benchmark summary/charts.' }
    }
    finally {
        Remove-Item -Path $TmpReportPy -Force -ErrorAction SilentlyContinue
    }

    $commitHash = (& git rev-parse HEAD).Trim()
    $runInfo = @"
Run Timestamp: $(Get-Date -Format 'yyyy-MM-ddTHH:mm:ssK')
Profiles: efk (isolated), then loki (isolated)
Git Commit: $commitHash
Command: powershell -ExecutionPolicy Bypass -File scripts/run-benchmark.ps1 -IdleWaitSeconds $IdleWaitSeconds -QueryIterations $QueryIterations
Dataset: 20,000 Nginx JSON lines (10,000 gateway + 5,000 web-1 + 5,000 web-2; 80% 2xx / 14% 4xx / 6% 5xx)
Result: PASS (20,000/20,000 ingested and verified on both EFK and Loki)
"@
    [System.IO.File]::WriteAllText((Join-Path $ResolvedOutputDir 'run-info.txt'), $runInfo + "`n", [System.Text.UTF8Encoding]::new($false))

    & powershell -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'reset-env.ps1') -PurgeVolumes
}
finally {
    Remove-Item -Path $TmpQueryPy -Force -ErrorAction SilentlyContinue
    Pop-Location
}
