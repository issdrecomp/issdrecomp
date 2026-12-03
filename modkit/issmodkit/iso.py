"""Leitura do disco do ISS Deluxe (BIN MODE2/2352, trilha única) e do ISO9660.

Só lê. Nunca grava no disco original: as mudanças viram operações de um .psxmod.
"""
from __future__ import annotations

import hashlib
import os
import struct
from dataclasses import dataclass, asdict

RAW = 2352
USER = 2048
USER_OFS = 24  # MODE2 Form 1: 12 sync + 4 header + 8 subheader


@dataclass
class DiscFile:
    path: str            # "SELECT/TEAM.DAT" (sem ";1")
    lba: int
    size: int
    xa_attr: int         # atributos XA (bit 0x2000 = Form 2 / XA intercalado)
    dir_lba: int         # setor do diretório que contém o registro
    rec_off: int         # deslocamento do registro dentro dos dados do diretório

    @property
    def sectors(self) -> int:
        return (self.size + USER - 1) // USER

    @property
    def is_form2(self) -> bool:
        # Atributo XA: 0x0800 = Form 1, 0x1000 = Form 2, 0x2000 = intercalado.
        # 0x3d55 (.STR de vídeo/XA) tem Form 2; 0x0d55 (dados) só Form 1.
        return bool(self.xa_attr & 0x1000)

    def to_json(self):
        return asdict(self)


class Disc:
    def __init__(self, bin_path: str):
        self.bin_path = bin_path
        self._f = open(bin_path, "rb")
        self.sector_count = os.path.getsize(bin_path) // RAW

    def close(self):
        self._f.close()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()

    def read_user(self, lba: int, count: int = 1) -> bytes:
        out = bytearray()
        for i in range(count):
            self._f.seek((lba + i) * RAW + USER_OFS)
            out += self._f.read(USER)
        return bytes(out)

    def read_file(self, df: DiscFile) -> bytes:
        return self.read_user(df.lba, df.sectors)[: df.size]

    def read_user_range(self, offset: int, length: int) -> bytes:
        """Fluxo 'disc_user' do psxrecomp: LBA*2048 + byte."""
        first = offset // USER
        last = (offset + length - 1) // USER
        data = self.read_user(first, last - first + 1)
        start = offset - first * USER
        return data[start : start + length]

    # ---- ISO9660 -------------------------------------------------------
    def files(self) -> list[DiscFile]:
        pvd = self.read_user(16)
        if pvd[1:6] != b"CD001":
            raise ValueError("disco sem volume ISO9660 no setor 16")
        root = pvd[156 : 156 + 34]
        out: list[DiscFile] = []
        self._walk(struct.unpack_from("<I", root, 2)[0], struct.unpack_from("<I", root, 10)[0], "", out)
        out.sort(key=lambda f: f.path)
        return out

    def _walk(self, lba: int, size: int, prefix: str, out: list):
        data = self.read_user(lba, (size + USER - 1) // USER)[:size]
        i = 0
        while i < len(data):
            n = data[i]
            if n == 0:  # registros não atravessam setores: pula para o próximo
                i = (i // USER + 1) * USER
                continue
            rec = data[i : i + n]
            name_len = rec[32]
            name = rec[33 : 33 + name_len]
            rec_off = i
            i += n
            if name in (b"\0", b"\1"):
                continue
            ext_lba = struct.unpack_from("<I", rec, 2)[0]
            ext_size = struct.unpack_from("<I", rec, 10)[0]
            flags = rec[25]
            text = name.decode("latin-1").split(";")[0]
            su = rec[33 + name_len + (0 if name_len % 2 else 1) :]
            xa = struct.unpack_from(">H", su, 4)[0] if len(su) >= 8 and su[6:8] == b"XA" else 0
            if flags & 2:
                self._walk(ext_lba, ext_size, prefix + text + "/", out)
            else:
                out.append(DiscFile(prefix + text, ext_lba, ext_size, xa, lba, rec_off))


def sha256_file(path: str, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def bin_from_cue(cue_path: str) -> str:
    """Devolve o .bin da trilha de dados (primeiro FILE) de um .cue."""
    base = os.path.dirname(os.path.abspath(cue_path))
    with open(cue_path, "r", encoding="latin-1") as f:
        for line in f:
            line = line.strip()
            if line.upper().startswith("FILE"):
                q1 = line.find('"')
                q2 = line.rfind('"')
                name = line[q1 + 1 : q2] if q1 >= 0 and q2 > q1 else line.split()[1]
                return os.path.join(base, name)
    raise ValueError("FILE não encontrado no .cue")


# ---- MSF / CdlFILE --------------------------------------------------------
def _bcd(n: int) -> int:
    return ((n // 10) << 4) | (n % 10)


def lba_to_msf_bcd(lba: int) -> bytes:
    a = lba + 150
    return bytes([_bcd(a // 4500), _bcd((a // 75) % 60), _bcd(a % 75)])


def cdlfile_key(lba: int, size: int) -> bytes:
    """CdlFILE da libcd: CdlLOC{minuto,segundo,setor,trilha} + u32 tamanho."""
    return lba_to_msf_bcd(lba) + b"\0" + struct.pack("<I", size)
