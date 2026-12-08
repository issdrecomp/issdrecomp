#!/usr/bin/env bash
# Instala o ISS Deluxe Recomp a partir do SEU disco (Linux e macOS).
#
# Uso (dentro da pasta do repositório):
#   bash setup.sh                       usa o disco que estiver na pasta disc/
#   bash setup.sh ~/Downloads/ISS.zip   aceita .zip, .cue, .bin ou a pasta com o .cue + .bin
#
# Opções: --sem-compilar  --sem-modkit  --sem-atalho
#         --sim   instala os programas que faltam sem perguntar (sem terminal, pede a
#                 senha numa janela pelo pkexec; usado pelo instalador gráfico install.sh)
#
# Etapas: confere os programas e o espaço livre, prepara e confere o disco, baixa o
# framework (submódulos + patches), gera o código C do jogo, compila, extrai os
# arquivos para o ModKit e cria um atalho no menu de aplicativos.
# Tudo o que aparece na tela também é gravado em setup.log.
set -eEuo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
GAME="$ROOT/ISSDeluxeRecomp"
DISC_DIR="$ROOT/disc"
EXE="$GAME/build-release/ISSDeluxe_Recompiled"
LOG="$ROOT/setup.log"
DISC=""; BUILD=1; MODKIT=1; SHORTCUT=1; SIM=0
for a in "$@"; do
  case "$a" in
    --sem-compilar) BUILD=0 ;;
    --sem-modkit)   MODKIT=0 ;;
    --sem-atalho)   SHORTCUT=0 ;;
    --sim)          SIM=1 ;;
    -h|--help)      sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    -*)             echo "Opção desconhecida: $a (use --help)" >&2; exit 1 ;;
    *)              DISC="$a" ;;
  esac
done

if [ -t 1 ]; then B=$'\e[1m'; R=$'\e[31m'; G=$'\e[32m'; Y=$'\e[33m'; C=$'\e[36m'; N=$'\e[0m'
else B=""; R=""; G=""; Y=""; C=""; N=""; fi
exec > >(tee "$LOG") 2>&1
export PYTHONUNBUFFERED=1   # mensagens do Python aparecem na hora, na ordem certa

ETAPA="início"
step() { ETAPA="$1"; printf '\n%s==> %s%s\n' "$C$B" "$1" "$N"; }
ok()   { printf '  %s✔%s %s\n' "$G" "$N" "$1"; }
warn() { printf '  %s!%s %s\n' "$Y" "$N" "$1"; }
die()  {
  trap - ERR
  printf '\n%s✘ %s%s\n' "$R$B" "$1" "$N"
  shift; for l in "$@"; do printf '  %s\n' "$l"; done
  printf '\nO registro completo está em: %s\n' "$LOG"
  exit 1
}
on_error() {
  trap - ERR
  printf '\n%s✘ A instalação parou na etapa "%s".%s\n' "$R$B" "$ETAPA" "$N"
  printf '  Veja "Problemas comuns" no README.md. Se pedir ajuda, envie o arquivo:\n  %s\n' "$LOG"
}
trap on_error ERR

# --- Programas necessários -------------------------------------------------
step "[1/7] Conferindo os programas necessários (alguns segundos)"

OS="$(uname -s)"; PM=""
if [ "$OS" = Darwin ]; then PM=brew
elif command -v pacman  >/dev/null 2>&1; then PM=pacman
elif command -v apt-get >/dev/null 2>&1; then PM=apt
elif command -v dnf     >/dev/null 2>&1; then PM=dnf
elif command -v zypper  >/dev/null 2>&1; then PM=zypper
fi
# Nome do pacote de cada ferramenta em cada gerenciador.
pkg() {
  case "$PM:$1" in
    pacman:python) echo python ;;  pacman:cc) echo gcc ;;   pacman:sdl3) echo sdl3 ;;
    apt:python)    echo python3 ;; apt:ninja) echo ninja-build ;; apt:cc) echo build-essential ;; apt:sdl3) echo libsdl3-dev ;;
    dnf:python)    echo python3 ;; dnf:ninja) echo ninja-build ;; dnf:cc) echo "gcc gcc-c++" ;; dnf:sdl3) echo SDL3-devel ;;
    zypper:python) echo python3 ;; zypper:cc) echo "gcc gcc-c++" ;; zypper:sdl3) echo SDL3-devel ;;
    brew:python)   echo python ;;  brew:cc) echo "" ;; brew:sdl3) echo sdl3 ;;
    *:*)           echo "$1" ;;
  esac
}
install_cmd() {  # install_cmd [-y] pacotes...   (-y: sem perguntas, para rodar sozinho)
  local y=""; if [ "${1:-}" = -y ]; then y=1; shift; fi
  case "$PM" in
    pacman) echo "sudo pacman -S --needed ${y:+--noconfirm }$*" ;;
    apt)    echo "sudo apt update && sudo apt install ${y:+-y }$*" ;;
    dnf)    echo "sudo dnf install ${y:+-y }$*" ;;
    zypper) echo "sudo zypper install ${y:+-y }$*" ;;
    brew)   echo "brew install $*" ;;
    *)      echo "(instale com o gerenciador de pacotes do seu sistema: $*)" ;;
  esac
}

add_pkg() { for p in $1; do case " $PKGS " in *" $p "*) ;; *) PKGS="${PKGS:+$PKGS }$p" ;; esac; done; }
need() {  # need <rótulo> <pacote> <comando> [comando...]
  local label="$1" p="$2"; shift 2
  for c in "$@"; do
    if command -v "$c" >/dev/null 2>&1; then ok "$label"; return 0; fi
  done
  MISSING+=("$label"); add_pkg "$(pkg "$p")"
}
check_tools() {
MISSING=(); PKGS=""
# O Git só é preciso na cópia feita com 'git clone'. O pacote .zip já vem completo.
if [ -e "$ROOT/.git" ]; then need "git" git git; fi
need "cmake"            cmake  cmake
need "ninja"            ninja  ninja ninja-build
need "compilador C"     cc     cc gcc clang
need "compilador C++"   cc     c++ g++ clang++

PY="$(command -v python3 || command -v python || true)"
if [ -n "$PY" ] && "$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)'; then
  ok "Python $("$PY" -c 'import platform; print(platform.python_version())')"
else
  if [ -n "$PY" ]; then warn "O Python instalado é antigo ($("$PY" --version 2>&1)). É preciso 3.11 ou mais novo."; fi
  MISSING+=("Python 3.11+"); add_pkg "$(pkg python)"
fi

XCODE_MSG=""
if [ "$OS" = Darwin ] && ! xcode-select -p >/dev/null 2>&1; then
  MISSING+=("ferramentas de linha de comando da Apple")
  XCODE_MSG="Antes, rode também:  xcode-select --install"
fi
}
check_tools

# Falta algo: oferece instalar na hora (o comando pede a senha do usuário).
# Sem terminal (instalador gráfico, --sim), a senha é pedida numa janela pelo pkexec.
run_install() {
  local cmd; cmd="$(install_cmd -y "$PKGS")"
  if [ -t 0 ] || [ "$PM" = brew ]; then bash -c "$cmd"
  elif command -v pkexec >/dev/null 2>&1; then pkexec sh -c "${cmd//sudo /}"
  else return 1; fi
}
if [ ${#MISSING[@]} -gt 0 ] && [ -n "$PM" ] && [ -n "$PKGS" ] && [ -z "$XCODE_MSG" ] && { [ -t 0 ] || [ "$SIM" = 1 ]; }; then
  printf '\n  %sFaltam programas: %s.%s\n' "$Y$B" "$(IFS=,; echo "${MISSING[*]}" | sed 's/,/, /g')" "$N"
  printf '  Para instalar, vou rodar:  %s\n' "$(install_cmd -y "$PKGS")"
  if [ "$SIM" = 1 ]; then
    resp=s; echo "  Instalando (a senha é pedida numa janela) ..."
  else
    printf '  Quer que eu instale agora? Ele vai pedir a sua senha. [S/n] '
    read -r resp || resp=n
  fi
  case "$resp" in
    ""|s|S|sim|Sim|y|Y)
      if run_install; then
        hash -r; echo; check_tools
      else
        warn "A instalação dos programas não terminou."
      fi ;;
  esac
fi

if [ ${#MISSING[@]} -gt 0 ]; then
  die "Faltam programas: $(IFS=,; echo "${MISSING[*]}" | sed 's/,/, /g')." \
      "" "Copie e cole este comando no terminal e aperte Enter (ele vai pedir a sua senha):" \
      "" "    $(install_cmd "$PKGS")" \
      "$XCODE_MSG" \
      "Depois rode de novo:  bash setup.sh"
fi

# SDL3 é recomendado: sem ele, o build baixa e compila uma cópia (mais lento, precisa de internet).
if command -v pkg-config >/dev/null 2>&1 && pkg-config --exists sdl3 2>/dev/null; then
  ok "SDL3 $(pkg-config --modversion sdl3)"
else
  warn "SDL3 não encontrado. O setup vai baixar uma cópia (demora mais). Para usar a do sistema:"
  warn "  $(install_cmd "$(pkg sdl3)")"
fi

# Espaço livre: imagem (270 MB) + C gerado (~2 GB) + build (~650 MB) + ModKit (~100 MB).
free_kb="$(df -Pk "$ROOT" | awk 'NR==2 {print $4}')"
free_gb=$(( free_kb / 1024 / 1024 ))
if [ ! -d "$GAME/generated" ] && [ "$free_kb" -lt $(( 4 * 1024 * 1024 )) ]; then
  die "Pouco espaço livre: ${free_gb} GB nesta partição. A instalação precisa de uns 4 GB." \
      "Libere espaço (esvazie a lixeira, apague downloads antigos) e rode de novo."
fi
ok "espaço livre: ${free_gb} GB"

# --- Disco -----------------------------------------------------------------
step "[2/7] Preparando o disco (até 1 minuto)"
mkdir -p "$DISC_DIR"

# Sem caminho: procura em disc/ o .cue com o nome oficial, depois qualquer .cue,
# depois um .zip e por fim um .bin.
OFICIAL="$DISC_DIR/International Superstar Soccer Deluxe (Europe).cue"
if [ -z "$DISC" ] && [ -f "$OFICIAL" ]; then DISC="$OFICIAL"; fi
if [ -z "$DISC" ]; then
  for ext in cue zip bin; do
    DISC="$(find "$DISC_DIR" -maxdepth 1 -iname "*.$ext" -print 2>/dev/null | sort | head -n1)"
    [ -n "$DISC" ] && break
  done
fi
if [ -z "$DISC" ]; then
  die "Não achei o disco do jogo." \
      "Copie o arquivo do jogo (.zip, ou .cue + .bin) para a pasta:" \
      "    $DISC_DIR" \
      "ou diga onde ele está, por exemplo:" \
      "    bash setup.sh ~/Downloads/\"International Superstar Soccer Deluxe (Europe).zip\"" \
      "Dica: digite 'bash setup.sh ' (com o espaço) e arraste o arquivo para a janela do terminal."
fi
[ -e "$DISC" ] || die "Arquivo não encontrado: $DISC" "Confira o nome e a pasta. Nomes com espaços precisam ficar entre aspas."
if [ -d "$DISC" ]; then DISC="$(cd "$DISC" && pwd)"
else DISC="$(cd "$(dirname "$DISC")" && pwd)/$(basename "$DISC")"; fi

# Prepara o disco em disc/: escolhe o arquivo certo se veio uma pasta, extrai .zip,
# cria o .cue que falta, copia o .bin e corrige um .cue que cita um .bin com outro nome. Imprime o caminho final do .cue.
# Os arquivos criados ficam listados em CRIADOS, para apagar se o disco for recusado.
CRIADOS="$DISC_DIR/.criados-pelo-setup"; : > "$CRIADOS"
DISC="$("$PY" - "$DISC" "$DISC_DIR" "$CRIADOS" <<'EOF'
import os, re, shutil, sys, zipfile

src, disc_dir, criados = sys.argv[1], sys.argv[2], sys.argv[3]
_open = open
def open(path, mode="r", **kw):  # anota cada arquivo gravado em disc/
    if "w" in mode:
        with _open(criados, "a", encoding="utf-8") as f: f.write(path + "\n")
    return _open(path, mode, **kw)
def copy(a, b):
    with open(b, "wb") as fo, _open(a, "rb") as fi: shutil.copyfileobj(fi, fo, 1 << 20)
def fail(*lines):
    print("\n".join("  " + l for l in lines), file=sys.stderr); sys.exit(2)
def same(a, b):
    return os.path.exists(b) and os.path.samefile(a, b)
def say(msg):
    print("  " + msg, file=sys.stderr)
def write_cue(cue_path, bin_name):
    with open(cue_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(f'FILE "{bin_name}" BINARY\n  TRACK 01 MODE2/2352\n    INDEX 01 00:00:00\n')

def pick_in_folder(folder):
    """Escolhe o arquivo do jogo dentro de uma pasta (e das subpastas, 1 nível):
    o .cue (de preferência o de nome oficial), senão um .zip com .bin, senão o .bin."""
    found = {".cue": [], ".zip": [], ".bin": []}
    for d in [folder] + sorted(os.path.join(folder, x) for x in os.listdir(folder)
                               if os.path.isdir(os.path.join(folder, x))):
        for f in sorted(os.listdir(d)):
            e = os.path.splitext(f)[1].lower()
            if e in found and os.path.isfile(os.path.join(d, f)):
                found[e].append(os.path.join(d, f))
    oficial = "international superstar soccer deluxe (europe)"
    for e in (".cue", ".zip", ".bin"):
        items = found[e]
        if e == ".zip":
            items = [z for z in items if zipfile.is_zipfile(z)
                     and any(n.lower().endswith(".bin") for n in zipfile.ZipFile(z).namelist())]
        if e == ".bin":  # o .bin da versão aceita tem 282.240.000 bytes
            items = sorted(items, key=lambda b: os.path.getsize(b) != 282240000)
        items = sorted(items, key=lambda x: os.path.splitext(os.path.basename(x))[0].lower() != oficial)
        if items:
            say(f"na pasta escolhida, vou usar: {os.path.relpath(items[0], folder)}")
            return items[0]
    fail("Não achei o jogo na pasta escolhida (nenhum .cue, .bin ou .zip com .bin):",
         "    " + folder,
         "Escolha a pasta onde estão o .cue e o .bin, ou o .zip do jogo.")

if os.path.isdir(src):
    src = pick_in_folder(src)
ext = os.path.splitext(src)[1].lower()
if ext in (".7z", ".rar"):
    fail(f"O arquivo {os.path.basename(src)} está compactado em {ext}.",
         "Extraia primeiro (botão direito > Extrair aqui) e rode o setup com o .cue ou o .bin.")
if ext in (".iso", ".chd", ".ecm", ".img", ".pbp"):
    fail(f"O formato {ext} não é aceito. É preciso o .bin + .cue (veja o guia do disco no README).")

if ext == ".zip":
    try:
        z = zipfile.ZipFile(src)
    except zipfile.BadZipFile:
        fail("O .zip está corrompido ou não é um .zip de verdade. Copie-o de novo.")
    members = [m for m in z.infolist() if not m.is_dir()]
    wanted = [m for m in members if m.filename.lower().endswith((".cue", ".bin"))]
    if not any(m.filename.lower().endswith(".bin") for m in wanted):
        others = ", ".join(os.path.basename(m.filename) for m in members[:5]) or "nada"
        fail("O .zip não tem nenhum arquivo .bin dentro (encontrei: " + others + ").",
             "É preciso o jogo em .bin + .cue (veja o guia do disco no README).")
    for m in wanted:
        name = os.path.basename(m.filename)
        dest = os.path.join(disc_dir, name)
        if os.path.exists(dest) and os.path.getsize(dest) == m.file_size:
            say(f"já extraído: {name}"); continue
        say(f"extraindo {name} ...")
        with z.open(m) as fi, open(dest, "wb") as fo:
            shutil.copyfileobj(fi, fo, 1 << 20)
    cues = [os.path.basename(m.filename) for m in wanted if m.filename.lower().endswith(".cue")]
    bins = [os.path.basename(m.filename) for m in wanted if m.filename.lower().endswith(".bin")]
    src = os.path.join(disc_dir, cues[0] if cues else bins[0])
    ext = os.path.splitext(src)[1].lower()

if ext == ".bin":
    name = os.path.basename(src)
    if not same(src, os.path.join(disc_dir, name)):
        say(f"copiando {name} ..."); copy(src, os.path.join(disc_dir, name))
    cue = os.path.join(disc_dir, os.path.splitext(name)[0] + ".cue")
    if not os.path.exists(cue):
        say("criando o .cue que faltava"); write_cue(cue, name)
    print(cue); sys.exit(0)

if ext != ".cue":
    fail(f"Não sei usar o arquivo {os.path.basename(src)}. Informe um .zip, .cue ou .bin.")

src_dir = os.path.dirname(src)
text = open(src, encoding="utf-8", errors="replace").read()
files = re.findall(r'^\s*FILE\s+"([^"]+)"', text, re.M)
if not files:
    fail("O .cue não cita nenhum arquivo .bin (linha FILE). Ele parece estar danificado.")
missing = [f for f in files if not os.path.isfile(os.path.join(src_dir, f))]
cue_out = os.path.join(disc_dir, os.path.basename(src))
if missing:
    bins = [f for f in os.listdir(src_dir) if f.lower().endswith(".bin")]
    if len(files) == 1 and len(bins) == 1:
        # Caso comum: o .bin foi renomeado. O jogo tem uma trilha só, basta apontar para ele.
        say(f"o .cue cita '{files[0]}', mas o .bin se chama '{bins[0]}': corrigindo o .cue")
        if not same(os.path.join(src_dir, bins[0]), os.path.join(disc_dir, bins[0])):
            say(f"copiando {bins[0]} ...")
            copy(os.path.join(src_dir, bins[0]), os.path.join(disc_dir, bins[0]))
        write_cue(cue_out, bins[0])
        print(cue_out); sys.exit(0)
    fail(f"O .cue cita '{missing[0]}', mas esse arquivo não está na mesma pasta do .cue:",
         "    " + src_dir,
         "Deixe o .cue e o .bin juntos, na mesma pasta, e rode de novo.")
for f in files:
    if not same(os.path.join(src_dir, f), os.path.join(disc_dir, f)):
        say(f"copiando {f} ...")
        copy(os.path.join(src_dir, f), os.path.join(disc_dir, f))
if not same(src, cue_out):
    copy(src, cue_out)
print(cue_out)
EOF
)" || die "Não foi possível preparar o disco (motivo acima)."
ok "disco: $DISC"

# --- Framework -------------------------------------------------------------
step "[3/7] Baixando o framework e conferindo o disco (1 a 5 minutos, precisa de internet)"
CLI="$GAME/psxrecomp/psxrecomp_cli.py"
if [ -e "$ROOT/.git" ]; then
  # Desfaz os patches antes de atualizar: com eles aplicados, o git recusa trocar o
  # commit do submódulo depois de um 'git pull'. Eles são reaplicados logo abaixo.
  for sub in psxrecomp recomp-ui; do
    [ -e "$GAME/$sub/.git" ] || continue
    for p in "$GAME"/mods/patches/"$sub"-*.patch; do
      [ -f "$p" ] || continue
      if git -C "$GAME/$sub" apply --reverse --check "$p" 2>/dev/null; then
        git -C "$GAME/$sub" apply --reverse "$p"
      fi
    done
  done
  git -C "$ROOT" submodule update --init --recursive \
    || die "Não foi possível baixar os submódulos (psxrecomp e recomp-ui)." \
           "Confira a internet e rode de novo: bash setup.sh"
elif [ ! -f "$CLI" ]; then
  die "Esta pasta está incompleta: falta o framework (psxrecomp e recomp-ui)." \
      "O botão 'Code > Download ZIP' do GitHub não traz o framework. Baixe o pacote" \
      "completo (iss-deluxe-recomp.zip) em:" \
      "    https://github.com/issdrecomp/issdrecomp/releases/latest" \
      "ou use: git clone --recursive https://github.com/issdrecomp/issdrecomp.git iss-deluxe"
fi
[ -f "$CLI" ] || die "Framework ausente: $CLI" "Rode: git submodule update --init --recursive"
ok "psxrecomp e recomp-ui prontos"

# mods/patches/<submódulo>-*.patch é aplicado dentro de ISSDeluxeRecomp/<submódulo>
for sub in psxrecomp recomp-ui; do
  for p in "$GAME"/mods/patches/"$sub"-*.patch; do
    [ -f "$p" ] || continue
    if [ ! -e "$GAME/$sub/.git" ]; then
      # Pacote .zip (sem Git): os patches vêm aplicados e listados em .patches-applied.
      if grep -qxF "$(basename "$p")" "$GAME/$sub/.patches-applied" 2>/dev/null; then
        ok "patch já aplicado (pacote): $(basename "$p")"; continue
      fi
      die "O pacote não traz o patch $(basename "$p") aplicado ao $sub." \
          "Baixe o pacote de novo em https://github.com/issdrecomp/issdrecomp/releases/latest"
    fi
    if git -C "$GAME/$sub" apply --reverse --check "$p" 2>/dev/null; then
      ok "patch já aplicado: $(basename "$p")"
    elif git -C "$GAME/$sub" apply "$p"; then
      ok "patch aplicado: $(basename "$p")"
    else
      die "O patch $(basename "$p") não se aplica ao $sub." \
          "Rode 'git submodule update --init --recursive' e depois 'bash setup.sh' de novo."
    fi
  done
done

# Confere o disco antes das etapas demoradas (leva menos de 1 segundo).
cd "$GAME"
if ! "$PY" "$CLI" verify-disc --config game.toml --project-root . --disc "$DISC"; then
  # Tira de disc/ o que este setup acabou de copiar, para não reaproveitar um disco recusado.
  while IFS= read -r f; do rm -f "$f"; done < "$CRIADOS"; rm -f "$CRIADOS"
  die "Este disco não é a versão aceita (International Superstar Soccer Deluxe, PAL europeia, SLES-00511)." \
      "Versões americana/japonesa, .iso ou cópias com erro de leitura são recusadas." \
      "Veja \"Qual versão do jogo eu preciso?\" no README.md."
fi
rm -f "$CRIADOS"
ok "disco conferido: é a versão PAL SLES-00511"

# --- Gerar e compilar -------------------------------------------------------
step "[4/7] Traduzindo o jogo para código C (2 a 5 minutos)"
"$PY" "$CLI" generate --config game.toml --project-root . --disc "$DISC"
ok "código C gerado em ISSDeluxeRecomp/generated/"

if [ "$BUILD" = 1 ]; then
  step "[5/7] Compilando o jogo (15 a 40 minutos, a etapa mais longa)"
  echo "  Aparecem muitas mensagens técnicas e avisos (\"warning\"). Isso é normal."
  "$PY" "$CLI" rebuild --config game.toml --project-root . --build-dir build-release \
    --target psx-runtime --exe-basename ISSDeluxe_Recompiled --no-pgo
  [ -x "$EXE" ] || die "A compilação terminou, mas o executável não apareceu em:" "    $EXE"
  ok "executável criado"
else
  step "[5/7] Compilação pulada (--sem-compilar)"
fi

# --- ModKit -----------------------------------------------------------------
if [ "$MODKIT" = 1 ]; then
  step "[6/7] Extraindo os arquivos do disco para o ModKit (cerca de 1 minuto)"
  mkdir -p "$ROOT/modkit_data"
  "$PY" - "$ROOT/modkit_data/config.json" "$DISC" "$GAME/build-release" <<'EOF'
import json, sys
json.dump({"cue": sys.argv[2], "game_dir": sys.argv[3]}, open(sys.argv[1], "w", encoding="utf-8"), indent=2)
EOF
  (cd "$ROOT/modkit" && "$PY" -m issmodkit extrair)
  ok "arquivos extraídos em modkit_data/"
else
  step "[6/7] ModKit pulado (--sem-modkit)"
fi

# --- Atalho -----------------------------------------------------------------
step "[7/7] Criando os atalhos"
LAUNCHER="$ROOT/jogar.sh"
if [ "$BUILD" = 1 ]; then
  cat > "$LAUNCHER" <<EOF
#!/bin/sh
# Abre o ISS Deluxe Recomp. Criado pelo setup.sh.
cd "$GAME/build-release" && exec ./ISSDeluxe_Recompiled "\$@"
EOF
  chmod +x "$LAUNCHER"
  ok "atalho para o terminal: $LAUNCHER"
fi
if [ "$BUILD" = 1 ] && [ "$SHORTCUT" = 1 ] && [ "$OS" = Linux ]; then
  APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
  mkdir -p "$APPS"
  DESKTOP="$APPS/iss-deluxe-recomp.desktop"
  cat > "$DESKTOP" <<EOF
[Desktop Entry]
Type=Application
Name=ISS Deluxe Recomp
Comment=International Superstar Soccer Deluxe, port nativo para PC
Exec="$LAUNCHER"
Path=$GAME/build-release
Icon=$GAME/assets/icone/psxrecomp.png
Terminal=false
Categories=Game;SportsGame;
EOF
  chmod +x "$DESKTOP"
  if command -v update-desktop-database >/dev/null 2>&1; then update-desktop-database "$APPS" >/dev/null 2>&1 || true; fi
  ok "atalho no menu de aplicativos: \"ISS Deluxe Recomp\""
fi

ETAPA="fim"
printf '\n%s✅ Instalação concluída!%s\n\n' "$G$B" "$N"
if [ "$BUILD" = 1 ]; then
  echo "  Para jogar, escolha uma opção:"
  if [ "$SHORTCUT" = 1 ] && [ "$OS" = Linux ]; then
    echo "    • procure \"ISS Deluxe Recomp\" no menu de aplicativos;"
  fi
  echo "    • ou rode no terminal:  \"$LAUNCHER\""
  echo
  echo "  Executável:     $EXE"
  echo "  Memory cards:   $GAME/saves/"
fi
if [ "$MODKIT" = 1 ]; then echo "  ModKit:         bash \"$ROOT/modkit/modkit.sh\""; fi
echo "  Registro:       $LOG"
exit 0
