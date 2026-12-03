"""SPU-ADPCM do PlayStation (blocos de 16 bytes = 28 amostras) e WAV.

Bloco: byte 0 = filtro (bits 4-6) | shift (bits 0-3); byte 1 = flags
(bit 0 = fim, bit 1 = repetir/continuar, bit 2 = início de loop); 14 bytes de nibbles.
"""
from __future__ import annotations

import io
import struct
import wave

FILTERS = ((0, 0), (60, 0), (115, -52), (98, -55), (122, -60))


def decode(data: bytes, start: int = 0, end: int | None = None) -> list[int]:
    end = len(data) if end is None else end
    out = []
    s1 = s2 = 0
    for p in range(start, end - 15, 16):
        hdr = data[p]
        shift = hdr & 15
        f = min((hdr >> 4) & 7, 4)
        k0, k1 = FILTERS[f]
        if shift > 12:
            shift = 9
        for b in data[p + 2:p + 16]:
            for nib in (b & 15, b >> 4):
                v = nib - 16 if nib >= 8 else nib
                v = (v << 12) >> shift
                v += (s1 * k0 + s2 * k1 + 32) >> 6
                v = -32768 if v < -32768 else (32767 if v > 32767 else v)
                out.append(v)
                s2, s1 = s1, v
    return out


def encode(samples: list[int], loop: bool = False) -> bytes:
    """Codifica PCM 16 bits em ADPCM. Último bloco com flag de fim (1) como no jogo."""
    n = len(samples)
    pad = (-n) % 28
    samples = list(samples) + [0] * pad
    out = bytearray()
    s1 = s2 = 0
    nblocks = len(samples) // 28
    for bi in range(nblocks):
        blk = samples[bi * 28:(bi + 1) * 28]
        best = None
        for f, (k0, k1) in enumerate(FILTERS):
            # estima o shift pelo maior resíduo com este filtro
            a1, a2 = s1, s2
            peak = 0
            for x in blk:
                r = x - ((a1 * k0 + a2 * k1 + 32) >> 6)
                peak = max(peak, abs(r))
                a2, a1 = a1, x
            # menor passo (1 << e) em que o resíduo cabe em 4 bits com sinal
            e = 0
            while e < 12 and peak > (7 << e) + (1 << e) // 2:
                e += 1
            shift = 12 - e
            for sh in (shift, min(12, shift + 1), max(0, shift - 1)):
                a1, a2 = s1, s2
                err = 0
                nibs = []
                for x in blk:
                    pred = (a1 * k0 + a2 * k1 + 32) >> 6
                    q = ((x - pred) << sh) + (1 << 11)
                    q >>= 12
                    q = -8 if q < -8 else (7 if q > 7 else q)
                    v = ((q << 12) >> sh) + pred
                    v = -32768 if v < -32768 else (32767 if v > 32767 else v)
                    err += (x - v) * (x - v)
                    nibs.append(q & 15)
                    a2, a1 = a1, v
                if best is None or err < best[0]:
                    best = (err, f, sh, nibs, a1, a2)
        _, f, sh, nibs, s1, s2 = best
        flags = 2
        if bi == nblocks - 1:
            flags = 3 if loop else 1
        out += bytes([(f << 4) | sh, flags])
        out += bytes(nibs[i] | (nibs[i + 1] << 4) for i in range(0, 28, 2))
    return bytes(out)


def clips(data: bytes, min_blocks: int = 3) -> list[tuple[int, int]]:
    """Divide um banco ADPCM em clipes pela flag de fim. Devolve (início, fim) em bytes."""
    out = []
    start = 0
    for p in range(0, len(data) - 15, 16):
        if data[p + 1] & 1:
            end = p + 16
            if (end - start) // 16 >= min_blocks:
                out.append((start, end))
            start = end
    if len(data) - start >= min_blocks * 16 and any(data[start:]):
        out.append((start, len(data) - len(data) % 16))
    return out


def wav_bytes(samples: list[int], rate: int) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(struct.pack(f"<{len(samples)}h", *samples))
    return buf.getvalue()


def read_wav(data: bytes, rate: int) -> list[int]:
    """Lê WAV PCM 8/16 bits, mono ou estéreo, e reamostra para `rate` (interpolação linear)."""
    with wave.open(io.BytesIO(data), "rb") as w:
        ch, width, src_rate, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        raw = w.readframes(n)
    if width == 2:
        vals = struct.unpack(f"<{len(raw) // 2}h", raw)
    elif width == 1:
        vals = [(b - 128) << 8 for b in raw]
    else:
        raise ValueError("use WAV PCM de 8 ou 16 bits")
    mono = [sum(vals[i:i + ch]) // ch for i in range(0, len(vals), ch)]
    if src_rate == rate or not mono:
        return mono
    ratio = src_rate / rate
    out = []
    for i in range(int(len(mono) / ratio)):
        x = i * ratio
        j = int(x)
        t = x - j
        a = mono[j]
        b = mono[j + 1] if j + 1 < len(mono) else a
        out.append(int(a + (b - a) * t))
    return out
