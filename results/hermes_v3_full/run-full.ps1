$ErrorActionPreference = 'Stop'
$Out = Join-Path $PSScriptRoot '.'
$Repo = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$CodeQL = Join-Path $Repo 'codeql/codeql.exe'
$Names = @('W','K','R','Omega','StoreFlow','WritePaths','ReadPaths','SnapshotReads','Structure','KStruct')
$Queries = $Names | ForEach-Object { Join-Path $Repo "core/$_.ql" }
$Status = @{ state='running'; started_utc=[DateTime]::UtcNow.ToString('o'); database='D:\hdb'; queries=$Names }
$Status | ConvertTo-Json -Depth 5 | Set-Content (Join-Path $Out 'run-status.json') -Encoding UTF8
Get-ChildItem (Join-Path $Repo 'core') -File | Where-Object Extension -In @('.ql','.qll','.yml') | Get-FileHash -Algorithm SHA256 | Select-Object Path,Hash | ConvertTo-Json | Set-Content (Join-Path $Out 'query-hashes.json') -Encoding UTF8
try {
    foreach ($Name in $Names) {
        $Status.current_query=$Name
        $Status | ConvertTo-Json -Depth 5 | Set-Content (Join-Path $Out 'run-status.json') -Encoding UTF8
        $ErrorActionPreference='Continue'
        & $CodeQL query run (Join-Path $Repo "core/$Name.ql") -d 'D:\hdb' -o (Join-Path $Out "$Name.bqrs") ("--common-caches=" + (Join-Path $Repo 'results/compile-cache')) --ram=12000 --threads=2 2>&1 | Tee-Object (Join-Path $Out "$Name.log")
        $Exit = $LASTEXITCODE
        $ErrorActionPreference='Stop'
        if ($Exit -ne 0) { throw "Query failed: $Name ($Exit)" }
        & $CodeQL bqrs decode (Join-Path $Out "$Name.bqrs") --format=csv ("--output=" + (Join-Path $Out "$Name.csv"))
        if ($LASTEXITCODE -ne 0) { throw "Decode failed: $Name" }
    }
    $env:PYTHONUTF8='1'
    & 'C:\Users\OS\AppData\Local\Programs\Python\Python312\python.exe' (Join-Path $Repo 'aggregate.py') $Out 2>&1 | Tee-Object (Join-Path $Out 'aggregate.log')
    if ($LASTEXITCODE -ne 0) { throw 'Aggregation failed' }
    $Status.state='complete'
} catch {
    $Status.state='failed'; $Status.error=$_.Exception.Message
    throw
} finally {
    $Status.finished_utc=[DateTime]::UtcNow.ToString('o')
    $Status | ConvertTo-Json -Depth 5 | Set-Content (Join-Path $Out 'run-status.json') -Encoding UTF8
}
