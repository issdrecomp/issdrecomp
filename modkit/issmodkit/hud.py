"""HUD personalizado: layout e arquivos do mod iss.hud-personalizada.

O plugin do port lê <pasta do jogo>/hud/layout.json e recarrega quando o arquivo
muda. Fontes ficam em hud/fontes/<id>.json + atlas PNG; imagens em qualquer
subpasta de hud/ (ex.: bandeiras/ALE.png). As fontes padrão (padrao,
padrao_negrito) e o layout de exemplo vêm embutidos no executável; o editor os
lê de ISSDeluxeRecomp/mods/src/hud.
"""
from __future__ import annotations

import json
import os
import re

from .workspace import REPO_ROOT, Workspace

BUILTIN_DIR = os.path.join(REPO_ROOT, "ISSDeluxeRecomp", "mods", "src", "hud")
BUILTIN_FONTS = ("padrao", "padrao_negrito")
ALLOWED_EXT = (".png", ".json")

# Mesma ordem e textos do plugin (iss_hud.c): ordem da tabela de vozes do jogo.
TEAMS = [
    ("ITA", "Itália"), ("HOL", "Holanda"), ("ING", "Inglaterra"), ("NOR", "Noruega"),
    ("ESP", "Espanha"), ("IRL", "Irlanda"), ("POR", "Portugal"), ("DIN", "Dinamarca"),
    ("ALE", "Alemanha"), ("FRA", "França"), ("BEL", "Bélgica"), ("SUE", "Suécia"),
    ("ROM", "Romênia"), ("BUL", "Bulgária"), ("RUS", "Rússia"), ("SUI", "Suíça"),
    ("GRE", "Grécia"), ("CRO", "Croácia"), ("AUT", "Áustria"), ("GAL", "País de Gales"),
    ("ESC", "Escócia"), ("IRN", "Irlanda do Norte"), ("TCH", "Rep. Tcheca"), ("POL", "Polônia"),
    ("JAP", "Japão"), ("COR", "Coreia do Sul"), ("TUR", "Turquia"), ("NIG", "Nigéria"),
    ("CAM", "Camarões"), ("MAR", "Marrocos"), ("BRA", "Brasil"), ("ARG", "Argentina"),
    ("COL", "Colômbia"), ("MEX", "México"), ("EUA", "EUA"), ("URU", "Uruguai"),
    ("WSS", "Combinado WSS"), ("ESA", "Combinado ESA"), ("ESB", "Combinado ESB"),
    ("ASS", "Combinado ASS"), ("AFS", "Combinado AFS"), ("SAS", "Combinado SAS"),
]


def hud_dir(ws: Workspace) -> str:
    gd = (ws.config.get("game_dir") or "").strip()
    if not gd or not os.path.isdir(gd):
        raise FileNotFoundError("Configure a pasta do executável do port (aba Início)")
    return os.path.join(gd, "hud")


def safe_rel(rel: str) -> str:
    rel = (rel or "").replace("\\", "/").strip("/")
    if not rel or ".." in rel.split("/") or ":" in rel or rel.startswith("/"):
        raise ValueError("caminho inválido")
    if not re.fullmatch(r"[A-Za-z0-9_\-./{} ]+", rel):
        raise ValueError("use só letras sem acento, números, espaço, _ - . / no nome do arquivo")
    if not rel.lower().endswith(ALLOWED_EXT):
        raise ValueError("só arquivos .png e .json")
    return rel


def _read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def state(ws: Workspace) -> dict:
    default = _read_json(os.path.join(BUILTIN_DIR, "layout_padrao.json"))
    fonts = {fid: _read_json(os.path.join(BUILTIN_DIR, fid + ".json")) for fid in BUILTIN_FONTS}
    layout = None
    images = []
    err = None
    try:
        d = hud_dir(ws)
    except FileNotFoundError as e:
        d, err = None, str(e)
    if d and os.path.isdir(d):
        lp = os.path.join(d, "layout.json")
        if os.path.exists(lp):
            try:
                layout = _read_json(lp)
            except ValueError as e:
                err = f"hud/layout.json inválido: {e}"
        fdir = os.path.join(d, "fontes")
        if os.path.isdir(fdir):
            for n in sorted(os.listdir(fdir)):
                if n.lower().endswith(".json"):
                    try:
                        fonts[n[:-5]] = _read_json(os.path.join(fdir, n))
                    except ValueError:
                        pass
        for root, _dirs, files in os.walk(d):
            rel_root = os.path.relpath(root, d).replace("\\", "/")
            if rel_root == "fontes" or rel_root.startswith("fontes/"):
                continue
            for n in files:
                if n.lower().endswith(".png"):
                    images.append(n if rel_root == "." else f"{rel_root}/{n}")
    return {
        "hud_dir": d, "layout": layout, "default": default, "fonts": fonts,
        "builtin_fonts": list(BUILTIN_FONTS), "images": sorted(images), "teams": TEAMS, "error": err,
    }


def _write_atomic(path: str, data: bytes):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


def save_layout(ws: Workspace, layout: dict) -> dict:
    if not isinstance(layout, dict) or not isinstance(layout.get("elementos"), list):
        raise ValueError("layout sem elementos")
    path = os.path.join(hud_dir(ws), "layout.json")
    _write_atomic(path, json.dumps(layout, ensure_ascii=False, indent=1).encode("utf-8"))
    return {"path": path}


def delete_layout(ws: Workspace) -> dict:
    path = os.path.join(hud_dir(ws), "layout.json")
    if os.path.exists(path):
        os.remove(path)
    return {"ok": True}


def put_file(ws: Workspace, rel: str, raw: bytes) -> dict:
    rel = safe_rel(rel)
    if rel.lower().endswith(".png") and not raw.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("o arquivo não é um PNG")
    if rel.lower().endswith(".json"):
        json.loads(raw.decode("utf-8"))
    if rel.lower() == "layout.json":
        raise ValueError("use Salvar no jogo para o layout")
    if len(raw) > 16 * 1024 * 1024:
        raise ValueError("arquivo grande demais (máx. 16 MB)")
    path = os.path.join(hud_dir(ws), *rel.split("/"))
    _write_atomic(path, raw)
    return {"path": rel, "size": len(raw)}


def get_file(ws: Workspace, rel: str) -> bytes:
    rel = safe_rel(rel)
    try:
        path = os.path.join(hud_dir(ws), *rel.split("/"))
        if os.path.isfile(path):
            with open(path, "rb") as f:
                return f.read()
    except FileNotFoundError:
        pass
    # fontes padrão: fontes/padrao.png -> mods/src/hud/padrao.png
    name = rel.split("/")[-1]
    if rel.startswith("fontes/") and name.rsplit(".", 1)[0] in BUILTIN_FONTS:
        with open(os.path.join(BUILTIN_DIR, name), "rb") as f:
            return f.read()
    raise FileNotFoundError(rel)
