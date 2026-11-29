param(
  [Parameter(Mandatory=$true)][string]$Src,
  [string]$Out = 'results/js',
  [string]$Database = '',
  [int]$Ram = 2700,
  [int]$Threads = 1,
  [string]$Python = 'python'
)
$ErrorActionPreference='Stop'
$Repo=$PSScriptRoot
$Cli=Join-Path $Repo 'codeql/codeql.exe'
$Source=(Resolve-Path -LiteralPath $Src).Path
New-Item -ItemType Directory -Force -Path $Out | Out-Null
$Output=(Resolve-Path -LiteralPath $Out).Path
$Cache=Join-Path $Repo 'results/compile-cache-js'
$Search=Join-Path $Repo 'codeql/qlpacks'
$Names=@('Structure','W','R','K','Omega','StoreFlow','ReadPaths','WritePaths')
$State=@{state='running';source=$Source;language='javascript-typescript';started_utc=[DateTime]::UtcNow.ToString('o');queries=$Names}
function Save-State { $State | ConvertTo-Json -Depth 5 | Set-Content (Join-Path $Output 'run-status.json') -Encoding UTF8 }
function Run-CodeQL([string[]]$Arguments,[string]$Log) {
  $ErrorActionPreference='Continue'
  Start-Transcript -Path (Join-Path $Output $Log) -Force | Out-Null
  try { & $Cli @Arguments; $Code=$LASTEXITCODE } finally { Stop-Transcript | Out-Null }
  $ErrorActionPreference='Stop'
  if($Code -ne 0){throw "CodeQL failed ($Code): $Log"}
}
try {
  Save-State
  if(!$Database){
    $Database=Join-Path $Output 'db'
    $State.current_query='database-create'; Save-State
    Run-CodeQL @('database','create',$Database,'--language=javascript-typescript','--build-mode=none',('--codescanning-config='+(Join-Path $Repo 'core-js/extraction.yml')),"--source-root=$Source","--ram=$Ram","--threads=$Threads","--common-caches=$Cache") 'database-create.log'
  }
  $Database=(Resolve-Path -LiteralPath $Database).Path
  $State.database=$Database
  Get-ChildItem (Join-Path $Repo 'core-js') -File | Get-FileHash -Algorithm SHA256 | Select-Object Path,Hash | ConvertTo-Json | Set-Content (Join-Path $Output 'query-hashes.json') -Encoding UTF8
  foreach($Name in $Names){
    $State.current_query=$Name; Save-State
    $Bqrs=Join-Path $Output "$Name.bqrs"
    Run-CodeQL @('query','run',(Join-Path $Repo "core-js/$Name.ql"),'-d',$Database,'-o',$Bqrs,"--search-path=$Search","--common-caches=$Cache","--ram=$Ram","--threads=$Threads") "$Name.log"
    Run-CodeQL @('bqrs','decode',$Bqrs,'--format=csv',('--output='+(Join-Path $Output "$Name.csv"))) "$Name-decode.log"
  }
  $State.current_query='aggregate'; Save-State
  $env:PYTHONUTF8='1'
  & $Python (Join-Path $Repo 'aggregate-js.py') $Output
  if($LASTEXITCODE -ne 0){throw 'Aggregation failed'}
  $State.state='complete'
} catch {
  $State.state='failed'; $State.error=$_.Exception.Message; throw
} finally {
  $State.finished_utc=[DateTime]::UtcNow.ToString('o'); Save-State
}
