[CmdletBinding()]
param(
    [string]$EsUrl = 'http://127.0.0.1:9200',
    [string]$KibanaUrl = 'http://127.0.0.1:5601',
    [string]$FluentBitUrl = 'http://127.0.0.1:2020',
    [int]$TimeoutSeconds = 120
)

$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot

function Wait-HttpOk {
    param(
        [string]$Name,
        [string]$Url,
        [scriptblock]$Predicate,
        [int]$MaxSeconds = 120
    )
    $deadline = (Get-Date).AddSeconds($MaxSeconds)
    while ((Get-Date) -lt $deadline) {
        try {
            $resp = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 5
            if (& $Predicate $resp) {
                Write-Host "[init-efk] $Name ready ($Url)" -ForegroundColor Green
                return
            }
        }
        catch {
            Start-Sleep -Seconds 2
            continue
        }
        Start-Sleep -Seconds 2
    }
    throw "Timed out waiting for $Name at $Url after ${MaxSeconds}s"
}

Wait-HttpOk -Name 'Elasticsearch' -Url "$EsUrl/_cluster/health" -MaxSeconds $TimeoutSeconds -Predicate {
    param($r)
    $j = $r.Content | ConvertFrom-Json
    return ($j.status -eq 'green' -or $j.status -eq 'yellow')
}

Wait-HttpOk -Name 'Fluent Bit' -Url "$FluentBitUrl/api/v1/health" -MaxSeconds 30 -Predicate {
    param($r)
    # Health_Check On (fluent-bit.conf): 200 "ok" when healthy, 500 "error" otherwise
    # PowerShell 5.1 returns raw byte[] when Content-Type is missing/non-text
    $txt = if ($r.Content -is [byte[]]) { [System.Text.Encoding]::UTF8.GetString($r.Content) } else { [string]$r.Content }
    return ($r.StatusCode -eq 200 -and $txt.Trim() -eq 'ok')
}

# Index templates are installed by the one-shot `es-init` service (docker-compose.yml)
# BEFORE fluent-bit starts (depends_on: service_completed_successfully). Here we only
# assert they exist, so a stack started some other way fails loudly instead of
# silently indexing with dynamic mappings.
foreach ($tplName in @('nginx-logs-template', 'app-logs-template')) {
    try {
        $res = Invoke-RestMethod -Method Get -Uri "$EsUrl/_index_template/$tplName"
    }
    catch {
        throw "ES index template $tplName missing - check 'docker compose logs es-init'"
    }
    if (-not $res.index_templates -or $res.index_templates.Count -lt 1) {
        throw "ES index template $tplName missing - check 'docker compose logs es-init'"
    }
    Write-Host "[init-efk] ES index template present (installed by es-init): $tplName" -ForegroundColor Cyan
}

$savedObjectsFile = Join-Path $RepoRoot 'infra\efk\kibana\saved-objects.ndjson'
if (Test-Path $savedObjectsFile) {
    Wait-HttpOk -Name 'Kibana' -Url "$KibanaUrl/api/status" -MaxSeconds $TimeoutSeconds -Predicate {
        param($r)
        $j = $r.Content | ConvertFrom-Json
        return ($j.status.overall.level -eq 'available')
    }

    Add-Type -AssemblyName System.Net.Http
    $httpClient = New-Object System.Net.Http.HttpClient
    try {
        $httpClient.DefaultRequestHeaders.Add('kbn-xsrf', 'true')
        $multipart = New-Object System.Net.Http.MultipartFormDataContent
        $bytes = [System.IO.File]::ReadAllBytes($savedObjectsFile)
        $fileContent = New-Object System.Net.Http.ByteArrayContent(, $bytes)
        $fileContent.Headers.ContentType = [System.Net.Http.Headers.MediaTypeHeaderValue]::Parse('application/x-ndjson')
        $multipart.Add($fileContent, 'file', 'saved-objects.ndjson')

        $importResp = $httpClient.PostAsync("$KibanaUrl/api/saved_objects/_import?overwrite=true", $multipart).GetAwaiter().GetResult()
        $importBody = $importResp.Content.ReadAsStringAsync().GetAwaiter().GetResult()
        if (-not $importResp.IsSuccessStatusCode) {
            throw "Kibana saved_objects import failed ($($importResp.StatusCode)): $importBody"
        }
        $importJson = $importBody | ConvertFrom-Json
        if (-not $importJson.success) {
            throw "Kibana saved_objects import reported failure: $importBody"
        }
        Write-Host "[init-efk] Imported Kibana saved objects (count=$($importJson.successCount))" -ForegroundColor Green

        $defaultBody = '{"data_view_id":"nginx-logs-dv","force":true}'
        $defaultHeaders = @{ 'kbn-xsrf' = 'true' }
        Invoke-RestMethod -Method Post -Uri "$KibanaUrl/api/data_views/default" -Headers $defaultHeaders -ContentType 'application/json' -Body $defaultBody | Out-Null
        Write-Host '[init-efk] Default Kibana Data View set to nginx-logs-dv' -ForegroundColor Green
    }
    finally {
        $httpClient.Dispose()
    }
}
else {
    Write-Host '[init-efk] No infra/efk/kibana/saved-objects.ndjson found yet; skipped Kibana import.' -ForegroundColor Yellow
}
