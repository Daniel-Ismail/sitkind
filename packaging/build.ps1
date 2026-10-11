param([ValidateSet('Portable','Store')][string]$Mode='Portable')
$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
if (!(Test-Path 'models\pose_landmarker_full.task') -or !(Test-Path 'models\face_landmarker.task')) {
    throw 'Run python tools\prepare_models.py --all first.'
}
python tools\make_assets.py
if ($LASTEXITCODE -ne 0) { throw 'Asset generation failed' }
$kind=if ($Mode -eq 'Portable') {'--onefile'} else {'--onedir'}
$destination=if ($Mode -eq 'Portable') {'dist\portable'} else {'dist\store'}
python -m PyInstaller --noconfirm --clean $kind --windowed --noupx --name SitKind `
 --manifest packaging\app.manifest --icon assets\branding\windows\sitkind.ico --add-data 'assets;assets' --add-data 'models;models' `
 --collect-all mediapipe --collect-submodules winrt --exclude-module tkinter `
 --distpath $destination main.py
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller build failed' }
Write-Host "Build complete: $destination"
