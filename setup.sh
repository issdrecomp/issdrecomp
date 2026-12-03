#!/usr/bin/env bash
# Prepara o ISS Deluxe Recompiled a partir do SEU disco (macOS/Linux).
# Mesmo fluxo do setup.ps1: copia o dump para disc/, submódulos + patches,
# gera o C (psxrecomp_cli generate), compila (rebuild) e extrai para o ModKit.
#
# Uso: ./setup.sh [caminho/do/jogo.cue] [--sem-compilar] [--sem-modkit]
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
GAME="$ROOT/ISSDeluxeRecomp"
DISC_DIR="$ROOT/disc"
DISC=""; BUILD=1; MODKIT=1
for a in "$@"; do
  case "$a" in
    --sem-compilar) BUILD=0 ;;
    --sem-modkit)   MODKIT=0 ;;
    *)              DISC="$a" ;;
  esac
done
step() { printf '\n==> %s\n' "$1"; }

PY="$(command -v python3 || command -v python || true)"
[ -n "$PY" ] || { echo "Python 3.11+ não encontrado" >&2; exit 1; }
"$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' \
  || { echo "É preciso Python 3.11 ou mais novo" >&2; exit 1; }

# 1. Disco
step "Localizando o disco"
if [ -z "$DISC" ]; then
  DISC="$(ls "$DISC_DIR"/*.cue 2>/dev/null | head -n1 || true)"
fi
[ -n "$DISC" ] && [ -f "$DISC" ] || { echo "Informe o .cue: ./setup.sh caminho/do/jogo.cue" >&2; exit 1; }
DISC="$(cd "$(dirname "$DISC")" && pwd)/$(basename "$DISC")"
mkdir -p "$DISC_DIR"
SRC_DIR="$(dirname "$DISC")"
if [ "$SRC_DIR" != "$(cd "$DISC_DIR" && pwd)" ]; then
  grep -E '^\s*FILE\s+"' "$DISC" | sed -E 's/^\s*FILE\s+"([^"]+)".*/\1/' | tr -d '\r' |
  while IFS= read -r b; do
    [ -f "$SRC_DIR/$b" ] || { echo "O .cue cita '$b', mas o arquivo não existe" >&2; exit 1; }
    echo "  copiando $b"; cp -f "$SRC_DIR/$b" "$DISC_DIR/"
  done
  cp -f "$DISC" "$DISC_DIR/"
  DISC="$DISC_DIR/$(basename "$DISC")"
fi
echo "  disco: $DISC"

# 2. Submódulos e patches
step "Preparando o framework (submódulos e patches)"
if [ -e "$ROOT/.git" ]; then git -C "$ROOT" submodule update --init --recursive; fi
CLI="$GAME/psxrecomp/psxrecomp_cli.py"
[ -f "$CLI" ] || { echo "Framework ausente: $CLI" >&2; exit 1; }
# mods/patches/<submódulo>-*.patch é aplicado dentro de ISSDeluxeRecomp/<submódulo>
for sub in psxrecomp recomp-ui; do
  for p in "$GAME"/mods/patches/"$sub"-*.patch; do
    [ -f "$p" ] || continue
    if git -C "$GAME/$sub" apply --reverse --check "$p" 2>/dev/null; then
      echo "  já aplicado: $(basename "$p")"
    else
      git -C "$GAME/$sub" apply "$p" && echo "  aplicado: $(basename "$p")"
    fi
  done
done

# 3 e 4. Gerar e compilar
cd "$GAME"
step "Gerando o código C do jogo (confere os hashes do disco)"
"$PY" "$CLI" generate --config game.toml --project-root . --disc "$DISC"
if [ "$BUILD" = 1 ]; then
  step "Compilando (pode levar vários minutos)"
  "$PY" "$CLI" rebuild --config game.toml --project-root . --build-dir build-release \
    --target psx-runtime --exe-basename ISSDeluxe_Recompiled --no-pgo
fi

# 5. ModKit
if [ "$MODKIT" = 1 ]; then
  step "Extraindo os arquivos do disco para o ModKit"
  mkdir -p "$ROOT/modkit_data"
  "$PY" - "$ROOT/modkit_data/config.json" "$DISC" "$GAME/build-release" <<'EOF'
import json, sys
json.dump({"cue": sys.argv[2], "game_dir": sys.argv[3]}, open(sys.argv[1], "w", encoding="utf-8"), indent=2)
EOF
  (cd "$ROOT/modkit" && "$PY" -m issmodkit extrair)
fi

step "Pronto"
[ "$BUILD" = 1 ] && echo "  Jogo:   $GAME/build-release/ISSDeluxe_Recompiled"
[ "$MODKIT" = 1 ] && echo "  ModKit: $ROOT/modkit/modkit.sh"
exit 0
