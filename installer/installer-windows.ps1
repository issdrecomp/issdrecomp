<#
  ISS Deluxe Recomp installer window (Windows). Opened by Install.bat.
  Janela do instalador do ISS Deluxe Recomp (Windows). Aberta pelo Install.bat.

  Pergunta onde está o jogo original (o .zip, o .cue/.bin ou a pasta com o .cue + .bin),
  confere a escolha e roda o setup.ps1 numa janela oculta, mostrando o progresso.
  O setup copia o jogo para a pasta disc\ (o arquivo original não muda) e monta tudo.
  Toda a saída do setup fica em installer.log, na pasta do projeto.
  Idiomas: inglês, português e espanhol (o do Windows; dá para trocar na janela).
#>
param([string]$Lang)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
Add-Type -AssemblyName System.IO.Compression.FileSystem
[Windows.Forms.Application]::EnableVisualStyles()

$Root    = Split-Path -Parent $PSScriptRoot
$Setup   = Join-Path $Root 'setup.ps1'
$DiscDir = Join-Path $Root 'disc'
$Exe     = Join-Path $Root 'ISSDeluxeRecomp\build-release\ISSDeluxe_Recompiled.exe'
$Saida   = Join-Path $Root 'installer.log'
$Oficial = 'International Superstar Soccer Deluxe (Europe)'
$BinSize = 282240000
# Porcentagem no início de cada etapa do setup. A compilação (etapa 5) é quase todo o tempo.
$Base    = @{ 1 = 1; 2 = 4; 3 = 7; 4 = 12; 5 = 18; 6 = 93; 7 = 98 }

$Verde    = [Drawing.Color]::FromArgb(0, 128, 0)
$Vermelho = [Drawing.Color]::FromArgb(190, 0, 0)
$Laranja  = [Drawing.Color]::FromArgb(176, 96, 0)

# --- Textos -------------------------------------------------------------------

$Textos = @{
  en = @{
    Title = 'ISS Deluxe Recomp Installer'
    Where = '1. Where is the original game? (European version, SLES-00511)'
    OptFile = 'A file: the .zip, the .cue or the .bin'
    OptFolder = 'A folder with the .cue and the .bin'
    Browse = 'Browse...'
    Step2 = '2. Install'
    Info = 'It takes 20 to 45 minutes and needs an internet connection. The game is copied to the project''s disc folder; your original file is not changed. If Python or Git is missing, it is installed (Windows may ask for permission).'
    ShowDetails = 'Show details'; HideDetails = 'Hide details'
    Install = 'Install'; TryAgain = 'Try again'; Play = 'Play'; ModKit = 'Open the ModKit'
    Close = 'Close'; Cancel = 'Cancel'
    Starting = 'Starting the installation...'
    Steps = @('Checking the required programs', 'Preparing the disc', 'Downloading the framework and checking the disc',
              'Translating the game into C code', 'Compiling the game (the longest step)',
              'Extracting the files for the ModKit', 'Creating the shortcuts')
    Compiling = 'Compiling the game: part {0} of {1} (the longest step)'
    Cancelled = 'Installation cancelled. Click Install to continue later: what was already done is reused.'
    Done = '✅ Installation complete! The "ISS Deluxe Recomp" shortcut is on your Desktop. The first time, check the Mods page in the launcher.'
    Failed = 'The installation stopped. The last messages below usually say what to do. Full log: installer.log'
    AskCancel = 'Cancel the installation?'
    AskClose = 'The installation is still running. Cancel it and close?'
    ErrStart = 'Could not start the setup: {0}'
    NoSetup = 'I couldn''t find setup.ps1 in {0}. Open Install.bat from inside the project folder.'
    PickFile = 'Choose the game: .zip, .cue or .bin'
    PickFolder = 'Choose the folder that has the game''s .cue and .bin'
    Filter = 'Game (*.zip;*.cue;*.bin)|*.zip;*.cue;*.bin|All files (*.*)|*.*'
    ChkEmpty = 'Choose the game file or folder. You can also drag it into this window.'
    ChkNotFound = 'I couldn''t find this file or folder.'
    ChkFolderEmpty = 'I couldn''t find the game in this folder (no .cue, .bin or .zip). Choose the folder that has the .cue and the .bin.'
    ChkFound = 'Found {0}. '
    ChkZipBad = 'This .zip is damaged or is not a real .zip.'
    ChkZipNoBin = 'This .zip has no .bin file inside.'
    ChkCueNoBin = 'The .bin is not in the same folder as the .cue. Put them together and choose again.'
    ChkArchive = 'The file is compressed as {0}. Extract it first (right-click > Extract) and choose the folder that comes out.'
    ChkFormat = 'The {0} format is not supported. You need the .bin + .cue (see the README).'
    ChkUnknown = 'Choose the .zip, the .cue, the .bin or the folder with the .cue and the .bin.'
    ChkOk = '✔ Looks right: the .bin is the size of the European version (SLES-00511).'
    ChkWarn = 'Warning: the .bin is not the size of the European version (282,240,000 bytes). The installation will most likely reject it.'
    ChkInDisc = '✔ The game is already in the project''s disc folder.'
    ChkError = 'Could not read the selection: {0}'
  }
  pt = @{
    Title = 'Instalador do ISS Deluxe Recomp'
    Where = '1. Onde está o jogo original? (versão europeia, SLES-00511)'
    OptFile = 'Um arquivo: o .zip, o .cue ou o .bin'
    OptFolder = 'Uma pasta com o .cue e o .bin'
    Browse = 'Procurar...'
    Step2 = '2. Instalar'
    Info = 'Leva de 20 a 45 minutos e precisa de internet. O jogo é copiado para a pasta disc do projeto; o arquivo original não muda. Se faltar o Python ou o Git, eles são instalados (o Windows pode pedir permissão).'
    ShowDetails = 'Mostrar detalhes'; HideDetails = 'Esconder detalhes'
    Install = 'Instalar'; TryAgain = 'Tentar de novo'; Play = 'Jogar'; ModKit = 'Abrir o ModKit'
    Close = 'Fechar'; Cancel = 'Cancelar'
    Starting = 'Começando a instalação...'
    Steps = @('Conferindo os programas necessários', 'Preparando o disco', 'Baixando o framework e conferindo o disco',
              'Traduzindo o jogo para código C', 'Compilando o jogo (a etapa mais longa)',
              'Extraindo os arquivos para o ModKit', 'Criando os atalhos')
    Compiling = 'Compilando o jogo: parte {0} de {1} (a etapa mais longa)'
    Cancelled = 'Instalação cancelada. Clique em Instalar para continuar depois: o que já foi feito é aproveitado.'
    Done = '✅ Instalação concluída! O atalho "ISS Deluxe Recomp" está na Área de Trabalho. Na primeira vez, ligue a Tradução PT-BR na página Mods do launcher.'
    Failed = 'A instalação parou. As últimas mensagens abaixo quase sempre dizem o que fazer (veja também "Deu erro, e agora?" no README). Registro completo: installer.log'
    AskCancel = 'Cancelar a instalação?'
    AskClose = 'A instalação ainda está rodando. Cancelar e fechar?'
    ErrStart = 'Não foi possível iniciar o setup: {0}'
    NoSetup = 'Não achei o setup.ps1 em {0}. Abra o Install.bat de dentro da pasta do projeto.'
    PickFile = 'Escolha o jogo: .zip, .cue ou .bin'
    PickFolder = 'Escolha a pasta onde estão o .cue e o .bin do jogo'
    Filter = 'Jogo (*.zip;*.cue;*.bin)|*.zip;*.cue;*.bin|Todos os arquivos (*.*)|*.*'
    ChkEmpty = 'Escolha o arquivo ou a pasta do jogo. Você também pode arrastá-lo para esta janela.'
    ChkNotFound = 'Não achei este arquivo ou pasta.'
    ChkFolderEmpty = 'Não achei o jogo nesta pasta (nenhum .cue, .bin ou .zip). Escolha a pasta onde estão o .cue e o .bin.'
    ChkFound = 'Encontrei {0}. '
    ChkZipBad = 'Este .zip está corrompido ou não é um .zip de verdade.'
    ChkZipNoBin = 'Este .zip não tem nenhum arquivo .bin dentro.'
    ChkCueNoBin = 'O .bin não está na mesma pasta do .cue. Deixe os dois juntos e escolha de novo.'
    ChkArchive = 'O arquivo está compactado em {0}. Extraia primeiro (botão direito > Extrair) e escolha a pasta que saiu.'
    ChkFormat = 'O formato {0} não é aceito. É preciso o .bin + .cue (veja "O meu arquivo do jogo serve?" no README).'
    ChkUnknown = 'Escolha o .zip, o .cue, o .bin ou a pasta com o .cue e o .bin.'
    ChkOk = '✔ Parece certo: o .bin tem o tamanho da versão europeia (SLES-00511).'
    ChkWarn = 'Atenção: o .bin não tem o tamanho da versão europeia (282.240.000 bytes). A instalação deve recusá-lo.'
    ChkInDisc = '✔ O jogo já está na pasta disc do projeto.'
    ChkError = 'Não consegui ler a escolha: {0}'
  }
  es = @{
    Title = 'Instalador de ISS Deluxe Recomp'
    Where = '1. ¿Dónde está el juego original? (versión europea, SLES-00511)'
    OptFile = 'Un archivo: el .zip, el .cue o el .bin'
    OptFolder = 'Una carpeta con el .cue y el .bin'
    Browse = 'Examinar...'
    Step2 = '2. Instalar'
    Info = 'Tarda de 20 a 45 minutos y necesita internet. El juego se copia a la carpeta disc del proyecto; tu archivo original no cambia. Si falta Python o Git, se instalan (Windows puede pedir permiso).'
    ShowDetails = 'Mostrar detalles'; HideDetails = 'Ocultar detalles'
    Install = 'Instalar'; TryAgain = 'Intentar de nuevo'; Play = 'Jugar'; ModKit = 'Abrir el ModKit'
    Close = 'Cerrar'; Cancel = 'Cancelar'
    Starting = 'Iniciando la instalación...'
    Steps = @('Comprobando los programas necesarios', 'Preparando el disco', 'Descargando el framework y comprobando el disco',
              'Traduciendo el juego a código C', 'Compilando el juego (el paso más largo)',
              'Extrayendo los archivos para el ModKit', 'Creando los accesos directos')
    Compiling = 'Compilando el juego: parte {0} de {1} (el paso más largo)'
    Cancelled = 'Instalación cancelada. Haz clic en Instalar para continuar más tarde: se aprovecha lo que ya se hizo.'
    Done = '✅ ¡Instalación completada! El acceso directo "ISS Deluxe Recomp" está en el Escritorio. La primera vez, revisa la página Mods del launcher.'
    Failed = 'La instalación se detuvo. Los últimos mensajes de abajo casi siempre dicen qué hacer. Registro completo: installer.log'
    AskCancel = '¿Cancelar la instalación?'
    AskClose = 'La instalación sigue en curso. ¿Cancelarla y cerrar?'
    ErrStart = 'No se pudo iniciar el setup: {0}'
    NoSetup = 'No encontré setup.ps1 en {0}. Abre Install.bat desde la carpeta del proyecto.'
    PickFile = 'Elige el juego: .zip, .cue o .bin'
    PickFolder = 'Elige la carpeta donde están el .cue y el .bin del juego'
    Filter = 'Juego (*.zip;*.cue;*.bin)|*.zip;*.cue;*.bin|Todos los archivos (*.*)|*.*'
    ChkEmpty = 'Elige el archivo o la carpeta del juego. También puedes arrastrarlo a esta ventana.'
    ChkNotFound = 'No encontré este archivo o carpeta.'
    ChkFolderEmpty = 'No encontré el juego en esta carpeta (ningún .cue, .bin o .zip). Elige la carpeta donde están el .cue y el .bin.'
    ChkFound = 'Encontré {0}. '
    ChkZipBad = 'Este .zip está dañado o no es un .zip de verdad.'
    ChkZipNoBin = 'Este .zip no tiene ningún archivo .bin dentro.'
    ChkCueNoBin = 'El .bin no está en la misma carpeta que el .cue. Ponlos juntos y elige de nuevo.'
    ChkArchive = 'El archivo está comprimido en {0}. Extráelo primero (clic derecho > Extraer) y elige la carpeta resultante.'
    ChkFormat = 'El formato {0} no es compatible. Necesitas el .bin + .cue (consulta el README).'
    ChkUnknown = 'Elige el .zip, el .cue, el .bin o la carpeta con el .cue y el .bin.'
    ChkOk = '✔ Parece correcto: el .bin tiene el tamaño de la versión europea (SLES-00511).'
    ChkWarn = 'Atención: el .bin no tiene el tamaño de la versión europea (282.240.000 bytes). Lo más probable es que la instalación lo rechace.'
    ChkInDisc = '✔ El juego ya está en la carpeta disc del proyecto.'
    ChkError = 'No se pudo leer la selección: {0}'
  }
}
$Idiomas = @(@('en', 'English'), @('pt', 'Português'), @('es', 'Español'))

if (-not $Lang) { $Lang = [Globalization.CultureInfo]::CurrentUICulture.TwoLetterISOLanguageName }
if (-not $Textos.ContainsKey($Lang)) { $Lang = 'en' }
$script:lang = $Lang

function T([string]$chave) { $Textos[$script:lang][$chave] }

function Show-Erro([string]$msg) {
    [void][Windows.Forms.MessageBox]::Show($msg, (T 'Title'), 'OK', 'Error')
}

# --- Conferência rápida da escolha (a conferência completa é feita pelo setup) ----
# Test-Escolha devolve chaves de texto (Msg, Prefixo), para a mensagem mudar junto com o idioma.

function Select-Melhor($arquivos, [string]$ext) {
    # Mesma ordem do setup: nome oficial primeiro, depois o .bin com o tamanho certo.
    @($arquivos | Where-Object { $_.Extension -eq $ext } |
      Sort-Object @{ e = { $_.BaseName -ne $Oficial } }, @{ e = { $_.Length -ne $BinSize } }, FullName) |
      Select-Object -First 1
}

function Test-Escolha([string]$p) {
    $p = $p.Trim().Trim('"')
    $r = [pscustomobject]@{ Ok = $false; Aviso = $false; Msg = @('ChkEmpty'); Achado = ''; Disco = $p }
    if (-not $p) { return $r }
    if (-not (Test-Path -LiteralPath $p)) { $r.Msg = @('ChkNotFound'); return $r }

    if (Test-Path -LiteralPath $p -PathType Container) {
        $dirs = @(Get-Item -LiteralPath $p) + @(Get-ChildItem -LiteralPath $p -Directory -ErrorAction SilentlyContinue)
        $arqs = @($dirs | ForEach-Object { Get-ChildItem -LiteralPath $_.FullName -File -ErrorAction SilentlyContinue })
        $f = $null
        foreach ($e in '.cue', '.zip', '.bin') { $f = Select-Melhor $arqs $e; if ($f) { break } }
        if (-not $f) { $r.Msg = @('ChkFolderEmpty'); return $r }
        $r.Achado = $f.Name
        $p = $f.FullName
    }

    $item = Get-Item -LiteralPath $p
    $tamanho = $null
    $ext = $item.Extension.ToLowerInvariant()
    switch ($ext) {
        '.zip' {
            try { $zip = [IO.Compression.ZipFile]::OpenRead($p) }
            catch { $r.Msg = @('ChkZipBad'); return $r }
            try {
                $bin = @($zip.Entries | Where-Object { $_.Name -match '\.bin$' }) | Select-Object -First 1
                if (-not $bin) { $r.Msg = @('ChkZipNoBin'); return $r }
                $tamanho = $bin.Length
            } finally { $zip.Dispose() }
        }
        '.cue' {
            $pasta = Split-Path -Parent $p
            $refs = @(Select-String -LiteralPath $p -Pattern '^\s*FILE\s+"(.+)"' | ForEach-Object { $_.Matches[0].Groups[1].Value })
            $bins = @(Get-ChildItem -LiteralPath $pasta -Filter *.bin -File)
            if ($refs.Count -gt 0 -and (Test-Path -LiteralPath (Join-Path $pasta $refs[0]))) {
                $tamanho = (Get-Item -LiteralPath (Join-Path $pasta $refs[0])).Length
            } elseif ($bins.Count -eq 1) {
                $tamanho = $bins[0].Length   # .bin renomeado: o setup corrige o .cue
            } else { $r.Msg = @('ChkCueNoBin'); return $r }
        }
        '.bin' { $tamanho = $item.Length }
        default {
            if ($ext -in '.7z', '.rar') { $r.Msg = @('ChkArchive', $ext) }
            elseif ($ext -in '.iso', '.chd', '.ecm', '.img', '.pbp') { $r.Msg = @('ChkFormat', $ext) }
            else { $r.Msg = @('ChkUnknown') }
            return $r
        }
    }
    $r.Ok = $true
    $r.Disco = $p
    if ($tamanho -eq $BinSize) { $r.Msg = @('ChkOk') } else { $r.Aviso = $true; $r.Msg = @('ChkWarn') }
    return $r
}

function Format-Check($r) {
    $t = (T $r.Msg[0]) -f @($r.Msg | Select-Object -Skip 1)
    if ($r.Achado) { $t = ((T 'ChkFound') -f $r.Achado) + $t }
    if ($r.Ok -and $r.Disco.StartsWith($DiscDir, [StringComparison]::OrdinalIgnoreCase)) {
        $t = (T 'ChkInDisc') + ' ' + $t.Replace('✔ ', '')
    }
    return $t
}

function Find-Sugestao {
    # O jogo já está em disc\? Senão, procura em Downloads, Área de Trabalho e Documentos.
    $c = Join-Path $DiscDir "$Oficial.cue"
    if ((Test-Path -LiteralPath $c) -and (Test-Path -LiteralPath (Join-Path $DiscDir "$Oficial.bin"))) { return $c }
    $lugares = @((Join-Path $env:USERPROFILE 'Downloads'), [Environment]::GetFolderPath('Desktop'),
                 [Environment]::GetFolderPath('MyDocuments'))
    foreach ($l in $lugares) {
        if (-not $l -or -not (Test-Path -LiteralPath $l)) { continue }
        $a = @(Get-ChildItem -LiteralPath $l -ErrorAction SilentlyContinue |
               Where-Object { $_.Name -like '*Superstar Soccer Deluxe*' })
        foreach ($e in '.zip', '.cue', '.bin') {
            $f = $a | Where-Object { -not $_.PSIsContainer -and $_.Extension -eq $e } | Select-Object -First 1
            if ($f) { return $f.FullName }
        }
        $d = $a | Where-Object { $_.PSIsContainer } | Select-Object -First 1
        if ($d) { return $d.FullName }
    }
    return ''
}

# --- Janela -------------------------------------------------------------------

$fonte   = New-Object Drawing.Font('Segoe UI', 9.75)
$negrito = New-Object Drawing.Font('Segoe UI', 10.5, [Drawing.FontStyle]::Bold)

$form = New-Object Windows.Forms.Form
$form.Font = $fonte
$form.AutoScaleMode = 'Dpi'
$form.FormBorderStyle = 'FixedDialog'
$form.MaximizeBox = $false
$form.StartPosition = 'CenterScreen'
$form.ClientSize = New-Object Drawing.Size(640, 470)
$form.AllowDrop = $true
$ico = Join-Path $Root 'ISSDeluxeRecomp\assets\icone\ISSDeluxe.ico'
if (Test-Path -LiteralPath $ico) { try { $form.Icon = New-Object Drawing.Icon($ico) } catch { } }

function New-Ctl([string]$tipo, [int]$x, [int]$y, [int]$w, [int]$h) {
    $c = New-Object "Windows.Forms.$tipo"
    $c.Location = New-Object Drawing.Point($x, $y)
    $c.Size = New-Object Drawing.Size($w, $h)
    $form.Controls.Add($c)
    return $c
}

$cbLang = New-Ctl ComboBox 500 12 120 26
$cbLang.DropDownStyle = 'DropDownList'
foreach ($i in $Idiomas) { [void]$cbLang.Items.Add($i[1]) }

$y = 12
$png = Join-Path $Root 'ISSDeluxeRecomp\launcher_assets\img\title_logo.png'
if (Test-Path -LiteralPath $png) {
    $logo = New-Ctl PictureBox 20 $y 470 80
    $logo.SizeMode = 'Zoom'
    $logo.Image = [Drawing.Image]::FromFile($png)
    $y += 90
} else { $y += 36 }
$lbl1 = New-Ctl Label 20 $y 600 24
$lbl1.Font = $negrito
$y += 28
$rbArq   = New-Ctl RadioButton 22 $y 300 24
$rbPasta = New-Ctl RadioButton 330 $y 290 24
$rbArq.Checked = $true
$y += 30
$txt = New-Ctl TextBox 20 ($y + 1) 490 26
$btnProc = New-Ctl Button 518 $y 102 28
$y += 34
$lblCheck = New-Ctl Label 20 $y 600 40
$y += 46
$lbl2 = New-Ctl Label 20 $y 600 24
$lbl2.Font = $negrito
$y += 26
$lblInfo = New-Ctl Label 20 $y 600 54
$y += 58
$bar = New-Ctl ProgressBar 20 $y 600 22
$y += 28
$lblEtapa = New-Ctl Label 20 $y 600 42
$y += 46
$lnkDet      = New-Ctl LinkLabel 20 ($y + 6) 180 22
$btnJogar    = New-Ctl Button 222 $y 126 32
$btnModKit   = New-Ctl Button 354 $y 130 32
$btnInstalar = New-Ctl Button 354 $y 130 32
$btnFechar   = New-Ctl Button 490 $y 130 32
$btnJogar.Visible = $false; $btnModKit.Visible = $false
$y += 42
$txtLog = New-Ctl TextBox 20 $y 600 230
$txtLog.Multiline = $true; $txtLog.ReadOnly = $true; $txtLog.ScrollBars = 'Vertical'; $txtLog.WordWrap = $false
$txtLog.Font = New-Object Drawing.Font('Consolas', 8.5)
$txtLog.Visible = $false
$AlturaBase = $y + 8
$form.ClientSize = New-Object Drawing.Size(640, $AlturaBase)
$form.AcceptButton = $btnInstalar

# --- Estado e textos que dependem dele ----------------------------------------

$script:rodando = $false
$script:estado = ''        # '', 'rodando', 'ok', 'falhou', 'cancelado'
$script:etapa = 0
$script:parte = $null      # @(a, b) durante a compilação
$script:jaFalhou = $false

function Set-Detalhes([bool]$mostrar) {
    $txtLog.Visible = $mostrar
    $lnkDet.Text = $(if ($mostrar) { T 'HideDetails' } else { T 'ShowDetails' })
    $h = $(if ($mostrar) { $AlturaBase + 240 } else { $AlturaBase })
    $form.ClientSize = New-Object Drawing.Size(640, $h)
}

function Update-Check {
    try { $r = Test-Escolha $txt.Text }
    catch { $r = [pscustomobject]@{ Ok = $false; Aviso = $false; Msg = @('ChkError', $_.Exception.Message); Achado = ''; Disco = '' } }
    $lblCheck.Text = Format-Check $r
    $lblCheck.ForeColor = $(if (-not $txt.Text.Trim()) { [Drawing.SystemColors]::ControlText }
                            elseif (-not $r.Ok) { $Vermelho } elseif ($r.Aviso) { $Laranja } else { $Verde })
    $btnInstalar.Enabled = $r.Ok -and -not $script:rodando
    return $r
}

function Update-Status {
    switch ($script:estado) {
        'rodando' {
            $lblEtapa.ForeColor = [Drawing.SystemColors]::ControlText
            if ($script:etapa -eq 0) { $lblEtapa.Text = T 'Starting' }
            elseif ($script:etapa -eq 5 -and $script:parte) {
                $lblEtapa.Text = '[5/7] ' + ((T 'Compiling') -f $script:parte[0], $script:parte[1])
            } else { $lblEtapa.Text = "[$($script:etapa)/7] " + (T 'Steps')[$script:etapa - 1] }
        }
        'ok'        { $lblEtapa.ForeColor = $Verde;    $lblEtapa.Text = T 'Done' }
        'falhou'    { $lblEtapa.ForeColor = $Vermelho; $lblEtapa.Text = T 'Failed' }
        'cancelado' { $lblEtapa.ForeColor = $Laranja;  $lblEtapa.Text = T 'Cancelled' }
        default     { $lblEtapa.Text = '' }
    }
}

function Set-Idioma([string]$codigo) {
    $script:lang = $codigo
    $form.Text = T 'Title'
    $lbl1.Text = T 'Where'
    $rbArq.Text = T 'OptFile'
    $rbPasta.Text = T 'OptFolder'
    $btnProc.Text = T 'Browse'
    $lbl2.Text = T 'Step2'
    $lblInfo.Text = T 'Info'
    $btnInstalar.Text = $(if ($script:jaFalhou) { T 'TryAgain' } else { T 'Install' })
    $btnJogar.Text = T 'Play'
    $btnModKit.Text = T 'ModKit'
    $btnFechar.Text = $(if ($script:rodando) { T 'Cancel' } else { T 'Close' })
    $lnkDet.Text = $(if ($txtLog.Visible) { T 'HideDetails' } else { T 'ShowDetails' })
    [void](Update-Check)
    Update-Status
}

function Set-Escolha([string]$p) {
    $txt.Text = $p
    if (Test-Path -LiteralPath $p -PathType Container) { $rbPasta.Checked = $true } else { $rbArq.Checked = $true }
    [void](Update-Check)
}

# --- Rodar o setup e acompanhar a saída ---------------------------------------

$script:proc = $null
$script:pos = 0
$script:resto = ''
$script:dec = [Text.Encoding]::UTF8.GetDecoder()
$timer = New-Object Windows.Forms.Timer
$timer.Interval = 400

function Read-Saida {
    if (-not (Test-Path -LiteralPath $Saida)) { return }
    $fs = [IO.File]::Open($Saida, 'Open', 'Read', 'ReadWrite, Delete')
    try {
        if ($fs.Length -le $script:pos) { return }
        $fs.Position = $script:pos
        $buf = [byte[]]::new([int]($fs.Length - $script:pos))
        $n = $fs.Read($buf, 0, $buf.Length)
        $script:pos += $n
        $chars = [char[]]::new($script:dec.GetCharCount($buf, 0, $n))
        $m = $script:dec.GetChars($buf, 0, $n, $chars, 0)
        $script:resto += [string]::new($chars, 0, $m)
    } finally { $fs.Dispose() }

    $linhas = $script:resto -split "`r?`n"
    $script:resto = $linhas[$linhas.Count - 1]
    if ($linhas.Count -lt 2) { return }
    $sb = New-Object Text.StringBuilder
    $mudou = $false
    for ($i = 0; $i -lt $linhas.Count - 1; $i++) {
        $l = $linhas[$i]
        [void]$sb.Append($l).Append("`r`n")
        if ($l -match '==> \[(\d)/7\]') {
            $script:etapa = [int]$Matches[1]; $script:parte = $null
            $bar.Value = $Base[$script:etapa]; $mudou = $true
        } elseif ($script:etapa -eq 5 -and $l -match '^\[(\d+)/(\d+)\]') {
            $a = [int]$Matches[1]; $b = [int]$Matches[2]
            if ($b -ge 100) {
                $script:parte = @($a, $b)
                $bar.Value = [math]::Min(100, 18 + [int][math]::Floor(75 * $a / $b)); $mudou = $true
            }
        }
    }
    if ($mudou) { Update-Status }
    if ($txtLog.TextLength -gt 400000) { $txtLog.Text = $txtLog.Text.Substring(200000) }
    $txtLog.AppendText($sb.ToString())
}

function Set-Rodando([bool]$sim) {
    $script:rodando = $sim
    foreach ($c in $rbArq, $rbPasta, $txt, $btnProc) { $c.Enabled = -not $sim }
    $btnInstalar.Enabled = -not $sim
    $btnFechar.Text = $(if ($sim) { T 'Cancel' } else { T 'Close' })
}

function Start-Instalacao {
    $r = Update-Check
    if (-not $r.Ok) { return }
    $disco = $r.Disco
    if ($disco.EndsWith('\')) { $disco += '.' }   # "C:\pasta\" + aspas quebraria a linha de comando

    Remove-Item -LiteralPath $Saida -Force -ErrorAction SilentlyContinue
    $script:pos = 0; $script:resto = ''; $script:etapa = 0; $script:parte = $null
    $script:dec = [Text.Encoding]::UTF8.GetDecoder()
    $txtLog.Clear()
    $btnJogar.Visible = $false; $btnModKit.Visible = $false; $btnInstalar.Visible = $true
    $bar.Value = 0
    $script:estado = 'rodando'; Update-Status
    Set-Rodando $true

    # cmd.exe grava toda a saída do setup (inclusive a dos compiladores) em installer.log;
    # a janela lê esse arquivo aos poucos. chcp 65001: acentos em UTF-8.
    $ps = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
    $cmd = "/d /s /c `"chcp 65001 >nul & `"$ps`" -NoProfile -ExecutionPolicy Bypass -File `"$Setup`" -Sim -Disc `"$disco`" > `"$Saida`" 2>&1`""
    $psi = New-Object Diagnostics.ProcessStartInfo((Join-Path $env:SystemRoot 'System32\cmd.exe'), $cmd)
    $psi.UseShellExecute = $false
    $psi.CreateNoWindow = $true
    $psi.WorkingDirectory = $Root
    $psi.EnvironmentVariables['PYTHONUNBUFFERED'] = '1'
    try { $script:proc = [Diagnostics.Process]::Start($psi) }
    catch {
        Set-Rodando $false; $script:estado = ''; Update-Status
        Show-Erro ((T 'ErrStart') -f $_.Exception.Message); return
    }
    $timer.Start()
}

function Stop-Instalacao {
    $timer.Stop()
    if ($script:proc -and -not $script:proc.HasExited) {
        # /T: encerra também o PowerShell, o Python e os compiladores abertos pelo setup.
        Start-Process taskkill.exe -ArgumentList '/PID', $script:proc.Id, '/T', '/F' -WindowStyle Hidden -Wait
    }
    Set-Rodando $false
    $bar.Value = 0
    $script:estado = 'cancelado'; Update-Status
}

function Complete-Instalacao([int]$codigo) {
    Set-Rodando $false
    if ($codigo -eq 0) {
        $bar.Value = 100
        $script:estado = 'ok'
        $btnInstalar.Visible = $false
        $btnJogar.Visible = (Test-Path -LiteralPath $Exe)
        $btnModKit.Visible = $true
        $form.AcceptButton = $btnJogar
    } else {
        $script:estado = 'falhou'
        $script:jaFalhou = $true
        $btnInstalar.Text = T 'TryAgain'
        [void](Update-Check)
        Set-Detalhes $true
        $txtLog.SelectionStart = $txtLog.TextLength
        $txtLog.ScrollToCaret()
    }
    Update-Status
}

# --- Eventos ------------------------------------------------------------------

$timer.Add_Tick({
    try {
        Read-Saida
        if ($script:proc.HasExited) {
            $timer.Stop()
            Read-Saida
            if ($script:resto) { $txtLog.AppendText($script:resto + "`r`n"); $script:resto = '' }
            Complete-Instalacao $script:proc.ExitCode
        }
    } catch { }   # arquivo ainda sendo criado: tenta de novo no próximo tique
})

$cbLang.Add_SelectedIndexChanged({ Set-Idioma $Idiomas[$cbLang.SelectedIndex][0] })

$btnProc.Add_Click({
    $ini = Join-Path $env:USERPROFILE 'Downloads'
    $atual = $txt.Text.Trim().Trim('"')
    if ($atual -and (Test-Path -LiteralPath $atual)) {
        $ini = $(if (Test-Path -LiteralPath $atual -PathType Container) { $atual } else { Split-Path -Parent $atual })
    }
    if ($rbPasta.Checked) {
        $dlg = New-Object Windows.Forms.FolderBrowserDialog
        $dlg.Description = T 'PickFolder'
        $dlg.ShowNewFolderButton = $false
        if (Test-Path -LiteralPath $ini) { $dlg.SelectedPath = $ini }
        if ($dlg.ShowDialog($form) -eq 'OK') { Set-Escolha $dlg.SelectedPath }
    } else {
        $dlg = New-Object Windows.Forms.OpenFileDialog
        $dlg.Title = T 'PickFile'
        $dlg.Filter = T 'Filter'
        if (Test-Path -LiteralPath $ini) { $dlg.InitialDirectory = $ini }
        if ($dlg.ShowDialog($form) -eq 'OK') { Set-Escolha $dlg.FileName }
    }
})

$txt.Add_TextChanged({ [void](Update-Check) })
$lnkDet.Add_LinkClicked({ Set-Detalhes (-not $txtLog.Visible) })
$btnInstalar.Add_Click({ Start-Instalacao })
$btnJogar.Add_Click({ Start-Process -FilePath $Exe -WorkingDirectory (Split-Path -Parent $Exe) })
$btnModKit.Add_Click({ Start-Process -FilePath (Join-Path $Root 'modkit\ModKit.bat') -WorkingDirectory (Join-Path $Root 'modkit') })
$btnFechar.Add_Click({
    if ($script:rodando) {
        $resp = [Windows.Forms.MessageBox]::Show((T 'AskCancel'), (T 'Title'), 'YesNo', 'Question')
        if ($resp -eq 'Yes') { Stop-Instalacao }
    } else { $form.Close() }
})
$form.Add_FormClosing({
    param($s, $e)
    if ($script:rodando) {
        $resp = [Windows.Forms.MessageBox]::Show((T 'AskClose'), (T 'Title'), 'YesNo', 'Question')
        if ($resp -eq 'Yes') { Stop-Instalacao } else { $e.Cancel = $true }
    }
})
# Arrastar o arquivo ou a pasta para a janela.
$form.Add_DragEnter({
    param($s, $e)
    if ($e.Data.GetDataPresent([Windows.Forms.DataFormats]::FileDrop) -and -not $script:rodando) { $e.Effect = 'Copy' }
})
$form.Add_DragDrop({
    param($s, $e)
    $arqs = $e.Data.GetData([Windows.Forms.DataFormats]::FileDrop)
    if ($arqs -and $arqs.Count -gt 0) { Set-Escolha $arqs[0] }
})

if (-not (Test-Path -LiteralPath $Setup)) {
    Show-Erro ((T 'NoSetup') -f $Root)
    exit 1
}
$sug = Find-Sugestao
if ($sug) { $txt.Text = $sug; if (Test-Path -LiteralPath $sug -PathType Container) { $rbPasta.Checked = $true } }
# Escolher o idioma na lista aplica todos os textos (Set-Idioma).
$cbLang.SelectedIndex = [array]::IndexOf(@($Idiomas | ForEach-Object { $_[0] }), $script:lang)

[void]$form.ShowDialog()
