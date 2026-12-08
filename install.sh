#!/usr/bin/env bash
# ISS Deluxe Recomp installer with windows (Linux and macOS).
# Instalador com janelas do ISS Deluxe Recomp (Linux e macOS).
#
# Pergunta onde está o jogo original (o .zip, o .cue/.bin ou a pasta com o .cue + .bin),
# copia o jogo para a pasta disc/ e monta tudo com o setup.sh, mostrando o progresso.
# O arquivo original não é alterado. Idiomas: inglês, português e espanhol (o do sistema).
#
# Uso: bash install.sh                 abre as janelas (zenity ou kdialog; no Mac, as do sistema)
#      bash install.sh --terminal      faz as perguntas no terminal
#      bash install.sh --lang en|pt|es escolhe o idioma
set -uo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
SETUP="$ROOT/setup.sh"
DISC_DIR="$ROOT/disc"
OFICIAL="International Superstar Soccer Deluxe (Europe)"
BIN_SIZE=282240000
NL=$'\n'

FORCE_TERMINAL=0; LNG=""
while [ $# -gt 0 ]; do
  case "$1" in
    --terminal) FORCE_TERMINAL=1 ;;
    --lang)     LNG="${2:-}"; shift ;;
    --lang=*)   LNG="${1#--lang=}" ;;
  esac
  shift
done

# --- Idioma: o do sistema (pt, es), senão inglês ------------------------------
if [ -z "$LNG" ]; then
  LNG="${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}"
  if [ -z "$LNG" ] && [ "$(uname -s)" = Darwin ]; then
    LNG="$(defaults read -g AppleLocale 2>/dev/null || true)"
  fi
fi
case "$LNG" in pt*|PT*) LNG=pt ;; es*|ES*) LNG=es ;; *) LNG=en ;; esac

# Textos com %s recebem valores pelo printf (ver tr_). \n vira quebra de linha.
case "$LNG" in
pt)
  T_TITLE="Instalador do ISS Deluxe Recomp"
  T_WHERE="Onde está o jogo original (versão europeia, SLES-00511)?"
  T_OPT_FILE="Um arquivo: o .zip, o .cue ou o .bin"
  T_OPT_FOLDER="Uma pasta com o .cue e o .bin"
  T_COLUMN="O que você tem"
  T_BTN_FILE="Um arquivo"; T_BTN_FOLDER="Uma pasta"
  T_PICK_FILE="Escolha o jogo: .zip, .cue ou .bin"
  T_PICK_FOLDER="Escolha a pasta com o .cue e o .bin"
  T_FILTER_GAME="Jogo (.zip, .cue, .bin)"; T_FILTER_ALL="Todos os arquivos"
  T_TERM_ASK="Onde está o jogo original? Pode ser o .zip, o .cue, o .bin ou a pasta com o .cue + .bin.\nArraste o arquivo ou a pasta para esta janela e aperte Enter:"
  T_YN="[S/n]"
  T_ERR_FOLDER="Não achei o jogo nesta pasta:\n\n%s\n\nEscolha a pasta onde estão o .cue e o .bin, ou escolha o .zip do jogo."
  T_ERR_NOTFOUND="Arquivo não encontrado:\n\n%s"
  T_SUM_FOLDER="Pasta: %s\nArquivos encontrados:"
  T_AND_MORE="e mais %s"
  T_SUM_FILE="Arquivo: %s"
  T_WARN_SIZE="Atenção: este .bin não tem o tamanho da versão europeia (282.240.000 bytes). A instalação deve recusá-lo."
  T_ERR_CUE="O .bin não está na mesma pasta do .cue:\n\n%s\n\nDeixe o .cue e o .bin juntos na mesma pasta e escolha de novo."
  T_ERR_ARCHIVE="O arquivo está compactado em .%s.\n\nExtraia primeiro (botão direito > Extrair aqui) e escolha a pasta que saiu."
  T_ERR_FORMAT="O formato .%s não é aceito. É preciso o jogo em .bin + .cue (ou o .zip com eles). Veja o README."
  T_ERR_UNKNOWN="Não sei usar este arquivo:\n\n%s\n\nEscolha o .zip, o .cue, o .bin ou a pasta com o .cue e o .bin."
  T_EXISTING="O jogo já está na pasta disc do projeto:\n\n%s\n\nQuer usar este?"
  T_BTN_USE="Usar este"; T_BTN_OTHER="Escolher outro"
  T_SUM_EXISTING="Jogo que já está na pasta disc do projeto."
  T_CONFIRM="Tudo pronto para instalar.\n\n%s\n\n• O jogo é copiado para a pasta disc do projeto; o arquivo original não muda.\n• Leva de 20 a 45 minutos e precisa de internet.\n• Se faltar algum programa, ele é instalado e o sistema pede a sua senha."
  T_BTN_INSTALL="Instalar"; T_BTN_CANCEL="Cancelar"
  T_STARTING="Começando a instalação..."
  T_STEPS="Conferindo os programas necessários|Preparando o disco|Baixando o framework e conferindo o disco|Traduzindo o jogo para código C|Compilando o jogo (a etapa mais longa)|Extraindo os arquivos para o ModKit|Criando os atalhos"
  T_COMPILING="Compilando o jogo: parte %s de %s (a etapa mais longa)"
  T_CANCELLED="Instalação cancelada.\n\nPara continuar depois, abra o instalador de novo: ele aproveita o que já foi feito."
  T_DONE="✅ Instalação concluída!\n\nO jogo está no menu de aplicativos como \"ISS Deluxe Recomp\". Na primeira vez, ligue a Tradução PT-BR na página Mods do launcher.\n\nEditor de times e uniformes (ModKit): bash modkit/modkit.sh"
  T_BTN_PLAY="Jogar agora"; T_BTN_CLOSE="Fechar"
  T_FAIL_TITLE="%s: a instalação parou"
  T_FAIL_HEAD="A instalação parou. As últimas mensagens estão abaixo; quase sempre elas dizem o que fazer.\nVeja também \"Deu erro, e agora?\" no README. Registro completo: %s"
  T_NO_TERM="Não achei um programa de terminal para mostrar a instalação.\n\nAbra um terminal na pasta %s e rode: bash setup.sh"
  T_NO_SETUP="Não achei o setup.sh em %s. Rode o instalador de dentro da pasta do projeto."
  T_PRESS_ENTER="Aperte Enter para fechar esta janela..."
  ;;
es)
  T_TITLE="Instalador de ISS Deluxe Recomp"
  T_WHERE="¿Dónde está el juego original (versión europea, SLES-00511)?"
  T_OPT_FILE="Un archivo: el .zip, el .cue o el .bin"
  T_OPT_FOLDER="Una carpeta con el .cue y el .bin"
  T_COLUMN="Lo que tienes"
  T_BTN_FILE="Un archivo"; T_BTN_FOLDER="Una carpeta"
  T_PICK_FILE="Elige el juego: .zip, .cue o .bin"
  T_PICK_FOLDER="Elige la carpeta con el .cue y el .bin"
  T_FILTER_GAME="Juego (.zip, .cue, .bin)"; T_FILTER_ALL="Todos los archivos"
  T_TERM_ASK="¿Dónde está el juego original? Puede ser el .zip, el .cue, el .bin o la carpeta con el .cue + .bin.\nArrastra el archivo o la carpeta a esta ventana y pulsa Enter:"
  T_YN="[S/n]"
  T_ERR_FOLDER="No encontré el juego en esta carpeta:\n\n%s\n\nElige la carpeta donde están el .cue y el .bin, o elige el .zip del juego."
  T_ERR_NOTFOUND="Archivo no encontrado:\n\n%s"
  T_SUM_FOLDER="Carpeta: %s\nArchivos encontrados:"
  T_AND_MORE="y %s más"
  T_SUM_FILE="Archivo: %s"
  T_WARN_SIZE="Atención: este .bin no tiene el tamaño de la versión europea (282.240.000 bytes). Lo más probable es que la instalación lo rechace."
  T_ERR_CUE="El .bin no está en la misma carpeta que el .cue:\n\n%s\n\nPon el .cue y el .bin juntos en la misma carpeta y elige de nuevo."
  T_ERR_ARCHIVE="El archivo está comprimido en .%s.\n\nExtráelo primero (clic derecho > Extraer aquí) y elige la carpeta resultante."
  T_ERR_FORMAT="El formato .%s no es compatible. Necesitas el juego en .bin + .cue (o el .zip que los contiene). Consulta el README."
  T_ERR_UNKNOWN="No sé usar este archivo:\n\n%s\n\nElige el .zip, el .cue, el .bin o la carpeta con el .cue y el .bin."
  T_EXISTING="El juego ya está en la carpeta disc del proyecto:\n\n%s\n\n¿Quieres usar este?"
  T_BTN_USE="Usar este"; T_BTN_OTHER="Elegir otro"
  T_SUM_EXISTING="Juego que ya está en la carpeta disc del proyecto."
  T_CONFIRM="Todo listo para instalar.\n\n%s\n\n• El juego se copia a la carpeta disc del proyecto; tu archivo original no cambia.\n• Tarda de 20 a 45 minutos y necesita internet.\n• Si falta algún programa, se instala y el sistema te pide la contraseña."
  T_BTN_INSTALL="Instalar"; T_BTN_CANCEL="Cancelar"
  T_STARTING="Iniciando la instalación..."
  T_STEPS="Comprobando los programas necesarios|Preparando el disco|Descargando el framework y comprobando el disco|Traduciendo el juego a código C|Compilando el juego (el paso más largo)|Extrayendo los archivos para el ModKit|Creando los accesos directos"
  T_COMPILING="Compilando el juego: parte %s de %s (el paso más largo)"
  T_CANCELLED="Instalación cancelada.\n\nPara continuar más tarde, abre el instalador de nuevo: aprovecha lo que ya se hizo."
  T_DONE="✅ ¡Instalación completada!\n\nEl juego está en el menú de aplicaciones como \"ISS Deluxe Recomp\". La primera vez, revisa la página Mods del launcher.\n\nEditor de equipos y uniformes (ModKit): bash modkit/modkit.sh"
  T_BTN_PLAY="Jugar ahora"; T_BTN_CLOSE="Cerrar"
  T_FAIL_TITLE="%s: la instalación se detuvo"
  T_FAIL_HEAD="La instalación se detuvo. Los últimos mensajes están abajo; casi siempre dicen qué hacer.\nRegistro completo: %s"
  T_NO_TERM="No encontré un programa de terminal para mostrar la instalación.\n\nAbre una terminal en la carpeta %s y ejecuta: bash setup.sh"
  T_NO_SETUP="No encontré setup.sh en %s. Ejecuta el instalador desde la carpeta del proyecto."
  T_PRESS_ENTER="Pulsa Enter para cerrar esta ventana..."
  ;;
*)
  T_TITLE="ISS Deluxe Recomp Installer"
  T_WHERE="Where is the original game (European version, SLES-00511)?"
  T_OPT_FILE="A file: the .zip, the .cue or the .bin"
  T_OPT_FOLDER="A folder with the .cue and the .bin"
  T_COLUMN="What you have"
  T_BTN_FILE="A file"; T_BTN_FOLDER="A folder"
  T_PICK_FILE="Choose the game: .zip, .cue or .bin"
  T_PICK_FOLDER="Choose the folder with the .cue and the .bin"
  T_FILTER_GAME="Game (.zip, .cue, .bin)"; T_FILTER_ALL="All files"
  T_TERM_ASK="Where is the original game? It can be the .zip, the .cue, the .bin or the folder with the .cue + .bin.\nDrag the file or folder into this window and press Enter:"
  T_YN="[Y/n]"
  T_ERR_FOLDER="I couldn't find the game in this folder:\n\n%s\n\nChoose the folder that has the .cue and the .bin, or choose the game's .zip."
  T_ERR_NOTFOUND="File not found:\n\n%s"
  T_SUM_FOLDER="Folder: %s\nFiles found:"
  T_AND_MORE="and %s more"
  T_SUM_FILE="File: %s"
  T_WARN_SIZE="Warning: this .bin is not the size of the European version (282,240,000 bytes). The installation will most likely reject it."
  T_ERR_CUE="The .bin is not in the same folder as the .cue:\n\n%s\n\nPut the .cue and the .bin together in the same folder and choose again."
  T_ERR_ARCHIVE="The file is compressed as .%s.\n\nExtract it first (right-click > Extract here) and choose the folder that comes out."
  T_ERR_FORMAT="The .%s format is not supported. You need the game as .bin + .cue (or the .zip containing them). See the README."
  T_ERR_UNKNOWN="I don't know how to use this file:\n\n%s\n\nChoose the .zip, the .cue, the .bin or the folder with the .cue and the .bin."
  T_EXISTING="The game is already in the project's disc folder:\n\n%s\n\nUse this one?"
  T_BTN_USE="Use this one"; T_BTN_OTHER="Choose another"
  T_SUM_EXISTING="Game already in the project's disc folder."
  T_CONFIRM="Ready to install.\n\n%s\n\n• The game is copied to the project's disc folder; your original file is not changed.\n• It takes 20 to 45 minutes and needs an internet connection.\n• If a program is missing, it is installed and the system asks for your password."
  T_BTN_INSTALL="Install"; T_BTN_CANCEL="Cancel"
  T_STARTING="Starting the installation..."
  T_STEPS="Checking the required programs|Preparing the disc|Downloading the framework and checking the disc|Translating the game into C code|Compiling the game (the longest step)|Extracting the files for the ModKit|Creating the shortcuts"
  T_COMPILING="Compiling the game: part %s of %s (the longest step)"
  T_CANCELLED="Installation cancelled.\n\nTo continue later, open the installer again: it reuses what was already done."
  T_DONE="✅ Installation complete!\n\nThe game is in your applications menu as \"ISS Deluxe Recomp\". The first time, check the Mods page in the launcher.\n\nTeam and kit editor (ModKit): bash modkit/modkit.sh"
  T_BTN_PLAY="Play now"; T_BTN_CLOSE="Close"
  T_FAIL_TITLE="%s: the installation stopped"
  T_FAIL_HEAD="The installation stopped. The last messages are below; they usually say what to do.\nFull log: %s"
  T_NO_TERM="I couldn't find a terminal program to show the installation.\n\nOpen a terminal in the folder %s and run: bash setup.sh"
  T_NO_SETUP="I couldn't find setup.sh in %s. Run the installer from inside the project folder."
  T_PRESS_ENTER="Press Enter to close this window..."
  ;;
esac

tr_() {  # tr_ <texto com %s> [valores...]  -> texto pronto (os valores entram sem interpretação)
  local fmt="$1"; shift
  # shellcheck disable=SC2059
  printf "$fmt" "$@"
}

UI=terminal
if [ "$FORCE_TERMINAL" = 0 ]; then
  if [ "$(uname -s)" = Darwin ]; then UI=mac
  elif [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
    if command -v zenity >/dev/null 2>&1; then UI=zenity
    elif command -v kdialog >/dev/null 2>&1; then UI=kdialog
    fi
  fi
fi
if [ "$UI" = terminal ] && [ ! -t 0 ]; then
  # Aberto com clique duplo, sem terminal e sem zenity/kdialog: reabre num terminal.
  for t in konsole gnome-terminal kgx xfce4-terminal mate-terminal xterm x-terminal-emulator; do
    command -v "$t" >/dev/null 2>&1 || continue
    case "$t" in
      gnome-terminal|kgx)           exec "$t" -- bash "$0" --terminal --lang "$LNG" ;;
      xfce4-terminal|mate-terminal) exec "$t" -x bash "$0" --terminal --lang "$LNG" ;;
      *)                            exec "$t" -e bash "$0" --terminal --lang "$LNG" ;;
    esac
  done
  exit 1
fi

# --- Janelas: uma função para cada tipo, em cada sistema ----------------------

osa() {  # osa <script AppleScript que usa argv> [argumentos...]
  local s="$1"; shift
  osascript -e "on run argv" -e "$s" -e "end run" "$@" 2>/dev/null
}

msg_info() {
  case "$UI" in
    zenity)  zenity --info --no-markup --title "$T_TITLE" --width 480 --text "$1" ;;
    kdialog) kdialog --title "$T_TITLE" --msgbox "$1" ;;
    mac)     osa 'display dialog (item 1 of argv) with title (item 2 of argv) buttons {"OK"} default button 1' "$1" "$T_TITLE" >/dev/null ;;
    *)       printf '\n%s\n' "$1" ;;
  esac
}

msg_error() {
  case "$UI" in
    zenity)  zenity --error --no-markup --title "$T_TITLE" --width 480 --text "$1" ;;
    kdialog) kdialog --title "$T_TITLE" --error "$1" ;;
    mac)     osa 'display dialog (item 1 of argv) with title (item 2 of argv) buttons {"OK"} default button 1 with icon stop' "$1" "$T_TITLE" >/dev/null ;;
    *)       printf '\n\e[31m✘\e[0m %s\n' "$1" >&2 ;;
  esac
}

ask() {  # ask <texto> <botão sim> <botão não>   -> 0 se escolheu "sim"
  case "$UI" in
    zenity)  zenity --question --no-markup --title "$T_TITLE" --width 480 --text "$1" \
               --ok-label "$2" --cancel-label "$3" ;;
    kdialog) kdialog --title "$T_TITLE" --yes-label "$2" --no-label "$3" --yesno "$1" ;;
    mac)     [ "$(osa 'button returned of (display dialog (item 1 of argv) with title (item 4 of argv) buttons {item 3 of argv, item 2 of argv} default button 2)' "$1" "$2" "$3" "$T_TITLE")" = "$2" ] ;;
    *)       local r; printf '\n%s\n%s ' "$1" "$T_YN"; read -r r || return 1
             case "$r" in ""|s|S|sim|Sim|si|Si|sí|Sí|y|Y|yes|Yes) return 0 ;; *) return 1 ;; esac ;;
  esac
}

choose_kind() {  # imprime "file" ou "folder"; falha se cancelou
  case "$UI" in
    zenity)  zenity --list --radiolist --title "$T_TITLE" --width 480 --height 240 --text "$T_WHERE" \
               --column "" --column "id" --column "$T_COLUMN" --hide-column 2 --print-column 2 \
               TRUE file "$T_OPT_FILE" FALSE folder "$T_OPT_FOLDER" ;;
    kdialog) kdialog --title "$T_TITLE" --radiolist "$T_WHERE" file "$T_OPT_FILE" on folder "$T_OPT_FOLDER" off ;;
    mac)     local b
             b="$(osa 'button returned of (display dialog (item 1 of argv) with title (item 2 of argv) buttons {item 3 of argv, item 4 of argv, item 5 of argv} default button 3 cancel button 1)' \
                  "$T_WHERE${NL}${NL}• $T_OPT_FILE${NL}• $T_OPT_FOLDER" "$T_TITLE" "$T_BTN_CANCEL" "$T_BTN_FOLDER" "$T_BTN_FILE")"
             case "$b" in "$T_BTN_FILE") echo file ;; "$T_BTN_FOLDER") echo folder ;; *) return 1 ;; esac ;;
  esac
}

start_dir() {
  local d; d="$(xdg-user-dir DOWNLOAD 2>/dev/null || true)"
  [ -d "$d" ] || d="$HOME/Downloads"; [ -d "$d" ] || d="$HOME"
  printf '%s' "$d"
}

pick() {  # pick file|folder  -> imprime o caminho escolhido; falha se cancelou
  local d; d="$(start_dir)"
  case "$UI:$1" in
    zenity:file)    zenity --file-selection --title "$T_PICK_FILE" --filename "$d/" \
                      --file-filter "$T_FILTER_GAME | *.zip *.cue *.bin *.ZIP *.CUE *.BIN" \
                      --file-filter "$T_FILTER_ALL | *" ;;
    zenity:folder)  zenity --file-selection --directory --title "$T_PICK_FOLDER" --filename "$d/" ;;
    kdialog:file)   kdialog --title "$T_PICK_FILE" --getopenfilename "$d" \
                      "*.zip *.cue *.bin *.ZIP *.CUE *.BIN|$T_FILTER_GAME" ;;
    kdialog:folder) kdialog --title "$T_PICK_FOLDER" --getexistingdirectory "$d" ;;
    mac:file)       osa 'POSIX path of (choose file with prompt (item 1 of argv))' "$T_PICK_FILE" ;;
    mac:folder)     osa 'POSIX path of (choose folder with prompt (item 1 of argv))' "$T_PICK_FOLDER" ;;
  esac
}

ask_path_terminal() {  # no terminal: aceita o caminho arrastado para a janela
  local p
  printf '\n%b\n> ' "$T_TERM_ASK"
  read -r p || return 1
  p="${p#"${p%%[![:space:]]*}"}"; p="${p%"${p##*[![:space:]]}"}"   # tira espaços das pontas
  case "$p" in \'*\') p="${p:1:${#p}-2}" ;; \"*\") p="${p:1:${#p}-2}" ;; esac
  p="${p#file://}"
  case "$p" in *\\*) p="$(printf '%s' "$p" | sed 's/\\\(.\)/\1/g')" ;; esac   # caminho com \ antes do espaço
  [ -n "$p" ] || return 1
  printf '%s' "$p"
}

# --- Conferência rápida da escolha (a conferência completa é feita pelo setup) ----

fsize() { stat -c %s "$1" 2>/dev/null || stat -f %z "$1" 2>/dev/null || echo 0; }
lower() { printf '%s' "$1" | tr 'A-Z' 'a-z'; }

check_choice() {  # check_choice <caminho>  -> 0 se parece certo; RESUMO ou ERRO explicam
  local p="$1" ext list n
  RESUMO=""; ERRO=""
  if [ -d "$p" ]; then
    list="$(find "$p" -maxdepth 2 -type f \( -iname '*.cue' -o -iname '*.bin' -o -iname '*.zip' \) 2>/dev/null | sort)"
    if [ -z "$list" ]; then ERRO="$(tr_ "$T_ERR_FOLDER" "$p")"; return 1; fi
    RESUMO="$(tr_ "$T_SUM_FOLDER" "$p")"
    n=0
    while IFS= read -r f; do
      n=$((n + 1)); [ "$n" -le 4 ] && RESUMO="$RESUMO${NL}   • ${f#"$p"/}"
    done <<< "$list"
    [ "$n" -gt 4 ] && RESUMO="$RESUMO${NL}   • $(tr_ "$T_AND_MORE" $((n - 4)))"
    return 0
  fi
  if [ ! -f "$p" ]; then ERRO="$(tr_ "$T_ERR_NOTFOUND" "$p")"; return 1; fi
  ext="$(lower "${p##*.}")"
  case "$ext" in
    zip) RESUMO="$(tr_ "$T_SUM_FILE" "$p")" ;;
    cue)
      if ! find "$(dirname "$p")" -maxdepth 1 -type f -iname '*.bin' | grep -q .; then
        ERRO="$(tr_ "$T_ERR_CUE" "$p")"; return 1
      fi
      RESUMO="$(tr_ "$T_SUM_FILE" "$p")" ;;
    bin)
      RESUMO="$(tr_ "$T_SUM_FILE" "$p")"
      [ "$(fsize "$p")" != "$BIN_SIZE" ] && RESUMO="$RESUMO${NL}${NL}$T_WARN_SIZE" ;;
    7z|rar)              ERRO="$(tr_ "$T_ERR_ARCHIVE" "$ext")"; return 1 ;;
    iso|chd|ecm|img|pbp) ERRO="$(tr_ "$T_ERR_FORMAT" "$ext")"; return 1 ;;
    *)                   ERRO="$(tr_ "$T_ERR_UNKNOWN" "$p")"; return 1 ;;
  esac
  return 0
}

# --- Rodar o setup ---------------------------------------------------------

# Converte a saída do setup.sh nas linhas que o zenity --progress entende:
# um número (porcentagem) e "# texto". A compilação (etapa 5) é quase todo o tempo.
# Os nomes das etapas vêm traduzidos (T_STEPS), não do texto do setup.
progress_filter() {
  awk -v steps="$T_STEPS" -v compiling="$T_COMPILING" '
    BEGIN { split("1 4 7 12 18 93 98", base, " "); split(steps, name, "|"); s = 0 }
    /==> \[[1-7]\/7\]/ {
      s = substr($0, index($0, "==> [") + 5, 1) + 0
      print base[s]; print "# [" s "/7] " name[s]; fflush(); next
    }
    s == 5 && /^\[[0-9]+\/[0-9]+\]/ {
      split(substr($0, 2), a, /[\/\]]/)
      if (a[2] >= 100) {
        p = 18 + int(75 * a[1] / a[2])
        if (p != last) { last = p; print p
          print "# [5/7] " sprintf(compiling, a[1], a[2]); fflush() }
      }
    }
  '
}

run_zenity() {  # run_zenity [disco]
  local out pid rc
  out="$(mktemp "${TMPDIR:-/tmp}/iss-installer.XXXXXX")"
  # setsid: o setup e tudo o que ele abre ficam num grupo, para o Cancelar parar tudo.
  setsid bash "$SETUP" --sim "$@" </dev/null >"$out" 2>&1 &
  pid=$!
  zenity --progress --title "$T_TITLE" --width 560 --auto-close --percentage 0 \
    --text "$T_STARTING" < <(tail -n +1 -f --pid="$pid" "$out" | progress_filter)
  if kill -0 "$pid" 2>/dev/null; then   # a janela foi fechada com o setup rodando
    kill -TERM -- "-$pid" 2>/dev/null; sleep 2; kill -KILL -- "-$pid" 2>/dev/null
    wait "$pid" 2>/dev/null; rm -f "$out"
    msg_info "$(tr_ "$T_CANCELLED")"
    return 130
  fi
  wait "$pid"; rc=$?
  if [ "$rc" -eq 0 ]; then
    rm -f "$out"
    if ask "$(tr_ "$T_DONE")" "$T_BTN_PLAY" "$T_BTN_CLOSE"; then
      setsid "$ROOT/jogar.sh" </dev/null >/dev/null 2>&1 &
    fi
  else
    { tr_ "$T_FAIL_HEAD" "$ROOT/setup.log"
      echo; echo; echo "────────────────────────────────────────"; echo
      tail -n 40 "$out"
    } | zenity --text-info --title "$(tr_ "$T_FAIL_TITLE" "$T_TITLE")" --width 820 --height 520 --font "monospace 9"
    rm -f "$out"
  fi
  return "$rc"
}

run_in_terminal() {  # run_in_terminal [disco]   (kdialog e Mac: o progresso aparece num terminal)
  if [ -t 0 ] && [ -t 1 ]; then exec bash "$SETUP" "$@"; fi
  if [ "$UI" = mac ]; then
    local cmd; cmd="bash $(printf '%q' "$SETUP")"; [ $# -gt 0 ] && cmd="$cmd $(printf '%q' "$1")"
    osa 'tell application "Terminal" to do script (item 1 of argv)' "$cmd" >/dev/null
    osa 'tell application "Terminal" to activate' >/dev/null
    return 0
  fi
  local wrap=(bash -c 'bash "$0" "${@:2}"; echo; read -rp "$1 " _' "$SETUP" "$T_PRESS_ENTER" "$@")
  for t in konsole gnome-terminal kgx xfce4-terminal mate-terminal tilix kitty alacritty xterm x-terminal-emulator; do
    command -v "$t" >/dev/null 2>&1 || continue
    case "$t" in
      gnome-terminal|kgx|tilix)     "$t" -- "${wrap[@]}" ;;
      xfce4-terminal|mate-terminal) "$t" -x "${wrap[@]}" ;;
      kitty)                        "$t" "${wrap[@]}" ;;
      *)                            "$t" -e "${wrap[@]}" ;;
    esac
    return $?
  done
  msg_error "$(tr_ "$T_NO_TERM" "$ROOT")"
  return 1
}

# --- Principal -------------------------------------------------------------

[ -f "$SETUP" ] || { msg_error "$(tr_ "$T_NO_SETUP" "$ROOT")"; exit 1; }

DISC=""; USAR_DISC=0
if [ -f "$DISC_DIR/$OFICIAL.cue" ] && [ -f "$DISC_DIR/$OFICIAL.bin" ]; then
  if ask "$(tr_ "$T_EXISTING" "$DISC_DIR/$OFICIAL.cue")" "$T_BTN_USE" "$T_BTN_OTHER"; then
    USAR_DISC=1; RESUMO="$T_SUM_EXISTING"
  fi
fi

if [ "$USAR_DISC" = 0 ]; then
  while :; do
    if [ "$UI" = terminal ]; then
      DISC="$(ask_path_terminal)" || exit 0
    else
      kind="$(choose_kind)" || exit 0
      [ -n "$kind" ] || exit 0
      DISC="$(pick "$kind")" || continue
      [ -n "$DISC" ] || continue
    fi
    DISC="${DISC%/}"
    if check_choice "$DISC"; then break; fi
    msg_error "$ERRO"
  done
fi

ask "$(tr_ "$T_CONFIRM" "$RESUMO")" "$T_BTN_INSTALL" "$T_BTN_CANCEL" || exit 0

ARGS=(); [ -n "$DISC" ] && ARGS=("$DISC")
if [ "$UI" = zenity ]; then run_zenity ${ARGS[@]+"${ARGS[@]}"}
else run_in_terminal ${ARGS[@]+"${ARGS[@]}"}; fi
