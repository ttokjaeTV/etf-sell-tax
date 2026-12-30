# Daily collection on the operator's PC (KOFIA is not reliably reachable from GitHub runners).
# Run by Windows Task Scheduler. Keep this file ASCII: Windows PowerShell 5.1 reads it without a BOM.
$repo = Split-Path $PSScriptRoot -Parent
$env:PYTHONIOENCODING = 'utf-8'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
New-Item -ItemType Directory -Force "$repo\.cache" | Out-Null
$log = "$repo\.cache\run_local.log"

function Write-Log($text) { $text | Out-File -FilePath $log -Append -Encoding utf8 }

function Invoke-Step($name, [scriptblock]$cmd) {
    Write-Log "-- $name"
    & $cmd 2>&1 | ForEach-Object { Write-Log "$_" }
    return $LASTEXITCODE
}

Set-Location $repo
Write-Log "== $(Get-Date -Format 'yyyy-MM-dd HH:mm')"
# new listings come from the etf-selector master file; an old copy is still usable
Invoke-Step 'pull etf-selector' { git -C ..\etf-selector pull --ff-only } | Out-Null
if ((Invoke-Step 'pull' { git pull --ff-only }) -ne 0) { Write-Log 'FAIL pull'; exit 1 }
if ((Invoke-Step 'collect' { python scripts\collect.py }) -ne 0) { Write-Log 'FAIL collect'; exit 1 }
git add data
git diff --cached --quiet -- data
if ($LASTEXITCODE -ne 0) {
    if ((Invoke-Step 'commit' { git commit -q -m 'data: update tax base prices' -- data }) -ne 0) { Write-Log 'FAIL commit'; exit 1 }
}
if ((Invoke-Step 'push' { git push }) -ne 0) { Write-Log 'FAIL push'; exit 1 }
Write-Log 'OK'
exit 0
