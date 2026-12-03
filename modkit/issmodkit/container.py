"""Contêineres .DAT do ISS Deluxe: u32 N, u32 offsets[N] (relativos ao início), dados.

Entradas podem ser contêineres aninhados. Cada entrada é endereçada por um
caminho de índices, ex. "0/2" = entrada 2 do contêiner que está na entrada 0.
Ao trocar uma entrada, os offsets são recalculados (alinhamento de 4 bytes) e o
arquivo pode mudar de tamanho; o construtor de mods realoca se precisar.
"""
from __future__ import annotations

import struct

from . import pic


def _is_container(data: bytes, b: int, e: int) -> bool:
    if e - b < 8 or data[b:b + 3] == b"PIC":
        return False
    n = struct.unpack_from("<I", data, b)[0]
    if not (1 <= n < 4096) or b + 4 + 4 * n > e:
        return False
    offs = struct.unpack_from(f"<{n}I", data, b + 4)
    return offs[0] == 4 + 4 * n and all(offs[i] <= offs[i + 1] for i in range(n - 1)) and b + offs[-1] <= e


def entries(data: bytes, base: int = 0, end: int | None = None, prefix: str = ""):
    """Gera (caminho, offset_absoluto, bytes) das folhas."""
    end = len(data) if end is None else end
    if not _is_container(data, base, end):
        yield prefix.rstrip("/") or "-", base, data[base:end]
        return
    n = struct.unpack_from("<I", data, base)[0]
    offs = struct.unpack_from(f"<{n}I", data, base + 4)
    for i in range(n):
        s = base + offs[i]
        e = base + offs[i + 1] if i + 1 < n else end
        if _is_container(data, s, e):
            yield from entries(data, s, e, f"{prefix}{i}/")
        else:
            yield f"{prefix}{i}", s, data[s:e]


def get(data: bytes, path: str) -> bytes:
    for p, _, b in entries(data):
        if p == path:
            return b
    raise KeyError(path)


def replace(data: bytes, path: str, new: bytes) -> bytes:
    """Devolve o contêiner com a entrada `path` trocada por `new`."""
    if path == "-":
        return new
    idx = [int(x) for x in path.split("/")]
    return _replace(data, idx, new)


def _replace(data: bytes, idx: list, new: bytes) -> bytes:
    n = struct.unpack_from("<I", data, 0)[0]
    offs = list(struct.unpack_from(f"<{n}I", data, 4)) + [len(data)]
    parts = [data[offs[i]:offs[i + 1]] for i in range(n)]
    i = idx[0]
    parts[i] = _replace(parts[i], idx[1:], new) if len(idx) > 1 else new
    out = bytearray(struct.pack("<I", n) + bytes(4 * n))
    for k, part in enumerate(parts):
        out += bytes(-len(out) % 4)
        struct.pack_into("<I", out, 4 + 4 * k, len(out))
        out += part
    return bytes(out)


def pics(data: bytes) -> list[dict]:
    """Imagens PIC de um arquivo (cabeçalho apenas, sem decodificar o corpo)."""
    out = []
    for path, off, b in entries(data):
        if b[:3] != b"PIC":
            continue
        try:
            z = b.index(0, b.index(0x1A))
            reserved, depth, w, h = struct.unpack_from(">HHHH", b, z + 1)
        except (ValueError, struct.error):
            continue
        out.append({"entry": path, "offset": off, "width": w, "height": min(h, 256),
                    "depth": depth or 8})
    return out


def decode_pic(data: bytes, path: str) -> pic.PicImage:
    return pic.decode(get(data, path))
