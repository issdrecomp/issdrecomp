"""Seleções do ISS Deluxe: elenco (nomes), bandeira e foto/uniforme.

Verificado no SLES_005.11:
* tabela de ponteiros de nomes: 36 seleções × 20 jogadores, ordem das seleções
  igual à da tabela de vozes (ITA, HOL, ENG...), elenco na ordem do time (o 1º
  ponteiro é o goleiro titular; conferido em 21/11/2026 contra os registros de
  atributos e os nomes na partida). O número da camisa não é esta ordem: vem do
  registro de atributos (ver novos_times.py);
* nomes de até 7 letras em campos de 8 bytes; de 8 letras em campos de 12 bytes.
  Alguns campos são compartilhados por mais de um jogador.
Verificado no SELECT/TEAM.DAT: entradas 84+i = bandeira (24x80, 4 bpp; as cores
vêm de uma CLUT aplicada pelo jogo) e 158+i = foto do time com o uniforme
(96x72, 16 bpp), para as 42 equipes (36 seleções + 6 combinados).

Ainda não localizados: nome da seleção (desenhado como gráfico) e CLUTs das
bandeiras. As cores do uniforme estão em kits.py.
"""
from __future__ import annotations

import struct

from . import texts
from .workspace import EXE_LOAD, EXE_HEADER, EXE_NAME, Workspace

TEAMS = [
    ("ITA", "Itália"), ("HOL", "Holanda"), ("ENG", "Inglaterra"), ("NOR", "Noruega"),
    ("SPA", "Espanha"), ("IRE", "Irlanda"), ("POR", "Portugal"), ("DEN", "Dinamarca"),
    ("GER", "Alemanha"), ("FRA", "França"), ("BEL", "Bélgica"), ("SWE", "Suécia"),
    ("ROM", "Romênia"), ("BUL", "Bulgária"), ("RUS", "Rússia"), ("SWI", "Suíça"),
    ("GRE", "Grécia"), ("CRO", "Croácia"), ("AUS", "Áustria"), ("WAL", "País de Gales"),
    ("SCO", "Escócia"), ("NIR", "Irlanda do Norte"), ("CZE", "Rep. Tcheca"), ("POL", "Polônia"),
    ("JAP", "Japão"), ("SKO", "Coreia do Sul"), ("TUR", "Turquia"), ("NIG", "Nigéria"),
    ("CAM", "Camarões"), ("MOR", "Marrocos"), ("BRA", "Brasil"), ("ARG", "Argentina"),
    ("COL", "Colômbia"), ("MEX", "México"), ("USA", "EUA"), ("URU", "Uruguai"),
    ("WSS", "Combinado WSS"), ("ESA", "Combinado ESA"), ("ESB", "Combinado ESB"),
    ("ASS", "Combinado ASS"), ("AFS", "Combinado AFS"), ("SAS", "Combinado SAS"),
]
PLAYERS = 20
NATIONAL = 36
TEAM_DAT = "SELECT/TEAM.DAT"
FLAG_ENTRY = 84
PHOTO_ENTRY = 158


def _ram_to_off(r: int) -> int:
    return r - EXE_LOAD + EXE_HEADER


def pointer_table(exe: bytes) -> tuple[int, list[int]]:
    """Acha a tabela de ponteiros (offset no arquivo, lista de offsets dos nomes)."""
    slots = {s["offset"] for s in texts.name_slots(exe)}
    first = exe.find(b"Fidrini\x00")
    target = struct.pack("<I", EXE_LOAD + first - EXE_HEADER)
    i = exe.find(target)
    if i < 0:
        raise ValueError("tabela de jogadores não encontrada")
    while _ram_to_off(struct.unpack_from("<I", exe, i - 4)[0]) in slots:
        i -= 4
    start = i
    out = []
    while len(out) < NATIONAL * PLAYERS:
        o = _ram_to_off(struct.unpack_from("<I", exe, i)[0])
        if o not in slots:
            break
        out.append(o)
        i += 4
    return start, out


def squads(ws: Workspace, mod: str | None) -> list[dict]:
    original = ws.read_original(EXE_NAME)
    exe = ws.read_effective(mod, EXE_NAME)
    _, ptrs = pointer_table(original)
    slots = {s["offset"]: s for s in texts.name_slots(original)}
    users: dict[int, int] = {}
    for p in ptrs:
        users[p] = users.get(p, 0) + 1
    out = []
    for t, (code, name) in enumerate(TEAMS):
        players = []
        if t < NATIONAL:
            block = ptrs[t * PLAYERS:(t + 1) * PLAYERS]
            for n, off in enumerate(block):
                s = slots[off]
                cur = exe[off:off + s["max"]].split(b"\0")[0].decode("ascii", "replace")
                players.append({"number": n + 1, "slot": off, "max": s["max"], "name": cur,
                                "original": s["text"], "shared": users[off] > 1})
        out.append({"index": t, "code": code, "name": name, "players": players,
                    "flag": f"{FLAG_ENTRY + t}", "photo": f"{PHOTO_ENTRY + t}"})
    return out


def save_names(ws: Workspace, mod: str, names: dict) -> dict:
    """names: {slot_offset: novo_nome}. Usa o mesmo mecanismo do editor de textos."""
    return texts.apply(ws, mod, {str(k): v for k, v in names.items()})
