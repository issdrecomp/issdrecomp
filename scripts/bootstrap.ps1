# Clona (ou atualiza) o framework psxrecomp em vendor\psxrecomp.
# Uso: .\scripts\bootstrap.ps1
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$Dest = Join-Path $Root 'vendor\psxrecomp'
$Url = if ($env:PSXRECOMP_URL) { $env:PSXRECOMP_URL } else { 'https://github.com/RetroPortingToolKit/psxrecomp.git' }

git config --global core.longpaths true
if (Test-Path (Join-Path $Dest '.git')) {
    Write-Host "Atualizando $Dest"
    git -C $Dest pull --ff-only
    git -C $Dest submodule update --init --recursive
} else {
    New-Item -ItemType Directory -Force (Join-Path $Root 'vendor') | Out-Null
    git clone --recurse-submodules $Url $Dest
}
if ($LASTEXITCODE -ne 0) { throw "git falhou ($LASTEXITCODE)" }
Write-Host "psxrecomp @ $(git -C $Dest rev-parse --short HEAD)"
