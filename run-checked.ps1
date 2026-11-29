param(
 [Parameter(Mandatory=$true)][ValidateSet('python','javascript')][string]$Language,
 [Parameter(Mandatory=$true)][string]$Database,
 [Parameter(Mandatory=$true)][string]$Out,
 [int]$Ram=6000, [int]$Threads=2, [int]$QuerySeconds=1200,
 [string[]]$Queries=@()
)
$ErrorActionPreference='Stop'
$Repo=$PSScriptRoot
$Db=(Resolve-Path -LiteralPath $Database).Path
if(Test-Path (Join-Path $Out 'run-status.json')){throw 'Choose a fresh output directory.'}
New-Item -ItemType Directory -Force $Out | Out-Null
$Output=(Resolve-Path -LiteralPath $Out).Path
$Pack=Join-Path $Output 'query-pack'
New-Item -ItemType Directory -Force $Pack | Out-Null
$SourcePack=if($Language -eq 'python'){'core'}else{'core-js'}
Get-ChildItem (Join-Path $Repo $SourcePack) -File | Where-Object Extension -In '.ql','.qll','.yml' | Copy-Item -Destination $Pack
Copy-Item (Join-Path $Repo 'aggregate_safe.py') $Output
$Cli=Join-Path $Repo 'codeql/codeql.exe'
$Python='C:\Users\OS\AppData\Local\Programs\Python\Python312\python.exe'
if(!$Queries.Count){
 $Queries=if($Language -eq 'python'){@('Structure','KStruct','Omega','R','SnapshotReads','W','K','StoreFlow','ReadPaths','WritePaths')}else{@('Structure','WStruct','K','Omega','R','StoreFlow','ReadPaths','WritePaths','W')}
}
$State=@{state='running';language=$Language;database=$Db;started_utc=[DateTime]::UtcNow.ToString('o');queries=$Queries;current_query='initializing';runner_pid=$PID;query_timeout_seconds=$QuerySeconds}
$Metrics=@()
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
 Get-ChildItem $Pack -File | Get-FileHash -Algorithm SHA256 | Select-Object Path,Hash | ConvertTo-Json | Set-Content (Join-Path $Output 'query-hashes.json') -Encoding UTF8
 $Failed=@()
 foreach($q in $Queries){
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
