"""Imagens TIM do PlayStation: leitura, exportação para PNG e importação de PNG.

Na importação, o tamanho e a profundidade de cor ficam iguais ao original (o jogo
espera o mesmo layout na VRAM). Em 4/8 bpp a paleta (CLUT) pode ser mantida
(cada pixel vai para a cor mais próxima) ou recalculada a partir da imagem nova.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass

from . import png

BPP = {0: 4, 1: 8, 2: 16, 3: 24}


@dataclass
class Tim:
    mode: int              # 0=4bpp 1=8bpp 2=16bpp 3=24bpp
    clut: list | None      # lista de paletas, cada uma lista de cores 16 bits
    clut_xy: tuple | None
    img_xy: tuple
    width: int             # em pixels
    height: int
    pixels: bytes          # dados crus da imagem
    raw_len: int           # bytes que o TIM ocupa no arquivo

    @property
    def bpp(self):
        return BPP[self.mode]


def parse(data: bytes, off: int = 0) -> Tim:
    magic, flags = struct.unpack_from("<II", data, off)
    if magic != 0x10:
        raise ValueError("não é TIM")
    mode = flags & 3
    p = off + 8
    clut = clut_xy = None
    if flags & 8:
        blen, cx, cy, cw, ch = struct.unpack_from("<IHHHH", data, p)
        colors = struct.unpack_from(f"<{cw * ch}H", data, p + 12)
        clut = [list(colors[i * cw:(i + 1) * cw]) for i in range(ch)]
        clut_xy = (cx, cy)
        p += blen
    blen, ix, iy, iw, ih = struct.unpack_from("<IHHHH", data, p)
    pix = data[p + 12:p + blen]
    # iw é contado em palavras de 16 bits da VRAM
    width = {0: iw * 4, 1: iw * 2, 2: iw, 3: iw * 2 // 3}[mode]
    return Tim(mode, clut, clut_xy, (ix, iy), width, ih, bytes(pix), p + blen - off)


def c16_to_rgba(c: int, alpha_zero: bool = True):
    r = (c & 31) << 3
    g = ((c >> 5) & 31) << 3
    b = ((c >> 10) & 31) << 3
    a = 0 if (alpha_zero and c == 0) else 255
    return r | (r >> 5), g | (g >> 5), b | (b >> 5), a


def rgba_to_c16(r, g, b, a) -> int:
    if a < 128:
        return 0
    c = (r >> 3) | ((g >> 3) << 5) | ((b >> 3) << 10)
    return c if c else 0x8000  # preto opaco: bit STP para não virar transparente


def indices(t: Tim) -> list[int]:
    out = []
    if t.mode == 0:
        for b in t.pixels:
            out += (b & 15, b >> 4)
    else:
        out = list(t.pixels)
    return out[: t.width * t.height]


def to_rgba(t: Tim, clut_index: int = 0) -> bytes:
    out = bytearray(t.width * t.height * 4)
    if t.mode in (0, 1):
        pal = [c16_to_rgba(c) for c in t.clut[clut_index]] if t.clut else \
            [(i * 17, i * 17, i * 17, 255) for i in range(256)]
        for i, k in enumerate(indices(t)):
            out[i * 4:i * 4 + 4] = bytes(pal[k] if k < len(pal) else (255, 0, 255, 255))
    elif t.mode == 2:
        for i, c in enumerate(struct.unpack_from(f"<{t.width * t.height}H", t.pixels)):
            out[i * 4:i * 4 + 4] = bytes(c16_to_rgba(c))
    else:
        for i in range(t.width * t.height):
            r, g, b = t.pixels[i * 3:i * 3 + 3]
            out[i * 4:i * 4 + 4] = bytes((r, g, b, 255))
    return bytes(out)


def to_png(data: bytes, off: int = 0, clut_index: int = 0) -> bytes:
    t = parse(data, off)
    return png.write_rgba(t.width, t.height, to_rgba(t, clut_index))


def _nearest(pal, r, g, b, a):
    if a < 128:
        for i, (pr, pg, pb, pa) in enumerate(pal):
            if pa == 0:
                return i
    best, bi = 1 << 30, 0
    for i, (pr, pg, pb, pa) in enumerate(pal):
        if pa == 0:
            continue
        d = (pr - r) ** 2 + (pg - g) ** 2 + (pb - b) ** 2
        if d < best:
            best, bi = d, i
    return bi


def _quantize(px: list, n: int) -> list:
    """Paleta por corte mediano simples (sem dependências)."""
    opaque = [p[:3] for p in px if p[3] >= 128]
    has_alpha = len(opaque) != len(px)
    slots = n - (1 if has_alpha else 0)
    boxes = [opaque] if opaque else []
    while boxes and len(boxes) < slots:
        boxes.sort(key=len, reverse=True)
        box = boxes.pop(0)
        if len(box) < 2:
            boxes.append(box)
            break
        ch = max(range(3), key=lambda k: max(p[k] for p in box) - min(p[k] for p in box))
        box.sort(key=lambda p: p[ch])
        mid = len(box) // 2
        boxes += [box[:mid], box[mid:]]
    pal = [(0, 0, 0, 0)] if has_alpha else []
    for box in boxes:
        r = sum(p[0] for p in box) // len(box)
        g = sum(p[1] for p in box) // len(box)
        b = sum(p[2] for p in box) // len(box)
        pal.append((r, g, b, 255))
    while len(pal) < n:
        pal.append((0, 0, 0, 255))
    return pal[:n]


def from_png(original: bytes, png_bytes: bytes, off: int = 0, new_palette: bool = False,
             clut_index: int = 0) -> bytes:
    """Gera um TIM com o mesmo layout do original a partir de um PNG do mesmo tamanho."""
    t = parse(original, off)
    w, h, rgba = png.read_rgba(png_bytes)
    if (w, h) != (t.width, t.height):
        raise ValueError(f"a imagem precisa ter {t.width}x{t.height} pixels (recebida {w}x{h})")
    px = [tuple(rgba[i:i + 4]) for i in range(0, len(rgba), 4)]
    out = bytearray(original[off:off + t.raw_len])
    img_start = t.raw_len - len(t.pixels)
    if t.mode in (0, 1):
        n = 16 if t.mode == 0 else 256
        if new_palette or not t.clut:
            pal = _quantize(px, n)
            if t.clut:
                cl_start = 8 + 12
                cw = len(t.clut[0])
                for i, c in enumerate(pal[:cw]):
                    struct.pack_into("<H", out, cl_start + (clut_index * cw + i) * 2, rgba_to_c16(*c))
                pal = [c16_to_rgba(rgba_to_c16(*c)) for c in pal]
        else:
            pal = [c16_to_rgba(c) for c in t.clut[clut_index]]
        cache = {}
        idx = []
        for p in px:
            k = cache.get(p)
            if k is None:
                k = cache[p] = _nearest(pal, *p)
            idx.append(k)
        if t.mode == 0:
            row = (len(t.pixels) // t.height) * 2  # largura em pixels incluindo enchimento
            data = bytearray(len(t.pixels))
            for y in range(t.height):
                for x in range(t.width):
                    i = y * row + x
                    k = idx[y * t.width + x]
                    data[i >> 1] |= k << (4 * (i & 1))
        else:
            data = bytearray(t.pixels)
            row = len(t.pixels) // t.height
            for y in range(t.height):
                for x in range(t.width):
                    data[y * row + x] = idx[y * t.width + x]
    elif t.mode == 2:
        data = bytearray()
        for p in px:
            data += struct.pack("<H", rgba_to_c16(*p))
    else:
        data = bytearray()
        for p in px:
            data += bytes(p[:3])
    out[img_start:img_start + len(data)] = data
    return bytes(original[:off]) + bytes(out) + bytes(original[off + t.raw_len:])


def find_tims(data: bytes, limit: int = 4096) -> list[int]:
    """Procura TIMs válidos dentro de um bloco de dados (para contêineres e texturas)."""
    found = []
    i = 0
    while i + 20 <= len(data) and len(found) < limit:
        if data[i] == 0x10 and data[i + 1:i + 4] == b"\0\0\0" and data[i + 4] in (0, 1, 2, 3, 8, 9) \
                and data[i + 5:i + 8] == b"\0\0\0":
            try:
                t = parse(data, i)
                if 0 < t.width <= 1024 and 0 < t.height <= 512 and i + t.raw_len <= len(data) \
                        and len(t.pixels) * 8 >= t.width * t.height * t.bpp:
                    if t.mode >= 2 or t.clut:
                        found.append(i)
                        i += t.raw_len
                        continue
            except (struct.error, ValueError, IndexError, ZeroDivisionError):
                pass
        i += 4
    return found
