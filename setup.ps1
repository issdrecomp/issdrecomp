﻿<#
.SYNOPSIS
  Instala o ISS Deluxe Recomp a partir do SEU disco: gera o código C do jogo,
  compila o executável, extrai os arquivos para o ModKit e cria atalhos.

.DESCRIPTION
  O repositório não traz nenhum dado do jogo. Este script:
    1. confere os programas (Git, Python 3.11+) e o espaço livre (~4 GB)
    2. localiza o seu disco (.zip, .cue, .bin ou a pasta com o .cue + .bin), extrai/copia para disc\
    3. baixa os submódulos (psxrecomp, recomp-ui), aplica os patches e confere o disco
    4. gera ISSDeluxeRecomp\generated\ (psxrecomp_cli generate)
    5. compila ISSDeluxeRecomp\build-release\ISSDeluxe_Recompiled.exe (psxrecomp_cli rebuild)
    6. extrai os arquivos do disco para modkit_data\original (ModKit)
    7. cria o atalho "ISS Deluxe Recomp" na Área de Trabalho e Jogar.bat na pasta do projeto

  O toolchain cmake-clang é baixado automaticamente. Tudo o que aparece na tela
  também é gravado em setup.log.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File setup.ps1
  (usa o disco da pasta disc\ ou abre uma janela para escolher o arquivo)
.EXAMPLE
  powershell -ExecutionPolicy Bypass -File setup.ps1 -Disc "$HOME\Downloads\ISS Deluxe.zip"
.EXAMPLE
  Install.bat  (instalador com janela em inglês, português e espanhol: escolhe o arquivo
  ou a pasta do jogo e mostra o progresso)
#>
param(
    [string]$Disc,
    [switch]$SemCompilar,   # só gera o C (não roda o rebuild)
    [switch]$SemModKit,     # não extrai os arquivos para o ModKit
    [switch]$SemAtalho,     # não cria o atalho na Área de Trabalho
    [switch]$Sim            # instala os programas que faltam sem perguntar (instalador com janela)
)
$ErrorActionPreference = 'Stop'
# O build roda passos em arquivos .bat, e o cmd.exe os lê na página de código do
# console. UTF-8 é o que faz funcionar caminhos com acento (ex.: "Área de Trabalho").
chcp 65001 | Out-Null
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$env:PYTHONUNBUFFERED = '1'   # mensagens do Python aparecem na hora, na ordem certa
# Saída redirecionada (instalador com janela): no Windows PowerShell 5.1 o stderr dos
# programas (avisos do compilador, progresso do git) pode virar erro fatal. Nesse caso
# ele é juntado à saída normal, linha por linha.
$Redirecionado = [Console]::IsOutputRedirected -or [Console]::IsErrorRedirected
$Root    = $PSScriptRoot
$Game    = Join-Path $Root 'ISSDeluxeRecomp'
$DiscDir = Join-Path $Root 'disc'
$Exe     = Join-Path $Game 'build-release\ISSDeluxe_Recompiled.exe'
$Log     = Join-Path $Root 'setup.log'
$script:Etapa = 'início'

try { Start-Transcript -LiteralPath $Log -Force | Out-Null } catch { }

function Write-Step($msg) { $script:Etapa = $msg; Write-Host "`n==> $msg" -ForegroundColor Cyan }
function Write-Ok($msg)   { Write-Host "  [OK] $msg" -ForegroundColor Green }
function Write-Warn($msg) { Write-Host "  [!] $msg" -ForegroundColor Yellow }
# Mensagem de erro em português, com o que fazer, e encerra.
function Stop-Setup([string[]]$Lines) {
    Write-Host "`n[X] $($Lines[0])" -ForegroundColor Red
    $Lines | Select-Object -Skip 1 | ForEach-Object { Write-Host "    $_" }
    Write-Host "`nO registro completo está em: $Log"
    try { Stop-Transcript | Out-Null } catch { }
    exit 1
}
# Roda um programa só para ver o código de saída, sem mostrar nada. No Windows
# PowerShell 5.1, redirecionar o stderr de um programa com ErrorAction 'Stop' vira
# erro fatal; por isso a preferência é relaxada durante a chamada.
function Test-Native([string]$Exe, [string[]]$ArgList) {
    $old = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
    try { & $Exe @ArgList 2>&1 | Out-Null; return $LASTEXITCODE } finally { $ErrorActionPreference = $old }
}
function Invoke-Native([string]$Exe, [string[]]$ArgList) {
    if ($Redirecionado) {
        $old = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
        try { & $Exe @ArgList 2>&1 | ForEach-Object { "$_" } } finally { $ErrorActionPreference = $old }
    } else { & $Exe @ArgList }
}
function Invoke-Checked {
    param([string]$Exe, [string[]]$ArgList)
    Invoke-Native $Exe $ArgList
    if ($LASTEXITCODE -ne 0) { throw "Falhou ($LASTEXITCODE): $Exe $($ArgList -join ' ')" }
}

try {
# --- 1. Programas e espaço ----------------------------------------------------
Write-Step '[1/7] Conferindo os programas necessários (alguns segundos)'
$WingetIds = @{ 'Git' = 'Git.Git'; 'Python 3.11 ou mais novo' = 'Python.Python.3.12' }
function Test-Tools {
    $script:faltam = @()
    # O Git só é preciso na cópia feita com 'git clone'. O pacote .zip já vem completo.
    if (Test-Path (Join-Path $Root '.git')) {
        if (Get-Command git -ErrorAction SilentlyContinue) { Write-Ok 'Git' } else { $script:faltam += 'Git' }
    }
    $script:Py = $null; $script:PyArgs = @()
    foreach ($cand in 'py -3', 'python') {
        $parts = $cand -split ' '
        if (-not (Get-Command $parts[0] -ErrorAction SilentlyContinue)) { continue }
        $a = @($parts | Select-Object -Skip 1)
        if ((Test-Native $parts[0] ($a + @('-c', 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)'))) -eq 0) {
            $script:Py = $parts[0]; $script:PyArgs = $a; break
        }
    }
    if ($script:Py) { Write-Ok ("Python " + (& $script:Py @script:PyArgs -c 'import platform; print(platform.python_version())')) }
    else { $script:faltam += 'Python 3.11 ou mais novo' }
}
Test-Tools

# Falta algo: oferece instalar na hora com o winget (já vem no Windows 10/11).
if ($faltam.Count -gt 0 -and (Get-Command winget -ErrorAction SilentlyContinue)) {
    Write-Host "`n  Faltam programas: $($faltam -join ', ')." -ForegroundColor Yellow
    if ($Sim) { $resp = 's'; Write-Host '  Instalando (o Windows pode pedir permissão) ...' }
    else { $resp = Read-Host '  Quer que eu instale agora? O Windows pode pedir permissão (S/n)' }
    if ($resp -eq '' -or $resp -match '^(s|sim|y|yes)$') {
        foreach ($f in $faltam) {
            Write-Host "  instalando $f ..."
            $old = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
            Invoke-Native winget @('install', '--id', $WingetIds[$f], '-e', '--accept-package-agreements', '--accept-source-agreements')
            $ErrorActionPreference = $old
        }
        # Recarrega o PATH para enxergar o que acabou de ser instalado, sem reabrir o terminal.
        $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
        Write-Host ''
        Test-Tools
    }
}

if ($faltam.Count -gt 0) {
    Stop-Setup (@("Faltam programas: $($faltam -join ', ').",
                  '',
                  'Abra o PowerShell e rode este(s) comando(s), um de cada vez:',
                  '') + ($faltam | ForEach-Object { "    winget install --id $($WingetIds[$_]) -e" }) + @(
                  '',
                  'Sem winget? Baixe em https://git-scm.com e https://www.python.org',
                  '(no instalador do Python, marque "Add python.exe to PATH").',
                  'Depois FECHE e abra de novo o PowerShell e rode o setup outra vez.'))
}

# Espaço livre: imagem (270 MB) + C gerado (~2 GB) + build (~650 MB) + ModKit (~100 MB).
$drive = New-Object IO.DriveInfo ([IO.Path]::GetPathRoot($Root))
$freeGb = [math]::Floor($drive.AvailableFreeSpace / 1GB)
if (-not (Test-Path (Join-Path $Game 'generated')) -and $drive.AvailableFreeSpace -lt 4GB) {
    Stop-Setup @("Pouco espaço livre: $freeGb GB no disco $($drive.Name). A instalação precisa de uns 4 GB.",
                 'Libere espaço (esvazie a Lixeira, apague downloads antigos) e rode de novo.')
}
Write-Ok "espaço livre: $freeGb GB"

# --- 2. Disco ---------------------------------------------------------------
Write-Step '[2/7] Preparando o disco (até 1 minuto)'
New-Item -ItemType Directory -Force $DiscDir | Out-Null
$Criados = @()   # arquivos copiados para disc\ nesta execução (apagados se o disco for recusado)

if (-not $Disc) {
    $oficial = Join-Path $DiscDir 'International Superstar Soccer Deluxe (Europe).cue'
    if (Test-Path -LiteralPath $oficial) { $Disc = $oficial }
    else {
        foreach ($ext in '*.cue', '*.zip', '*.bin') {
            $found = Get-ChildItem -LiteralPath $DiscDir -Filter $ext -File -ErrorAction SilentlyContinue |
                     Sort-Object Name | Select-Object -First 1
            if ($found) { $Disc = $found.FullName; break }
        }
    }
}
if (-not $Disc) {
    Add-Type -AssemblyName System.Windows.Forms
    $dlg = New-Object System.Windows.Forms.OpenFileDialog
    $dlg.Title  = 'Escolha o International Superstar Soccer Deluxe (PAL, SLES-00511): .zip, .cue ou .bin'
    $dlg.Filter = 'Jogo (*.zip;*.cue;*.bin)|*.zip;*.cue;*.bin|Todos os arquivos (*.*)|*.*'
    if ($dlg.ShowDialog() -ne 'OK') {
        Stop-Setup @('Nenhum disco escolhido.',
                     "Copie o arquivo do jogo (.zip, ou .cue + .bin) para $DiscDir e rode de novo.")
    }
    $Disc = $dlg.FileName
}
if (-not (Test-Path -LiteralPath $Disc)) {
    Stop-Setup @("Arquivo não encontrado: $Disc", 'Confira o nome e a pasta. Nomes com espaços precisam ficar entre aspas.')
}
# Veio uma pasta: escolhe o arquivo do jogo dentro dela (e das subpastas, 1 nível):
# o .cue (de preferência o de nome oficial), senão um .zip, senão o .bin.
if (Test-Path -LiteralPath $Disc -PathType Container) {
    $pasta = (Resolve-Path -LiteralPath $Disc).Path
    $dirs = @(Get-Item -LiteralPath $pasta) + @(Get-ChildItem -LiteralPath $pasta -Directory -ErrorAction SilentlyContinue)
    $achados = @($dirs | ForEach-Object { Get-ChildItem -LiteralPath $_.FullName -File -ErrorAction SilentlyContinue })
    $escolhido = $null
    foreach ($e in '.cue', '.zip', '.bin') {
        $c = @($achados | Where-Object { $_.Extension -eq $e } |
               Sort-Object @{ e = { $_.BaseName -ne 'International Superstar Soccer Deluxe (Europe)' } },
                           @{ e = { $_.Length -ne 282240000 } }, FullName)
        if ($c.Count -gt 0) { $escolhido = $c[0].FullName; break }
    }
    if (-not $escolhido) {
        Stop-Setup @('Não achei o jogo na pasta escolhida (nenhum .cue, .bin ou .zip):', "    $pasta",
                     'Escolha a pasta onde estão o .cue e o .bin, ou o .zip do jogo.')
    }
    Write-Host "  na pasta escolhida, vou usar: $($escolhido.Substring($pasta.TrimEnd('\').Length + 1))"
    $Disc = $escolhido
}
$Disc = (Resolve-Path -LiteralPath $Disc).Path
$ext  = [IO.Path]::GetExtension($Disc).ToLowerInvariant()

function Copy-ToDisc([string]$src) {
    $dest = Join-Path $DiscDir (Split-Path -Leaf $src)
    if ((Resolve-Path -LiteralPath (Split-Path -Parent $src)).Path -eq (Resolve-Path -LiteralPath $DiscDir).Path) { return $dest }
    Write-Host "  copiando $(Split-Path -Leaf $src) ..."
    Copy-Item -LiteralPath $src -Destination $dest -Force
    $script:Criados += $dest
    return $dest
}
function New-Cue([string]$cuePath, [string]$binName) {
    $txt = "FILE `"$binName`" BINARY`n  TRACK 01 MODE2/2352`n    INDEX 01 00:00:00`n"
    [IO.File]::WriteAllText($cuePath, $txt, (New-Object Text.UTF8Encoding $false))
    $script:Criados += $cuePath
}

if ($ext -in '.7z', '.rar') {
    Stop-Setup @("O arquivo está compactado em $ext.",
                 'Extraia primeiro (botão direito > Extrair tudo / 7-Zip > Extrair aqui) e escolha o .cue ou o .bin.')
}
if ($ext -in '.iso', '.chd', '.ecm', '.img', '.pbp') {
    Stop-Setup @("O formato $ext não é aceito. É preciso o .bin + .cue (veja o guia do disco no README).")
}
if ($ext -eq '.zip') {
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    try { $zip = [IO.Compression.ZipFile]::OpenRead($Disc) }
    catch { Stop-Setup @('O .zip está corrompido ou não é um .zip de verdade. Copie-o de novo.') }
    try {
        $entries = @($zip.Entries | Where-Object { $_.Name -match '\.(cue|bin)$' })
        if (-not ($entries | Where-Object { $_.Name -match '\.bin$' })) {
            $vistos = ($zip.Entries | Select-Object -First 5 | ForEach-Object { $_.Name }) -join ', '
            Stop-Setup @("O .zip não tem nenhum arquivo .bin dentro (encontrei: $vistos).",
                         'É preciso o jogo em .bin + .cue (veja o guia do disco no README).')
        }
        foreach ($e in $entries) {
            $dest = Join-Path $DiscDir $e.Name
            if ((Test-Path -LiteralPath $dest) -and (Get-Item -LiteralPath $dest).Length -eq $e.Length) {
                Write-Host "  já extraído: $($e.Name)"; continue
            }
            Write-Host "  extraindo $($e.Name) ..."
            [IO.Compression.ZipFileExtensions]::ExtractToFile($e, $dest, $true)
            $Criados += $dest
        }
        $cue = $entries | Where-Object { $_.Name -match '\.cue$' } | Select-Object -First 1
        $bin = $entries | Where-Object { $_.Name -match '\.bin$' } | Select-Object -First 1
        $Disc = Join-Path $DiscDir $(if ($cue) { $cue.Name } else { $bin.Name })
        $ext  = [IO.Path]::GetExtension($Disc).ToLowerInvariant()
    } finally { $zip.Dispose() }
}
if ($ext -eq '.bin') {
    $bin = Copy-ToDisc $Disc
    $Disc = [IO.Path]::ChangeExtension($bin, '.cue')
    if (-not (Test-Path -LiteralPath $Disc)) {
        Write-Host '  criando o .cue que faltava'
        New-Cue $Disc (Split-Path -Leaf $bin)
    }
} elseif ($ext -eq '.cue') {
    # Copia o .cue e os .bin que ele cita. Se o .bin foi renomeado e há um só .bin
    # na pasta, corrige o .cue (o jogo tem uma trilha só).
    $srcDir = Split-Path -Parent $Disc
    $bins = @(Select-String -LiteralPath $Disc -Pattern '^\s*FILE\s+"(.+)"' |
              ForEach-Object { $_.Matches[0].Groups[1].Value })
    if ($bins.Count -eq 0) { Stop-Setup @('O .cue não cita nenhum arquivo .bin (linha FILE). Ele parece estar danificado.') }
    $faltando = @($bins | Where-Object { -not (Test-Path -LiteralPath (Join-Path $srcDir $_)) })
    $cueDest = Join-Path $DiscDir (Split-Path -Leaf $Disc)
    if ($faltando.Count -gt 0) {
        $naPasta = @(Get-ChildItem -LiteralPath $srcDir -Filter *.bin -File)
        if ($bins.Count -eq 1 -and $naPasta.Count -eq 1) {
            Write-Host "  o .cue cita '$($bins[0])', mas o .bin se chama '$($naPasta[0].Name)': corrigindo o .cue"
            $b = Copy-ToDisc $naPasta[0].FullName
            New-Cue $cueDest (Split-Path -Leaf $b)
        } else {
            Stop-Setup @("O .cue cita '$($faltando[0])', mas esse arquivo não está na mesma pasta do .cue:",
                         "    $srcDir",
                         'Deixe o .cue e o .bin juntos, na mesma pasta, e rode de novo.')
        }
    } else {
        foreach ($b in $bins) { Copy-ToDisc (Join-Path $srcDir $b) | Out-Null }
        Copy-ToDisc $Disc | Out-Null
    }
    $Disc = $cueDest
} elseif ($ext -ne '.zip') {
    Stop-Setup @("Não sei usar o arquivo $(Split-Path -Leaf $Disc). Escolha um .zip, .cue ou .bin.")
}
Write-Ok "disco: $Disc"

# --- 3. Submódulos, patches e conferência do disco ----------------------------
Write-Step '[3/7] Baixando o framework e conferindo o disco (1 a 5 minutos, precisa de internet)'
$Cli = Join-Path $Game 'psxrecomp\psxrecomp_cli.py'
if (Test-Path (Join-Path $Root '.git')) {
    git -C $Root config core.longpaths true
    # Desfaz os patches antes de atualizar: com eles aplicados, o git recusa trocar o
    # commit do submódulo depois de um 'git pull'. Eles são reaplicados logo abaixo.
    foreach ($p in Get-ChildItem (Join-Path $Game 'mods\patches') -Filter '*.patch' -ErrorAction SilentlyContinue) {
        $sub = @('psxrecomp', 'recomp-ui') | Where-Object { $p.Name.StartsWith("$_-") } | Select-Object -First 1
        if (-not $sub -or -not (Test-Path (Join-Path $Game "$sub\.git"))) { continue }
        if ((Test-Native git @('-C', (Join-Path $Game $sub), 'apply', '--reverse', '--check', $p.FullName)) -eq 0) {
            Invoke-Checked git @('-C', (Join-Path $Game $sub), 'apply', '--reverse', $p.FullName)
        }
    }
    $old = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
    Invoke-Native git @('-C', $Root, 'submodule', 'update', '--init', '--recursive')
    $subCode = $LASTEXITCODE; $ErrorActionPreference = $old
    if ($subCode -ne 0) {
        Stop-Setup @('Não foi possível baixar os submódulos (psxrecomp e recomp-ui).',
                     'Confira a internet e rode o setup de novo.')
    }
} elseif (-not (Test-Path $Cli)) {
    Stop-Setup @('Esta pasta está incompleta: falta o framework (psxrecomp e recomp-ui).',
                 "O botão 'Code > Download ZIP' do GitHub não traz o framework. Baixe o pacote",
                 'completo (iss-deluxe-recomp.zip) em:',
                 '    https://github.com/issdrecomp/issdrecomp/releases/latest',
                 'ou use: git clone --recursive https://github.com/issdrecomp/issdrecomp.git iss-deluxe')
} else {
    # Pacote .zip baixado da internet: tira a marca "veio da internet" dos scripts, para o
    # Windows não perguntar de novo a cada .bat (Jogar.bat, ModKit.bat).
    Get-ChildItem -LiteralPath $Root -Recurse -File -Include *.bat, *.ps1, *.cmd -ErrorAction SilentlyContinue |
        Unblock-File -ErrorAction SilentlyContinue
}
if (-not (Test-Path $Cli)) { Stop-Setup @("Framework ausente: $Cli", "Rode: git submodule update --init --recursive") }
Write-Ok 'psxrecomp e recomp-ui prontos'

# mods\patches\<submódulo>-*.patch é aplicado dentro de ISSDeluxeRecomp\<submódulo>
foreach ($p in Get-ChildItem (Join-Path $Game 'mods\patches') -Filter '*.patch' -ErrorAction SilentlyContinue) {
    $sub = @('psxrecomp', 'recomp-ui') | Where-Object { $p.Name.StartsWith("$_-") } | Select-Object -First 1
    if (-not $sub) { continue }
    $fw = Join-Path $Game $sub
    if (-not (Test-Path (Join-Path $fw '.git'))) {
        # Pacote .zip (sem Git): os patches vêm aplicados e listados em .patches-applied.
        $lista = Join-Path $fw '.patches-applied'
        if ((Test-Path -LiteralPath $lista) -and ((Get-Content -LiteralPath $lista) -contains $p.Name)) {
            Write-Ok "patch já aplicado (pacote): $($p.Name)"; continue
        }
        Stop-Setup @("O pacote não traz o patch $($p.Name) aplicado ao $sub.",
                     'Baixe o pacote de novo em https://github.com/issdrecomp/issdrecomp/releases/latest')
    }
    if ((Test-Native git @('-C', $fw, 'apply', '--reverse', '--check', $p.FullName)) -eq 0) {
        Write-Ok "patch já aplicado: $($p.Name)"; continue
    }
    if ((Test-Native git @('-C', $fw, 'apply', '--check', $p.FullName)) -ne 0) {
        Stop-Setup @("O patch $($p.Name) não se aplica ao $sub.",
                     "Rode 'git submodule update --init --recursive' e depois o setup de novo.")
    }
    Invoke-Checked git @('-C', $fw, 'apply', $p.FullName)
    Write-Ok "patch aplicado: $($p.Name)"
}

# --- 4 e 5. Conferir, gerar e compilar ---------------------------------------
# Caminhos com acento (ex.: "Área de Trabalho") precisam do chcp 65001 do início e
# do patch mods\patches\psxrecomp-utf8-paths.patch, aplicado acima.
Push-Location $Game
try {
    # Confere o disco antes das etapas demoradas (leva menos de 1 segundo).
    $old = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
    Invoke-Native $Py ($PyArgs + @($Cli, 'verify-disc', '--config', 'game.toml', '--project-root', '.', '--disc', $Disc))
    $verifyCode = $LASTEXITCODE; $ErrorActionPreference = $old
    if ($verifyCode -ne 0) {
        $Criados | ForEach-Object { Remove-Item -LiteralPath $_ -Force -ErrorAction SilentlyContinue }
        Stop-Setup @('Este disco não é a versão aceita (International Superstar Soccer Deluxe, PAL europeia, SLES-00511).',
                     'Versões americana/japonesa, .iso ou cópias com erro de leitura são recusadas.',
                     'Veja "Qual versão do jogo eu preciso?" no README.md.')
    }
    Write-Ok 'disco conferido: é a versão PAL SLES-00511'

    Write-Step '[4/7] Traduzindo o jogo para código C (2 a 5 minutos)'
    Invoke-Checked $Py ($PyArgs + @($Cli, 'generate', '--config', 'game.toml', '--project-root', '.', '--disc', $Disc))
    Write-Ok 'código C gerado em ISSDeluxeRecomp\generated\'

    if (-not $SemCompilar) {
        Write-Step '[5/7] Compilando o jogo (15 a 40 minutos, a etapa mais longa)'
        Write-Host '  Na primeira vez, o toolchain (cmake, clang) é baixado. Aparecem muitas'
        Write-Host '  mensagens técnicas e avisos ("warning"). Isso é normal.'
        Invoke-Checked $Py ($PyArgs + @($Cli, 'rebuild', '--config', 'game.toml', '--project-root', '.',
            '--build-dir', 'build-release', '--target', 'psx-runtime',
            '--exe-basename', 'ISSDeluxe_Recompiled', '--no-pgo'))
        if (-not (Test-Path -LiteralPath $Exe)) {
            Stop-Setup @('A compilação terminou, mas o executável não apareceu em:', "    $Exe")
        }
        Write-Ok 'executável criado'
    } else { Write-Step '[5/7] Compilação pulada (-SemCompilar)' }
} finally { Pop-Location }

# --- 6. ModKit --------------------------------------------------------------
if (-not $SemModKit) {
    Write-Step '[6/7] Extraindo os arquivos do disco para o ModKit (cerca de 1 minuto)'
    $data = Join-Path $Root 'modkit_data'
    New-Item -ItemType Directory -Force $data | Out-Null
    $cfg = [ordered]@{ cue = $Disc; game_dir = (Join-Path $Game 'build-release') }
    [IO.File]::WriteAllText((Join-Path $data 'config.json'), ($cfg | ConvertTo-Json), (New-Object Text.UTF8Encoding $false))
    Push-Location (Join-Path $Root 'modkit')
    try { Invoke-Checked $Py ($PyArgs + @('-m', 'issmodkit', 'extrair')) } finally { Pop-Location }
    Write-Ok 'arquivos extraídos em modkit_data\'
} else { Write-Step '[6/7] ModKit pulado (-SemModKit)' }

# --- 7. Atalhos -------------------------------------------------------------
Write-Step '[7/7] Criando os atalhos'
$Bat = Join-Path $Root 'Jogar.bat'
$Lnk = $null
if (-not $SemCompilar) {
    $batTxt = "@echo off`r`nrem Abre o ISS Deluxe Recomp. Criado pelo setup.ps1.`r`nchcp 65001 >nul`r`ncd /d `"%~dp0ISSDeluxeRecomp\build-release`"`r`nstart `"`" `"ISSDeluxe_Recompiled.exe`" %*`r`n"
    [IO.File]::WriteAllText($Bat, $batTxt, (New-Object Text.UTF8Encoding $false))
    Write-Ok "Jogar.bat: $Bat"
    if (-not $SemAtalho) {
        try {
            $Lnk = Join-Path ([Environment]::GetFolderPath('Desktop')) 'ISS Deluxe Recomp.lnk'
            $sh = New-Object -ComObject WScript.Shell
            $s = $sh.CreateShortcut($Lnk)
            $s.TargetPath = $Exe
            $s.WorkingDirectory = Split-Path -Parent $Exe
            $s.IconLocation = "$Exe,0"
            $s.Description = 'International Superstar Soccer Deluxe, port nativo para PC'
            $s.Save()
            Write-Ok "atalho na Área de Trabalho: $Lnk"
        } catch { Write-Warn "Não foi possível criar o atalho na Área de Trabalho ($($_.Exception.Message)). Use o Jogar.bat."; $Lnk = $null }
    }
}

$script:Etapa = 'fim'
Write-Host "`nInstalação concluída!" -ForegroundColor Green
if (-not $SemCompilar) {
    Write-Host '  Para jogar, escolha uma opção:'
    if ($Lnk) { Write-Host '    - clique duas vezes em "ISS Deluxe Recomp" na Área de Trabalho;' }
    Write-Host "    - ou clique duas vezes em Jogar.bat, na pasta $Root"
    Write-Host ''
    Write-Host "  Executável:     $Exe"
    Write-Host "  Memory cards:   $Game\saves\"
}
if (-not $SemModKit) { Write-Host "  ModKit:         $Root\modkit\ModKit.bat" }
Write-Host "  Registro:       $Log"
}
catch {
    Write-Host "`n[X] A instalação parou na etapa `"$script:Etapa`"." -ForegroundColor Red
    Write-Host "    Erro: $($_.Exception.Message)"
    Write-Host '    Veja "Problemas comuns" no README.md. Se pedir ajuda, envie o arquivo:'
    Write-Host "    $Log"
    try { Stop-Transcript | Out-Null } catch { }
    exit 1
}
try { Stop-Transcript | Out-Null } catch { }
