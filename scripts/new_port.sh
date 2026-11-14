#!/usr/bin/env bash
# Cria o projeto do jogo (ISSDeluxeRecomp/) com o scaffold oficial do psxrecomp.
#
# Uso:
#   scripts/new_port.sh                 # só scaffold + probe do disco (rápido)
#   scripts/new_port.sh --generate      # + gera o C recompilado
#   scripts/new_port.sh --generate --enable-build   # + compila o executável
# Qualquer flag extra é repassada ao setup_project.sh (ex.: --players 4, --bios bios/SCPH1001.BIN).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SETUP="$ROOT/vendor/psxrecomp/tools/new_project_layout/setup_project.sh"
NAME="${PORT_NAME:-ISSDeluxeRecomp}"

[ -f "$SETUP" ] || { echo "Rode scripts/bootstrap.sh primeiro." >&2; exit 1; }

CUE="${DISC_CUE:-}"
if [ -z "$CUE" ]; then
  n=$(find "$ROOT/disc" -maxdepth 2 -iname '*.cue' | wc -l | tr -d ' ')
  [ "$n" = "1" ] || { echo "Esperado exatamente 1 .cue em disc/ (achei $n). Ou defina DISC_CUE=/caminho/jogo.cue" >&2; exit 1; }
  CUE=$(find "$ROOT/disc" -maxdepth 2 -iname '*.cue')
fi

# O scaffold escolhe o primeiro python3 do PATH; garante um >= 3.11 na frente.
for c in python3.13 python3.12 python3.11; do
  if command -v "$c" >/dev/null; then
    shim="$ROOT/vendor/.pyshim"; mkdir -p "$shim"; ln -sf "$(command -v "$c")" "$shim/python3"
    export PATH="$shim:$PATH"; break
  fi
done

# Defaults conservadores para a primeira rodada: sem netplay, sem GitHub, sem CI.
# Jogadores=2 (ISS suporta multitap; aumente depois com --players).
exec sh "$SETUP" \
  --disc "$CUE" \
  --dir "$ROOT" \
  --name "$NAME" \
  --github-repo "$NAME" \
  --players 2 \
  --enable-recomp-ui --enable-wizard \
  --no-netplay --no-ci --no-github --no-fetch-boxart \
  --publisher "Konami" \
  --yes \
  "$@"
