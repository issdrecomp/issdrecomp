"""Constrói um pacote .psxmod a partir de uma pasta de mod.

Regra do mod: um arquivo na pasta do mod com o mesmo caminho de um arquivo do CD
"sobrescreve" o original. O psxrecomp não troca arquivos por nome; ele aplica
operações sobre o disco original sem modificá-lo. Este construtor faz a tradução:

* arquivo de dados (Form 1) que cabe nos setores do original:
  overlay `disc_user` no mesmo LBA;
* arquivo maior que a alocação original: overlay na área livre de ZZZZMIN3.PAD
  (enchimento no fim do disco) e o arquivo passa a apontar para lá;
* LBA ou tamanho mudou: patch no registro do diretório ISO9660 (LBA e tamanho,
  nas duas ordens de bytes) e nas cópias CdlFILE pré-preenchidas no executável;
* SLES_005.11 (executável): o código é recompilado, então só dados mudam, via
  patches `main_exe` (mesmo tamanho obrigatório);
* .STR (vídeo/XA, Form 2): ainda não suportado.
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import struct
import zipfile
from dataclasses import dataclass, field

from . import iso
from .workspace import (EXE_HEADER, EXE_LOAD, EXE_NAME, GAME_ID, PAD_FILE, Workspace,
                        iter_mod_files, read_mod_meta)

FORMAT_VERSION = 10
FEATURE = "conteudo"


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _hex(b: bytes) -> str:
    return " ".join(f"{x:02x}" for x in b)


def _q(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def package_id(folder: str) -> str:
    s = re.sub(r"[^a-z0-9_-]+", "-", folder.lower()).strip("-") or "mod"
    return f"iss.user.{s}"[:96]


@dataclass
class BuildReport:
    package_id: str = ""
    version: str = ""
    out_dir: str = ""
    archive: str = ""
    entries: list = field(default_factory=list)   # {path, action, detail}
    errors: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    pad_used_sectors: int = 0
    pad_total_sectors: int = 0

    def ok(self):
        return not self.errors

    def to_json(self):
        return self.__dict__


def exe_patches(original: bytes, modded: bytes, gap: int = 8):
    """Agrupa diferenças do executável em patches guardados (endereço de RAM)."""
    diffs = [i for i in range(EXE_HEADER, len(original)) if original[i] != modded[i]]
    runs = []
    for i in diffs:
        if runs and i - runs[-1][1] <= gap:
            runs[-1][1] = i
        else:
            runs.append([i, i])
    return [(EXE_LOAD + (a - EXE_HEADER), original[a:b + 1], modded[a:b + 1]) for a, b in runs]


def build(ws: Workspace, folder: str, install: bool = True, enable: bool = True) -> BuildReport:
    mod_dir = ws.mod_dir(folder)
    meta = read_mod_meta(mod_dir)
    rep = BuildReport(package_id=package_id(folder), version=meta["version"])
    index = ws.index()
    files = ws.files()
    pad = files.get(PAD_FILE)
    if pad is None:
        rep.errors.append(f"{PAD_FILE} não encontrado no índice")
        return rep
    pad_next = pad.lba
    pad_end = pad.lba + pad.sectors
    rep.pad_total_sectors = pad.sectors

    exe_orig = ws.read_original(EXE_NAME)
    exe_work = bytearray(exe_orig)  # executável final (dados do mod + realocações)
    patches = []      # (target, location, expected, replace)
    overlays = []     # (offset, disc_path, payload, expected_sha)
    dir_updates = []  # (DiscFile, new_lba, new_size)

    mod_files = list(iter_mod_files(mod_dir))
    if not mod_files:
        from . import kits
        game_dir = ws.config.get("game_dir") or ""
        if kits.designs(ws, folder) and install and os.path.isdir(game_dir):
            # só estampas sobre as cores originais: não há pacote de disco, só texturas HD
            rep.warnings.append("nenhum arquivo do disco mudou: instalei só as estampas dos uniformes")
            _install_kit_prints(ws, folder, game_dir, rep)
            return rep
        rep.errors.append("a pasta do mod não tem nenhum arquivo para substituir")
        return rep

    with iso.Disc(ws.bin_path()) as disc:
        for disc_path, local in sorted(mod_files):
            df = files.get(disc_path)
            if df is None:
                rep.errors.append(f"{disc_path}: não existe no CD (o nome precisa ser igual ao original)")
                continue
            with open(local, "rb") as f:
                data = f.read()
            if disc_path == EXE_NAME:
                try:
                    if len(data) != len(exe_orig):
                        raise ValueError(f"{EXE_NAME} precisa manter o tamanho original")
                    if data[:EXE_HEADER] != exe_orig[:EXE_HEADER]:
                        raise ValueError("o cabeçalho PS-X EXE não pode ser alterado")
                    exe_work[EXE_HEADER:] = data[EXE_HEADER:]
                    rep.entries.append({"path": disc_path, "action": "patch do executável",
                                        "detail": "diferenças viram patches main_exe"})
                except ValueError as e:
                    rep.errors.append(f"{disc_path}: {e}")
                continue
            if df.is_form2:
                rep.errors.append(f"{disc_path}: arquivos .STR (vídeo/XA) ainda não são suportados")
                continue
            if data == ws.read_original(disc_path):
                rep.warnings.append(f"{disc_path}: idêntico ao original, ignorado")
                continue
            if not data:
                rep.errors.append(f"{disc_path}: arquivo vazio")
                continue
            need = (len(data) + iso.USER - 1) // iso.USER
            if need <= df.sectors:
                lba = df.lba
                action = "substituído no lugar"
            else:
                if pad_next + need > pad_end:
                    rep.errors.append(f"{disc_path}: sem espaço livre em {PAD_FILE} para realocar")
                    continue
                lba = pad_next
                pad_next += need
                action = f"realocado para a área livre (LBA {lba})"
            payload = data + b"\0" * (need * iso.USER - len(data))
            offset = lba * iso.USER
            expected = disc.read_user_range(offset, len(payload))
            overlays.append((offset, disc_path, payload, _sha(expected)))
            if lba != df.lba or len(data) != df.size:
                dir_updates.append((df, lba, len(data)))
            rep.entries.append({"path": disc_path, "action": action,
                                "detail": f"{df.size} → {len(data)} bytes"})

        # Registro de diretório ISO9660: LBA e tamanho em LE+BE (16 bytes a partir de +2)
        for df, lba, size in dir_updates:
            loc = df.dir_lba * iso.USER + df.rec_off + 2
            old = disc.read_user_range(loc, 16)
            if struct.unpack_from("<I", old, 0)[0] != df.lba or struct.unpack_from("<I", old, 8)[0] != df.size:
                rep.errors.append(f"{df.path}: registro de diretório não confere com o índice")
                continue
            new = struct.pack("<I", lba) + struct.pack(">I", lba) + struct.pack("<I", size) + struct.pack(">I", size)
            patches.append(("disc_user", loc, old, new))
            # Cópias CdlFILE pré-preenchidas no executável (sons/músicas)
            key = iso.cdlfile_key(df.lba, df.size)
            hits = [m.start() for m in re.finditer(re.escape(key), bytes(exe_orig))]
            for h in hits:
                exe_work[h:h + 8] = iso.cdlfile_key(lba, size)
            if hits:
                rep.entries.append({"path": df.path, "action": "tabela CdlFILE do executável",
                                    "detail": f"{len(hits)} referência(s) atualizada(s)"})

    for addr, old, new in exe_patches(exe_orig, bytes(exe_work)):
        patches.append(("main_exe", addr, old, new))

    rep.pad_used_sectors = pad_next - pad.lba
    if rep.errors:
        return rep

    # ---- grava o pacote --------------------------------------------------
    out_root = os.path.join(ws.root, "build", rep.package_id, rep.version)
    if os.path.isdir(out_root):
        shutil.rmtree(out_root)
    os.makedirs(os.path.join(out_root, "data"), exist_ok=True)
    m = []
    m.append(f"format_version = {FORMAT_VERSION}")
    m.append(f"id = {_q(rep.package_id)}")
    m.append(f"version = {_q(rep.version)}")
    m.append(f"name = {_q(meta['name'] or folder)}")
    m.append(f"author = {_q(meta['author'])}")
    m.append(f"description = {_q(meta['description'])}")
    m.append('resolver = "declarative"')
    # "shared", como os mods de conteúdo do port (ex.: iss.traducao-ptbr). Com "isolated" o
    # runtime exige que todo recurso do plano tenha SHA-256, e a pasta do pacote de texturas
    # HD (recurso de diretório) não tem: o jogo se recusava a abrir com as estampas ligadas.
    m.append('save_compatibility = "shared"')
    m.append("")
    m.append("# Gerado pelo ISS ModKit. Não edite à mão: edite a pasta do mod e reconstrua.")
    m.append("[[target]]")
    m.append(f"game_id = {_q(GAME_ID)}")
    m.append(f"disc_sha256 = {_q(index['disc_sha256'])}")
    m.append("")
    m.append("[[feature]]")
    m.append(f"id = {_q(FEATURE)}")
    m.append(f"name = {_q(meta['name'] or folder)}")
    m.append(f"description = {_q('Substitui ' + str(len(overlays)) + ' arquivo(s) do CD')}")
    m.append('group = "ISS ModKit"')
    m.append("default_enabled = true")
    for i, (offset, disc_path, payload, exp) in enumerate(overlays):
        rel = "data/" + disc_path
        dst = os.path.join(out_root, *rel.split("/"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "wb") as f:
            f.write(payload)
        m.append("")
        m.append(f"# {disc_path}")
        m.append("[[overlay]]")
        m.append(f"feature = {_q(FEATURE)}")
        m.append('target = "disc_user"')
        m.append(f"offset = {offset}")
        m.append(f"file = {_q(rel)}")
        m.append(f"sha256 = {_q(_sha(payload))}")
        m.append(f"expected_sha256 = {_q(exp)}")
    for target, loc, old, new in patches:
        m.append("")
        m.append("[[patch]]")
        m.append(f"feature = {_q(FEATURE)}")
        m.append(f"target = {_q(target)}")
        m.append(("address" if target == "main_exe" else "offset") + f" = 0x{loc:08X}")
        m.append(f"expected = {_q(_hex(old))}")
        m.append(f"replace = {_q(_hex(new))}")
    with open(os.path.join(out_root, "manifest.toml"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(m) + "\n")
    rep.out_dir = out_root

    archive = os.path.join(ws.root, "build", f"{rep.package_id}-{rep.version}.psxmod")
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for root, _, names in os.walk(out_root):
            for n in names:
                p = os.path.join(root, n)
                z.write(p, os.path.relpath(p, out_root).replace("\\", "/"))
    rep.archive = archive

    if install:
        game_dir = ws.config.get("game_dir") or ""
        if not game_dir or not os.path.isdir(game_dir):
            rep.warnings.append("pasta do port não configurada: pacote não instalado")
        else:
            dst = os.path.join(game_dir, "mods", "installed", rep.package_id, rep.version)
            if os.path.isdir(dst):
                shutil.rmtree(dst)
            shutil.copytree(out_root, dst)
            if enable:
                set_enabled(game_dir, rep.package_id, rep.version, True)
            rep.entries.append({"path": "(instalação)", "action": "instalado no port",
                                "detail": dst})
            _install_kit_prints(ws, folder, game_dir, rep)
    return rep


def _install_kit_prints(ws: Workspace, folder: str, game_dir: str, rep: "BuildReport"):
    """Estampas dos uniformes: vão para o pacote de texturas HD do port (só OpenGL)."""
    from . import kits
    hd = kits.install_hd(ws, folder, game_dir, rep.package_id)
    rep.warnings += hd["warnings"]
    if not hd["files"]:
        return
    set_feature(game_dir, "psx.enhancement.hd-textures", "hd-textures", True)
    rep.entries.append({"path": "(estampas)", "action": f"{hd['files']} texturas HD",
                        "detail": f"{', '.join(hd['slots'])}. Em {hd['dir']}. "
                                  "Aparecem no renderizador OpenGL com o mod HD Texture Packs ligado "
                                  "(o ModKit liga); nos outros renderizadores ficam só as cores."})


# ---- state.toml do port ------------------------------------------------------
def set_enabled(game_dir: str, pkg: str, version: str, enabled: bool):
    """Liga/desliga o pacote no mods/state.toml do port (mesmo formato que o launcher grava)."""
    import tomllib
    path = os.path.join(game_dir, "mods", "state.toml")
    state = {"format_version": 2}
    if os.path.exists(path):
        with open(path, "rb") as f:
            state = tomllib.load(f)
    pkgs = [p for p in state.get("package", []) if p.get("id") != pkg]
    pkgs.append({"id": pkg, "version": version, "enabled": enabled})
    feats = [x for x in state.get("feature", [])
             if not (x.get("package_id") == pkg and x.get("id") == FEATURE)]
    feats.append({"package_id": pkg, "id": FEATURE, "enabled": enabled})
    state["package"] = pkgs
    state["feature"] = feats
    with open(path + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        f.write(_dump_state(state))
    os.replace(path + ".tmp", path)


def set_feature(game_dir: str, pkg: str, feature: str, enabled: bool, version: str | None = None):
    """Liga/desliga uma função de um pacote já existente (ex.: texturas HD do psxrecomp)."""
    import tomllib
    path = os.path.join(game_dir, "mods", "state.toml")
    state = {"format_version": 2}
    if os.path.exists(path):
        with open(path, "rb") as f:
            state = tomllib.load(f)
    feats = state.setdefault("feature", [])
    for x in feats:
        if x.get("package_id") == pkg and x.get("id") == feature:
            x["enabled"] = enabled
            break
    else:
        feats.append({"package_id": pkg, "id": feature, "enabled": enabled})
    if not any(p.get("id") == pkg for p in state.setdefault("package", [])):
        state["package"].append({"id": pkg, "version": version} if version else {"id": pkg})
    with open(path + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        f.write(_dump_state(state))
    os.replace(path + ".tmp", path)


def _val(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    return _q(str(v))


def _dump_state(state: dict) -> str:
    out = [f"format_version = {state.get('format_version', 2)}"]
    for table in ("quick_mods", "sources"):
        if state.get(table):
            out.append(f"\n[{table}]")
            out += [f"{_q(k)} = {_val(v)}" for k, v in state[table].items()]
    for arr in ("package", "feature"):
        for item in state.get(arr, []):
            out.append(f"\n[[{arr}]]")
            for k, v in item.items():
                if not isinstance(v, dict):
                    out.append(f"{k} = {_val(v)}")
            for k, v in item.items():
                if isinstance(v, dict):
                    out.append(f"[{arr}.{k}]")
                    out += [f"{_q(kk)} = {_val(vv)}" for kk, vv in v.items()]
    return "\n".join(out) + "\n"
