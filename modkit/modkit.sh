#!/bin/sh
# Abre o ISS ModKit no navegador (macOS/Linux). Requer Python 3.11+.
cd "$(dirname "$0")" && exec python3 -m issmodkit "$@"
