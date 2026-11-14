# Cria o projeto do jogo (ISSDeluxeRecomp\) com o scaffold oficial do psxrecomp.
#
# Uso:
#   .\scripts\new_port.ps1                         # scaffold + probe do disco
#   .\scripts\new_port.ps1 -Generate -EnableBuild  # + gera o C e compila o executavel
# Parametros extras sao repassados ao setup_project.ps1 (ex.: -Players 4, -Bios bios\SCPH1001.BIN).
$ErrorActionPreference = 'Stop'
$Root  = Split-Path -Parent $PSScriptRoot
$Setup = Join-Path $Root 'vendor\psxrecomp\tools\new_project_layout\setup_project.ps1'
$Name  = if ($env:PORT_NAME) { $env:PORT_NAME } else { 'ISSDeluxeRecomp' }

if (-not (Test-Path $Setup)) { throw "Rode .\scripts\bootstrap.ps1 primeiro." }

$Cue = $env:DISC_CUE
if (-not $Cue) {
    $cues = @(Get-ChildItem (Join-Path $Root 'disc') -Filter *.cue -Recurse -Depth 1)
    if ($cues.Count -ne 1) { throw "Esperado exatamente 1 .cue em disc\ (achei $($cues.Count)). Ou defina `$env:DISC_CUE." }
    $Cue = $cues[0].FullName
}

if (-not $env:PSXRECOMP_TOOLCHAIN_DIR) {
    $guess = Join-Path (Split-Path -Parent $Root) 'Toolchain'
    if (Test-Path (Join-Path $guess 'bin\cmake.exe')) { $env:PSXRECOMP_TOOLCHAIN_DIR = $guess }
    else { throw "Defina `$env:PSXRECOMP_TOOLCHAIN_DIR (pasta que contem bin\cmake.exe)." }
}
$env:Path = "$(Join-Path $env:PSXRECOMP_TOOLCHAIN_DIR 'bin');$env:Path"

# Padroes conservadores para a primeira rodada: sem netplay, sem GitHub, sem CI.
# Jogadores=2 (o ISS aceita multitap; aumente depois com -Players).
& powershell -ExecutionPolicy Bypass -File $Setup `
    -Disc $Cue -Dir $Root -Name $Name -GithubRepo $Name `
    -Players 2 -EnableRecompUi -EnableWizard `
    -NoNetplay -NoCi -NoGithub -NoFetchBoxart `
    -Publisher 'Konami' -Yes @args
exit $LASTEXITCODE
