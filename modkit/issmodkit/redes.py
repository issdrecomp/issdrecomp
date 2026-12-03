"""Tipos de rede do gol: redesenha o gol do ISS com outro perfil lateral.

Achados (21/11/2026, disco PAL SLES-00511):

* O gol é um sprite de dezenas de peças (8x8 e 16x16) da página de textura
  "trave" (página 17 das folhas STAGE/A_PLAY*, VRAM (448,256), coluna de CLUT
  14 = paleta em (224,485)). São 30 quadros contíguos no executável, de
  0x8016CD70 a 0x8017032F, no formato dos quadros dos jogadores (ver kits.py).
  A tabela de animação em 0x8011C54C tem pares (duração|flags, quadro) e cada
  sequência termina num quadro parado: 0x8016CD70 (gol de cima, "A") ou
  0x8016D428 (gol de baixo, "B"). Os outros 28 são a rede ondulando com a bola.
* Projeção oblíqua: altura sobe 1 px por px, a largura do gol (96 px) anda na
  diagonal (-1,-1) e a profundidade anda na horizontal (+x no gol A, -x no B).
  O perfil original tem 64 px de altura, 37 px de profundidade em cima e 60 no
  chão.
* As ondulações originais também usam peças da "página 19", uma área de VRAM
  que o jogo recarrega durante a partida (na demonstração ela tem jogadores).
  Os quadros novos usam só a página 17, no espaço que era exclusivo do gol.

O gerador desenha o gol em 3D com o perfil escolhido, corta em peças, reúne as
repetidas (com espelhamento) e grava a página e os quadros no mod. A colisão da
bola continua a do jogo (só o desenho muda).
"""
from __future__ import annotations

import math
import struct

from . import png, rawpages
from .workspace import EXE_HEADER, EXE_LOAD, EXE_NAME, Workspace

# ---------------------------------------------------------------- perfis ---
# Pontos em "quadradinhos" da figura de referência: altura do gol = 16.
# Cada perfil vai do alto do poste (0,16) até o chão no fundo (D,0).
# ("L", x, y) = reta até o ponto; ("C", c1, c2, p) = curva cúbica.

H_CELLS = 16.0


def _poly(*segs):
    return [("L", 0.0, 16.0)] + list(segs)


PROFILES = {
    "original": {"nome": "Original do ISS", "ano": "",
                 "segs": _poly(("L", 9.25, 16), ("L", 15, 0))},
    "fifa": {"nome": "Padrão FIFA", "ano": "Copas de 70, 90 e 98-18",
             "segs": _poly(("L", 9.7, 16), ("L", 9.7, 6), ("C", (9.7, 2.2), (10.2, 0.3), (11.1, 0)))},
    "1930": {"nome": "Copa de 1930", "ano": "1930",
             "segs": _poly(("L", 3.0, 16), ("L", 19, 0))},
    "1934": {"nome": "Copas de 1934, 38 e 54", "ano": "1934/38/54",
             "segs": _poly(("L", 5.0, 16), ("L", 13, 0))},
    "1950": {"nome": "Copa de 1950", "ano": "1950",
             "segs": _poly(("L", 3.0, 16), ("C", (4.0, 7.0), (9.0, 0.4), (20.0, 0)))},
    "1958": {"nome": "Copas de 1958 e 66", "ano": "1958/66",
             "segs": _poly(("L", 5.0, 16), ("C", (5.6, 8.0), (8.0, 1.0), (13.0, 0)))},
    "1962": {"nome": "Copa de 1962", "ano": "1962",
             "segs": _poly(("L", 5.5, 16), ("C", (8.6, 16), (10.0, 13.0), (10.0, 9.5)), ("L", 10.0, 3.0),
                           ("C", (10.0, 1.0), (10.8, 0.2), (12.0, 0)))},
    "1970": {"nome": "Copa de 1970 (Guadalajara)", "ano": "1970",
             "segs": [("L", 0.0, 16.0), ("L", 10.0, 0)]},
    "1974": {"nome": "Copa de 1974", "ano": "1974",
             "segs": _poly(("L", 10.0, 16), ("L", 10.0, 0))},
    "1978": {"nome": "Copa de 1978", "ano": "1978",
             "segs": _poly(("L", 3.2, 16), ("L", 10.0, 0))},
    "1982": {"nome": "Copa de 1982", "ano": "1982",
             "segs": _poly(("L", 3.2, 16), ("C", (3.8, 8.0), (6.0, 1.0), (10.0, 0)))},
    "1986": {"nome": "Copa de 1986", "ano": "1986",
             "segs": _poly(("L", 16.0, 16), ("L", 16.0, 0))},
    "1994": {"nome": "Copa de 1994", "ano": "1994",
             "segs": _poly(("L", 16.0, 16), ("L", 16.0, 5.0), ("C", (16.0, 1.8), (16.8, 0.3), (18.0, 0)))},
    "vila_belmiro": {"nome": "Vila Belmiro 2020", "ano": "2020",
                     "segs": _poly(("L", 13.4, 16), ("C", (9.6, 12.5), (8.2, 4.0), (9.8, 0)))},
    "batistao": {"nome": "Batistão 2020", "ano": "2020",
                 "segs": [("L", 0.0, 16.0), ("C", (6.0, 13.0), (12.0, 13.2), (17.9, 16.4)), ("L", 17.9, 5.0),
                          ("C", (17.9, 1.8), (18.7, 0.3), (20.0, 0))]},
}
ORDER = ["original", "fifa", "1930", "1934", "1950", "1958", "1962", "1970", "1974", "1978", "1982",
         "1986", "1994", "vila_belmiro", "batistao"]

GOAL_H = 64          # px na tela
PX_PER_CELL = GOAL_H / H_CELLS
WIDTH = 96           # largura do gol, em px na diagonal
# Profundidade dos perfis da figura multiplicada por este fator (igual para todos,
# para manter a proporção entre eles): os quadros parados têm tamanho máximo fixo
# no executável e os mais fundos não caberiam em tamanho real.
DEPTH_SCALE = 0.75
RIPPLE_R = 7.0       # raio (px) da rede empurrada pela bola
GRID = 4             # espaçamento da malha: múltiplo de 8 para as peças se repetirem


def profile_points(key: str, step: float = 0.5) -> list[tuple[float, float]]:
    """Polilinha (d, h) em px, do alto do poste até o chão, com pontos a cada ~step px."""
    segs = PROFILES[key]["segs"]
    ks = 1.0 if key == "original" else DEPTH_SCALE
    pts = [(segs[0][1] * PX_PER_CELL * ks, segs[0][2] * PX_PER_CELL)]
    for s in segs[1:]:
        p0 = pts[-1]
        if s[0] == "L":
            p1 = (s[1] * PX_PER_CELL * ks, s[2] * PX_PER_CELL)
            n = max(1, int(math.dist(p0, p1) / step))
            pts += [(p0[0] + (p1[0] - p0[0]) * k / n, p0[1] + (p1[1] - p0[1]) * k / n) for k in range(1, n + 1)]
        else:
            c1, c2, p3 = [(x * PX_PER_CELL * ks, y * PX_PER_CELL) for x, y in s[1:]]
            n = 200
            for k in range(1, n + 1):
                t = k / n
                a, b, c, d = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t, t ** 3
                pts.append((a * p0[0] + b * c1[0] + c * c2[0] + d * p3[0],
                            a * p0[1] + b * c1[1] + c * c2[1] + d * p3[1]))
    # reamostra por comprimento de arco
    out = [pts[0]]
    acc = 0.0
    for a, b in zip(pts, pts[1:]):
        acc += math.dist(a, b)
        if acc >= step:
            out.append(b)
            acc = 0.0
    if out[-1] != pts[-1]:
        out.append(pts[-1])
    return out


def _arc(pts):
    s = [0.0]
    for a, b in zip(pts, pts[1:]):
        s.append(s[-1] + math.dist(a, b))
    return s


def _at_arc(pts, arc, t):
    """Ponto da polilinha no comprimento t."""
    if t <= 0:
        return pts[0]
    for k in range(1, len(pts)):
        if arc[k] >= t:
            u = (t - arc[k - 1]) / max(1e-9, arc[k] - arc[k - 1])
            a, b = pts[k - 1], pts[k]
            return (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)
    return pts[-1]


def _inside(poly, x, y):
    c = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


# ------------------------------------------------------------- desenho ---
# Índices da paleta original (SLES_005.11 +0x1656A4): 8 o mais claro,
# 9 c d e f escurecendo; 1/6 bem escuros.
NET_NEAR, NET_KNOT, NET_SURF, NET_FAR, NET_FAR_KNOT = 0xC, 0x8, 0xC, 0xE, 0xD
TUBE = (0xE, 0x8, 0xD)        # borda, centro, outra borda (3 px)
THIN = (0xD, 0xC)
THIN_FAR = (0xE, 0xD)

# Âncoras medidas nos quadros parados: base do poste mais próximo.
VIEWS = {
    "A": {"sx": +1, "px": 18, "py": 45},   # gol de cima: rede para a direita, sem o fundo
    "B": {"sx": -1, "px": 75, "py": 45},   # gol de baixo: rede para a esquerda, fundo visível
    # lateral do lado de lá: objeto à parte, com a origem perto do poste do fundo
    "FA": {"sx": +1, "px": -31, "py": -1},
    "FB": {"sx": -1, "px": 28, "py": -1},
}


class Canvas:
    def __init__(self):
        self.px: dict[tuple[int, int], int] = {}

    def put(self, x, y, c):
        self.px[(int(round(x)), int(round(y)))] = c

    def line(self, x0, y0, x1, y1, c, knots=None):
        x0, y0, x1, y1 = map(lambda v: int(round(v)), (x0, y0, x1, y1))
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
        err = dx + dy
        while True:
            self.px[(x0, y0)] = c
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def tube(self, pts, colors=TUBE):
        """Tubo de 3 (ou 2) px ao longo de uma polilinha na tela."""
        k = len(colors)
        offs = [o - (k - 1) / 2 for o in range(k)]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            dx, dy = x1 - x0, y1 - y0
            L = math.hypot(dx, dy) or 1
            nx, ny = -dy / L, dx / L          # normal
            # luz vinda de cima/esquerda: o lado com normal para cima-esquerda é a borda clara
            if nx + ny > 0:
                nx, ny = -nx, -ny
            n = max(1, int(L * 2))
            for i in range(n + 1):
                t = i / n
                cx, cy = x0 + dx * t, y0 + dy * t
                for o, c in zip(offs, colors):
                    self.put(cx + nx * o, cy + ny * o, c)


def render(key: str, view: str, bulge=None) -> dict:
    """Desenha o gol com o perfil ``key`` na vista A ou B (ou FA/FB, a lateral do
    lado de lá, que o jogo desenha como outro objeto). Retorna {(x,y): índice}.
    bulge = (superfície, t_frac, w_frac, força): rede empurrada pela bola."""
    v = VIEWS[view]
    sx, PX, PY = v["sx"], v["px"], v["py"]

    def P(d, h, w):
        return (PX + sx * d - w, PY - h - w)

    prof = profile_points(key)
    arc = _arc(prof)
    L = arc[-1]
    D = prof[-1][0]
    panel = [(0.0, 0.0), (0.0, GOAL_H)] + prof[1:] + [(D, 0.0)]

    def disp(surface, t, w):
        """Deslocamento (dd, dh, dw) da rede empurrada pela bola."""
        if not bulge or bulge[0] != surface:
            return 0.0, 0.0, 0.0
        _, tf, wf, force = bulge
        if surface == "side":
            # lateral: tf = d/D, wf ignorado, t = (d, h)
            d, h = t
            cd, ch = tf * D, wf * GOAL_H
            r2 = ((d - cd) ** 2 + (h - ch) ** 2) / (RIPPLE_R ** 2)
            a = force * 0.6 * math.exp(-r2)
            return 0.0, 0.0, (-a if a >= 0.5 else 0.0)        # para fora do gol (w < 0)
        r2 = ((t - tf * L) ** 2 + (w - wf * WIDTH) ** 2) / (RIPPLE_R ** 2)
        a = force * math.exp(-r2)
        if a < 0.5:                 # sem caudas: o resto da rede fica igual ao quadro parado
            return 0.0, 0.0, 0.0
        # normal para fora do gol no plano (d, h)
        p0 = _at_arc(prof, arc, max(0, t - 1))
        p1 = _at_arc(prof, arc, min(L, t + 1))
        tx, ty = p1[0] - p0[0], p1[1] - p0[1]
        n = math.hypot(tx, ty) or 1
        nd, nh = -ty / n, tx / n
        if nd < 0 or (abs(nd) < 1e-6 and nh < 0):
            nd, nh = -nd, -nh
        return nd * a, nh * a, 0.0

    cv = Canvas()

    # 1. lateral do fundo (w = WIDTH): só a malha, mais escura
    def side_panel(w, col, knot, surface):
        Dmax = max(p[0] for p in panel)
        for gx in range(GRID, int(Dmax) + 1, GRID):
            ys = [h for h in range(0, GOAL_H + 8) if _inside(panel, gx, h + 0.01)]
            for h in ys:
                dd, dh, dw = disp(surface, (gx, h), w)
                cv.put(*P(gx + dd, h + dh, w + dw), knot if h % GRID == 0 else col)
        for gh in range(GRID, GOAL_H + 8, GRID):
            for d in range(0, int(Dmax) + 1):
                if _inside(panel, d + 0.01, gh):
                    dd, dh, dw = disp(surface, (d, gh), w)
                    cv.put(*P(d + dd, gh + dh, w + dw), knot if d % GRID == 0 else col)

    if view in ("FA", "FB"):
        side_panel(0, NET_FAR, NET_FAR_KNOT, "far")
        cv.tube([P(d, h, 0) for d, h in prof], (NET_FAR,))
        cv.tube([P(0, 0, 0), P(D, 0, 0)], THIN_FAR)
        cv.tube([P(0, 0, 0), P(0, GOAL_H, 0)], (0xE, 0xC, 0xD))  # poste do fundo
        return cv.px

    # 2. superfície varrida (teto + fundo). No gol A só o teto, como no jogo
    # original: nessa vista a câmera olha o fundo de cima para baixo a ~45°, e um
    # fundo inclinado perto disso (1930, 1934...) ficaria de perfil, uma faixa
    # colada ao travessão. Teto = trecho contínuo e quase horizontal (inclinação
    # até ~37°) que sai do alto do poste; o resto do perfil fica de fora.
    roof_end = L
    if view == "A":
        roof_end = 0.0
        for i in range(int(L) + 1):
            p0 = _at_arc(prof, arc, max(0, i - 1.5))
            p1 = _at_arc(prof, arc, min(L, i + 1.5))
            tx, ty = p1[0] - p0[0], p1[1] - p0[1]
            if tx / (math.hypot(tx, ty) or 1) < 0.8:
                break
            roof_end = float(i)

    for k in range(1, int(L / GRID) + 1):          # linhas ao longo da largura
        t = k * GRID
        if t > roof_end:
            break
        d, h = _at_arc(prof, arc, t)
        last = None
        for w in range(0, WIDTH + 1):
            dd, dh, dw = disp("surf", t, w)
            p = P(d + dd, h + dh, w)
            if last:
                cv.line(*last, *p, NET_SURF)
            last = p
    for w in range(GRID, WIDTH, GRID):                # linhas ao longo do perfil
        last = None
        for i in range(int(roof_end) + 1):
            d, h = _at_arc(prof, arc, i)
            dd, dh, dw = disp("surf", i, w)
            p = P(d + dd, h + dh, w)
            if last:
                cv.line(*last, *p, NET_SURF)
            last = p
    if view == "A" and 0 < roof_end < L:           # borda de trás do teto
        d, h = _at_arc(prof, arc, roof_end)
        cv.tube([P(d, h, 0), P(d, h, WIDTH)], (NET_SURF,))

    # 3. barra de trás no chão: só no gol B. No gol A o fundo fica oculto (como no
    # original) e essa barra, reta, cortaria a lateral pela corda nos perfis de
    # borda côncava (1950, 1958, 1982), parecendo que falta um pedaço da rede.
    if view == "B":
        cv.tube([P(D, 0, 0), P(D, 0, WIDTH)], THIN)
    cv.tube([P(0, GOAL_H, 0), P(0, GOAL_H, WIDTH)])           # travessão

    # 4. lateral da frente
    side_panel(0, NET_NEAR, NET_KNOT, "side")
    cv.tube([P(d, h, 0) for d, h in prof], THIN)
    cv.tube([P(0, 0, 0), P(D, 0, 0)])
    cv.tube([P(0, 0, 0), P(0, GOAL_H, 0)])                    # poste da frente
    return cv.px


# ------------------------------------------------- quadros no executável ---
PAGE = 17
CLUT_COL = 14
FRAMES_LO, FRAMES_HI = 0x8016CD70, 0x80170330
ANIM_TABLE = (0x8011C54C, 0x8011C720)   # pares (duração|flags, quadro)
STATIC = {"A": 0x8016CD70, "B": 0x8016D428}
SHEET_FILES = ("STAGE/A_PLAY0.DAT", "STAGE/A_PLAY1.DAT", "STAGE/A_PLAY2.DAT")


def _off(addr: int) -> int:
    return addr - EXE_LOAD + EXE_HEADER


def parse_frame(exe: bytes, addr: int):
    """(peças, tamanho em bytes). Peça = (flags, dx, dy, tile)."""
    o0 = o = _off(addr)
    n = exe[o]
    o += 1
    parts, hi = [], 0
    for _ in range(n):
        f = exe[o]
        dx, dy = struct.unpack_from("bb", exe, o + 1)
        if f & 0x20:
            t = exe[o + 3] + hi
            o += 4
        else:
            t = exe[o + 3] | exe[o + 4] << 8
            hi = exe[o + 4] << 8
            o += 5
        parts.append((f, dx, dy, t))
    return parts, o - o0


def goal_frames(exe: bytes) -> list[int]:
    """Os 30 quadros do gol, em ordem de endereço (os que a tabela de animação aponta)."""
    out = set()
    for a in range(*ANIM_TABLE, 4):
        v = struct.unpack_from("<I", exe, _off(a))[0]
        if FRAMES_LO <= v < FRAMES_HI:
            out.add(v)
    return sorted(out)


def _cells_of(parts, page=PAGE):
    s = set()
    for f, dx, dy, t in parts:
        if t >> 10 != page:
            continue
        size = 16 if f & 0x10 else 8
        u0, v0 = tile_uv(t)
        for yy in range(0, size, 8):
            for xx in range(0, size, 8):
                s.add(((u0 + xx) // 8, (v0 + yy) // 8))
    return s


def tile_uv(t: int) -> tuple[int, int]:
    t &= 0x3FF
    return (t & 15) * 8 + ((t & 0x100) >> 1), ((t & 0xF0) >> 1) + ((t & 0x200) >> 2)


def uv_tile(u: int, v: int, page: int = PAGE) -> int:
    return page << 10 | (v >= 128) << 9 | (u >= 128) << 8 | ((v % 128) // 8) << 4 | (u % 128) // 8


def free_cells(exe: bytes) -> set:
    """Células 8x8 da página que só o gol usa (as dos goleiros e afins ficam intactas)."""
    goal = goal_frames(exe)
    g = set()
    for a in goal:
        g |= _cells_of(parse_frame(exe, a)[0])
    words = struct.unpack_from(f"<{(len(exe) - EXE_HEADER) // 4}I", exe, EXE_HEADER)
    other = set()
    for v in set(words):
        if not 0x80150000 <= v < 0x80180000 or v in goal:
            continue
        try:
            parts, _ = parse_frame(exe, v)
        except (IndexError, struct.error):
            continue
        if not parts or len(parts) > 40 or not all(-128 <= dx < 128 for _, dx, _, _ in parts):
            continue
        other |= _cells_of(parts)
    return g - other


def frame_ranges(exe: bytes) -> list[tuple[int, int]]:
    """Faixas de bytes ocupadas pelos 30 quadros (as lacunas entre eles ficam intactas)."""
    rs = []
    for a in goal_frames(exe):
        rs.append((a, a + parse_frame(exe, a)[1]))
    rs.sort()
    merged = []
    for a, b in rs:
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(b, merged[-1][1]))
        else:
            merged.append((a, b))
    return merged


# ------------------------------------------------------------ peças ---
def _flips(block: tuple, size: int):
    """(conteúdo, flags) para as 4 variantes de espelhamento."""
    rows = [block[i * size:(i + 1) * size] for i in range(size)]
    yield block, 0
    yield tuple(c for r in rows for c in reversed(r)), 0x80
    yield tuple(c for r in reversed(rows) for c in r), 0x40
    yield tuple(c for r in reversed(rows) for c in reversed(r)), 0xC0


class Packer:
    """Guarda blocos 8x8/16x16 na página, reaproveitando os iguais (com espelhamento)."""

    def __init__(self, free: set):
        self.free = set(free)
        self.page: dict[tuple[int, int], int] = {}     # (u,v) -> índice
        self.known: dict[tuple, tuple[int, int, int]] = {}   # conteúdo -> (u, v, flags)

    def _alloc(self, size: int):
        n = size // 8
        for (cx, cy) in sorted(self.free, key=lambda c: (c[1], c[0])):
            cells = [(cx + i, cy + j) for j in range(n) for i in range(n)]
            if all(c in self.free for c in cells) and cx + n <= 32 and cy + n <= 32:
                for c in cells:
                    self.free.discard(c)
                return cx * 8, cy * 8
        return None

    def place(self, block: tuple, size: int):
        hit = self.known.get(block)
        if hit:
            return hit
        uv = self._alloc(size)
        if uv is None:
            return None
        u, v = uv
        for i, c in enumerate(block):
            self.page[(u + i % size, v + i // size)] = c
        for var, fl in _flips(block, size):
            self.known.setdefault(var, (u, v, fl))
        return self.known[block]


def cut(img: dict, packer: Packer, phase: tuple[int, int] = (0, 0)):
    """Imagem -> lista de peças (flags, dx, dy, tile), ou None se a página encheu.

    Cobre as células 8x8 não vazias com blocos 16x16 numa grade de 8 px deslocada
    por ``phase`` (os blocos podem se sobrepor: onde se sobrepõem trazem o mesmo
    conteúdo), escolhidos de forma gulosa; uma célula que sobra sozinha vira peça
    8x8 (gasta menos página)."""
    ox, oy = phase
    cells = {((x + ox) // 8, (y + oy) // 8) for (x, y), c in img.items() if c}

    def block(bx, by, size):
        x0, y0 = bx * 8 - ox, by * 8 - oy
        return tuple(img.get((x0 + i % size, y0 + i // size), 0) for i in range(size * size))

    cand = {}
    for (cx, cy) in cells:
        for bx in (cx - 1, cx):
            for by in (cy - 1, cy):
                if (bx, by) not in cand:
                    cand[(bx, by)] = {(bx, by), (bx + 1, by), (bx, by + 1), (bx + 1, by + 1)} & cells
    content = {}
    left = set(cells)
    parts = []
    while left:
        best = None
        for (bx, by), q in cand.items():
            gain = len(q & left)
            if gain < 2 or (best and gain < best[0][0]):
                continue
            if (bx, by) not in content:
                content[(bx, by)] = block(bx, by, 16)
            score = (gain, content[(bx, by)] in packer.known, -by, -bx)
            if best is None or score > best[0]:
                best = (score, bx, by)
        if best is None:
            break
        _, bx, by = best
        r = packer.place(content[(bx, by)], 16)
        if r is None:
            return None
        u, v, fl = r
        parts.append((0x10 | fl | CLUT_COL, bx * 8 - ox, by * 8 - oy, uv_tile(u, v)))
        left -= cand[(bx, by)]
    for (cx, cy) in sorted(left, key=lambda c: (c[1], c[0])):
        r = packer.place(block(cx, cy, 8), 8)
        if r is None:
            return None
        u, v, fl = r
        parts.append((fl | CLUT_COL, cx * 8 - ox, cy * 8 - oy, uv_tile(u, v)))
    return parts


def encode_frame(parts) -> bytes:
    parts = sorted(parts, key=lambda p: (p[3] >> 8, p[2], p[1]))
    out = bytearray([len(parts)])
    hi = None
    for f, dx, dy, t in parts:
        if not (-128 <= dx <= 127 and -128 <= dy <= 127):
            raise ValueError("peça fora do alcance do quadro")
        if t >> 8 == hi:
            out += bytes([f | 0x20]) + struct.pack("bb", dx, dy) + bytes([t & 0xFF])
        else:
            out += bytes([f & ~0x20]) + struct.pack("bb", dx, dy) + struct.pack("<H", t)
            hi = t >> 8
    if len(parts) > 255:
        raise ValueError("peças demais num quadro")
    return bytes(out)


# ------------------------------------------------------------ montagem ---
FIXED = {                      # quadros citados direto pelo código recompilado
    0x8016CD70: "A", 0x8016CE64: "FA", 0x8016D428: "B", 0x8016D578: "FB",
    0x8016FFE0: None, 0x80170188: None,
}
FAR = {"A": 0x8016CE64, "B": 0x8016D578}
PAGE_COPIES = rawpages.PAGES["trave"]["copies"]
PAGE_SIZE = rawpages.SIZE
PHASES = [(x, y) for y in range(0, 8, 2) for x in range(0, 8, 2)]


def all_frames(exe: bytes) -> list[int]:
    """Os 30 quadros da tabela + as duas laterais do fundo."""
    return sorted(set(goal_frames(exe)) | set(FAR.values()))


def region(exe: bytes) -> list[tuple[int, int]]:
    """Bytes que os quadros do gol ocupam (com o enchimento até o alinhamento de 4)."""
    rs = sorted((a, a + parse_frame(exe, a)[1]) for a in all_frames(exe))
    out = []
    for a, b in rs:
        if out and a - out[-1][1] < 4:
            out[-1] = (out[-1][0], max(b, out[-1][1]))
        else:
            out.append((a, b))
    return out


class _Sheet:
    def __init__(self, ws: Workspace):
        sheet = b"".join(ws.read_original(p) for p in SHEET_FILES)
        self.rows = len(sheet) // 128
        self.px = bytearray(len(sheet) * 2)
        for i, b in enumerate(sheet):
            self.px[2 * i] = b & 15
            self.px[2 * i + 1] = b >> 4

    def compose(self, parts) -> dict:
        img = {}
        for f, dx, dy, t in reversed(parts):
            size = 16 if f & 0x10 else 8
            u0, v0 = tile_uv(t)
            for y in range(size):
                for x in range(size):
                    sx, sy = (size - 1 - x if f & 0x80 else x), (size - 1 - y if f & 0x40 else y)
                    r = (t >> 10) * 256 + v0 + sy
                    c = self.px[r * 256 + u0 + sx] if r < self.rows else 0
                    if c:
                        img[(dx + x, dy + y)] = c
        return img


_RIPPLES = None


def ripple_params(ws: Workspace) -> dict[int, tuple]:
    """Para cada quadro de ondulação original: (vista, superfície, t, w, força).
    Vêm da diferença com o quadro parado, lida sobre o modelo do gol original."""
    global _RIPPLES
    if _RIPPLES is not None:
        return _RIPPLES
    exe = ws.read_original(EXE_NAME)
    sh = _Sheet(ws)
    base = {v: sh.compose(parse_frame(exe, a)[0]) for v, a in STATIC.items()}
    prof = profile_points("original")
    arc = _arc(prof)
    L, D = arc[-1], prof[-1][0]
    panel = [(0.0, 0.0), (0.0, GOAL_H)] + prof[1:] + [(D, 0.0)]
    raw = {}
    for a in goal_frames(exe):
        if a in STATIC.values():
            continue
        img = sh.compose(parse_frame(exe, a)[0])
        view = max(STATIC, key=lambda v: sum(img.get(p) == c for p, c in base[v].items()))
        b = base[view]
        diff = [p for p in set(img) | set(b) if img.get(p) != b.get(p)]
        if not diff:
            continue
        cx = sum(x for x, _ in diff) / len(diff)
        cy = sum(y for _, y in diff) / len(diff)
        V = VIEWS[view]
        d, h = (cx - V["px"]) * V["sx"], V["py"] - cy
        if _inside(panel, d, h):                       # lateral da frente
            raw[a] = (view, "side", d / D, h / GOAL_H, len(diff))
            continue
        val = (cx - V["px"]) - (cy - V["py"])          # = sx*d + h, sem w
        i = min(range(len(prof)), key=lambda k: abs(V["sx"] * prof[k][0] + prof[k][1] - val))
        w = V["py"] - prof[i][1] - cy
        raw[a] = (view, "surf", arc[i] / L, min(1.0, max(0.0, w / WIDTH)), len(diff))
    mx = max(p[4] for p in raw.values())
    # posição arredondada e força em dois níveis: impactos parecidos viram quadros
    # iguais e compartilham peças (a página tem pouco espaço livre)
    _RIPPLES = {a: (v, s, round(t * 8) / 8, round(w * 8) / 8, 3.0 if n < mx * 0.6 else 6.0)
                for a, (v, s, t, w, n) in raw.items()}
    return _RIPPLES


def _best_phase(img, free, limit):
    best = None
    for ph in PHASES:
        pk = Packer(free)
        parts = cut(img, pk, ph)
        if parts is None:
            continue
        n = len(encode_frame(parts))
        score = (n > limit, len(free) - len(pk.free), n)
        if best is None or score < best[0]:
            best = (score, ph)
    return best[1] if best else (0, 0)


def build(ws: Workspace, key: str) -> dict:
    """Gera a página, os quadros e a tabela para o perfil ``key``."""
    if key not in PROFILES or key == "original":
        raise ValueError("tipo de rede desconhecido")
    exe = ws.read_original(EXE_NAME)
    free = free_cells(exe)
    path0, off0 = PAGE_COPIES[0]
    page = bytearray(ws.read_original(path0)[off0:off0 + PAGE_SIZE])
    regs = region(exe)

    # espaço de cada quadro fixo: até o próximo fixo ou o fim da faixa
    limits = {}
    for a in FIXED:
        end = next(e for s, e in regs if s <= a < e)
        nxt = [f for f in FIXED if a < f < end]
        limits[a] = min(nxt + [end]) - a

    # A fase da grade sai dos quadros parados; as ondulações usam a mesma, para
    # reaproveitar as peças que não mudam.
    views = {"A": STATIC["A"], "B": STATIC["B"], "FA": FAR["A"], "FB": FAR["B"]}
    imgs = {v: render(key, v) for v in views}
    phase = {v: _best_phase(imgs[v], free, limits[views[v]]) for v in views}

    pk = Packer(free)
    enc: dict[int, bytes] = {}
    for v, a in views.items():
        parts = cut(imgs[v], pk, phase[v])
        if parts is None:
            raise ValueError("a página de textura encheu nos quadros parados")
        enc[a] = encode_frame(parts)
        if v in ("A", "B") and len(enc[a]) > limits[a]:
            raise ValueError(f"o gol {v} parado não cabe no executável ({len(enc[a])} > {limits[a]} bytes)")

    # ondulações, da mais forte para a mais fraca; se a página encher, fica o parado
    # Se a página encher, reaproveita a ondulação já feita mais próxima (mesma vista
    # e superfície); sem nenhuma, fica o quadro parado.
    params = ripple_params(ws)
    plain = []
    done = []                       # (params, bytes)
    for a, (view, surf, t, w, force) in sorted(params.items(), key=lambda kv: -kv[1][4]):
        same = [d for d in done if d[0][:5] == (view, surf, t, w, force)]
        if same:
            enc[a] = same[0][1]
            continue
        parts = cut(render(key, view, (surf, t, w, force)), pk, phase[view])
        if parts is not None and not (a in FIXED and len(encode_frame(parts)) > limits[a]):
            enc[a] = encode_frame(parts)
            done.append(((view, surf, t, w, force), enc[a]))
            continue
        near = [d for d in done if d[0][0] == view and d[0][1] == surf
                and not (a in FIXED and len(d[1]) > limits[a])]
        if near:
            enc[a] = min(near, key=lambda d: (d[0][2] - t) ** 2 + (d[0][3] - w) ** 2
                         + 0.01 * (d[0][4] - force) ** 2)[1]
        else:
            enc[a] = enc[STATIC[view]]
        plain.append(a)

    # endereços: fixos no lugar; os outros no espaço livre (iguais compartilham)
    used = sorted((a, a + len(enc[a])) for a in FIXED)
    for (s1, e1), (s2, _) in zip(used, used[1:]):
        if e1 > s2:
            raise ValueError(f"o quadro em 0x{s1:08X} invade o de 0x{s2:08X}")
    holes = []
    for s, e in regs:
        cur = s
        for us, ue in used:
            if us >= e or ue <= cur:
                continue
            if us > cur:
                holes.append([cur, us])
            cur = max(cur, ue)
        if cur < e:
            holes.append([cur, e])
    placed = {a: a for a in FIXED}
    where = {}
    for a in FIXED:
        where.setdefault(enc[a], a)
    for a in sorted(enc, key=lambda k: -len(enc[k])):
        if a in placed:
            continue
        if enc[a] in where:
            placed[a] = where[enc[a]]
            continue
        n = len(enc[a])
        for hole in holes:
            s = (hole[0] + 3) & ~3
            if s + n <= hole[1]:
                placed[a] = where[enc[a]] = s
                hole[0] = s + n
                break
        else:
            raise ValueError("os quadros não cabem no espaço do executável")
    frames = {where[b]: b for b in set(enc.values()) if b in where}
    frames.update({a: enc[a] for a in FIXED})

    table = {}
    for t in range(*ANIM_TABLE, 4):
        v = struct.unpack_from("<I", exe, _off(t))[0]
        if v in placed and placed[v] != v:
            table[t] = struct.pack("<I", placed[v])

    for (cx, cy) in free:                  # o espaço do gol começa limpo
        for y in range(8):
            o = (cy * 8 + y) * 128 + cx * 4
            page[o:o + 4] = bytes(4)
    for (u, v), c in pk.page.items():
        o = v * 128 + u // 2
        page[o] = (page[o] & 0xF0) | c if u % 2 == 0 else (page[o] & 0x0F) | c << 4
    return {"page": bytes(page), "regions": regs, "frames": frames, "table": table,
            "stats": {"celulas": len(free) - len(pk.free), "celulas_livres": len(free),
                      "ondulacoes": len(params), "ondulacoes_proprias": len(done),
                      "ondulacoes_aproximadas": len(plain),
                      "bytes": sum(len(b) for b in frames.values()),
                      "bytes_regiao": sum(e - s for s, e in regs)}}


def _editor_file(ws: Workspace, mod: str) -> str:
    import os
    return os.path.join(ws.mod_dir(mod), "_editor", "rede.json")


def apply(ws: Workspace, mod: str, key: str) -> dict:
    """Grava o tipo de rede no mod: página (nas duas cópias), quadros e tabela."""
    import json
    import os
    if key == "original":
        revert(ws, mod)
        return {"tipo": key, "stats": {}}
    r = build(ws, key)
    for path, off in PAGE_COPIES:
        data = bytearray(ws.read_effective(mod, path))
        data[off:off + PAGE_SIZE] = r["page"]
        ws.write_mod_file(mod, path, bytes(data))
    exe = bytearray(ws.read_effective(mod, EXE_NAME))
    for s, e in r["regions"]:
        exe[_off(s):_off(e)] = bytes(e - s)
    for a, b in r["frames"].items():
        exe[_off(a):_off(a) + len(b)] = b
    for a, b in r["table"].items():
        exe[_off(a):_off(a) + 4] = b
    ws.write_mod_file(mod, EXE_NAME, bytes(exe))
    p = _editor_file(ws, mod)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump({"tipo": key}, f)
    return {"tipo": key, "stats": r["stats"]}


def revert(ws: Workspace, mod: str):
    """Volta o gol original (página, quadros e tabela). A paleta não é mexida."""
    import os
    o = ws.read_original(EXE_NAME)
    for path, off in PAGE_COPIES:
        orig = ws.read_original(path)
        data = bytearray(ws.read_effective(mod, path))
        data[off:off + PAGE_SIZE] = orig[off:off + PAGE_SIZE]
        ws.write_mod_file(mod, path, bytes(data))
    exe = bytearray(ws.read_effective(mod, EXE_NAME))
    for s, e in region(o):
        exe[_off(s):_off(e)] = o[_off(s):_off(e)]
    exe[_off(ANIM_TABLE[0]):_off(ANIM_TABLE[1])] = o[_off(ANIM_TABLE[0]):_off(ANIM_TABLE[1])]
    ws.write_mod_file(mod, EXE_NAME, bytes(exe))
    try:
        os.remove(_editor_file(ws, mod))
    except OSError:
        pass


def current(ws: Workspace, mod: str | None) -> str:
    """Tipo de rede gravado no mod ("original" se nenhum)."""
    import json
    if not mod:
        return "original"
    try:
        with open(_editor_file(ws, mod), encoding="utf-8") as f:
            return json.load(f).get("tipo") or "original"
    except (OSError, ValueError):
        return "original"


def preview_png(key: str, view: str = "B", scale: int = 2, palette=None) -> bytes:
    """Prévia do gol inteiro (quadro principal + lateral do fundo), PNG transparente."""
    m, f = VIEWS[view], VIEWS["F" + view]       # poste de lá = poste de cá + (-96, -96)
    ox, oy = m["px"] - WIDTH - f["px"], m["py"] - WIDTH - f["py"]
    img = {(x + ox, y + oy): c for (x, y), c in render(key, "F" + view).items()}
    img.update(render(key, view))
    pal = palette or [(0, 0, 0, 0)] + [(220, 220, 200, 255)] * 15
    xs = [x for x, _ in img]
    ys = [y for _, y in img]
    x0, y0 = min(xs) - 1, min(ys) - 1
    w, h = (max(xs) - x0 + 2) * scale, (max(ys) - y0 + 2) * scale
    buf = bytearray(w * h * 4)
    for (x, y), c in img.items():
        col = bytes(pal[c])
        for yy in range(scale):
            o = (((y - y0) * scale + yy) * w + (x - x0) * scale) * 4
            buf[o:o + 4 * scale] = col * scale
    return png.write_rgba(w, h, bytes(buf))
