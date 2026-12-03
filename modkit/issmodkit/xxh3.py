"""XXH3-64 sem semente (chave padrão), em Python puro.

É o hash que o psxrecomp usa (formato DuckStation) para identificar texturas e
paletas nos pacotes de texturas HD. Reimplementado a partir do xxHash v0.8.3
(BSD-2-Clause, Yann Collet), em ``ISSDeluxeRecomp/psxrecomp/runtime/third_party/xxhash.h``.
Conferido com os vetores de ``psxrecomp/docs/DUCKSTATION_TEXTURE_FORMAT.md``.
"""
from __future__ import annotations

import struct

M = (1 << 64) - 1
P32_1, P32_2, P32_3 = 0x9E3779B1, 0x85EBCA77, 0xC2B2AE3D
P64_1, P64_2, P64_3, P64_4, P64_5 = (0x9E3779B185EBCA87, 0xC2B2AE3D27D4EB4F, 0x165667B19E3779F9,
                                     0x85EBCA77C2B2AE63, 0x27D4EB2F165667C5)
MX1, MX2 = 0x165667919E3779F9, 0x9FB21C651E98DF25
SECRET = bytes.fromhex(
    "b8fe6c3923a44bbe7c01812cf721ad1cded46de9839097db7240a4a4b7b3671f"
    "cb79e64eccc0e578825ad07dccff7221b8084674f743248ee03590e6813a264c"
    "3c2852bb91c300cb88d0658b1b532ea371644897a20df94e3819ef46a9deacd8"
    "a8fa763fe39c343ff9dcbbc7c70b4f1d8a51e04bcdb45931c89f7ec9d9787364"
    "eac5ac8334d3ebc3c581a0fffa1363eb170ddd51b7f0da49d316552629d4689e"
    "2b16be587d47a1fc8ff8b8d17ad031ce45cb3a8f95160428afd7fbcabb4b407e")


def _r64(b, o):
    return struct.unpack_from("<Q", b, o)[0]


def _r32(b, o):
    return struct.unpack_from("<I", b, o)[0]


def _rotl(x, r):
    return ((x << r) | (x >> (64 - r))) & M


def _fold(a, b):
    p = (a & M) * (b & M)
    return (p ^ (p >> 64)) & M


def _avalanche64(h):
    h ^= h >> 33
    h = (h * P64_2) & M
    h ^= h >> 29
    h = (h * P64_3) & M
    return h ^ (h >> 32)


def _avalanche(h):
    h ^= h >> 37
    h = (h * MX1) & M
    return h ^ (h >> 32)


def _rrmxmx(h, n):
    h ^= _rotl(h, 49) ^ _rotl(h, 24)
    h = (h * MX2) & M
    h ^= ((h >> 35) + n) & M
    h = (h * MX2) & M
    return h ^ (h >> 28)


def _mix16(d, o, so):
    return _fold(_r64(d, o) ^ _r64(SECRET, so), _r64(d, o + 8) ^ _r64(SECRET, so + 8))


def _long(d: bytes) -> int:
    n = len(d)
    acc = [P32_3, P64_1, P64_2, P64_3, P64_4, P32_2, P64_5, P32_1]
    stripes_per_block = (len(SECRET) - 64) // 8
    block = 64 * stripes_per_block

    def stripe(o, so):
        for lane in range(8):
            v = _r64(d, o + lane * 8)
            k = v ^ _r64(SECRET, so + lane * 8)
            acc[lane ^ 1] = (acc[lane ^ 1] + v) & M
            acc[lane] = (acc[lane] + (k & 0xFFFFFFFF) * (k >> 32)) & M

    nb = (n - 1) // block
    for b in range(nb):
        for s in range(stripes_per_block):
            stripe(b * block + s * 64, s * 8)
        for lane in range(8):  # scramble
            a = acc[lane]
            a ^= a >> 47
            a ^= _r64(SECRET, len(SECRET) - 64 + lane * 8)
            acc[lane] = (a * P32_1) & M
    for s in range(((n - 1) - block * nb) // 64):
        stripe(nb * block + s * 64, s * 8)
    stripe(n - 64, len(SECRET) - 64 - 7)
    r = (n * P64_1) & M
    for i in range(4):
        r = (r + _fold(acc[2 * i] ^ _r64(SECRET, 11 + 16 * i), acc[2 * i + 1] ^ _r64(SECRET, 11 + 16 * i + 8))) & M
    return _avalanche(r)


def xxh3_64(d: bytes) -> int:
    n = len(d)
    if n == 0:
        return _avalanche64(_r64(SECRET, 56) ^ _r64(SECRET, 64))
    if n <= 3:
        c = (d[0] << 16) | (d[n >> 1] << 24) | d[n - 1] | (n << 8)
        return _avalanche64(c ^ (_r32(SECRET, 0) ^ _r32(SECRET, 4)))
    if n <= 8:
        flip = _r64(SECRET, 8) ^ _r64(SECRET, 16)
        v = (_r32(d, n - 4) + (_r32(d, 0) << 32)) & M
        return _rrmxmx(v ^ flip, n)
    if n <= 16:
        lo = _r64(d, 0) ^ (_r64(SECRET, 24) ^ _r64(SECRET, 32))
        hi = _r64(d, n - 8) ^ (_r64(SECRET, 40) ^ _r64(SECRET, 48))
        swap = int.from_bytes(lo.to_bytes(8, "little"), "big")
        return _avalanche((n + swap + hi + _fold(lo, hi)) & M)
    if n <= 128:
        acc = (n * P64_1) & M
        if n > 32:
            if n > 64:
                if n > 96:
                    acc += _mix16(d, 48, 96) + _mix16(d, n - 64, 112)
                acc += _mix16(d, 32, 64) + _mix16(d, n - 48, 80)
            acc += _mix16(d, 16, 32) + _mix16(d, n - 32, 48)
        acc += _mix16(d, 0, 0) + _mix16(d, n - 16, 16)
        return _avalanche(acc & M)
    if n <= 240:
        acc = (n * P64_1) & M
        for i in range(8):
            acc += _mix16(d, 16 * i, 16 * i)
        end = _mix16(d, n - 16, 136 - 17)
        acc = _avalanche(acc & M)
        for i in range(8, n // 16):
            end += _mix16(d, 16 * i, 16 * (i - 8) + 3)
        return _avalanche((acc + end) & M)
    return _long(d)


def hex16(d: bytes) -> str:
    return "%016X" % xxh3_64(d)
