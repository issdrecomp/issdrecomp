"""Times novos e edições de seleção: entram no jogo pelo mod iss.times-novos.

Como funciona (detalhes em ISSDeluxeRecomp/mods/README.md, "Times novos"):

* O jogo só conhece 42 times (36 seleções + 6 combinados) e todas as tabelas
  dele têm esse tamanho. Um time novo não ganha um número novo: ele **ocupa a
  vaga de uma seleção** enquanto estiver escalado, e a seleção volta quando ele
  sai. A troca é feita dentro do jogo, na tela de escolha de times (SELECT sobre
  a bandeira), ou aqui, pelo campo "vaga inicial".
* Editar uma seleção original (aba Times, clicando nela) cria um registro
  "fixo": ele é o ocupante padrão da vaga da própria seleção e não pode ser
  levado para outra vaga. O que não for editado continua igual ao original
  (bandeira, foto, nome curto e letreiro originais).
* O plugin troca os dados da vaga na RAM (nomes, atributos, letreiro) e troca
  as imagens quando o jogo as envia para a VRAM (bandeira, paleta da bandeira,
  nome pequeno do placar, foto, cores do uniforme). Para reconhecer cada imagem
  original ele compara o conteúdo enviado, então precisa das imagens originais
  já decodificadas: este módulo as tira do **seu disco** e grava tudo em
  ``<pasta do port>/times/pack.bin``. Esse arquivo contém dados do jogo e não
  deve ser distribuído.

Formatos conferidos no SLES-00511 (21/11/2026):

* bandeira: PIC 24x80 4 bpp (4 quadros tremulando + 1 reto), entradas 8+d de
  OPEN/OPEN_2.DAT (d = posição na tela de escolha); a paleta fica à parte, em
  MODE/MODE_3.DAT entradas 11..13 (3 linhas de 16 paletas; índice por seleção
  na tabela CLUT_INDEX);
* nome pequeno (placar e tela de escolha): 32x8 px dentro da metade direita do
  atlas MODE/MODE_1.DAT entrada 18 (128x128, 4 bpp), posição em LABEL_UV;
* foto: 24 faixas PIC 96x3 de 16 bits em OPEN/OPEN_3..8.DAT, entrada 8+(d%6);
* letreiro grande: quadro de sprite montado com a fonte 8x16 da página 512
  (A-Z e ponto); o plugin monta o quadro a partir do texto;
* atributos: 7 bytes por jogador (tabela de ponteiros 0x80119D48);
* nomes: 9 bytes por jogador na RAM (0x801CB098), copiados do executável.
"""
from __future__ import annotations

import json
import math
import os
import re
import struct

from . import container, kits, pic, png, teams, tim
from .workspace import EXE_HEADER, EXE_LOAD, EXE_NAME, Workspace

NATIONAL = 36
PLAYERS = 20
PACK_MAGIC = b"ISSTIME5"
SLOTS = 42                       # 36 seleções + 6 combinados (página de times criados)
TF_FIXED, TF_KEEP_BANNER = 1, 2
MAX_ALT_KITS = 144
STAT_TABLE = 0x80119D48          # 42 ponteiros -> 20 x 7 bytes
BANNER_TABLE = 0x8011EFC4        # 42 ponteiros -> quadro do letreiro
ORDER_TABLE = 0x8011F114         # posição na tela de escolha -> seleção
FLAG_FILE = "OPEN/OPEN_2.DAT"
FLAG_ENTRY = 8
PHOTO_FILES = "OPEN/OPEN_%s.DAT"  # 3..8 = páginas de 6 seleções
CLUT_FILE = "MODE/MODE_3.DAT"
CLUT_ENTRIES = ("11", "12", "13")
ATLAS_FILE = "MODE/MODE_1.DAT"
ATLAS_ENTRY = "18"
FLAG_W, FLAG_H, FLAG_FRAMES = 24, 16, 5
FLAG_BYTES = (FLAG_W // 4) * 2 * FLAG_H * FLAG_FRAMES     # 960
STRIPS, STRIP_BYTES = 24, 96 * 3 * 2                      # 576
PHOTO_W, PHOTO_H = 96, 72
LABEL_W, LABEL_H = 32, 8
LABEL_BYTES = LABEL_W // 4 * 2 * LABEL_H                  # 128
ATLAS_BYTES = 128 // 4 * 2 * 128                          # 8192

# Medido na tela de escolha (21/11/2026), na ordem das seleções (ITA, HOL, ENG...).
# Índice da paleta da bandeira: VRAM x = 16*(i%16), y = 509 + i//16.
CLUT_INDEX = [6, 1, 13, 12, 19, 8, 28, 15, 3, 7, 9, 14, 10, 4, 2, 36, 30, 27, 5, 39, 24, 23,
              25, 22, 0, 32, 26, 11, 17, 21, 40, 20, 18, 16, 34, 29,
              # combinados (página ALLSTAR), medidos em 22/11/2026
              35, 33, 42, 41, 38, 37]
# Canto do nome pequeno no atlas de 256x128 (u, v); todos ficam na metade direita.
LABEL_UV = [(128, 0), (192, 8), (160, 40), (160, 16), (224, 32), (128, 8), (224, 56), (224, 16),
            (160, 8), (128, 16), (224, 0), (192, 16), (160, 0), (128, 48), (224, 8), (192, 64),
            (160, 64), (128, 72), (192, 56), (160, 32), (224, 64), (224, 48), (160, 56), (128, 64),
            (224, 40), (160, 24), (192, 48), (192, 0), (224, 24), (160, 48), (192, 32), (192, 40),
            (128, 32), (128, 24), (192, 24), (128, 56),
            (128, 40), (192, 72), (160, 80), (224, 72), (128, 80), (160, 72)]   # combinados

# Aparências (pele + cor do cabelo) por time: o bit 0x10 do 7º byte de cada
# jogador escolhe a 1ª ou a 2ª. Índices 1..6 da paleta do uniforme: 1 = cabelo,
# 2..6 = pele do mais escuro ao mais claro. Repetidos nas colunas de jogador de
# linha e de goleiro dos dois uniformes.
LOOK_COLS = {"1": (0, 3, 8, 11), "2": (1, 4, 9, 12)}
LOOK_IDX = range(1, 7)

POSITIONS = {1: "Goleiro", 2: "Defesa", 3: "Defesa", 4: "Meio-campo", 5: "Meio-campo",
             6: "Ataque", 7: "Ataque"}

# Fonte 3x7 do nome pequeno (mesmo desenho das originais: 3 px + 1 de espaço).
_F = {
    "A": ".#. #.# #.# ### #.# #.# #.#", "B": "##. #.# #.# ##. #.# #.# ##.",
    "C": ".## #.. #.. #.. #.. #.. .##", "D": "##. #.# #.# #.# #.# #.# ##.",
    "E": "### #.. #.. ##. #.. #.. ###", "F": "### #.. #.. ##. #.. #.. #..",
    "G": ".## #.. #.. #.# #.# #.# .##", "H": "#.# #.# #.# ### #.# #.# #.#",
    "I": "### .#. .#. .#. .#. .#. ###", "J": "..# ..# ..# ..# ..# #.# .#.",
    "K": "#.# #.# #.# ##. #.# #.# #.#", "L": "#.. #.. #.. #.. #.. #.. ###",
    "M": "#.# ### ### #.# #.# #.# #.#", "N": "#.# #.# ### ### ### #.# #.#",
    "O": ".#. #.# #.# #.# #.# #.# .#.", "P": "##. #.# #.# ##. #.. #.. #..",
    "Q": ".#. #.# #.# #.# #.# ### .##", "R": "##. #.# #.# ##. #.# #.# #.#",
    "S": ".## #.. #.. .#. ..# ..# ##.", "T": "### .#. .#. .#. .#. .#. .#.",
    "U": "#.# #.# #.# #.# #.# #.# ###", "V": "#.# #.# #.# #.# #.# #.# .#.",
    "W": "#.# #.# #.# #.# ### ### #.#", "X": "#.# #.# #.# .#. #.# #.# #.#",
    "Y": "#.# #.# #.# .#. .#. .#. .#.", "Z": "### ..# ..# .#. #.. #.. ###",
    "0": "### #.# #.# #.# #.# #.# ###", "1": ".#. ##. .#. .#. .#. .#. ###",
    "2": "##. ..# ..# .#. #.. #.. ###", "3": "##. ..# ..# .#. ..# ..# ##.",
    "4": "#.# #.# #.# ### ..# ..# ..#", "5": "### #.. #.. ##. ..# ..# ##.",
    "6": ".## #.. #.. ##. #.# #.# .#.", "7": "### ..# ..# .#. .#. .#. .#.",
    "8": ".#. #.# #.# .#. #.# #.# .#.", "9": ".#. #.# #.# .## ..# ..# ##.",
    ".": "... ... ... ... ... ... .#.", "-": "... ... ... ### ... ... ...",
    " ": "... ... ... ... ... ... ...",
}
FONT3 = {k: v.split() for k, v in _F.items()}
LABEL_BG = (8, 8, 7, 6, 5, 4, 3)   # degradê de fundo das originais, linha a linha
LABEL_FG = 0xE
BANNER_OK = "ABCDEFGHIJKLMNOPQRSTUVWXYZ. "


# ---- utilidades ---------------------------------------------------------------
def _off(addr: int) -> int:
    return addr - EXE_LOAD + EXE_HEADER


def ascii_upper(s: str) -> str:
    import unicodedata
    s = unicodedata.normalize("NFKD", s or "")
    return "".join(c for c in s if not unicodedata.combining(c)).upper()


def ascii_name(s: str, limit: int) -> str:
    import unicodedata
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = "".join(c if 32 <= ord(c) < 127 else "?" for c in s)
    return s[:limit]


def pack4(indices, w: int, h: int) -> bytes:
    """Índices 4 bpp -> palavras da VRAM (4 pixels por palavra, o 1º no nibble baixo)."""
    out = bytearray()
    for y in range(h):
        row = indices[y * w:(y + 1) * w]
        for x in range(0, w, 4):
            out += struct.pack("<H", row[x] | row[x + 1] << 4 | row[x + 2] << 8 | row[x + 3] << 12)
    return bytes(out)


def unpack4(data: bytes, w: int, h: int) -> list[int]:
    out = []
    words = struct.unpack(f"<{len(data) // 2}H", data)
    for wd in words[:w * h // 4]:
        out += [wd & 15, (wd >> 4) & 15, (wd >> 8) & 15, (wd >> 12) & 15]
    return out


def c15(r: int, g: int, b: int) -> int:
    c = (r >> 3) | (g >> 3) << 5 | (b >> 3) << 10
    return c or 0x0421          # 0 seria transparente


def c15_rgba(c: int):
    if c == 0:
        return (0, 0, 0, 0)
    r, g, b = c & 31, (c >> 5) & 31, (c >> 10) & 31
    return (r << 3 | r >> 2, g << 3 | g >> 2, b << 3 | b >> 2, 255)


def _resample(w: int, h: int, rgba: bytes, tw: int, th: int) -> list[tuple]:
    """Média por área (qualquer tamanho -> tw x th), com alfa."""
    out = []
    for ty in range(th):
        y0, y1 = ty * h / th, (ty + 1) * h / th
        ys = range(int(y0), max(int(math.ceil(y1)), int(y0) + 1))
        for tx in range(tw):
            x0, x1 = tx * w / tw, (tx + 1) * w / tw
            xs = range(int(x0), max(int(math.ceil(x1)), int(x0) + 1))
            acc = [0, 0, 0, 0]
            n = 0
            for y in ys:
                if y >= h:
                    continue
                for x in xs:
                    if x >= w:
                        continue
                    o = (y * w + x) * 4
                    a = rgba[o + 3]
                    acc[0] += rgba[o] * a
                    acc[1] += rgba[o + 1] * a
                    acc[2] += rgba[o + 2] * a
                    acc[3] += a
                    n += 1
            if not n or acc[3] == 0:
                out.append((0, 0, 0, 0))
            else:
                out.append((acc[0] // acc[3], acc[1] // acc[3], acc[2] // acc[3], acc[3] // n))
    return out


# ---- originais do disco --------------------------------------------------------
class Originals:
    """Tudo o que o plugin precisa das 36 seleções, já decodificado."""

    def __init__(self, ws: Workspace):
        exe = ws.read_original(EXE_NAME)
        self.exe = exe
        self.order = list(struct.unpack_from("<42H", exe, _off(ORDER_TABLE)))
        self.display = {t: d for d, t in enumerate(self.order)}
        self.stats = []
        for t in range(NATIONAL):
            p = struct.unpack_from("<I", exe, _off(STAT_TABLE) + 4 * t)[0]
            self.stats.append(exe[_off(p):_off(p) + PLAYERS * 7])
        self.banner_ptr = list(struct.unpack_from(f"<{SLOTS}I", exe, _off(BANNER_TABLE)))
        _, ptrs = teams.pointer_table(exe)
        self.names = []
        for t in range(NATIONAL):
            block = ptrs[t * PLAYERS:(t + 1) * PLAYERS]      # ordem da tabela do jogo
            self.names.append([exe[o:o + 12].split(b"\0")[0][:8] for o in block])
        kd = ws.read_original(kits.KIT_FILES[1])
        base = kits._table_base(kd)
        self.kits = [kd[base + t * 512:base + (t + 1) * 512] for t in range(SLOTS)]
        cd = ws.read_original(CLUT_FILE)
        self.clut_rows = [container.get(cd, e) for e in CLUT_ENTRIES]
        if any(len(r) != 512 for r in self.clut_rows):
            raise ValueError("MODE_3.DAT com formato inesperado")
        a = pic.decode(container.get(ws.read_original(ATLAS_FILE), ATLAS_ENTRY))
        if (a.width, a.height, a.depth) != (128, 128, 4):
            raise ValueError("atlas de nomes com formato inesperado")
        self.atlas = pack4(a.pixels, 128, 128)
        fd = ws.read_original(FLAG_FILE)
        fent = {p: b for p, _, b in container.entries(fd)}
        self.flags = []
        for t in range(NATIONAL):
            img = pic.decode(fent[str(FLAG_ENTRY + self.display[t])])
            if (img.width, img.height, img.depth) != (24, 80, 4):
                raise ValueError("bandeira com formato inesperado")
            self.flags.append(pack4(img.pixels, 24, 80))
        self.photos = [None] * NATIONAL
        for page in range(NATIONAL // 6):
            pd = ws.read_original(PHOTO_FILES % "345678"[page])
            pent = {p: b for p, _, b in container.entries(pd)}
            for j in range(6):
                t = self.order[page * 6 + j]
                strips = []
                for k in range(STRIPS):
                    img = pic.decode(pent[f"{8 + j}/{k}"])
                    if (img.width, img.height) != (96, 3) or img.depth < 15:
                        raise ValueError("foto com formato inesperado")
                    strips.append(struct.pack("<288H", *img.pixels))
                self.photos[t] = strips

    def flag_clut(self, t: int) -> bytes:
        i = CLUT_INDEX[t]
        return self.clut_rows[i // 16][(i % 16) * 32:(i % 16) * 32 + 32]

    def label(self, t: int) -> bytes:
        u, v = LABEL_UV[t]
        u -= 128
        out = bytearray()
        for y in range(LABEL_H):
            o = (v + y) * 64 + u // 2
            out += self.atlas[o:o + LABEL_W // 2]
        return bytes(out)


_ORIG: dict[str, Originals] = {}


def originals(ws: Workspace) -> Originals:
    o = _ORIG.get(ws.root)
    if o is None:
        o = _ORIG[ws.root] = Originals(ws)
    return o


# ---- armazenamento dos times ----------------------------------------------------
def store_dir(ws: Workspace) -> str:
    d = os.path.join(ws.root, "novos_times")
    os.makedirs(d, exist_ok=True)
    return d


def _team_dir(ws: Workspace, tid: str) -> str:
    if not re.fullmatch(r"[a-z0-9_]{1,20}", tid or ""):
        raise ValueError("identificador inválido")
    return os.path.join(store_dir(ws), tid)


def _default_team(ws: Workspace, tid: str, name: str, base: int) -> dict:
    o = originals(ws)
    base_kits = _kit_colors(o.kits[base])
    return {
        "id": tid, "nome": name, "letreiro": ascii_upper(name)[:8], "rotulo": ascii_upper(name)[:8],
        "base": base, "vaga": -1, "fixo": False,
        "jogadores": [{"nome": o.names[base][i].decode("ascii", "replace"),
                       "stats": o.stats[base][i * 7:i * 7 + 7].hex()} for i in range(PLAYERS)],
        "uniformes": {"1": base_kits[1], "2": base_kits[2]},
        "aparencias": _looks(o.kits[base]),
    }


def selection_id(team: int) -> str:
    return "sel_" + teams.TEAMS[team][0].lower()


def selection_default(ws: Workspace, team: int) -> dict:
    """Registro de edição de uma seleção, igual ao original (ainda não salvo)."""
    if not 0 <= team < NATIONAL:
        raise ValueError("seleção inválida")
    t = _default_team(ws, selection_id(team), teams.TEAMS[team][1], team)
    t.update(letreiro="", rotulo="", vaga=team, fixo=True)
    return t


def _looks(line: bytes) -> dict:
    out = {}
    for k, cols in LOOK_COLS.items():
        cl = struct.unpack_from("<16H", line, cols[2] * 32)
        out[k] = [kits.rgb15_to_hex(cl[i]) for i in LOOK_IDX]
    return out


def skin_presets(o: "Originals") -> dict:
    """Tons de pele e cores de cabelo que existem no jogo (para escolher no editor)."""
    ramps, hair = {}, {}
    for line in o.kits:
        for cols in LOOK_COLS.values():
            cl = struct.unpack_from("<16H", line, cols[2] * 32)
            r = tuple(kits.rgb15_to_hex(cl[i]) for i in range(2, 7))
            ramps[r] = ramps.get(r, 0) + 1
            h = kits.rgb15_to_hex(cl[1])
            hair[h] = hair.get(h, 0) + 1

    def lum(hx):
        return 0.3 * int(hx[1:3], 16) + 0.59 * int(hx[3:5], 16) + 0.11 * int(hx[5:7], 16)
    return {"pele": sorted((list(r) for r in ramps), key=lambda r: -lum(r[2])),
            "cabelo": sorted(hair, key=lum)}


def _kit_colors(line: bytes) -> dict:
    out = {}
    for tipo, (light, _dark) in kits.KIT_COLS.items():
        cl = struct.unpack_from("<16H", line, light * 32)
        out[tipo] = [kits.rgb15_to_hex(cl[i]) for i in kits.KIT_IDX]
    return out


def list_teams(ws: Workspace) -> list[dict]:
    out = []
    d = store_dir(ws)
    for n in sorted(os.listdir(d)):
        p = os.path.join(d, n, "team.json")
        if os.path.isfile(p):
            with open(p, encoding="utf-8") as f:
                t = json.load(f)
            t["tem_bandeira"] = os.path.isfile(os.path.join(d, n, "bandeira.png"))
            t["tem_foto"] = os.path.isfile(os.path.join(d, n, "foto.png"))
            out.append(t)
    return out


def get_team(ws: Workspace, tid: str) -> dict:
    with open(os.path.join(_team_dir(ws, tid), "team.json"), encoding="utf-8") as f:
        return json.load(f)


def _validate(ws: Workspace, t: dict) -> dict:
    o = originals(ws)
    fixed = bool(t.get("fixo"))
    base = int(t.get("base", 0))
    if not 0 <= base < NATIONAL:
        raise ValueError("seleção-modelo inválida")
    vaga = int(t.get("vaga", -1))
    if not -1 <= vaga < NATIONAL:
        raise ValueError("vaga inválida")
    if fixed:
        # edição de seleção: presa à própria vaga; vazio = letreiro/nome curto originais
        if t.get("id") != selection_id(base):
            raise ValueError("edição de seleção com identificador errado")
        vaga = base
        name = teams.TEAMS[base][1]
        banner = "".join(c for c in ascii_upper(t.get("letreiro") or "") if c in BANNER_OK).strip()[:8]
        label = "".join(c for c in ascii_upper(t.get("rotulo") or "") if c in FONT3).strip()[:8]
    else:
        if str(t.get("id", "")).startswith("sel_"):
            raise ValueError("identificador reservado para as seleções")
        name = (t.get("nome") or "").strip()[:31]
        if not name:
            raise ValueError("o time precisa de um nome")
        banner = "".join(c for c in ascii_upper(t.get("letreiro") or name) if c in BANNER_OK).strip()[:8]
        label = "".join(c for c in ascii_upper(t.get("rotulo") or name) if c in FONT3).strip()[:8]
        if not banner or not label:
            raise ValueError("letreiro e nome curto precisam de pelo menos uma letra (A-Z)")
    players = []
    src = t.get("jogadores") or []
    for i in range(PLAYERS):
        p = src[i] if i < len(src) else {}
        nm = ascii_name((p.get("nome") or "").strip(), 8) or o.names[base][i].decode("ascii", "replace")
        st = p.get("stats") or o.stats[base][i * 7:i * 7 + 7].hex()
        raw = bytes.fromhex(st)
        if len(raw) != 7:
            raise ValueError(f"atributos do jogador {i + 1} inválidos")
        players.append({"nome": nm, "stats": raw.hex()})
    unis = {}
    for tipo in ("1", "2"):
        cols = (t.get("uniformes") or {}).get(tipo) or _kit_colors(o.kits[base])[int(tipo)]
        if len(cols) != 8 or not all(re.fullmatch(r"#[0-9a-fA-F]{6}", c or "") for c in cols):
            raise ValueError("cada uniforme tem 8 cores no formato #rrggbb")
        unis[tipo] = [c.lower() for c in cols]
    looks = {}
    for k in LOOK_COLS:
        cols = (t.get("aparencias") or {}).get(k) or _looks(o.kits[base])[k]
        if len(cols) != 6 or not all(re.fullmatch(r"#[0-9a-fA-F]{6}", c or "") for c in cols):
            raise ValueError("cada aparência tem 6 cores (cabelo + 5 tons de pele)")
        looks[k] = [c.lower() for c in cols]
    return {"id": t["id"], "nome": name, "letreiro": banner, "rotulo": label, "base": base,
            "vaga": vaga, "fixo": fixed, "jogadores": players, "uniformes": unis, "aparencias": looks}


def create_team(ws: Workspace, name: str, base: int) -> dict:
    name = (name or "").strip()
    if not name:
        raise ValueError("dê um nome ao time")
    stem = re.sub(r"[^a-z0-9]+", "_", ascii_upper(name).lower()).strip("_")[:16] or "time"
    if stem.startswith("sel_"):
        stem = "t_" + stem[:14]
    tid, n = stem, 2
    while os.path.exists(os.path.join(store_dir(ws), tid)):
        tid = f"{stem}_{n}"[:20]
        n += 1
    t = _default_team(ws, tid, name, int(base))
    return save_team(ws, t)


def save_team(ws: Workspace, t: dict) -> dict:
    t = _validate(ws, t)
    d = _team_dir(ws, t["id"])
    os.makedirs(d, exist_ok=True)
    tmp = os.path.join(d, "team.json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(t, f, ensure_ascii=False, indent=1)
    os.replace(tmp, os.path.join(d, "team.json"))
    return t


def delete_team(ws: Workspace, tid: str) -> dict:
    import shutil
    d = _team_dir(ws, tid)
    if os.path.isdir(d):
        shutil.rmtree(d)
    return {"ok": True}


def put_image(ws: Workspace, tid: str, kind: str, raw: bytes) -> dict:
    if kind not in ("bandeira", "foto"):
        raise ValueError("tipo de imagem inválido")
    w, h, _ = png.read_rgba(raw)          # valida
    d = _team_dir(ws, tid)
    if not os.path.isdir(d):
        raise FileNotFoundError(tid)
    with open(os.path.join(d, kind + ".png"), "wb") as f:
        f.write(raw)
    return {"width": w, "height": h}


def delete_image(ws: Workspace, tid: str, kind: str) -> dict:
    p = os.path.join(_team_dir(ws, tid), kind + ".png")
    if kind in ("bandeira", "foto") and os.path.isfile(p):
        os.remove(p)
    return {"ok": True}


# ---- conversão para os formatos do jogo ------------------------------------------
def _flag_source(ws: Workspace, t: dict) -> list[tuple]:
    """24x16 RGBA: a imagem enviada ou, sem ela, faixas com as cores do uniforme 1."""
    p = os.path.join(_team_dir(ws, t["id"]), "bandeira.png")
    if os.path.isfile(p):
        with open(p, "rb") as f:
            w, h, rgba = png.read_rgba(f.read())
        px = _resample(w, h, rgba, FLAG_W, FLAG_H)
        return [(r, g, b, 255) if a >= 128 else (0, 0, 0, 255) for r, g, b, a in px]
    cols = t["uniformes"]["1"]

    def rgb(hx):
        return (int(hx[1:3], 16), int(hx[3:5], 16), int(hx[5:7], 16), 255)
    shirt, shorts = rgb(cols[2]), rgb(cols[5])
    return [shirt if x < 8 or x >= 16 else shorts for _y in range(FLAG_H) for x in range(FLAG_W)]


def flag_frames(src: list[tuple]) -> list[list[tuple]]:
    """4 quadros tremulando + 1 reto (ordem do jogo). Fora da bandeira = transparente."""
    frames = []
    for f in range(4):
        fr = [(0, 0, 0, 0)] * (FLAG_W * FLAG_H)
        for x in range(FLAG_W):
            ph = 2 * math.pi * (x / 14.0 - f / 4.0)
            amp = 1.6 * x / (FLAG_W - 1)                   # preso no mastro, solto na ponta
            dy = int(round(amp * math.sin(ph)))
            light = 1.0 + 0.22 * math.cos(ph) * (0.35 + 0.65 * x / (FLAG_W - 1))
            for y in range(FLAG_H):
                sy = y - dy
                if 0 <= sy < FLAG_H:
                    r, g, b, _a = src[sy * FLAG_W + x]
                    fr[y * FLAG_W + x] = (min(255, int(r * light)), min(255, int(g * light)),
                                          min(255, int(b * light)), 255)
        frames.append(fr)
    frames.append(list(src))
    return frames


def _has_image(ws: Workspace, t: dict, kind: str) -> bool:
    try:
        return os.path.isfile(os.path.join(_team_dir(ws, t["id"]), kind + ".png"))
    except ValueError:
        return False


def flag_data(ws: Workspace, t: dict) -> tuple[bytes, bytes]:
    """(960 bytes de pixels 4 bpp, 32 bytes de paleta). Índice 0 = transparente."""
    if t.get("fixo") and not _has_image(ws, t, "bandeira"):
        o = originals(ws)
        return o.flags[t["base"]], o.flag_clut(t["base"])
    frames = flag_frames(_flag_source(ws, t))
    allpx = [p for fr in frames for p in fr]
    pal = tim._quantize(allpx + [(0, 0, 0, 0)], 16)        # garante o índice transparente
    if pal[0][3] != 0:
        pal = [(0, 0, 0, 0)] + pal[:15]
    cache: dict = {}
    idx = []
    for p in allpx:
        k = cache.get(p)
        if k is None:
            k = cache[p] = tim._nearest(pal, *p)
        idx.append(k)
    clut = struct.pack("<16H", *[0 if a == 0 else c15(r, g, b) for r, g, b, a in pal])
    return pack4(idx, FLAG_W, FLAG_H * FLAG_FRAMES), clut


def label_data(text: str) -> bytes:
    """Nome pequeno 32x8 no estilo das originais (fundo em degradê, letras 3x7)."""
    text = text[:8]
    w = 4 * len(text) - 1
    x0 = max(1, (LABEL_W - w) // 2)
    grid = [[0] * LABEL_W for _ in range(LABEL_H)]
    lo, hi = max(0, x0 - 1), min(LABEL_W - 1, x0 + w)
    for y in range(7):
        for x in range(lo, hi + 1):
            grid[y][x] = LABEL_BG[y]
    for x in range(lo + 1, hi):
        grid[7][x] = 3
    for i, ch in enumerate(text):
        g = FONT3.get(ch, FONT3[" "])
        for y in range(7):
            for k in range(3):
                x = x0 + 4 * i + k
                if g[y][k] == "#" and x < LABEL_W:
                    grid[y][x] = LABEL_FG
    return pack4([v for row in grid for v in row], LABEL_W, LABEL_H)


def kit_line(o: Originals, t: dict) -> bytes:
    line = bytearray(o.kits[t["base"]])
    for tipo, cols in t["uniformes"].items():
        words = [kits.hex_to_rgb15(c) for c in cols]
        for col in kits.KIT_COLS[int(tipo)]:
            for k, i in enumerate(kits.KIT_IDX):
                struct.pack_into("<H", line, col * 32 + i * 2, words[k])
    # Aparências: só reescreve a que mudou (as colunas de goleiro/2º uniforme de
    # algumas seleções têm tons próprios, que ficam como estão).
    base_looks = _looks(o.kits[t["base"]])
    for k, cols in (t.get("aparencias") or {}).items():
        if k not in LOOK_COLS or [c.lower() for c in cols] == base_looks[k]:
            continue
        words = [kits.hex_to_rgb15(c) for c in cols]
        for col in LOOK_COLS[k]:
            for n, i in enumerate(LOOK_IDX):
                struct.pack_into("<H", line, col * 32 + i * 2, words[n])
    return bytes(line)


def label_bytes(o: Originals, t: dict) -> bytes:
    if t.get("fixo") and not t.get("rotulo"):
        return o.label(t["base"])
    return label_data(t["rotulo"])


def photo_data(ws: Workspace, o: Originals, t: dict) -> list[bytes]:
    """24 faixas de 96x3 (16 bits). Sem foto enviada: a original (edição de seleção)
    ou um painel com a bandeira e as cores (time novo)."""
    p = os.path.join(_team_dir(ws, t["id"]), "foto.png")
    if t.get("fixo") and not os.path.isfile(p):
        return list(o.photos[t["base"]])
    if os.path.isfile(p):
        with open(p, "rb") as f:
            w, h, rgba = png.read_rgba(f.read())
        px = _resample(w, h, rgba, PHOTO_W, PHOTO_H)
        words = [c15(r, g, b) if a >= 128 else 0x0421 for r, g, b, a in px]
    else:
        cols = t["uniformes"]["1"]

        def rgb(hx):
            return (int(hx[1:3], 16), int(hx[3:5], 16), int(hx[5:7], 16))
        shirt, shorts = rgb(cols[2]), rgb(cols[5])
        flag = _flag_source(ws, t)
        words = []
        for y in range(PHOTO_H):
            k = 0.55 + 0.45 * y / (PHOTO_H - 1)
            for x in range(PHOTO_W):
                fx, fy = (x - 12) // 3, (y - 12) // 3       # bandeira 3x no centro (72x48)
                if 0 <= fx < FLAG_W and 0 <= fy < FLAG_H and x >= 12 and y >= 12:
                    r, g, b, _a = flag[fy * FLAG_W + fx]
                elif x < 10 or x >= PHOTO_W - 10 or y < 10 or y >= 62:
                    base = shirt if (x // 6 + y // 6) % 2 == 0 else shorts
                    r, g, b = (int(c * k) for c in base)
                else:
                    r, g, b = 16, 16, 24
                words.append(c15(r, g, b))
    return [struct.pack("<288H", *words[k * 288:(k + 1) * 288]) for k in range(STRIPS)]


# ---- prévias --------------------------------------------------------------------
def _png_scaled(w: int, h: int, px: list[tuple], scale: int) -> bytes:
    out = bytearray()
    for y in range(h):
        line = bytearray()
        for x in range(w):
            line += bytes(px[y * w + x]) * scale
        out += bytes(line) * scale
    return png.write_rgba(w * scale, h * scale, bytes(out))


def _flag_strip(pix: bytes, clut: bytes, scale: int) -> bytes:
    """Os 5 quadros lado a lado: o reto primeiro, depois os 4 tremulando."""
    pal = [c15_rgba(c) for c in struct.unpack("<16H", clut)]
    idx = unpack4(pix, FLAG_W, FLAG_H * FLAG_FRAMES)
    px = []
    for y in range(FLAG_H):
        for f in (4, 0, 1, 2, 3):
            px += [pal[i] for i in idx[(f * FLAG_H + y) * FLAG_W:(f * FLAG_H + y + 1) * FLAG_W]]
    return _png_scaled(FLAG_W * 5, FLAG_H, px, scale)


def image_png(ws: Workspace, kind: str, tid: str | None = None, sel: int | None = None,
              scale: int = 0) -> bytes:
    """Prévia de um time novo / edição salva (tid) ou da seleção original (sel)."""
    o = originals(ws)
    if tid:
        t = get_team(ws, tid)
    elif sel is not None:
        t = selection_default(ws, int(sel))
    else:
        raise ValueError("time não informado")
    if kind == "bandeira":
        pix, clut = flag_data(ws, t)
        return _flag_strip(pix, clut, scale or 4)
    if kind == "rotulo":
        cl = struct.unpack_from("<16H", container.get(ws.read_original(FLAG_FILE), "4"), 0)
        pal = [c15_rgba(c) for c in cl]
        idx = unpack4(label_bytes(o, t), LABEL_W, LABEL_H)
        return _png_scaled(LABEL_W, LABEL_H, [pal[i] for i in idx], scale or 5)
    if kind == "foto":
        strips = photo_data(ws, o, t)
        words = [w for s in strips for w in struct.unpack("<288H", s)]
        return _png_scaled(PHOTO_W, PHOTO_H, [c15_rgba(w & 0x7FFF) for w in words], scale or 2)
    raise ValueError("prévia desconhecida")


def preview(ws: Workspace, tid: str, kind: str) -> bytes:
    o = originals(ws)
    t = get_team(ws, tid)
    if kind == "bandeira":
        pix, clut = flag_data(ws, t)
        pal = [c15_rgba(c) for c in struct.unpack("<16H", clut)]
        idx = unpack4(pix, FLAG_W, FLAG_H * FLAG_FRAMES)
        # os 5 quadros lado a lado
        px = []
        for y in range(FLAG_H):
            for f in (4, 0, 1, 2, 3):
                px += [pal[i] for i in idx[(f * FLAG_H + y) * FLAG_W:(f * FLAG_H + y + 1) * FLAG_W]]
        return _png_scaled(FLAG_W * 5, FLAG_H, px, 4)
    if kind == "rotulo":
        cl = struct.unpack_from("<16H", container.get(ws.read_original(FLAG_FILE), "4"), 0)
        pal = [c15_rgba(c) for c in cl]
        idx = unpack4(label_data(t["rotulo"]), LABEL_W, LABEL_H)
        return _png_scaled(LABEL_W, LABEL_H, [pal[i] for i in idx], 5)
    if kind == "foto":
        strips = photo_data(ws, o, t)
        words = [w for s in strips for w in struct.unpack("<288H", s)]
        return _png_scaled(PHOTO_W, PHOTO_H, [c15_rgba(w & 0x7FFF) for w in words], 2)
    raise ValueError("prévia desconhecida")


def original_flag_png(ws: Workspace, team: int) -> bytes:
    o = originals(ws)
    pal = [c15_rgba(c) for c in struct.unpack("<16H", o.flag_clut(team))]
    idx = unpack4(o.flags[team], FLAG_W, FLAG_H * FLAG_FRAMES)
    flat = idx[4 * FLAG_H * FLAG_W:]
    return _png_scaled(FLAG_W, FLAG_H, [pal[i] for i in flat], 3)


# ---- pacote para o plugin ----------------------------------------------------------
def game_times_dir(ws: Workspace) -> str:
    gd = (ws.config.get("game_dir") or "").strip()
    if not gd or not os.path.isdir(gd):
        raise FileNotFoundError("Configure a pasta do executável do port (aba Início)")
    return os.path.join(gd, "times")


def alt_kits(ws: Workspace, o: Originals) -> list[tuple[int, bytes]]:
    seen = set()
    out = []
    for m in ws.list_mods():
        for path in kits.KIT_FILES:
            if path not in m.get("files", []):
                continue
            data = ws.read_effective(m["folder"], path)
            try:
                base = kits._table_base(data)
            except (ValueError, struct.error):
                continue
            for t in range(SLOTS):
                line = data[base + t * 512:base + (t + 1) * 512]
                if len(line) == 512 and line != o.kits[t] and (t, line) not in seen:
                    seen.add((t, line))
                    out.append((t, line))
    return out[:MAX_ALT_KITS]


def build_pack(ws: Workspace) -> dict:
    """Grava <port>/times/pack.bin (lido pelo plugin iss.times ao iniciar o jogo)."""
    o = originals(ws)
    tl = [_validate(ws, t) for t in list_teams(ws)]
    out = bytearray()
    out += PACK_MAGIC
    out += struct.pack("<II", len(tl), SLOTS)
    out += bytes(CLUT_INDEX)
    out += bytes(u - 128 for u, _v in LABEL_UV)
    out += bytes(v for _u, v in LABEL_UV)
    out += struct.pack(f"<{SLOTS}I", *o.banner_ptr)
    for t in range(NATIONAL):
        out += o.stats[t]
    for t in range(SLOTS):
        out += o.kits[t]
    for r in o.clut_rows:
        out += r
    out += o.atlas
    for t in range(NATIONAL):
        out += o.flags[t]
    for t in range(NATIONAL):
        out += b"".join(o.photos[t])
    # Uniformes trocados por mods do ModKit (aba Uniformes): a linha de cores que
    # sai do disco deixa de ser a original, então o plugin também as reconhece.
    alt = alt_kits(ws, o)
    out += struct.pack("<I", len(alt))
    for team, line in alt:
        out += struct.pack("<I", team) + line
    # Times criados vão para a página de times criados (lugar dos combinados), na
    # ordem alfabética, repetidos pelo plugin até completar as 6 posições.
    tl.sort(key=lambda t: (not t["fixo"], t["nome"].lower()))
    for t in tl:
        vaga = t["vaga"] if t["fixo"] else -1
        flags = (TF_FIXED if t["fixo"] else 0) | (TF_KEEP_BANNER if t["fixo"] and not t["letreiro"] else 0)
        flag, clut = flag_data(ws, t)
        rec = bytearray()
        rec += t["id"].encode("ascii").ljust(24, b"\0")
        rec += ascii_name(t["nome"], 47).encode("ascii").ljust(48, b"\0")   # o aviso do jogo só tem ASCII
        rec += t["letreiro"].encode("ascii").ljust(12, b"\0")
        rec += struct.pack("<iiI", vaga, t["base"], flags)
        for p in t["jogadores"]:
            # o jogo centra os nomes com espaços à esquerda no campo de 8 letras
            nm = p["nome"].strip().encode("ascii", "replace")[:8]
            rec += (b" " * ((8 - len(nm)) // 2) + nm).ljust(9, b"\0")
        for p in t["jogadores"]:
            rec += bytes.fromhex(p["stats"])
        rec += kit_line(o, t)
        rec += clut
        rec += flag
        rec += label_bytes(o, t)
        rec += b"".join(photo_data(ws, o, t))
        out += rec
    d = game_times_dir(ws)
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, "pack.bin")
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(out)
    os.replace(tmp, path)
    return {"path": path, "teams": len(tl), "bytes": len(out),
            "novos": sum(not t["fixo"] for t in tl), "editadas": sum(t["fixo"] for t in tl),
            "nomes": [t["nome"] for t in tl]}


def times_state(ws: Workspace) -> dict:
    """Tudo o que a aba Times precisa para a lista de equipes."""
    base = state(ws)
    o = originals(ws)
    recs = base.pop("teams")
    edited = {t["base"]: t for t in recs if t.get("fixo")}
    novos = [t for t in recs if not t.get("fixo")]
    sel = []
    for t in range(NATIONAL):
        code, name = teams.TEAMS[t]
        e = edited.get(t)
        sel.append({"index": t, "code": code, "name": name, "pos": o.display.get(t, t),
                    "editada": bool(e), "id": e["id"] if e else None})
    base.update(
        selecoes=sorted(sel, key=lambda x: x["pos"]),
        novos=[{"id": t["id"], "nome": t["nome"], "base": t["base"], "vaga": t["vaga"],
                "rotulo": t["rotulo"], "tem_bandeira": t["tem_bandeira"], "tem_foto": t["tem_foto"]}
               for t in novos],
        combinados=[{"index": i, "code": c, "name": n} for i, (c, n) in enumerate(teams.TEAMS) if i >= NATIONAL],
        presets=skin_presets(o),
        aparencias_base=[_looks(k) for k in o.kits],
    )
    return base


def team_full(ws: Workspace, tid: str | None = None, sel: int | None = None) -> dict:
    """Registro completo para o editor: o salvo ou, para uma seleção sem edição, o original."""
    if tid:
        d = _team_dir(ws, tid)
        if not os.path.isfile(os.path.join(d, "team.json")):
            raise FileNotFoundError("time não encontrado")
        t = _validate(ws, get_team(ws, tid))
        saved = True
    else:
        sel = int(sel)
        p = os.path.join(store_dir(ws), selection_id(sel), "team.json")
        saved = os.path.isfile(p)
        t = _validate(ws, get_team(ws, selection_id(sel))) if saved else selection_default(ws, sel)
    t["salvo"] = saved
    t["tem_bandeira"] = _has_image(ws, t, "bandeira")
    t["tem_foto"] = _has_image(ws, t, "foto")
    return t


def state(ws: Workspace) -> dict:
    err = None
    pack = None
    try:
        p = os.path.join(game_times_dir(ws), "pack.bin")
        pack = {"path": p, "exists": os.path.isfile(p),
                "mtime": os.path.getmtime(p) if os.path.isfile(p) else None}
    except FileNotFoundError as e:
        err = str(e)
    o = originals(ws)
    return {
        "teams": list_teams(ws),
        "selecoes": [{"index": i, "code": c, "name": n} for i, (c, n) in enumerate(teams.TEAMS[:NATIONAL])],
        "posicoes": POSITIONS,
        "base_kits": [_kit_colors(k) for k in o.kits],
        "pack": pack, "error": err,
    }
