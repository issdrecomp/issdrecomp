#!/usr/bin/env bash
# Verifica se a máquina tem tudo que o psxrecomp precisa (macOS/Linux).
# Uso: scripts/check_env.sh
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
fail=0

ok()   { printf '  \033[32m✔\033[0m %s\n' "$*"; }
bad()  { printf '  \033[31m✘\033[0m %s\n' "$*"; fail=1; }
warn() { printf '  \033[33m!\033[0m %s\n' "$*"; }

# version_ge "3.11.2" "3.11"
version_ge() { [ "$(printf '%s\n%s\n' "$2" "$1" | sort -V | head -1)" = "$2" ]; }

echo "== Ferramentas"
if command -v git >/dev/null; then ok "git $(git --version | awk '{print $3}')"; else bad "git ausente"; fi

PY=""
for c in python3.13 python3.12 python3.11 python3; do
  if command -v "$c" >/dev/null; then
    v=$("$c" -c 'import sys;print("%d.%d.%d"%sys.version_info[:3])')
    if version_ge "$v" "3.11"; then PY="$c"; ok "$c $v (>= 3.11 exigido pelo psxrecomp_cli.py)"; break; fi
  fi
done
[ -n "$PY" ] || bad "Python >= 3.11 não encontrado (python3 atual: $(python3 --version 2>&1)). Ex.: brew install python@3.12"

if command -v cmake >/dev/null; then
  v=$(cmake --version | head -1 | awk '{print $3}')
  if version_ge "$v" "3.20"; then ok "cmake $v"; else bad "cmake $v < 3.20"; fi
else bad "cmake ausente (brew install cmake)"; fi

if command -v ninja >/dev/null; then ok "ninja $(ninja --version)"; else bad "ninja ausente (brew install ninja)"; fi
if command -v pkg-config >/dev/null; then ok "pkg-config"; else bad "pkg-config ausente (brew install pkg-config)"; fi

if command -v clang >/dev/null; then
  ok "$(clang --version | head -1)"
  if [ "$(uname)" = "Darwin" ]; then
    maj=$(clang --version | head -1 | sed -E 's/.*version ([0-9]+).*/\1/')
    [ "${maj:-0}" -ge 15 ] 2>/dev/null || warn "Apple clang $maj: o recompilador é C++20; se falhar, atualize o Xcode CLT ou use clang do Homebrew (brew install llvm)"
  fi
else bad "clang ausente (xcode-select --install)"; fi

command -v ccache >/dev/null && ok "ccache (opcional)" || warn "ccache ausente (opcional, acelera rebuilds)"
command -v sdl3-config >/dev/null || pkg-config --exists sdl3 2>/dev/null && ok "SDL3 do sistema" || warn "SDL3 não instalado — o CMake baixa o SDL 3.4.x automaticamente"

echo "== Framework"
if [ -f "$ROOT/vendor/psxrecomp/psxrecomp_cli.py" ]; then
  ok "vendor/psxrecomp @ $(git -C "$ROOT/vendor/psxrecomp" rev-parse --short HEAD)"
else bad "vendor/psxrecomp ausente — rode scripts/bootstrap.sh"; fi

echo "== Disco"
cues=$(find "$ROOT/disc" -maxdepth 2 -iname '*.cue' 2>/dev/null)
if [ -z "$cues" ]; then
  bad "nenhum .cue em disc/ — coloque o dump do seu ISS Deluxe (cue + bins)"
else
  echo "$cues" | while read -r c; do
    ok "$(basename "$c")"
    # confere se os .bin referenciados existem
    grep -i '^ *FILE' "$c" | sed -E 's/^ *FILE +"?([^"]+)"? +BINARY.*/\1/I' | while read -r b; do
      [ -f "$(dirname "$c")/$b" ] && ok "  └ $b" || bad "  └ faltando: $b"
    done
  done
fi

echo
if [ $fail -eq 0 ]; then echo "Tudo pronto. Próximo passo: scripts/new_port.sh"; else echo "Corrija os itens ✘ acima."; fi
exit $fail
