#Requires -Version 7
param([string]$Runtime=$env:DSH_MUSIC_RUNTIME,[string]$Mpv=$env:DSH_MUSIC_MPV,[switch]$Check,[switch]$Tests)
$ErrorActionPreference='Stop'
if(!$IsWindows -or [System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture -ne 'X64'){throw 'Requires Windows x64'}
if(!$Runtime){$Runtime=Join-Path $env:LOCALAPPDATA 'DSHMusic/runtime'}
if(![IO.Path]::IsPathFullyQualified($Runtime)){throw 'Runtime must be absolute'}
$venv=Join-Path $Runtime 'venv'
$python=Join-Path $venv 'Scripts/python.exe'
$env:DSH_MUSIC_RUNTIME=$Runtime
if(!$Mpv){$Mpv=Join-Path $Runtime 'libmpv-2.dll'}
$env:DSH_MUSIC_MPV=$Mpv
function Assert-CommandSucceeded([string]$Step){if($LASTEXITCODE -ne 0){throw "$Step failed ($LASTEXITCODE)"}}
if(!$Check){
  if(!$env:UV_LINK_MODE){$env:UV_LINK_MODE='copy'}
  if(!(Get-Command uv -ErrorAction SilentlyContinue)){throw 'Install uv first: https://docs.astral.sh/uv/'}
  New-Item -ItemType Directory -Path $Runtime -Force|Out-Null
  if(!(Test-Path -LiteralPath $python)){uv venv --python 3.12 $venv;Assert-CommandSucceeded 'Python 3.12 environment'}
  uv pip install --python $python -r (Join-Path $PSScriptRoot 'requirements.txt')
  Assert-CommandSucceeded 'Python dependencies'
  if($Tests){uv pip install --python $python pytest;Assert-CommandSucceeded 'pytest'}
  if(!(Test-Path -LiteralPath $Mpv)){
    if($Mpv -ne (Join-Path $Runtime 'libmpv-2.dll')){throw 'Custom mpv library not found'}
    $seven=(Get-Command 7z.exe -ErrorAction SilentlyContinue).Source
    if(!$seven){$seven=Join-Path $env:ProgramFiles '7-Zip/7z.exe'}
    if(!(Test-Path -LiteralPath $seven)){throw 'Install 7-Zip or provide -Mpv with an existing libmpv-2.dll'}
    $package=Join-Path $Runtime 'mpv-dev-20261210.7z'
    $digest='9f7cb0c52e4e1297aa5ab2e33fe59273b81646a8d93b9361042d8d4c875d3af5'
    if(!(Test-Path $package) -or (Get-FileHash -LiteralPath $package).Hash -ne $digest){
      Invoke-WebRequest 'https://github.com/shinchiro/mpv-winbuild-cmake/releases/download/20261210/mpv-dev-x86_64-20261210-git-afd386480c.7z' -OutFile $package
    }
    if((Get-FileHash -LiteralPath $package).Hash -ne $digest){throw 'libmpv archive checksum mismatch'}
    & $seven e "-o$Runtime" $package libmpv-2.dll -aos
    Assert-CommandSucceeded 'Extract libmpv'
  }
}
if(!(Test-Path -LiteralPath $python)){throw 'Music runtime missing. Run ./setup.ps1 first.'}
if(!(Test-Path -LiteralPath $Mpv)){throw 'libmpv-2.dll missing'}
& $python (Join-Path $PSScriptRoot 'doctor.py')
Assert-CommandSucceeded 'Player self-check'
if(Get-Command node -ErrorAction SilentlyContinue){node --check (Join-Path $PSScriptRoot 'index.mjs');Assert-CommandSucceeded 'Node syntax'}
else{Write-Warning 'Use a DSH web host with its own Node runtime'}
Write-Output "Music runtime ready: $Runtime"
