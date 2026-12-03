<#
.SYNOPSIS
  Prepara o ISS Deluxe Recompiled a partir do SEU disco: gera o código C do jogo,
  compila o executável e extrai os arquivos para o ModKit.

.DESCRIPTION
  O repositório não traz nenhum dado do jogo. Este script:
    1. localiza o seu dump (.cue + .bin) e copia para disc\
    2. baixa os submódulos (psxrecomp, recomp-ui) e aplica os patches de mods\patches
    3. confere os hashes do disco e gera ISSDeluxeRecomp\generated\ (psxrecomp_cli generate)
    4. compila ISSDeluxeRecomp\build-release\ISSDeluxe_Recompiled.exe (psxrecomp_cli rebuild)
    5. extrai os arquivos do disco para modkit_data\original (ModKit)

  Requisitos: Git, Python 3.11+. O toolchain cmake-clang é baixado automaticamente.

.EXAMPLE
  .\setup.ps1 -Disc "D:\Jogos\International Superstar Soccer Deluxe (Europe).cue"
.EXAMPLE
  .\setup.ps1            # usa disc\*.cue ou abre uma janela para escolher o arquivo
#>
param(
    [string]$Disc,
    [switch]$SemCompilar,   # só gera o C (não roda o rebuild)
    [switch]$SemModKit      # não extrai os arquivos para o ModKit
)
$ErrorActionPreference = 'Stop'
# O build roda passos em arquivos .bat, e o cmd.exe os lê na página de código do
# console. UTF-8 é o que faz funcionar caminhos com acento (ex.: "Área de Trabalho").
chcp 65001 | Out-Null
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$Root    = $PSScriptRoot
$Game    = Join-Path $Root 'ISSDeluxeRecomp'
$DiscDir = Join-Path $Root 'disc'

function Write-Step($msg) { Write-Host "`n==> $msg" -ForegroundColor Cyan }
function Invoke-Checked {
    param([string]$Exe, [string[]]$ArgList)
    & $Exe @ArgList
    if ($LASTEXITCODE -ne 0) { throw "Falhou ($LASTEXITCODE): $Exe $($ArgList -join ' ')" }
}

# --- Python 3.11+ -----------------------------------------------------------
$Py = $null; $PyArgs = @()
if (Get-Command py -ErrorAction SilentlyContinue) { $Py = 'py'; $PyArgs = @('-3') }
elseif (Get-Command python -ErrorAction SilentlyContinue) { $Py = 'python' }
if (-not $Py) { throw 'Python 3.11+ não encontrado. Instale em https://www.python.org/' }
& $Py @PyArgs -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)'
if ($LASTEXITCODE -ne 0) { throw 'É preciso Python 3.11 ou mais novo.' }
if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw 'Git não encontrado.' }

# --- 1. Disco ---------------------------------------------------------------
Write-Step 'Localizando o disco'
if (-not $Disc) {
    $found = Get-ChildItem -Path $DiscDir -Filter *.cue -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($found) { $Disc = $found.FullName }
}
if (-not $Disc) {
    Add-Type -AssemblyName System.Windows.Forms
    $dlg = New-Object System.Windows.Forms.OpenFileDialog
    $dlg.Title  = 'Escolha o .cue do International Superstar Soccer Deluxe (PAL, SLES-00511)'
    $dlg.Filter = 'Imagem de CD (*.cue)|*.cue'
    if ($dlg.ShowDialog() -ne 'OK') { throw 'Nenhum disco escolhido.' }
    $Disc = $dlg.FileName
}
$Disc = (Resolve-Path -LiteralPath $Disc).Path
if ([IO.Path]::GetExtension($Disc) -ne '.cue') { throw "Informe o arquivo .cue (recebido: $Disc)" }

# Copia o .cue e os .bin que ele referencia para disc\ (se ainda não estiverem lá).
New-Item -ItemType Directory -Force $DiscDir | Out-Null
$srcDir = Split-Path -Parent $Disc
if ((Resolve-Path -LiteralPath $srcDir).Path -ne (Resolve-Path -LiteralPath $DiscDir).Path) {
    $bins = Select-String -LiteralPath $Disc -Pattern '^\s*FILE\s+"(.+)"' |
            ForEach-Object { $_.Matches[0].Groups[1].Value }
    foreach ($b in $bins) {
        $src = Join-Path $srcDir $b
        if (-not (Test-Path -LiteralPath $src)) { throw "O .cue cita '$b', mas o arquivo não existe em $srcDir" }
        Write-Host "  copiando $b"
        Copy-Item -LiteralPath $src -Destination $DiscDir -Force
    }
    Copy-Item -LiteralPath $Disc -Destination $DiscDir -Force
    $Disc = Join-Path $DiscDir (Split-Path -Leaf $Disc)
}
Write-Host "  disco: $Disc"

# --- 2. Submódulos e patches ------------------------------------------------
Write-Step 'Preparando o framework (submódulos e patches)'
if (Test-Path (Join-Path $Root '.git')) {
    git -C $Root config core.longpaths true
    Invoke-Checked git @('-C', $Root, 'submodule', 'update', '--init', '--recursive')
}
$Cli = Join-Path $Game 'psxrecomp\psxrecomp_cli.py'
if (-not (Test-Path $Cli)) { throw "Framework ausente: $Cli (rode 'git submodule update --init --recursive')" }

# mods\patches\<submódulo>-*.patch é aplicado dentro de ISSDeluxeRecomp\<submódulo>
foreach ($p in Get-ChildItem (Join-Path $Game 'mods\patches') -Filter '*.patch' -ErrorAction SilentlyContinue) {
    $sub = @('psxrecomp', 'recomp-ui') | Where-Object { $p.Name.StartsWith("$_-") } | Select-Object -First 1
    if (-not $sub) { continue }
    $fw = Join-Path $Game $sub
    git -C $fw apply --reverse --check $p.FullName 2>$null
    if ($LASTEXITCODE -eq 0) { Write-Host "  já aplicado: $($p.Name)"; continue }
    git -C $fw apply --check $p.FullName 2>$null
    if ($LASTEXITCODE -ne 0) { throw "O patch $($p.Name) não se aplica a este commit do $sub." }
    Invoke-Checked git @('-C', $fw, 'apply', $p.FullName)
    Write-Host "  aplicado: $($p.Name)"
}

# --- 3 e 4. Gerar e compilar ------------------------------------------------
# Caminhos com acento (ex.: "Área de Trabalho") precisam do chcp 65001 do início e
# do patch mods\patches\psxrecomp-utf8-paths.patch, aplicado acima.
$BuildGame = $Game; $BuildDisc = $Disc
$BuildCli = Join-Path $BuildGame 'psxrecomp\psxrecomp_cli.py'
Push-Location $BuildGame
try {
    Write-Step 'Gerando o código C do jogo (confere os hashes do disco)'
    Invoke-Checked $Py ($PyArgs + @($BuildCli, 'generate', '--config', 'game.toml', '--project-root', '.', '--disc', $BuildDisc))

    if (-not $SemCompilar) {
        Write-Step 'Compilando (pode levar vários minutos)'
        Invoke-Checked $Py ($PyArgs + @($BuildCli, 'rebuild', '--config', 'game.toml', '--project-root', '.',
            '--build-dir', 'build-release', '--target', 'psx-runtime',
            '--exe-basename', 'ISSDeluxe_Recompiled', '--no-pgo'))
    }
} finally { Pop-Location }

# --- 5. ModKit --------------------------------------------------------------
if (-not $SemModKit) {
    Write-Step 'Extraindo os arquivos do disco para o ModKit'
    $data = Join-Path $Root 'modkit_data'
    New-Item -ItemType Directory -Force $data | Out-Null
    $cfg = [ordered]@{ cue = $Disc; game_dir = (Join-Path $Game 'build-release') }
    [IO.File]::WriteAllText((Join-Path $data 'config.json'), ($cfg | ConvertTo-Json), (New-Object Text.UTF8Encoding $false))
    Push-Location (Join-Path $Root 'modkit')
    try { Invoke-Checked $Py ($PyArgs + @('-m', 'issmodkit', 'extrair')) } finally { Pop-Location }
}

Write-Step 'Pronto'
if (-not $SemCompilar) { Write-Host "  Jogo:   $Game\build-release\ISSDeluxe_Recompiled.exe" }
if (-not $SemModKit)   { Write-Host "  ModKit: $Root\modkit\ModKit.bat" }
