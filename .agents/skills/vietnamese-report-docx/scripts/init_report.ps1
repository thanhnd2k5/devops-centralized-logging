param(
  [string]$TargetDir = '.\report',
  [switch]$Force
)

$ErrorActionPreference = 'Stop'

$skillRoot = Split-Path $PSScriptRoot -Parent
$templateDir = Join-Path $skillRoot 'resources\report-template'
$scriptsSrcDir = $PSScriptRoot

New-Item -ItemType Directory -Force -Path $TargetDir | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $TargetDir 'assets') | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $TargetDir 'images') | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $TargetDir 'scripts') | Out-Null

# Always update build tooling and filters; keep user-authored *.md and cover.json unless -Force
$toolingFiles = @('build.ps1', 'build.sh', 'fit-images.lua', 'ptit-layout.lua', 'reference.docx')
foreach ($f in $toolingFiles) {
  Copy-Item (Join-Path $templateDir $f) (Join-Path $TargetDir $f) -Force
}

$assetFiles = Get-ChildItem (Join-Path $templateDir 'assets') -File
foreach ($af in $assetFiles) {
  $dest = Join-Path $TargetDir "assets\$($af.Name)"
  if ($Force -or -not (Test-Path $dest)) {
    Copy-Item $af.FullName $dest -Force
  }
}

$starterFiles = Get-ChildItem $templateDir -File | Where-Object {
  $_.Name -match '^[0-9]{2}-.*\.md$' -or $_.Name -in @('cover.json', 'diagrams_spec.example.mjs')
}
foreach ($sf in $starterFiles) {
  $dest = Join-Path $TargetDir $sf.Name
  if ($Force -or -not (Test-Path $dest)) {
    Copy-Item $sf.FullName $dest -Force
  }
}

$runtimeScripts = @(
  'activity_svg.mjs',
  'capture_ui.mjs',
  'chrome_utils.mjs',
  'erd_svg.mjs',
  'polish_docx.ps1',
  'render_diagrams.mjs',
  'svg_helpers.mjs',
  'update_toc_word.ps1'
)
foreach ($rs in $runtimeScripts) {
  Copy-Item (Join-Path $scriptsSrcDir $rs) (Join-Path $TargetDir "scripts\$rs") -Force
}

Write-Host "Initialized report workspace at $((Resolve-Path $TargetDir).Path)"
Write-Host "Next steps:"
Write-Host "  1. Edit $TargetDir\cover.json with your topic, lecturer, and member details."
Write-Host "  2. Create or edit numbered Markdown files (00-bia.md, 01-*.md, 02-*.md...) matching your course/lecturer outline (place table captions ABOVE tables)."
Write-Host "  3. Build Word output: cd $TargetDir; .\build.ps1"
