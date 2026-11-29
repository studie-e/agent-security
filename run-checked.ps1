param(
 [Parameter(Mandatory=$true)][ValidateSet('python','javascript')][string]$Language,
 [Parameter(Mandatory=$true)][string]$Database,
 [Parameter(Mandatory=$true)][string]$Out,
 [int]$Ram=6000, [int]$Threads=2, [int]$QuerySeconds=1200,
 [string[]]$Queries=@(), [switch]$Resume
)
$ErrorActionPreference='Stop'
$Repo=$PSScriptRoot
$Db=(Resolve-Path -LiteralPath $Database).Path
if ($Resume -and $Queries.Count) { throw 'Resume uses the original query list.' }
New-Item -ItemType Directory -Force $Out | Out-Null
$Output=(Resolve-Path -LiteralPath $Out).Path
$Pack=Join-Path $Output 'query-pack'
$statusFile=Join-Path $Output 'run-status.json'
$metricsFile=Join-Path $Output 'metrics.json'
$hashFile=Join-Path $Output 'query-hashes.json'
$Cli=Join-Path $Repo 'codeql/codeql.exe'
$Python='C:\Users\OS\AppData\Local\Programs\Python\Python312\python.exe'
if(!$Queries.Count){
 $Queries=if($Language -eq 'python'){@('Structure','KStruct','Omega','R','SnapshotReads','W','K','StoreFlow','ReadPaths','WritePaths')}else{@('Structure','WStruct','K','Omega','R','StoreFlow','ReadPaths','WritePaths','W')}
}
$State=@{state='running';language=$Language;database=$Db;started_utc=[DateTime]::UtcNow.ToString('o');queries=$Queries;current_query='initializing';runner_pid=$PID;query_timeout_seconds=$QuerySeconds}
$Metrics=@()
$decoded=@{}
# The OS releases this directory-specific lock when a runner exits unexpectedly.
$lock=[IO.File]::Open((Join-Path $Output 'runner.lock'), 'OpenOrCreate', 'ReadWrite', 'None')
try {
if ($Resume) {
 $prior=Get-Content -LiteralPath $statusFile -Raw | ConvertFrom-Json
 if ($prior.state -eq 'complete' -or $prior.language -ne $Language -or $prior.database -ne $Db) {
   throw 'Resume requires an unfinished run with the same language and database.'
 }
 foreach ($recordedPid in @($prior.runner_pid,$prior.evaluator_launcher_pid)) {
   if ($recordedPid -and (Get-Process -Id $recordedPid -ErrorAction SilentlyContinue)) {
     throw "Recorded process $recordedPid is still present. Verify its identity before resuming."
   }
 }
 $manifest=Get-Content -LiteralPath $hashFile -Raw | ConvertFrom-Json
 $files=@(Get-ChildItem -LiteralPath $Pack -File | Where-Object Extension -In '.ql','.qll','.yml')
 if ($files.Count -ne $manifest.Count) { throw 'Frozen query pack file count changed.' }
 foreach ($item in $manifest) {
   $file=Join-Path $Pack ([IO.Path]::GetFileName($item.Path))
   if ((Get-FileHash -LiteralPath $file).Hash -ne $item.Hash) { throw "Frozen file changed: $file" }
 }
 if (Test-Path -LiteralPath $metricsFile) {
   $priorMetrics=Get-Content -LiteralPath $metricsFile -Raw | ConvertFrom-Json
   $Metrics=@($priorMetrics)
 }
 foreach ($metric in $Metrics) { $decoded[$metric.step]=$metric.exit_code }
 $Queries=@($prior.queries)
 $State.queries=$Queries
 $State.started_utc=$prior.started_utc
 $State.resumed_utc=[DateTime]::UtcNow.ToString('o')
} else {
 if (Test-Path -LiteralPath $statusFile) { throw 'Choose a fresh output directory or use -Resume.' }
 New-Item -ItemType Directory -Force $Pack | Out-Null
 $SourcePack=if($Language -eq 'python'){'core'}else{'core-js'}
 Get-ChildItem (Join-Path $Repo $SourcePack) -File | Where-Object Extension -In '.ql','.qll','.yml' | Copy-Item -Destination $Pack
 Copy-Item (Join-Path $Repo 'aggregate_safe.py') $Output
 Get-ChildItem $Pack -File | Get-FileHash -Algorithm SHA256 | Select-Object Path,Hash | ConvertTo-Json | Set-Content $hashFile -Encoding UTF8
}
function Save-State {
 $tmp=Join-Path $Output 'run-status.json.tmp'
 $State | ConvertTo-Json -Depth 6 | Set-Content $tmp -Encoding UTF8
 Move-Item -LiteralPath $tmp -Destination (Join-Path $Output 'run-status.json') -Force
}
function Invoke-Bounded([string[]]$Arguments,[string]$Label){
 $quoted=@($Arguments | ForEach-Object {'"'+$_.Replace('"','\"')+'"'})
 $watch=[Diagnostics.Stopwatch]::StartNew()
 $p=Start-Process -FilePath $Cli -ArgumentList $quoted -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $Output "$Label.stdout.log") -RedirectStandardError (Join-Path $Output "$Label.stderr.log")
 # Retain the native process handle before it exits (Windows PowerShell otherwise loses ExitCode).
 $null=$p.Handle
 $State.evaluator_launcher_pid=$p.Id;Save-State
 $timedOut=-not $p.WaitForExit($QuerySeconds*1000)
 if($timedOut){ & taskkill.exe /PID $p.Id /T /F | Out-Null; $p.WaitForExit() }
 $code=if($timedOut){124}else{$p.ExitCode}
 if($null -eq $code){$code=125}
 $script:Metrics+=@{step=$Label;seconds=[Math]::Round($watch.Elapsed.TotalSeconds,2);exit_code=$code;timed_out=$timedOut}
 $script:Metrics | ConvertTo-Json -Depth 5 | Set-Content (Join-Path $Output 'metrics.json') -Encoding UTF8
 return $code
}
try {
 Save-State
 $Failed=@()
 foreach($q in $Queries){
   if ($Resume -and $decoded.ContainsKey("$q-decode") -and $decoded["$q-decode"] -eq 0 -and
       $decoded[$q] -eq 0 -and (Test-Path -LiteralPath (Join-Path $Output "$q.csv") -PathType Leaf)) { continue }
   $State.current_query=$q;Save-State
   Write-Host "$(Get-Date -Format o) $Language $q (budget ${QuerySeconds}s)"
   $bqrs=Join-Path $Output "$q.bqrs"
   $exit=Invoke-Bounded @('query','run',(Join-Path $Pack "$q.ql"),'-d',$Db,'-o',$bqrs,("--search-path="+(Join-Path $Repo 'codeql/qlpacks')),("--common-caches="+(Join-Path $Repo "results/checked-cache-$Language")),"--ram=$Ram","--threads=$Threads") $q
   if($exit -ne 0){$Failed+=$q;continue}
   $exit=Invoke-Bounded @('bqrs','decode',$bqrs,'--format=csv',("--output="+(Join-Path $Output "$q.csv"))) "$q-decode"
   if($exit -ne 0){$Failed+=$q}
 }
 # Structural W remains separately named: do not silently substitute it for full provenance.
 $State.current_query='aggregate';Save-State
 $env:PYTHONUTF8='1'
 $entry=Join-Path $Output 'aggregate-run.py'
 "from aggregate_safe import aggregate`naggregate(r'$Output', '$Language')" | Set-Content $entry -Encoding UTF8
 & $Python $entry
 if($LASTEXITCODE -ne 0){throw 'Aggregation failed'}
 $State.failed_queries=$Failed
 $State.state=if($Failed.Count){'partial'}else{'complete'}
} catch {$State.state='failed';$State.error=$_.Exception.Message;throw}
finally {
 if($State.state -eq 'running'){$State.state='interrupted'}
 $State.finished_utc=[DateTime]::UtcNow.ToString('o');Save-State
}
} finally { $lock.Dispose() }
