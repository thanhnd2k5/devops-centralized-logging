[CmdletBinding()]
param(
    [switch]$PurgeVolumes
)

$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot

Push-Location $RepoRoot
try {
    $composeArgs = @('compose', '--profile', 'all', 'down', '--remove-orphans')
    if ($PurgeVolumes) {
        $composeArgs += '-v'
        Write-Host '[reset-env] Stopping all profiles and purging named Docker volumes...' -ForegroundColor Yellow
    } else {
        Write-Host '[reset-env] Stopping all profiles (preserving named Docker volumes)...' -ForegroundColor Cyan
    }

    & docker @composeArgs
    if ($LASTEXITCODE -ne 0) {
        throw "docker $($composeArgs -join ' ') failed with exit code $LASTEXITCODE"
    }

    if ($PurgeVolumes) {
        $tmpBench = Join-Path $RepoRoot 'tmp\bench-20k'
        if (Test-Path $tmpBench) {
            Remove-Item -Path $tmpBench -Recurse -Force
            Write-Host '[reset-env] Removed temporary benchmark directory tmp\bench-20k.' -ForegroundColor DarkGray
        }
        Write-Host '[reset-env] Clean reset complete (containers + volumes purged).' -ForegroundColor Green
    } else {
        Write-Host '[reset-env] Environment stopped cleanly.' -ForegroundColor Green
    }
}
finally {
    Pop-Location
}
