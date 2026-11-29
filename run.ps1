# Dùng (PowerShell): .\run.ps1 <thư mục source agent> [out_dir] [RAM_MB] [THREADS]
# Ví dụ: .\run.ps1 testagent out
#        .\run.ps1 ..\hermes out-hermes 12000 4
param(
  [Parameter(Mandatory = $true)][string]$Src,
  [string]$Out = "out",
  [int]$Ram = 4096,
  [int]$Threads = 0
)
$ErrorActionPreference = "Stop"
$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
$CodeQL = if ($env:CODEQL) { $env:CODEQL } else { "codeql" }

New-Item -ItemType Directory -Force -Path $Out | Out-Null
$Db = Join-Path $Out "db"

Write-Host "[1/3] Tao database..."
& $CodeQL database create $Db --language=python --source-root=$Src --overwrite --threads=$Threads --ram=$Ram
if ($LASTEXITCODE -ne 0) { throw "database create that bai" }

Write-Host "[2/3] Chay cac query..."
$Queries = @("W", "R", "K", "Omega", "StoreFlow", "WritePaths", "ReadPaths", "SnapshotReads", "Structure") | ForEach-Object { Join-Path $Here "core/$_.ql" }
& $CodeQL database run-queries $Db @Queries --ram=$Ram --threads=$Threads
if ($LASTEXITCODE -ne 0) { throw "run-queries that bai" }

Write-Host "[3/3] Xuat CSV va tong hop A..."
foreach ($q in @("W", "R", "K", "Omega", "StoreFlow", "WritePaths", "ReadPaths", "SnapshotReads")) {
  $bqrs = Get-ChildItem -Path (Join-Path $Db "results") -Recurse -Filter "$q.bqrs" | Select-Object -First 1
  & $CodeQL bqrs decode --format=csv $bqrs.FullName --output=(Join-Path $Out "$q.csv")
}
python (Join-Path $Here "aggregate.py") $Out
