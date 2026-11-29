param([string]$OutDir = 'results/researchagent_v1')
$ErrorActionPreference='Stop'
$Repo=$PSScriptRoot
Set-Location -LiteralPath $Repo
$Out=Join-Path $Repo $OutDir
$Original=(Resolve-Path '..\ResearchAgent').Path
$Source=Join-Path $Out 'source'
$Pack=Join-Path $Out 'query-pack'
$Db=Join-Path $Out 'db'
$Cli=Join-Path $Repo 'codeql/codeql.exe'
$Python='C:\Users\OS\AppData\Local\Programs\Python\Python312\python.exe'
$Names=@('Structure','KStruct','W','K','R','Omega','StoreFlow','WritePaths','ReadPaths','SnapshotReads')
if(Test-Path $Db){throw 'Database already exists; use a new output directory.'}
New-Item -ItemType Directory -Force $Out,$Source,$Pack | Out-Null
$State=@{state='running';source=$Original;analyzed_source=$Source;started_utc=[DateTime]::UtcNow.ToString('o');queries=$Names;current_query='snapshot'}
function Save-State { $State | ConvertTo-Json -Depth 6 | Set-Content (Join-Path $Out 'run-status.json') -Encoding UTF8 }
function Run-Cli([string[]]$Arguments,[string]$Log){
  $ErrorActionPreference='Continue'
  & $Cli @Arguments 2>&1 | ForEach-Object { $_.ToString() } | Tee-Object -FilePath (Join-Path $Out $Log)
  $Exit=$LASTEXITCODE
  $ErrorActionPreference='Stop'
  if($Exit -ne 0){throw "CodeQL failed: $Log ($Exit)"}
}
try {
 Save-State
 foreach($Name in @('main.py','ui.py')){Copy-Item -LiteralPath (Join-Path $Original $Name) -Destination $Source}
 Get-ChildItem (Join-Path $Original 'agent') -Recurse -Filter '*.py' -File | ForEach-Object {
   $Relative=$_.FullName.Substring($Original.Length+1)
   $Dest=Join-Path $Source $Relative
   New-Item -ItemType Directory -Force (Split-Path $Dest) | Out-Null
   Copy-Item -LiteralPath $_.FullName -Destination $Dest
 }
 Get-ChildItem (Join-Path $Repo 'core') -File | Where-Object Extension -In '.ql','.qll','.yml' | Copy-Item -Destination $Pack
 Get-ChildItem $Source -File -Recurse | Get-FileHash -Algorithm SHA256 | Select-Object Path,Hash | ConvertTo-Json | Set-Content (Join-Path $Out 'source-hashes.json') -Encoding UTF8
 Get-ChildItem $Pack -File | Get-FileHash -Algorithm SHA256 | Select-Object Path,Hash | ConvertTo-Json | Set-Content (Join-Path $Out 'query-hashes.json') -Encoding UTF8
 @{included=@('main.py','ui.py','agent/**/*.py');excluded='Nested agent repositories, benchmarks, runtime memory/logs, .env';reason='Standalone ResearchAgent application and its local modules';original=$Original} | ConvertTo-Json | Set-Content (Join-Path $Out 'scope.json') -Encoding UTF8
 $State.current_query='waiting-memory'; Save-State
 while((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory -lt 4194304){
   Write-Host "$(Get-Date -Format o) Waiting for at least 4 GiB free RAM."
   Start-Sleep -Seconds 30
 }
 $State.current_query='database-create'; Save-State
 Run-Cli @('database','create',$Db,'--language=python',"--source-root=$Source",'--ram=2700','--threads=1') 'database-create.log'
 $State.database=$Db
 foreach($Name in $Names){
   $State.current_query=$Name; Save-State
   $Bqrs=Join-Path $Out "$Name.bqrs"
   Run-Cli @('query','run',(Join-Path $Pack "$Name.ql"),'-d',$Db,'-o',$Bqrs,("--search-path="+(Join-Path $Repo 'codeql/qlpacks')),("--common-caches="+(Join-Path $Out 'cache')),'--ram=2700','--threads=1') "$Name.log"
   Run-Cli @('bqrs','decode',$Bqrs,'--format=csv',("--output="+(Join-Path $Out "$Name.csv"))) "$Name-decode.log"
 }
 $State.current_query='aggregate'; Save-State
 $env:PYTHONUTF8='1'
 & $Python (Join-Path $Repo 'aggregate.py') $Out
 if($LASTEXITCODE -ne 0){throw 'Aggregation failed'}
 $State.state='complete'
} catch {$State.state='failed';$State.error=$_.Exception.Message;throw}
finally {$State.finished_utc=[DateTime]::UtcNow.ToString('o'); Save-State}
