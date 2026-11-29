param([string]$CodeQL = '.\codeql\codeql.exe', [string]$Python = 'python')
$ErrorActionPreference = 'Stop'
$env:PATH = (Split-Path (Get-Command $Python).Source) + ';' + $env:PATH
& $CodeQL database create results/regression-db --overwrite --language=python --source-root=testagent --common-caches=results/compile-cache --ram=4096 --threads=2
if ($LASTEXITCODE -ne 0) { throw 'Database creation failed' }
foreach ($q in @('K','KStruct','W','Omega','ReadPaths','RegressionEdges','SnapshotReads','WritePaths','R')) {
    & $CodeQL query run "core/$q.ql" -d results/regression-db -o "results/$q-regression.bqrs" --common-caches=results/compile-cache --ram=4096 --threads=2
    if ($LASTEXITCODE -ne 0) { throw "Query failed: $q" }
    & $CodeQL bqrs decode "results/$q-regression.bqrs" --format=csv --output="results/$q-regression.csv"
    if ($LASTEXITCODE -ne 0) { throw "Decode failed: $q" }
}
& $Python check_regression.py
if ($LASTEXITCODE -ne 0) { throw 'Regression checks failed' }
