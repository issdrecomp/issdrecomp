# Verifica se a máquina Windows tem tudo que o psxrecomp precisa.
# Uso (PowerShell, na raiz do repositório):  .\scripts\check_env.ps1
$ErrorActionPreference = 'Continue'
$Root = Split-Path -Parent $PSScriptRoot
$script:fail = $false
function Ok($m)   { Write-Host "  [OK]  $m" -ForegroundColor Green }
function Bad($m)  { Write-Host "  [X]   $m" -ForegroundColor Red; $script:fail = $true }
function Warn($m) { Write-Host "  [!]   $m" -ForegroundColor Yellow }

# Toolchain portátil (cmake + ninja + clang) do RetroPorting-Toolchains
if (-not $env:PSXRECOMP_TOOLCHAIN_DIR) {
    $guess = Join-Path (Split-Path -Parent $Root) 'Toolchain'
    if (Test-Path (Join-Path $guess 'bin\cmake.exe')) { $env:PSXRECOMP_TOOLCHAIN_DIR = $guess }
}
if ($env:PSXRECOMP_TOOLCHAIN_DIR) {
    $bin = Join-Path $env:PSXRECOMP_TOOLCHAIN_DIR 'bin'
    if ($env:Path -notlike "*$bin*") { $env:Path = "$bin;$env:Path" }
}

Write-Host "== Ferramentas"
foreach ($c in 'git','cmake','ninja','clang') {
    $cmd = Get-Command $c -ErrorAction SilentlyContinue
    if ($cmd) { Ok "$c -> $($cmd.Source)" } else { Bad "$c nao encontrado" }
}
if (-not $env:PSXRECOMP_TOOLCHAIN_DIR) {
    Warn "PSXRECOMP_TOOLCHAIN_DIR nao definido. Extraia cmake-clang-v1-windows-x64.zip em ..\Toolchain ou defina a variavel."
} else { Ok "PSXRECOMP_TOOLCHAIN_DIR = $env:PSXRECOMP_TOOLCHAIN_DIR" }

$py = $null
if ($env:PSXRECOMP_PYTHON) { $py = $env:PSXRECOMP_PYTHON }
elseif (Get-Command py -ErrorAction SilentlyContinue) { $py = 'py' }
elseif (Get-Command python -ErrorAction SilentlyContinue) { $py = 'python' }
if ($py) {
    $v = & $py -c "import sys;print('%d.%d.%d'%sys.version_info[:3])" 2>$null
    if ($v -and [version]$v -ge [version]'3.11') { Ok "Python $v ($py)" }
    else { Bad "Python $v < 3.11 (instale pelo python.org e marque 'Add to PATH')" }
} else { Bad "Python nao encontrado (python.org; desative os aliases da Microsoft Store)" }

$lp = (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem' -ErrorAction SilentlyContinue).LongPathsEnabled
if ($lp -eq 1) { Ok "Long paths habilitado" } else { Warn "LongPathsEnabled=0: use uma pasta curta (ex.: C:\RecompDev) ou habilite caminhos longos" }
if ((git config --get core.longpaths) -ne 'true') { Warn "git core.longpaths desligado (git config --global core.longpaths true)" }

Write-Host "== Framework"
$fw = Join-Path $Root 'vendor\psxrecomp\psxrecomp_cli.py'
if (Test-Path $fw) { Ok "vendor\psxrecomp @ $(git -C (Join-Path $Root 'vendor\psxrecomp') rev-parse --short HEAD)" }
else { Bad "vendor\psxrecomp ausente: rode .\scripts\bootstrap.ps1" }

Write-Host "== Disco"
$cues = @(Get-ChildItem (Join-Path $Root 'disc') -Filter *.cue -Recurse -Depth 1 -ErrorAction SilentlyContinue)
if ($cues.Count -eq 0) { Bad "nenhum .cue em disc\ (copie o dump do ISS Deluxe: .cue + .bin)" }
foreach ($c in $cues) {
    Ok $c.Name
    Select-String -Path $c.FullName -Pattern '^\s*FILE\s+"?([^"]+?)"?\s+BINARY' | ForEach-Object {
        $b = $_.Matches[0].Groups[1].Value
        if (Test-Path (Join-Path $c.DirectoryName $b)) { Ok "  - $b" } else { Bad "  - faltando: $b" }
    }
}

Write-Host ""
if ($script:fail) { Write-Host "Corrija os itens [X] acima."; exit 1 }
Write-Host "Tudo pronto. Proximo passo: .\scripts\new_port.ps1"
