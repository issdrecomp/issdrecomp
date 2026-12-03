"""ISS Deluxe (PS1, SLES-00511) image codec.

The "compression" inside the .DAT containers is NOT an LZ scheme: every compressed
entry is an X68000-style "PIC" image (Yanagisawa PIC format, as used by many Japanese
PC tools), decoded by the game routines

    0x8001dac4  load_pic_direct(src, vram_x, vram_y)          -> always 16bpp in VRAM
    0x8001dbe4  load_pic_indexed(src, x, y, clut_x, clut_y)   -> 4/8bpp texture + CLUT
    0x8001de80  pic_read_header      0x8001e050  pic_decode_body
    0x8001e4e8  getbits(n)           0x8001e5f8  getbit()      0x8001e680 next byte
    0x8001e214  read_length          0x8001e268  read_color
    0x8001e13c  read_chain           0x8001e320  colour-cache init (128-entry LRU list
                                                  at 0x801853a8, head index at gp+0x2d10)

Bitstream: MSB-first. Layout:
    "PIC" <free text> 0x1A <bytes until 0x00> u16be reserved, u16be depth (0 => 8),
    u16be width, u16be height (clamped to 256),
    [palette: 16 (depth 4) or 256 (depth 8) entries of 16 bits: G5 R5 B5 I1]
    body: repeat { length L (unary-prefixed Elias-gamma-like code);
                   L-1 pixels copy current colour (switching to chain-marked colours);
                   one new colour; 1 bit "chain follows" [+ chain codes] }

API
    decode(data, pos=0) -> PicImage            full decode (pixels as list of ints)
    decompress(data, pos=0) -> bytes           VRAM-ready payload as uploaded by the
                                               game (16bpp: u16le BGR555 per pixel;
                                               8bpp/4bpp: packed indices, low nibble first)
    compress(img: PicImage) -> bytes           encoder producing a stream the game decodes
    iter_container(data) -> [(offset, bytes)]  walk (nested) .DAT containers
"""
import struct
from dataclasses import dataclass, field

__all__ = ['PicImage', 'decode', 'decompress', 'compress', 'iter_container',
           'palette_to_psx', 'to_rgb']


@dataclass
class PicImage:
    width: int
    height: int
    depth: int                      # 4, 8 (indexed), 15, 16 (direct colour)
    pixels: list                    # palette indices, or PSX BGR555 (no STP bit)
    palette_raw: list = field(default_factory=list)   # X68K G5R5B5I1 words as stored
    tag: bytes = b''                # text between "PIC" and 0x1A (e.g. b'/MM/XSS/:')
    extra: bytes = b''              # bytes between 0x1A and the 0x00 terminator
    reserved: int = 0
    depth_raw: int = None           # depth field as stored (0 means 8)
    used: int = 0                   # compressed bytes consumed (bytes touched)

    @property
    def palette(self):
        return palette_to_psx(self.palette_raw)


def palette_to_psx(raw):
    """Same conversion as the game (0x8001df94..): I bit forces colour (1,1,1);
    non-black entries get the STP bit 0x8000; pure black stays 0 (transparent)."""
    out = []
    for w in raw:
        g, r, b, i = w >> 11 & 31, w >> 6 & 31, w >> 1 & 31, w & 1
        if i:
            g = r = b = 1
        out.append((0x8000 | b << 10 | g << 5 | r) if (g | r | b) else 0)
    return out


# ----------------------------------------------------------------------------- bits
class _BitReader:
    def __init__(s, d, pos):
        s.d, s.p, s.n = d, pos, 8
        s.cur = d[pos]

    def bit(s):
        if s.n == 0:
            s.p += 1
            s.cur = s.d[s.p] if s.p < len(s.d) else 0
            s.n = 8
        s.n -= 1
        b = s.cur >> 7
        s.cur = (s.cur << 1) & 0xff
        return b

    def bits(s, k):
        v = 0
        for _ in range(k):
            v = (v << 1) | s.bit()
        return v


class _BitWriter:
    def __init__(s):
        s.out = bytearray(); s.acc = 0; s.n = 0

    def bits(s, v, k):
        for i in range(k - 1, -1, -1):
            s.acc = (s.acc << 1) | ((v >> i) & 1); s.n += 1
            if s.n == 8:
                s.out.append(s.acc); s.acc = 0; s.n = 0

    def bit(s, b):
        s.bits(b, 1)

    def getvalue(s):
        out = bytearray(s.out)
        if s.n:
            out.append(s.acc << (8 - s.n))
        return bytes(out)


# ------------------------------------------------------------------- colour cache
class _Cache:
    """128-entry circular doubly linked list (game: 12-byte nodes {col,prev,next})."""
    def __init__(s):
        s.col = [0] * 128
        s.prv = [(i - 1) & 127 for i in range(128)]
        s.nxt = [(i + 1) & 127 for i in range(128)]
        s.cur = 0

    def new(s, c):            # 0x8001e38c (store into oldest slot = cur.next)
        e = s.nxt[s.cur]; s.col[e] = c; s.cur = e

    def use(s, i):            # 0x8001e3e0 (move i right after cur, make it cur)
        cur = s.cur
        if i != cur:
            s.prv[s.nxt[i]] = s.prv[i]; s.nxt[s.prv[i]] = s.nxt[i]
            s.prv[s.nxt[cur]] = i; s.nxt[i] = s.nxt[cur]; s.nxt[cur] = i; s.prv[i] = cur
            s.cur = i
        return s.col[i]


def _x68k_to_psx(v15):        # GGGGGRRRRRBBBBB -> BBBBBGGGGGRRRRR
    return ((v15 >> 5) & 0x3ff) | ((v15 & 0x1f) << 10)


def _psx_to_x68k(c):
    return ((c & 0x3ff) << 5) | ((c >> 10) & 0x1f)


# ------------------------------------------------------------------------- decode
def decode(data, pos=0, trace=None):
    br = _BitReader(data, pos)
    if bytes(br.bits(8) for _ in range(3)) != b'PIC':
        raise ValueError('not a PIC stream at 0x%x' % pos)
    tag = bytearray()
    while True:
        c = br.bits(8)
        if c == 0x1a:
            break
        tag.append(c)
    extra = bytearray()
    while True:
        c = br.bits(8)
        if c == 0:
            break
        extra.append(c)
    rsv = br.bits(16)
    depth_raw = br.bits(16)
    depth = depth_raw or 8
    w = br.bits(16)
    h = min(br.bits(16), 256)
    pal = []
    if depth <= 8:
        n = (16 if depth == 4 else 0) + (256 if depth == 8 else 0)
        pal = [br.bits(16) for _ in range(n)]
    if depth > 16:
        raise ValueError('unsupported depth %d' % depth)

    cache = _Cache()

    def read_color():
        if depth < 15:
            return br.bits(depth)
        if br.bit():
            i = br.bits(7)
            if trace is not None: trace.append(('cache', i))
            return cache.use(i)
        c = _x68k_to_psx(br.bits(15)); cache.new(c)
        if trace is not None: trace.append(('new', c))
        if depth == 16:
            br.bit()                     # intensity bit, ignored by the game
        return c

    def read_len():
        n = 1
        while br.bit():
            n += 1
        return br.bits(n) + (1 << n) - 1

    N = w * h
    buf = [0] * N
    p = -1
    cur = 0
    done = False
    while not done:
        ln = read_len()
        if trace is not None: trace.append(('len', ln))
        for _ in range(ln - 1):
            p += 1
            if p >= N:
                done = True; break
            v = buf[p]
            if v:
                cur = v & 0x7fff
            buf[p] = cur
        if done:
            break
        p += 1
        if p >= N:
            break
        cur = read_color()
        buf[p] = cur
        if br.bit():
            q = p; mark = cur | 0x8000
            while True:
                c = br.bits(2)
                if trace is not None: trace.append(('ch', c))
                if c == 0:
                    if not br.bit():
                        break
                    q += 2 if br.bit() else -2
                elif c == 1:
                    q -= 1
                elif c == 3:
                    q += 1
                q += w
                if 0 <= q < N:
                    buf[q] = mark
    return PicImage(w, h, depth, buf, pal, bytes(tag), bytes(extra), rsv, depth_raw,
                    br.p + 1 - pos)


def decompress(data, pos=0):
    """Return the payload exactly as the game uploads it to VRAM via 0x8001dbe4
    (indexed images packed; direct-colour images as little-endian u16)."""
    img = decode(data, pos)
    px = img.pixels
    if img.depth == 4:
        return b''.join(struct.pack('<H', px[i] | px[i + 1] << 4 | px[i + 2] << 8 | px[i + 3] << 12)
                        for i in range(0, len(px) & ~3, 4))
    if img.depth == 8:
        return bytes(v & 0xff for v in px[:len(px) & ~1])
    return struct.pack('<%dH' % len(px), *px)


def to_rgb(img):
    """Pixels as 15-bit PSX colours (palette applied as in 0x8001dac4)."""
    if img.depth <= 8:
        pal = img.palette
        return [pal[i] for i in img.pixels]
    return list(img.pixels)


# ------------------------------------------------------------------------- encode
def compress(img, chains=True):
    """Encode a PicImage. Output decodes (game routine / decode()) to img.pixels."""
    w, h, depth = img.width, img.height, img.depth
    px = img.pixels
    N = w * h
    bw = _BitWriter()
    for b in b'PIC' + img.tag + b'\x1a' + img.extra + b'\x00':
        bw.bits(b, 8)
    bw.bits(img.reserved, 16)
    bw.bits(depth if img.depth_raw is None else img.depth_raw, 16)
    bw.bits(w, 16); bw.bits(h, 16)
    if depth <= 8:
        n = 16 if depth == 4 else 256
        pal = list(img.palette_raw) + [0] * (n - len(img.palette_raw))
        for v in pal[:n]:
            bw.bits(v, 16)

    # change points: pixel 0 (decoder starts with current colour 0) + colour changes
    change = [False] * N
    prev = 0
    for i in range(N):
        if px[i] != prev:
            change[i] = True
        prev = px[i]
    claimed = [False] * N
    cache = _Cache()

    def write_color(c):
        if depth < 15:
            bw.bits(c, depth); return
        # find c in cache, prefer the current/most recent occurrence
        idx = -1
        j = cache.cur
        for _ in range(128):
            if cache.col[j] == c:
                idx = j; break
            j = cache.prv[j]
        if idx >= 0:
            bw.bit(1); bw.bits(idx, 7); cache.use(idx)
        else:
            bw.bit(0); bw.bits(_psx_to_x68k(c), 15); cache.new(c)
            if depth == 16:
                bw.bit(0)

    def write_len(L):
        n = (L + 1).bit_length() - 1                # 2^n - 1 <= L <= 2^(n+1) - 2
        for _ in range(n - 1):
            bw.bit(1)
        bw.bit(0)
        bw.bits(L + 1 - (1 << n), n)

    # x offsets in preference order -> chain code
    OFFS = ((0, (2, 2)), (-1, (1, 2)), (1, (3, 2)), (-2, (0b0010, 4)), (2, (0b0011, 4)))
    last = -1
    for p in range(N):
        if not change[p] or claimed[p]:
            continue
        write_len(p - last)
        last = p
        c = px[p]
        write_color(c)
        if not chains:
            bw.bit(0); continue
        codes = []
        q = p
        while q + w < N:
            x = q % w
            nxt = None
            for dx, code in OFFS:
                if 0 <= x + dx < w:
                    t = q + w + dx
                    if change[t] and not claimed[t] and px[t] == c:
                        nxt = (t, code); break
            if nxt is None:
                break
            q = nxt[0]; claimed[q] = True; codes.append(nxt[1])
        if codes:
            bw.bit(1)
            for v, k in codes:
                bw.bits(v, k)
            bw.bits(0, 3)                      # 00 + 0 = end of chain
        else:
            bw.bit(0)
    write_len(N - last)                        # final run reaches the end -> stop
    out = bw.getvalue()
    out += b'\x00' * (-len(out) % 4)           # containers keep entries 4-aligned
    return out


# ---------------------------------------------------------------------- container
def iter_container(data, base=0, end=None, recurse=True):
    """Yield (absolute_offset, entry_bytes) for leaf entries of a .DAT container.
    Format: u32 N, u32 offsets[N] (relative to container start), data. Nested
    containers are detected heuristically (first offset == 4+4N, monotonic)."""
    if end is None:
        end = len(data)

    def is_container(b, e):
        if e - b < 8:
            return False
        n = struct.unpack_from('<I', data, b)[0]
        if not (1 <= n < 4096) or b + 4 + 4 * n > e:
            return False
        offs = struct.unpack_from('<%dI' % n, data, b + 4)
        return offs[0] == 4 + 4 * n and all(offs[i] <= offs[i + 1] for i in range(n - 1)) \
            and b + offs[-1] <= e

    if not is_container(base, end):
        yield base, data[base:end]; return
    n = struct.unpack_from('<I', data, base)[0]
    offs = struct.unpack_from('<%dI' % n, data, base + 4)
    for i in range(n):
        s = base + offs[i]
        e = base + offs[i + 1] if i + 1 < n else end
        if recurse and data[s:s + 3] != b'PIC' and is_container(s, e):
            yield from iter_container(data, s, e, True)
        else:
            yield s, data[s:e]


if __name__ == '__main__':
    import sys
    d = open(sys.argv[1], 'rb').read()
    for off, ent in iter_container(d):
        if ent[:3] == b'PIC':
            im = decode(ent)
            print('0x%06x %6d PIC depth=%2d %3dx%3d tag=%r used=%d' %
                  (off, len(ent), im.depth, im.width, im.height, im.tag, im.used))
        else:
            print('0x%06x %6d raw  %s' % (off, len(ent), ent[:16].hex()))
