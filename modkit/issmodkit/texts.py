"""Textos do executável (menus, cenários, mensagens) para edição e tradução.

Os textos ficam como strings ASCII terminadas em zero dentro do SLES_005.11.
A edição é no lugar: cada texto tem no máximo o tamanho do original (o jogo
guarda ponteiros fixos para eles). Nos cenários o jogo usa '_' como espaço.
A fonte do jogo só tem ASCII: acentos são convertidos (á→a) com aviso.

As edições ficam em <mod>/_editor/textos.json e o SLES_005.11 do mod é gerado a
partir delas; o construtor transforma as diferenças em patches de memória.
"""
from __future__ import annotations

import re
import unicodedata

from .workspace import EXE_HEADER, EXE_NAME, Workspace

_MIN_LEN = 3
_PRINTABLE = re.compile(rb"[\x20-\x7e]{%d,}" % _MIN_LEN)


def _looks_like_text(s: bytes) -> bool:
    letters = sum(c.isalpha() for c in s.decode("ascii"))
    if letters < max(2, len(s) // 3):
        return False
    if re.search(rb"[{}|~^`]", s):
        return False
    return True


# Tabelas de nomes de jogadores (campos fixos). Cada seleção tem 20 jogadores:
# nomes de 8 letras ficam na tabela "longa" (campos de 12 bytes), os de até 7
# letras na "curta" (campos de 8 bytes), na ordem das seleções.
NAME_TABLES = (
    {"anchor": b"Anticoli\x00", "slot": 12, "max": 8, "label": "jogador (nome longo)"},
    {"anchor": b"Fidrini\x00", "slot": 8, "max": 7, "label": "jogador"},
)


def name_slots(exe: bytes) -> list[dict]:
    out = []
    for t in NAME_TABLES:
        a = exe.find(t["anchor"])
        if a < 0:
            continue
        pat = re.compile(rb"[A-Za-z .'_-]{1,%d}\x00{%d,}" % (t["max"], t["slot"] - t["max"]))
        while pat.fullmatch(exe[a:a + t["slot"]]):
            out.append({"offset": a, "text": exe[a:a + t["slot"]].rstrip(b"\0").decode("ascii"),
                        "max": t["max"], "kind": t["label"]})
            a += t["slot"]
    return out


def scan(exe: bytes) -> list[dict]:
    names = name_slots(exe)
    taken = set()
    for n in names:
        taken.update(range(n["offset"], n["offset"] + n["max"] + 1))
    out = list(names)
    for m in _PRINTABLE.finditer(exe, EXE_HEADER):
        a, b = m.start(), m.end()
        if a in taken:
            continue
        # precisa terminar em zero e começar depois de um zero (ou alinhado)
        if b >= len(exe) or exe[b] != 0:
            continue
        if a > 0 and exe[a - 1] != 0 and a % 4:
            continue
        s = exe[a:b]
        if not _looks_like_text(s):
            continue
        # o compilador alinha strings em 4 bytes: os zeros até o alinhamento são
        # enchimento e podem ser usados (sempre sobra 1 byte para o terminador)
        end = b + 1  # depois do terminador
        while end < len(exe) and end % 4 and exe[end] == 0:
            end += 1
        cap = end - a - 1
        text = s.decode("ascii")
        out.append({"offset": a, "text": text, "max": cap,
                    "kind": "arquivo" if text.startswith("\\") or ";1" in text else
                            ("cenário" if "_" in text else "texto")})
    out.sort(key=lambda e: e["offset"])
    return out


def to_game_ascii(text: str) -> tuple[str, bool]:
    norm = unicodedata.normalize("NFKD", text)
    ascii_text = "".join(c for c in norm if ord(c) < 128 and c.isprintable())
    return ascii_text, ascii_text != text


def entries(ws: Workspace, mod: str | None) -> list[dict]:
    exe = ws.read_original(EXE_NAME)
    edits = (ws.editor_json(mod, "textos.json", {}) if mod else {}) or {}
    out = []
    for e in scan(exe):
        if e["kind"] == "arquivo":
            continue
        e["new"] = edits.get(str(e["offset"]), "")
        out.append(e)
    return out


def apply(ws: Workspace, mod: str, edits: dict) -> dict:
    """edits: {offset: novo_texto}. Valida, salva no _editor e regenera o SLES_005.11 do mod."""
    original = ws.read_original(EXE_NAME)
    known = {str(e["offset"]): e for e in scan(original)}
    # parte do executável atual do mod (preserva outras edições) e restaura as áreas de texto
    exe = bytearray(ws.read_effective(mod, EXE_NAME))
    for e in known.values():
        exe[e["offset"]:e["offset"] + e["max"]] = original[e["offset"]:e["offset"] + e["max"]]
    saved = (ws.editor_json(mod, "textos.json", {}) or {})
    saved.update({k: v for k, v in edits.items()})
    saved = {k: v for k, v in saved.items() if v != "" and k in known and v != known[k]["text"]}
    problems = []
    for k, v in saved.items():
        e = known[k]
        txt, changed = to_game_ascii(v)
        if changed:
            problems.append({"offset": int(k), "msg": "acentos/símbolos convertidos para ASCII"})
        if len(txt) > e["max"]:
            problems.append({"offset": int(k), "msg": f"cortado em {e['max']} caracteres"})
            txt = txt[: e["max"]]
        off = e["offset"]
        exe[off:off + e["max"]] = txt.encode("ascii") + bytes(e["max"] - len(txt))
    ws.save_editor_json(mod, "textos.json", saved)
    ws.write_mod_file(mod, EXE_NAME, bytes(exe))
    return {"edited": len(saved), "problems": problems}
