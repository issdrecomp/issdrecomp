"""Exportar/importar imagens PIC (gráficos comprimidos dos .DAT) como PNG.

Cores: o PIC guarda 15 bits por cor. Pixel 0 é transparente no PS1, então ele
vira alfa 0 no PNG; preto opaco no PNG vira (1,1,1), como o próprio jogo faz.
Imagens de 4/8 bpp: por padrão a paleta original é mantida (cada pixel vai para
a cor mais próxima), o que preserva os índices usados por CLUTs trocadas em
tempo de execução (bandeiras, gramados). Paletas zeradas (cores definidas pelo
jogo) são exportadas como tons de cinza = índice.
"""
from __future__ import annotations

from . import container, pic, png, tim


def _rgba15(c: int):
    if c == 0:
        return (0, 0, 0, 0)
    r, g, b = (c & 31) << 3, ((c >> 5) & 31) << 3, ((c >> 10) & 31) << 3
    return (r | r >> 5, g | g >> 5, b | b >> 5, 255)


def _to15(r, g, b, a) -> int:
    if a < 128:
        return 0
    c = (r >> 3) | ((g >> 3) << 5) | ((b >> 3) << 10)
    return c or 0x0421


def _palette_rgba(img: pic.PicImage):
    pal = img.palette
    n = 16 if img.depth == 4 else 256
    if not any(pal):  # paleta definida em tempo de execução
        step = 255 // (n - 1)
        return [(i * step, i * step, i * step, 255) for i in range(n)], True
    return [_rgba15(c & 0x7FFF) for c in pal] + [(0, 0, 0, 0)] * (n - len(pal)), False


def to_png(entry: bytes) -> bytes:
    img = pic.decode(entry)
    if img.depth <= 8:
        pal, _ = _palette_rgba(img)
        px = [pal[i] for i in img.pixels]
    else:
        px = [_rgba15(c) for c in img.pixels]
    return png.write_rgba(img.width, img.height, b"".join(bytes(p) for p in px))


def from_png(entry: bytes, png_bytes: bytes, new_palette: bool = False) -> bytes:
    img = pic.decode(entry)
    w, h, rgba = png.read_rgba(png_bytes)
    if (w, h) != (img.width, img.height):
        raise ValueError(f"a imagem precisa ter {img.width}x{img.height} pixels (recebida {w}x{h})")
    px = [tuple(rgba[i:i + 4]) for i in range(0, len(rgba), 4)]
    if img.depth <= 8:
        pal, gray = _palette_rgba(img)
        orig_idx = list(img.pixels)
        keep = not (new_palette and not gray)
        if not keep:
            n = len(pal)
            q = tim._quantize(px, n)
            raw = []
            for (r, g, b, a) in q:
                c = _to15(r, g, b, a)
                # X68000: G5 R5 B5 I1
                raw.append((((c >> 5) & 31) << 11) | ((c & 31) << 6) | (((c >> 10) & 31) << 1))
            img.palette_raw = raw
            pal = [_rgba15(c & 0x7FFF) for c in img.palette]
        cache = {}
        out = []
        for i, p in enumerate(px):
            # pixel com a mesma cor de antes: mantém o índice (paletas têm cores
            # repetidas e o jogo pode aplicar CLUTs diferentes a cada índice)
            if keep and i < len(orig_idx) and orig_idx[i] < len(pal) and \
                    (pal[orig_idx[i]] == p or (p[3] < 128 and pal[orig_idx[i]][3] == 0)):
                out.append(orig_idx[i])
                continue
            k = cache.get(p)
            if k is None:
                k = cache[p] = tim._nearest(pal, *p)
            out.append(k)
        img.pixels = out
    else:
        img.pixels = [_to15(*p) for p in px]
    return pic.compress(img)


def file_images(data: bytes) -> list[dict]:
    return container.pics(data)


def export_png(data: bytes, entry: str) -> bytes:
    return to_png(container.get(data, entry))


def import_png(data: bytes, entry: str, png_bytes: bytes, new_palette: bool = False) -> bytes:
    new_entry = from_png(container.get(data, entry), png_bytes, new_palette)
    return container.replace(data, entry, new_entry)
