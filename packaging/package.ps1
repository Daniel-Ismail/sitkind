param([Parameter(Mandatory=$true)][string]$IdentityName,
      [Parameter(Mandatory=$true)][string]$Publisher,
      [Parameter(Mandatory=$true)][string]$PublisherDisplayName,
      [string]$Version='0.1.0.0')
$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
if (!(Get-Command MakeAppx.exe -ErrorAction SilentlyContinue)) { throw 'Run in an x64 Developer PowerShell with Windows SDK MakeAppx.exe on PATH.' }
if (!(Test-Path dist\store\SitKind\SitKind.exe)) { throw 'Build Store mode first.' }
$stage=Join-Path (Get-Location) 'dist\msix-stage'
if (Test-Path $stage) { Remove-Item -Recurse -Force $stage }
New-Item -ItemType Directory -Path $stage | Out-Null
Copy-Item -Recurse dist\store\SitKind $stage
Copy-Item -Recurse packaging\Assets $stage
[xml]$xml=Get-Content packaging\AppxManifest.xml
$xml.Package.Identity.Name=$IdentityName
$xml.Package.Identity.Publisher=$Publisher
$xml.Package.Identity.Version=$Version
$xml.Package.Properties.PublisherDisplayName=$PublisherDisplayName
$xml.Save((Join-Path $stage 'AppxManifest.xml'))
MakeAppx.exe pack /d $stage /p dist\SitKind.msix /o
if ($LASTEXITCODE -ne 0) { throw 'MSIX validation/pack failed' }
