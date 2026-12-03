#!/usr/bin/env python3
"""Gera o pacote declarativo da traducao PT-BR (patches protegidos no executavel).

    python mods/tools/build_ptbr_mod.py [caminho-do-SLES_005.11]

Le mods/translations/ptbr.json ({offset_hex_no_arquivo: texto}) e escreve
mods/preloaded/packages/iss.traducao-ptbr/<versao>/manifest.toml.
Cada patch confere os bytes originais (guarda) e troca o texto no mesmo espaco:
texto + zeros ate o fim do campo. A fonte do jogo so tem ASCII, entao os
acentos sao removidos aqui (o JSON guarda o portugues correto).
"""
import json, os, sys, unicodedata

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
VERSION = "1.0.0"
PKG = "iss.traducao-ptbr"
LOAD, HDR = 0x80010000, 0x800
DISC_SHA256 = "397b3b76776cdf8a529e14279eef1df072b44d2410ca2ca4a9f2c4f955761d4f"


def find_exe(arg):
    cands = [arg] if arg else []
    cands += [os.path.join(ROOT, "disc", "SLES_005.11"),
              os.path.join(ROOT, "..", "modkit_data", "original", "SLES_005.11")]
    for c in cands:
        if c and os.path.isfile(c):
            return c
    sys.exit("SLES_005.11 nao encontrado; passe o caminho como argumento")


def game_ascii(text):
    norm = unicodedata.normalize("NFKD", text)
    return "".join(c for c in norm if ord(c) < 128 and (c == "\n" or c.isprintable()))


def main():
    exe = open(find_exe(sys.argv[1] if len(sys.argv) > 1 else ""), "rb").read()
    table = json.load(open(os.path.join(ROOT, "mods", "translations", "ptbr.json"), encoding="utf-8"))
    patches, skipped, cut = [], 0, []
    for key in sorted(table, key=lambda k: int(k, 16)):
        off = int(key, 16)
        end = exe.index(b"\0", off)
        src = exe[off:end]
        cap_end = end + 1
        while cap_end % 4 and exe[cap_end] == 0:
            cap_end += 1
        cap = cap_end - off - 1          # sempre sobra 1 byte para o terminador
        new = game_ascii(table[key]).encode("ascii")
        if new == src:
            skipped += 1
            continue
        if len(new) > cap:
            cut.append((key, src.decode("latin1"), new.decode(), cap))
            new = new[:cap]
        patches.append((off, exe[off:off + cap + 1], new + bytes(cap + 1 - len(new)), src))
    out_dir = os.path.join(ROOT, "mods", "preloaded", "packages", PKG, VERSION)
    os.makedirs(out_dir, exist_ok=True)
    hx = lambda b: " ".join("%02x" % x for x in b)
    with open(os.path.join(out_dir, "manifest.toml"), "w", encoding="utf-8", newline="\n") as f:
        f.write(f'''format_version = 10
id = "{PKG}"
version = "{VERSION}"
name = "Tradução PT-BR"
author = "ISS Deluxe Recomp"
description = "Menus, mensagens, treinos e cenários em português do Brasil. A fonte do jogo não tem acentos, então o texto aparece sem eles. A narração continua em inglês."
resolver = "declarative"
save_compatibility = "shared"

# Gerado por mods/tools/build_ptbr_mod.py a partir de mods/translations/ptbr.json.
# Não edite à mão: edite o JSON e gere de novo.
[[target]]
game_id = "SLES-00511"
disc_sha256 = "{DISC_SHA256}"

[[feature]]
id = "textos"
name = "Tradução PT-BR"
description = "Troca os textos do jogo por português do Brasil ({len(patches)} textos). Vale a partir da próxima vez que o jogo for iniciado."
group = "Idioma"
default_enabled = false
''')
        for off, old, new, src in patches:
            f.write(f'''
[[patch]]
feature = "textos"
target = "main_exe"
address = 0x{LOAD + off - HDR:08X}
expected = "{hx(old)}"
replace = "{hx(new)}"
''')
    print(f"{len(patches)} patches, {skipped} iguais ao original, {len(cut)} cortados")
    for c in cut:
        print("  CORTADO", c)


if __name__ == "__main__":
    main()
