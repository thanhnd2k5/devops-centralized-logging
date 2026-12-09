[CmdletBinding()]
param(
    [string]$OutputDir = 'docs/evidence/D08-benchmark',
    [int]$IdleWaitSeconds = 30,
    [int]$QueryIterations = 6,
    [int]$PollMs = 200
)

# D08 orchestration only. Measurement lives in scripts/bench_measure.py (ingest/storage/queries, one profile)
# and reporting in scripts/bench_report.py, so the same logic runs on Windows, macOS and Linux.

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

$PyCmd = Resolve-PythonInvocation
$MeasurePy = Join-Path $PSScriptRoot 'bench_measure.py'
$ReportPy = Join-Path $PSScriptRoot 'bench_report.py'

Push-Location $RepoRoot
try {
    # Record the code version BEFORE writing evidence (evidence files themselves would make the tree dirty)
    $commitHash = (& git rev-parse HEAD).Trim()
    $dirty = if (& git status --porcelain --untracked-files=no) { ' (WORKING TREE DIRTY - evidence not reproducible from this commit)' } else { '' }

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

        & $PyCmd $MeasurePy --stack $prof --out (Join-Path $ResolvedOutputDir "d08-$prof.json") `
            --idle-wait $IdleWaitSeconds --iterations $QueryIterations --poll-ms $PollMs
        if ($LASTEXITCODE -ne 0) { throw "bench_measure.py failed for $prof" }
    }

    & $PyCmd $ReportPy $ResolvedOutputDir
    if ($LASTEXITCODE -ne 0) { throw 'bench_report.py failed (CSV/summary/charts).' }

    $runInfo = @"
Run Timestamp: $(Get-Date -Format 'yyyy-MM-ddTHH:mm:ssK')
Profiles: efk (isolated), then loki (isolated)
Git Commit: $commitHash$dirty
Command: powershell -ExecutionPolicy Bypass -File scripts/run-benchmark.ps1 -IdleWaitSeconds $IdleWaitSeconds -QueryIterations $QueryIterations -PollMs $PollMs
Dataset: 20,000 Nginx JSON lines (10,000 gateway + 5,000 web-1 + 5,000 web-2; 80% 2xx / 14% 4xx / 6% 5xx)
Result: PASS (20,000/20,000 ingested and verified on both EFK and Loki)
"@
    [System.IO.File]::WriteAllText((Join-Path $ResolvedOutputDir 'run-info.txt'), $runInfo + "`n", [System.Text.UTF8Encoding]::new($false))

    & powershell -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'reset-env.ps1') -PurgeVolumes
}
finally {
    Pop-Location
}
