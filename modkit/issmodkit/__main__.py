"""ISS ModKit — editor de mods do International Superstar Soccer Deluxe (port psxrecomp).

Uso:
  py -m issmodkit                  abre a interface no navegador
  py -m issmodkit extrair          extrai o disco para modkit_data/original
  py -m issmodkit construir <mod>  gera o .psxmod e instala no port
"""
from __future__ import annotations

import argparse
import json
import sys

from . import builder
from .server import serve
from .workspace import DEFAULT_DATA, Workspace


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="issmodkit", description="ISS Deluxe ModKit")
    ap.add_argument("--dados", default=DEFAULT_DATA, help="pasta de trabalho (padrão: modkit_data)")
    ap.add_argument("--porta", type=int, default=8765)
    ap.add_argument("--sem-navegador", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("extrair")
    b = sub.add_parser("construir")
    b.add_argument("mod")
    b.add_argument("--sem-instalar", action="store_true")
    a = ap.parse_args(argv)
    ws = Workspace(a.dados)
    if a.cmd == "extrair":
        idx = ws.extract(lambda i, n, p: print(f"\r{i + 1}/{n} {p:<40}", end=""))
        print(f"\n{len(idx['files'])} arquivos. Disco conhecido: {idx['known_disc']}")
    elif a.cmd == "construir":
        rep = builder.build(ws, a.mod, install=not a.sem_instalar)
        print(json.dumps(rep.to_json(), indent=1, ensure_ascii=False))
        sys.exit(0 if rep.ok() else 1)
    else:
        serve(ws, a.porta, not a.sem_navegador)


if __name__ == "__main__":
    main()
