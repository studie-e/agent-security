$Host.UI.RawUI.WindowTitle = 'CodeQL Hermes - Live progress'
$ErrorActionPreference = 'Continue'
while ($true) {
    Clear-Host
    Write-Host 'CODEQL HERMES - LIVE PROGRESS' -ForegroundColor Cyan
    Write-Host 'Read-only log viewer. Closing this window does NOT stop CodeQL.'
    Write-Host ('Updated: ' + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))
    $Status = Get-Content (Join-Path $PSScriptRoot 'run-status.json') -Raw | ConvertFrom-Json
    Write-Host ('State: ' + $Status.state + ' | Query: ' + $Status.current_query) -ForegroundColor Yellow
    $QueryLog = Join-Path $PSScriptRoot ($Status.current_query + '.log')
    if (Test-Path $QueryLog) { Get-Content $QueryLog -Tail 10 }
    Write-Host "`nLatest evaluator details:" -ForegroundColor Cyan
    $Detail = Get-ChildItem 'D:\hdb\log' -Filter 'execute-queries*' | Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if ($Detail) { Get-Content -LiteralPath $Detail.FullName -Tail 8 }
    if ($Status.state -ne 'running') { Write-Host "`nRun finished. See run-status.json and A.json."; break }
    Start-Sleep -Seconds 5
}
