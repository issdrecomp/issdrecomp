"""Uniformes: cores por seleção, sprites dos jogadores e molde de pintura.

Verificado no disco PAL (SLES-00511) e na VRAM de uma partida:

* Cores: ``COIN/COIN_K.DAT`` e ``OPEN/SMAE_B.DAT`` (idênticos; o jogo monta o
  nome em tempo de execução) são contêineres .DAT de 8 entradas. As entradas
  4..7 (8 KB cada, contíguas) formam uma tabela com uma linha de CLUT por
  seleção (512 bytes = 16 paletas de 16 cores), na ordem do elenco (ITA, HOL,
  ENG...). Na partida a linha do time da esquerda vai para a VRAM y=488 e a do
  outro para y=489. Colunas 8/9 = uniforme 1 (pele clara/escura), 11/12 =
  uniforme 2; 0/1/3/4 = cabeça. Índices: 7-9 camisa (escuro, médio, claro),
  10-12 calção, 13-14 meião (escuro, claro), 15 contorno/sombra.
* Sprites: ``STAGE/A_PLAY0..2.DAT`` são folhas 4 bpp lineares de 256 px de
  largura, concatenadas em "páginas" de 256x256 (as páginas 0-7 ficam na VRAM em
  x=512.., tpage 8..15). Os quadros são definidos no executável (região
  0x80160000..0x80178000): ``N`` + N partes ``flags, dx, dy, tile_lo[, tile_hi]``
  (flags bit 5: parte curta de 4 bytes que herda o byte alto do tile anterior;
  bit 4: 16x16, senão 8x8; bits 6/7: espelha y/x; bits 0-3: coluna da CLUT).
  Tile no estilo SNES: 16 caracteres 8x8 por linha, bit 8 = u+128, bit 9 =
  v+128, tile>>10 = página. Tiles >= 0x6000 são peças dinâmicas (cabelo extra,
  números) e não entram aqui. Montador: 0x8001A540.
* Direções: tabelas de 8 ponteiros com o padrão A,B,C,B,A,D,E,D (as metades
  são espelhadas pelo jogo): C = de frente, E = de costas, A = perfil,
  B/D = três quartos.
"""
from __future__ import annotations

import base64
import struct
import threading

from .teams import TEAMS
from .xxh3 import hex16
from .workspace import EXE_HEADER, EXE_LOAD, EXE_NAME, Workspace

KIT_FILES = ("COIN/COIN_K.DAT", "OPEN/SMAE_B.DAT")
SHEET_FILES = ("STAGE/A_PLAY0.DAT", "STAGE/A_PLAY1.DAT", "STAGE/A_PLAY2.DAT")
ROW_BYTES = 512
KIT_COLS = {1: (8, 9), 2: (11, 12)}  # tipo -> colunas (pele clara, pele escura)
KIT_IDX = range(7, 15)                # 8 cores: camisa x3, calção x3, meião x2
N_TEAMS = 42
FRAME_LO, FRAME_HI = 0x80160000, 0x80178000
ANIM_LO, ANIM_HI = 0x80120000, 0x80128000

SHIRT, SHORTS, SOCKS = {7, 8, 9}, {10, 11, 12}, {13, 14}
SHADE = {7: 0, 8: 1, 9: 2, 10: 0, 11: 1, 12: 2, 13: 0, 14: 2}
# proporção média dos tons do jogo em relação ao tom claro (medida nas 42 linhas)
SHADE_FACTORS = {"camisa": (0.65, 0.86, 1.0), "calcao": (0.65, 0.86, 1.0), "meiao": (0.67, 1.0, 1.0)}

# ---- molde (tamanho real no jogo, medido nos quadros) ------------------------
# Uma vista (frente ou costas) tem 14x29 px: camisa 14x12 com mangas, calção 10x7
# e dois meiões 4x8. Na tela a camisa tem ~10 px de tronco + mangas, o calção
# ~9x6 e cada meião ~4x7.
TPL_W, TPL_H = 14, 29
PARTS = {
    "camisa": (0, 0, 14, 12),
    "calcao": (2, 13, 10, 7),
    "meiao_e": (2, 21, 4, 8),
    "meiao_d": (8, 21, 4, 8),
}
PART_CODE = {"camisa": 1, "calcao": 2, "meiao_e": 3, "meiao_d": 4}


def _mask() -> list[list[int]]:
    m = [[0] * TPL_W for _ in range(TPL_H)]
    for y in range(12):
        for x in range(14):
            if y == 0:
                inside = 2 <= x <= 11 and x not in (6, 7)   # ombros e gola
            elif y == 1:
                inside = 1 <= x <= 12
            elif y <= 4:
                inside = True                              # mangas
            else:
                inside = 2 <= x <= 11                      # tronco
            if inside:
                m[y][x] = 1
    for y in range(13, 20):
        for x in range(2, 12):
            if not (y >= 18 and x in (6, 7)):  # vão entre as pernas
                m[y][x] = 2
    for y in range(21, 29):
        for x in range(2, 6):
            m[y][x] = 3
        for x in range(8, 12):
            m[y][x] = 4
    return m


MASK = _mask()


def template_info() -> dict:
    return {"w": TPL_W, "h": TPL_H, "mask": ["".join(str(v) for v in r) for r in MASK],
            "parts": {k: list(v) for k, v in PARTS.items()}, "shade": SHADE_FACTORS}


# ---- cores --------------------------------------------------------------------
def _table_base(data: bytes) -> int:
    n = struct.unpack_from("<I", data, 0)[0]
    if n != 8:
        raise ValueError("tabela de uniformes com formato inesperado")
    return struct.unpack_from("<I", data, 4 + 4 * 4)[0]


def _clut(data: bytes, team: int, col: int) -> list[int]:
    return list(struct.unpack_from("<16H", data, _table_base(data) + team * ROW_BYTES + col * 32))


def rgb15_to_hex(c: int) -> str:
    r, g, b = c & 31, (c >> 5) & 31, (c >> 10) & 31
    return "#%02x%02x%02x" % (r << 3 | r >> 2, g << 3 | g >> 2, b << 3 | b >> 2)


def hex_to_rgb15(h: str) -> int:
    h = h.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    c = (r >> 3) | (g >> 3) << 5 | (b >> 3) << 10
    return c or 0x8000  # preto opaco (0 seria transparente)


def kits(ws: Workspace, mod: str | None) -> list[dict]:
    data = ws.read_effective(mod, KIT_FILES[0])
    orig = ws.read_original(KIT_FILES[0])
    out = []
    for t, (code, name) in enumerate(TEAMS[:N_TEAMS]):
        team = {"index": t, "code": code, "name": name, "kits": {}, "skin": {}}
        for tipo, (light, dark) in KIT_COLS.items():
            cl = _clut(data, t, light)
            team["kits"][tipo] = [rgb15_to_hex(cl[i]) for i in KIT_IDX]
            # CLUT inteira das duas variações de pele (cabelo, pele e contorno vêm daqui)
            team["skin"][tipo] = [[rgb15_to_hex(c) if c else None for c in _clut(data, t, col)]
                                  for col in (light, dark)]
            team.setdefault("edited", {})[tipo] = cl != _clut(orig, t, light)
        out.append(team)
    return out


def save_kit(ws: Workspace, mod: str, team: int, tipo: int, colors: list[str], design=None) -> dict:
    if not 0 <= team < N_TEAMS or tipo not in KIT_COLS:
        raise ValueError("slot inválido")
    if len(colors) != 8:
        raise ValueError("são 8 cores: camisa x3, calção x3, meião x2")
    words = [hex_to_rgb15(c) for c in colors]
    changed = False
    for path in KIT_FILES:
        data = bytearray(ws.read_effective(mod, path))
        base = _table_base(data) + team * ROW_BYTES
        for col in KIT_COLS[tipo]:
            for k, i in enumerate(KIT_IDX):
                struct.pack_into("<H", data, base + col * 32 + i * 2, words[k])
        changed |= ws.write_mod_file(mod, path, bytes(data))
    code = TEAMS[team][0]
    if design is not None:
        designs = ws.editor_json(mod, "uniformes.json", {}) or {}
        designs[f"{code}_{tipo}"] = dict(design, team=team, tipo=tipo, colors=colors)
        ws.save_editor_json(mod, "uniformes.json", designs)
    return {"changed": changed, "slot": f"{TEAMS[team][1]} — uniforme {tipo}"}


def revert_kit(ws: Workspace, mod: str, team: int, tipo: int) -> dict:
    orig = ws.read_original(KIT_FILES[0])
    colors = [rgb15_to_hex(_clut(orig, team, KIT_COLS[tipo][0])[i]) for i in KIT_IDX]
    for path in KIT_FILES:
        data = bytearray(ws.read_effective(mod, path))
        o = ws.read_original(path)
        base = _table_base(data) + team * ROW_BYTES
        for col in KIT_COLS[tipo]:
            a = base + col * 32
            data[a:a + 32] = o[a:a + 32]
        ws.write_mod_file(mod, path, bytes(data))
    designs = ws.editor_json(mod, "uniformes.json", {}) or {}
    if designs.pop(f"{TEAMS[team][0]}_{tipo}", None) is not None:
        ws.save_editor_json(mod, "uniformes.json", designs)
    return {"colors": colors}


def designs(ws: Workspace, mod: str | None) -> dict:
    return (ws.editor_json(mod, "uniformes.json", {}) or {}) if mod else {}


# ---- quadros dos jogadores -------------------------------------------------------
def _exe_off(addr: int) -> int:
    return addr - EXE_LOAD + EXE_HEADER


def parse_frame(exe: bytes, addr: int):
    o = _exe_off(addr)
    if not 0 <= o < len(exe):
        return None
    n = exe[o]
    o += 1
    if not 1 <= n <= 24:
        return None
    parts, hi = [], 0
    for _ in range(n):
        if o + 4 > len(exe):
            return None
        f = exe[o]
        dx, dy = struct.unpack_from("bb", exe, o + 1)
        if f & 0x20:
            tile = exe[o + 3] + hi
            o += 4
        else:
            tile = exe[o + 3] | exe[o + 4] << 8
            hi = exe[o + 4] << 8
            o += 5
        parts.append((f, dx, dy, tile))
    return parts


def _pointers(exe: bytes, lo: int, hi: int) -> dict[int, list[int]]:
    out: dict[int, list[int]] = {}
    words = struct.unpack_from(f"<{(len(exe) - EXE_HEADER) // 4}I", exe, EXE_HEADER)
    for k, v in enumerate(words):
        if lo <= v < hi:
            out.setdefault(v, []).append(EXE_LOAD + 4 * k)
    return out


def _views(exe: bytes, frames: set[int]) -> dict[int, str]:
    """Rótulo de direção de cada quadro, pelas tabelas de 8 direções."""
    words = struct.unpack_from(f"<{(len(exe) - EXE_HEADER) // 4}I", exe, EXE_HEADER)

    def word_at(a):
        k = (a - EXE_LOAD) // 4
        return words[k] if 0 <= k < len(words) else 0

    starts, groups = set(), []
    for k in range(len(words) - 8):
        g = words[k:k + 8]
        if not all(ANIM_LO <= v < ANIM_HI for v in g):
            continue
        a, b, c, b2, a2, d, e, d2 = g
        if b == b2 and a == a2 and d == d2 and len({a, b, c, d, e}) == 5:
            groups.append((a, b, c, d, e))
            starts.update(g)
    label, seqs = {}, []
    for a, b, c, d, e in groups:
        for start, name in ((c, "frente"), (e, "costas"), (a, "lado"), (b, "tres_frente"), (d, "tres_costas")):
            p, seq = start, []
            while True:
                v = word_at(p)
                if v not in frames:
                    break
                label.setdefault(v, name)
                seq.append(v)
                p += 4
                if p in starts:
                    break
            seqs.append((name, seq))
    # Tabelas sem espelhamento: blocos de 8 ponteiros (um por direção, mesma ordem:
    # 0 direita, 1 baixo-direita, 2 baixo = de frente, ..., 6 cima = de costas).
    # Conferido: concordam com os rótulos acima e a fração de cabelo na cabeça bate.
    direction = ("lado", "tres_frente", "frente", "tres_frente", "lado", "tres_costas", "costas", "tres_costas")
    all_starts = {v for v in words if ANIM_LO <= v < ANIM_HI}
    k = 0
    while k < len(words):
        if not ANIM_LO <= words[k] < ANIM_HI:
            k += 1
            continue
        j = k
        while j < len(words) and ANIM_LO <= words[j] < ANIM_HI:
            j += 1
        run = words[k:j]
        if len(run) % 8 == 0:
            for g in range(0, len(run), 8):
                grp = run[g:g + 8]
                if not all(word_at(s) in frames for s in grp):
                    continue
                for d, s in enumerate(grp):
                    p = s
                    while word_at(p) in frames:
                        label.setdefault(word_at(p), direction[d])
                        p += 4
                        if p in all_starts:
                            break
        k = j
    return label, seqs


class Sprites:
    """Folhas + quadros, decodificados uma vez (são do disco original)."""

    def __init__(self, ws: Workspace):
        sheet = b"".join(ws.read_original(p) for p in SHEET_FILES)
        self.sheet = sheet
        self.rows = len(sheet) // 128
        self.px = bytearray(len(sheet) * 2)
        for i, b in enumerate(sheet):
            self.px[2 * i] = b & 15
            self.px[2 * i + 1] = b >> 4
        exe = ws.read_original(EXE_NAME)
        frames = {}
        for a in sorted(_pointers(exe, FRAME_LO, FRAME_HI)):
            p = parse_frame(exe, a)
            if not p or not all(-64 <= dx < 64 and -96 <= dy < 64 for _, dx, dy, _ in p):
                continue
            if not any(f & 15 == 8 and tile < 0x6000 for f, _, _, tile in p):
                continue  # só quadros com corpo de jogador
            frames[a] = p
        self.frames = frames
        self.views, self.seqs = _views(exe, set(frames))

    @staticmethod
    def where(tile: int, x: int, y: int) -> tuple[int, int, int]:
        """(página, u, v) na folha."""
        page, t = tile >> 10, tile & 0x3FF
        return page, (t & 15) * 8 + ((t & 0x100) >> 1) + x, ((t & 0xF0) >> 1) + ((t & 0x200) >> 2) + y

    def pixel(self, tile: int, x: int, y: int) -> int:
        page, u, v = self.where(tile, x, y)
        row = page * 256 + v
        return self.px[row * 256 + u] if row < self.rows else 0

    def compose(self, parts, src: dict | None = None):
        """Índices do corpo (só peças da coluna 8 = uniforme) num dicionário (x,y)->idx.
        Com ``src``, anota de que pixel da folha veio cada pixel do quadro."""
        img = {}
        for f, dx, dy, tile in reversed(parts):  # a 1a peça fica por cima
            if tile >= 0x6000 or f & 15 != 8:
                continue
            size = 16 if f & 0x10 else 8
            fx, fy = f & 0x80, f & 0x40
            for y in range(size):
                for x in range(size):
                    sx, sy = size - 1 - x if fx else x, size - 1 - y if fy else y
                    i = self.pixel(tile, sx, sy)
                    if i:
                        img[(dx + x, dy + y)] = i
                        if src is not None:
                            src[(dx + x, dy + y)] = self.where(tile, sx, sy)
        return img


def _components(pts: set) -> list[set]:
    comps, seen = [], set()
    for p in pts:
        if p in seen:
            continue
        stack, comp = [p], set()
        seen.add(p)
        while stack:
            x, y = stack.pop()
            comp.add((x, y))
            for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if q in pts and q not in seen:
                    seen.add(q)
                    stack.append(q)
        comps.append(comp)
    return comps


def _bbox(pts):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1


def _nearest_in_part(part: str, tx: int, ty: int) -> tuple[int, int]:
    code = PART_CODE[part]
    if MASK[ty][tx] == code:
        return tx, ty
    best = None
    for y in range(TPL_H):
        for x in range(TPL_W):
            if MASK[y][x] == code:
                d = (x - tx) ** 2 + (y - ty) ** 2
                if best is None or d < best[0]:
                    best = (d, x, y)
    return best[1], best[2]


_NEAR: dict = {}


def _to_template(part: str, fx: float, fy: float) -> tuple[int, int]:
    x0, y0, w, h = PARTS[part]
    tx = x0 + min(w - 1, max(0, int(fx * w)))
    ty = y0 + min(h - 1, max(0, int(fy * h)))
    key = (part, tx, ty)
    if key not in _NEAR:
        _NEAR[key] = _nearest_in_part(part, tx, ty)
    return _NEAR[key]


def view_features(img: dict):
    """Cabelo x rosto na cabeça e formato da camisa: separam frente, lado e costas."""
    shirt = [p for p, i in img.items() if i in SHIRT]
    if not shirt:
        return None
    x0, y0, w, h = _bbox(shirt)
    head = {p: i for p, i in img.items() if p[1] < y0 + 2 and 1 <= i <= 6}
    if not head:
        return None
    _, hy0, _, hh = _bbox(head)
    hair = sum(1 for i in head.values() if i == 1) / len(head)
    low = [i for p, i in head.items() if p[1] >= hy0 + hh // 2]
    face = sum(1 for i in low if i != 1) / max(1, len(low))
    return (hair * 2.0, face * 1.5, min(w / max(h, 1), 2.0))


def guess_view(train: list, img: dict) -> str:
    """Quadro sem rótulo nas tabelas: vizinhos mais próximos entre os rotulados."""
    f = view_features(img)
    if f is None or not train:
        return "lado"
    near = sorted(train, key=lambda t: sum((a - b) ** 2 for a, b in zip(t[0], f)))[:7]
    votes: dict[str, float] = {}
    for k, (feat, view) in enumerate(near):
        votes[view] = votes.get(view, 0) + 1 / (1 + k)
    return max(votes, key=votes.get)


def map_frame(sp: Sprites, parts, view: str | None, train: list | None = None):
    """Mapeamento do quadro: imagem (x,y)->índice, origem na folha e, para cada pixel de
    uniforme, o pixel do molde (vista, tx, ty) que ele mostra."""
    src: dict = {}
    img = sp.compose(parts, src)
    if not img:
        return None
    shorts = {p for p, i in img.items() if i in SHORTS}
    tone79 = {p for p, i in img.items() if i in SHIRT}
    socks = {p for p, i in img.items() if i in SOCKS}
    # a faixa no alto do meião usa os tons da camisa: é um pedaço pequeno, abaixo
    # do calção e encostado no meião (em quadros de jogador caído o tronco pode
    # ficar abaixo do calção, por isso o tamanho e o contato contam)
    shirt, ring = set(), set()
    cy_short = sum(p[1] for p in shorts) / len(shorts) if shorts else None
    for comp in _components(tone79):
        cy = sum(p[1] for p in comp) / len(comp)
        touches = any((x + dx, y + dy) in socks for x, y in comp
                      for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
        is_ring = touches and len(comp) <= 16 and (cy_short is None or cy > cy_short)
        (ring if is_ring else shirt).update(comp)
    view = view or guess_view(train or [], img)
    side = view in ("frente", "tres_frente", "lado") and "f" or "c"
    kit = {}

    def put(pts, part, squeeze=False):
        if not pts:
            return
        x0, y0, w, h = _bbox(pts)
        for (x, y) in pts:
            fx = (x - x0 + 0.5) / w
            fy = (y - y0 + 0.5) / h
            if squeeze:  # perfil: só o meio do molde aparece
                fx = 0.25 + fx * 0.5
            kit[(x, y)] = (side,) + _to_template(part, fx, fy)

    put(shirt, "camisa", view == "lado")
    put(shorts, "calcao", view == "lado")
    legs = socks | ring
    if legs:
        comps = sorted(_components(legs), key=len, reverse=True)
        if len(comps) >= 2 and len(comps[1]) >= 4:
            a, b = comps[0], comps[1]
            for c in comps[2:]:  # pedaços soltos vão para a perna mais próxima
                cx = sum(p[0] for p in c) / len(c)
                ax = sum(p[0] for p in a) / len(a)
                bx = sum(p[0] for p in b) / len(b)
                (a if abs(cx - ax) <= abs(cx - bx) else b).update(c)
            ax = sum(p[0] for p in a) / len(a)
            bx = sum(p[0] for p in b) / len(b)
            left, right = (a, b) if ax <= bx else (b, a)
        else:
            mid = sorted(p[0] for p in legs)[len(legs) // 2]
            left = {p for p in legs if p[0] < mid} or legs
            right = {p for p in legs if p[0] >= mid}
        put(left, "meiao_e")
        put(right, "meiao_d")
    return {"img": img, "src": src, "kit": kit, "view": view}


def encode_frame(m: dict, pagemap: dict) -> dict:
    """Quadro para a prévia. O uniforme usa o mapa por pixel da folha (o mesmo das
    texturas HD), então a prévia mostra o que o jogo vai desenhar."""
    img, src = m["img"], m["src"]
    x0, y0, w, h = _bbox(img)
    idx = bytearray(w * h)
    kmap = bytearray()
    for (x, y), i in img.items():
        pos = (y - y0) * w + x - x0
        idx[pos] = i
        t = pagemap.get(src[(x, y)]) if i in SHADE else None
        if t:
            vside, tx, ty = t
            kmap += struct.pack("<HBBB", pos, (0 if vside == "f" else 1) << 4 | SHADE[i], tx, ty)
    return {"x": x0, "y": y0, "w": w, "h": h, "view": m["view"],
            "idx": base64.b64encode(bytes(idx)).decode(), "kit": base64.b64encode(bytes(kmap)).decode()}


_CACHE: dict = {}
_LOCK = threading.Lock()


def _analyse(ws: Workspace) -> dict:
    """Quadros mapeados + mapa por pixel da folha (voto da maioria entre os quadros)."""
    with _LOCK:
        if "an" not in _CACHE:
            sp = Sprites(ws)
            train = []
            for a, view in sp.views.items():
                f = view_features(sp.compose(sp.frames[a]))
                if f:
                    train.append((f, view))
            maps, by_key, by_addr = [], {}, {}
            votes: dict = {}
            for a, parts in sp.frames.items():
                key = tuple(parts)
                if key in by_key:
                    by_addr[a] = by_key[key]
                    continue
                m = map_frame(sp, parts, sp.views.get(a), train)
                if m and m["kit"]:
                    m["addr"] = "%08X" % a
                    by_key[key] = by_addr[a] = m
                    maps.append(m)
                    for p, t in m["kit"].items():
                        c = votes.setdefault(m["src"][p], {})
                        c[t] = c.get(t, 0) + 1
            pagemap = {s: max(c, key=c.get) for s, c in votes.items()}
            _CACHE["an"] = {"sp": sp, "maps": maps, "by_addr": by_addr, "pagemap": pagemap}
        return _CACHE["an"]


def sprite_data(ws: Workspace) -> dict:
    """Todos os quadros com uniforme, prontos para a prévia (cacheado)."""
    an = _analyse(ws)
    with _LOCK:
        if "data" not in _CACHE:
            sp, pagemap, by_addr = an["sp"], an["pagemap"], an["by_addr"]
            enc = {id(m): dict(encode_frame(m, pagemap), addr=m["addr"]) for m in an["maps"]}
            out = list(enc.values())
            by_addr = {a: enc[id(m)] for a, m in by_addr.items()}
            order = {"frente": 0, "tres_frente": 1, "lado": 2, "tres_costas": 3, "costas": 4}
            out.sort(key=lambda m: (order.get(m["view"], 5), m["addr"]))
            pos = {id(m): i for i, m in enumerate(out)}
            # animações para os bonecos grandes: a 1a sequência longa de frente e de costas
            anims = {}
            for name, seq in sp.seqs:
                if name in ("frente", "costas") and name not in anims and len(seq) >= 4:
                    ids = [pos[id(by_addr[a])] for a in seq if a in by_addr]
                    if len(ids) >= 4:
                        anims[name] = ids
            _CACHE["data"] = {"frames": out, "anims": anims, "template": template_info()}
        return _CACHE["data"]


# ---- estampa: pacote de texturas HD (psxrecomp / formato DuckStation) ------------------
# Cada página de sprite vira duas substituições "texpage" P4 (linhas 0-119 e 128-255: na
# partida o jogo reescreve as linhas 120-127 das páginas 12-15 da VRAM, e o hash da
# origem precisa bater com a VRAM). A identidade junta o hash XXH3 dos pixels da folha
# e o hash das 16 cores da CLUT do time, então a estampa só aparece quando as cores
# salvas no mod estão ativas no jogo.
GAME_ID = "SLES-00511"
HD_RECTS = ((0, 120), (128, 128))
GROUP_SLOTS = {"camisa": (0, 1, 2), "calcao": (3, 4, 5), "meiao": (6, 7, 7)}


def _hex_rgb(h: str) -> tuple[int, int, int]:
    return int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16)


def _c15_rgb(c: int) -> tuple[int, int, int]:
    return tuple(round(((c >> s) & 31) * 255 / 31) for s in (0, 5, 10))


def kit_color(painted: str, part_code: int, shade: int, colors: list[str]) -> tuple[int, int, int]:
    """Cor final de um pixel de uniforme. Se a pintura usa a cor clara de uma peça do
    jogo, saem os tons exatos do jogo; senão a cor é escurecida pelas proporções médias."""
    p15 = hex_to_rgb15(painted)
    for g, slots in GROUP_SLOTS.items():
        if hex_to_rgb15(colors[slots[2]]) == p15:
            return _c15_rgb(hex_to_rgb15(colors[slots[shade]]))
    g = "camisa" if part_code == 1 else "calcao" if part_code == 2 else "meiao"
    f = SHADE_FACTORS[g][shade]
    return tuple(min(255, round(v * f)) for v in _hex_rgb(painted))


def hd_images(ws: Workspace, mod: str, design: dict) -> list[tuple[str, int, bytes]]:
    """(nome do arquivo, altura, RGBA) de todas as substituições de um uniforme salvo."""
    an = _analyse(ws)
    sp, pm = an["sp"], an["pagemap"]
    team, tipo, colors = design["team"], int(design["tipo"]), design["colors"]
    D = [design["frente"], design["costas"]]
    data = ws.read_effective(mod, KIT_FILES[0])
    pages = sorted({k[0] for k in pm})
    out = []
    for col in KIT_COLS[tipo]:
        clut = _clut(data, team, col)
        pal_hash = hex16(struct.pack("<16H", *clut))
        native = [None] + [_c15_rgb(c) for c in clut[1:]]
        for page in pages:
            for y0, h in HD_RECTS:
                if not any(k[0] == page and y0 <= k[2] < y0 + h for k in pm):
                    continue
                base = page * 32768 + y0 * 128
                src = sp.sheet[base:base + h * 128]
                if len(src) < h * 128:
                    continue
                rgba = bytearray(256 * h * 4)
                for v in range(h):
                    row = (page * 256 + y0 + v) * 256
                    for u in range(256):
                        i = sp.px[row + u]
                        if not i:
                            continue
                        t = pm.get((page, u, y0 + v)) if i in SHADE else None
                        if t:
                            side, tx, ty = t
                            c = kit_color(D[0 if side == "f" else 1][ty][tx], MASK[ty][tx], SHADE[i], colors)
                        else:
                            c = native[i]
                        o = (v * 256 + u) * 4
                        rgba[o:o + 4] = bytes((*c, 255))
                name = f"texpage-P4-{hex16(src)}-{pal_hash}-64x256-0-{y0}-256x{h}-P0-15.png"
                out.append((name, h, bytes(rgba)))
    return out


def install_hd(ws: Workspace, mod: str, game_dir: str, package_id: str) -> dict:
    """Grava as estampas dos uniformes do mod no pacote de texturas do port."""
    import os
    import shutil
    from . import png
    root = os.path.join(game_dir, "mods", "texture-packs", GAME_ID, "replacements", "modkit", package_id)
    if os.path.isdir(root):
        shutil.rmtree(root)
    designs_ = designs(ws, mod)
    if not designs_:
        return {"files": 0, "dir": root, "slots": [], "warnings": []}
    os.makedirs(root, exist_ok=True)
    seen, warnings, slots, n = {}, [], [], 0
    for key, d in designs_.items():
        if "frente" not in d or "team" not in d:
            continue
        slot = f"{TEAMS[d['team']][1]} — uniforme {d['tipo']}"
        for name, h, rgba in hd_images(ws, mod, d):
            if name in seen:
                if seen[name] != slot:
                    warnings.append(f"{slot} tem as mesmas cores de {seen[name]}: a estampa de {seen[name]} vale para os dois.")
                continue
            seen[name] = slot
            with open(os.path.join(root, name), "wb") as f:
                f.write(png.write_rgba(256, h, rgba))
            n += 1
        slots.append(slot)
    return {"files": n, "dir": root, "slots": slots, "warnings": sorted(set(warnings))}
