#!/usr/bin/env bash
# Clona (ou atualiza) o framework psxrecomp em vendor/psxrecomp.
# Esta cópia serve só para rodar o scaffold e consultar docs; o projeto do jogo
# recebe o seu próprio submódulo psxrecomp fixado num commit.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEST="$ROOT/vendor/psxrecomp"
URL="${PSXRECOMP_URL:-https://github.com/RetroPortingToolKit/psxrecomp.git}"

if [ -d "$DEST/.git" ]; then
  echo "Atualizando $DEST"
  git -C "$DEST" pull --ff-only
  git -C "$DEST" submodule update --init --recursive
else
  mkdir -p "$ROOT/vendor"
  git clone --recurse-submodules "$URL" "$DEST"
fi
echo "psxrecomp @ $(git -C "$DEST" rev-parse --short HEAD)"
