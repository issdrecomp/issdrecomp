"""Páginas de textura gravadas cruas (sem PIC/TIM) nos arquivos do disco.

Achadas olhando a VRAM numa partida (21/11/2026): o jogo copia o bloco do
arquivo direto para a VRAM. Cada página tem 256x256 texels de 4 bpp, guardada
linha a linha (64 palavras = 128 bytes por linha). A paleta de 16 cores fica no
executável. Uma página pode ter cópias em mais de um arquivo; a edição grava em
todas.

* "trave": trave e rede do gol (várias perspectivas prontas) e outras figuras.
  STAGE/A_PLAY2.DAT +0x18000 (partida) e STAGE/A_TOSS.DAT +0x8000 (cópia
  idêntica). VRAM (448,256), paleta em (224,485), lida de SLES_005.11 +0x1656A4.
"""
from __future__ import annotations

import struct

from . import png, tim
from .workspace import EXE_NAME, Workspace

PAGES = {
    "trave": {
        "name": "Trave e rede do gol",
        "copies": [("STAGE/A_PLAY2.DAT", 0x18000), ("STAGE/A_TOSS.DAT", 0x8000)],
        "clut": 0x1656A4,           # offset no SLES_005.11
        "w": 256, "h": 256,
    },
}
ROW = 128                           # bytes por linha (256 texels de 4 bits)
SIZE = ROW * 256


def entry_id(pid: str) -> str:
    return "raw:" + pid


def page_for(path: str, entry: str) -> dict | None:
    if not entry.startswith("raw:"):
        return None
    p = PAGES.get(entry[4:])
    if not p or p["copies"][0][0] != path.upper():
        raise ValueError("página desconhecida")
    return p


def entries_for(path: str) -> list[dict]:
    """Entradas desta página para a lista de imagens (só no 1º arquivo de cada página)."""
    return [{"entry": entry_id(k), "width": p["w"], "height": p["h"], "depth": 4, "label": p["name"]}
            for k, p in PAGES.items() if p["copies"][0][0] == path.upper()]


def _palette(ws: Workspace, mod: str | None, p: dict) -> list[tuple]:
    exe = ws.read_effective(mod, EXE_NAME)
    cl = struct.unpack_from("<16H", exe, p["clut"])
    out = []
    for c in cl:
        if c == 0:
            out.append((0, 0, 0, 0))
        else:
            r, g, b = c & 31, (c >> 5) & 31, (c >> 10) & 31
            out.append((r << 3 | r >> 2, g << 3 | g >> 2, b << 3 | b >> 2, 255))
    return out


def _block(ws: Workspace, mod: str | None, p: dict) -> bytes:
    path, off = p["copies"][0]
    return ws.read_effective(mod, path)[off:off + SIZE]


def _indices(block: bytes) -> list[int]:
    out = []
    for b in block:
        out += [b & 15, b >> 4]
    return out


def to_png(ws: Workspace, mod: str | None, p: dict) -> bytes:
    pal = _palette(ws, mod, p)
    return png.write_rgba(p["w"], p["h"], b"".join(bytes(pal[i]) for i in _indices(_block(ws, mod, p))))


def _new_palette(ws: Workspace, mod: str, p: dict, rgba: bytes) -> list[tuple]:
    """Paleta recalculada a partir da imagem (índice 0 = transparente), gravada no executável do mod."""
    px = [tuple(rgba[i:i + 4]) for i in range(0, len(rgba), 4)]
    px = [(0, 0, 0, 0) if c[3] < 128 else (c[0], c[1], c[2], 255) for c in px]
    q = [c for c in tim._quantize([c for c in px if c[3]] or [(0, 0, 0, 255)], 15) if c[3]]
    pal = list(dict.fromkeys(q))[:15]                       # sem cores repetidas
    pal = [(0, 0, 0, 0)] + pal + [(0, 0, 0, 255)] * (15 - len(pal))
    words = []
    for r, g, b, a in pal:
        c = (r >> 3) | (g >> 3) << 5 | (b >> 3) << 10
        words.append(0 if not a else (c or 0x0421))       # 0 = transparente no PS1
    exe = bytearray(ws.read_effective(mod, EXE_NAME))
    struct.pack_into("<16H", exe, p["clut"], *words)
    ws.write_mod_file(mod, EXE_NAME, bytes(exe))
    return _palette(ws, mod, p)


def import_png(ws: Workspace, mod: str, p: dict, raw: bytes, new_palette: bool = False) -> dict:
    """Converte o PNG para os 16 índices da paleta e grava em todas as cópias.
    new_palette: recalcula as 16 cores a partir da imagem (gravadas no SLES_005.11 do mod)."""
    w, h, rgba = png.read_rgba(raw)
    if (w, h) != (p["w"], p["h"]):
        raise ValueError(f"a imagem precisa ter {p['w']}x{p['h']} pixels (recebida {w}x{h})")
    pal = _new_palette(ws, mod, p, rgba) if new_palette else _palette(ws, mod, p)
    old = _indices(_block(ws, mod, p))
    transparent = next((i for i, c in enumerate(pal) if c[3] == 0), None)
    opaque = [(i, c) for i, c in enumerate(pal) if c[3] != 0]
    cache: dict = {}
    idx = []
    for n in range(w * h):
        px = tuple(rgba[n * 4:n * 4 + 4])
        o = old[n]
        # mesma cor de antes: mantém o índice (há cores repetidas na paleta)
        if (px[3] < 128 and pal[o][3] == 0) or (px[3] >= 128 and pal[o] == (px[0], px[1], px[2], 255)):
            idx.append(o)
            continue
        if px[3] < 128 and transparent is not None:
            idx.append(transparent)
            continue
        k = cache.get(px[:3])
        if k is None:
            k = cache[px[:3]] = opaque[tim._nearest([c for _, c in opaque], *px[:3], 255)][0]
        idx.append(k)
    block = bytes(idx[i] | idx[i + 1] << 4 for i in range(0, len(idx), 2))
    changed = False
    for path, off in p["copies"]:
        data = bytearray(ws.read_effective(mod, path))
        data[off:off + SIZE] = block
        changed |= ws.write_mod_file(mod, path, bytes(data))
    return {"changed": changed, "size": SIZE, "original_size": SIZE,
            "files": [c[0] for c in p["copies"]]}


def revert(ws: Workspace, mod: str, p: dict):
    exe = bytearray(ws.read_effective(mod, EXE_NAME))
    o = ws.read_original(EXE_NAME)
    exe[p["clut"]:p["clut"] + 32] = o[p["clut"]:p["clut"] + 32]
    ws.write_mod_file(mod, EXE_NAME, bytes(exe))
    for path, off in p["copies"]:
        orig = ws.read_original(path)
        data = bytearray(ws.read_effective(mod, path))
        data[off:off + SIZE] = orig[off:off + SIZE]
        ws.write_mod_file(mod, path, bytes(data))


def edited(ws: Workspace, mod: str | None, p: dict) -> bool:
    if not mod:
        return False
    path, off = p["copies"][0]
    exe, o = ws.read_effective(mod, EXE_NAME), ws.read_original(EXE_NAME)
    return (ws.read_effective(mod, path)[off:off + SIZE] != ws.read_original(path)[off:off + SIZE]
            or exe[p["clut"]:p["clut"] + 32] != o[p["clut"]:p["clut"] + 32])
