"""Espaço de trabalho do ModKit.

modkit_data/                 (fora do git: contém dados do jogo)
  config.json                caminho do .cue, pasta do executável do port
  original/                  arquivos extraídos do disco, mesma árvore do CD
  original/_index.json       LBA, tamanho e registro de diretório de cada arquivo
  mods/<Nome>/               um mod = arquivos no mesmo formato e caminho do original
  mods/<Nome>/mod.toml       nome, autor, versão, descrição
  mods/<Nome>/_editor/       fontes dos editores (ignorado pelo construtor)
  transcricoes.json          transcrição + tempos dos áudios originais
"""
from __future__ import annotations

import json
import os
import re

from . import iso

GAME_ID = "SLES-00511"
EXE_NAME = "SLES_005.11"
EXE_LOAD = 0x80010000
EXE_HEADER = 0x800
PAD_FILE = "ZZZZMIN3.PAD"   # enchimento no fim do disco: espaço livre para realocação
KNOWN_DISC_SHA256 = "397b3b76776cdf8a529e14279eef1df072b44d2410ca2ca4a9f2c4f955761d4f"

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DEFAULT_DATA = os.path.join(REPO_ROOT, "modkit_data")


def _default_config():
    disc_dir = os.path.join(REPO_ROOT, "disc")
    cue = ""
    if os.path.isdir(disc_dir):
        for n in sorted(os.listdir(disc_dir)):
            if n.lower().endswith(".cue"):
                cue = os.path.join(disc_dir, n)
                break
    game_dir = os.path.join(REPO_ROOT, "ISSDeluxeRecomp", "build-release")
    return {"cue": cue, "game_dir": game_dir if os.path.isdir(game_dir) else ""}


class Workspace:
    def __init__(self, root: str = DEFAULT_DATA):
        self.root = os.path.abspath(root)
        os.makedirs(self.root, exist_ok=True)
        os.makedirs(self.mods_dir, exist_ok=True)
        self.config = _default_config()
        if os.path.exists(self.config_path):
            with open(self.config_path, encoding="utf-8") as f:
                self.config.update(json.load(f))
        self._index = None

    # ---- caminhos ------------------------------------------------------
    @property
    def config_path(self):
        return os.path.join(self.root, "config.json")

    @property
    def original_dir(self):
        return os.path.join(self.root, "original")

    @property
    def mods_dir(self):
        return os.path.join(self.root, "mods")

    @property
    def index_path(self):
        return os.path.join(self.original_dir, "_index.json")

    def save_config(self):
        with open(self.config_path, "w", encoding="utf-8") as f:
            json.dump(self.config, f, indent=2, ensure_ascii=False)

    def bin_path(self) -> str:
        cue = self.config.get("cue") or ""
        if not cue or not os.path.exists(cue):
            raise FileNotFoundError("Configure o caminho do .cue do seu disco do ISS Deluxe")
        return iso.bin_from_cue(cue)

    # ---- extração ------------------------------------------------------
    @property
    def extracted(self) -> bool:
        return os.path.exists(self.index_path)

    def extract(self, progress=None) -> dict:
        """Extrai todos os arquivos Form 1 e grava o índice. .STR (Form 2) só entram no índice."""
        bin_path = self.bin_path()
        sha = iso.sha256_file(bin_path)
        with iso.Disc(bin_path) as disc:
            files = disc.files()
            for i, df in enumerate(files):
                if progress:
                    progress(i, len(files), df.path)
                if df.is_form2:
                    continue
                dst = os.path.join(self.original_dir, *df.path.split("/"))
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with open(dst, "wb") as f:
                    f.write(disc.read_file(df))
        index = {
            "disc_sha256": sha,
            "known_disc": sha == KNOWN_DISC_SHA256,
            "sector_count": os.path.getsize(bin_path) // iso.RAW,
            "files": [f.to_json() for f in files],
        }
        with open(self.index_path, "w", encoding="utf-8") as f:
            json.dump(index, f, indent=1)
        self._index = None
        return index

    def index(self) -> dict:
        if self._index is None:
            if not self.extracted:
                raise FileNotFoundError("Extraia o disco primeiro (botão 'Extrair disco')")
            with open(self.index_path, encoding="utf-8") as f:
                self._index = json.load(f)
        return self._index

    def files(self) -> dict[str, iso.DiscFile]:
        return {f["path"].upper(): iso.DiscFile(**f) for f in self.index()["files"]}

    def original_path(self, disc_path: str) -> str:
        return os.path.join(self.original_dir, *disc_path.split("/"))

    def read_original(self, disc_path: str) -> bytes:
        with open(self.original_path(disc_path), "rb") as f:
            return f.read()

    # ---- mods ----------------------------------------------------------
    def list_mods(self) -> list[dict]:
        out = []
        for name in sorted(os.listdir(self.mods_dir)):
            d = os.path.join(self.mods_dir, name)
            if os.path.isdir(d):
                meta = read_mod_meta(d)
                meta["folder"] = name
                meta["files"] = [p for p, _ in iter_mod_files(d)]
                out.append(meta)
        return out

    def create_mod(self, name: str, author: str = "", description: str = "") -> str:
        folder = safe_folder(name)
        d = os.path.join(self.mods_dir, folder)
        os.makedirs(os.path.join(d, "_editor"), exist_ok=True)
        meta_path = os.path.join(d, "mod.toml")
        if not os.path.exists(meta_path):
            write_mod_meta(d, {"name": name, "author": author, "version": "1.0.0",
                               "description": description})
        return folder

    def mod_dir(self, folder: str) -> str:
        d = os.path.join(self.mods_dir, safe_folder(folder))
        if not os.path.isdir(d):
            raise FileNotFoundError(f"mod não existe: {folder}")
        return d

    def mod_file_path(self, folder: str, disc_path: str) -> str:
        return os.path.join(self.mod_dir(folder), *disc_path.split("/"))

    def read_effective(self, folder: str | None, disc_path: str) -> bytes:
        """Conteúdo visto pelo jogo com o mod: o do mod se existir, senão o original."""
        if folder:
            p = self.mod_file_path(folder, disc_path)
            if os.path.exists(p):
                with open(p, "rb") as f:
                    return f.read()
        return self.read_original(disc_path)

    def write_mod_file(self, folder: str, disc_path: str, data: bytes):
        p = self.mod_file_path(folder, disc_path)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        if data == self.read_original(disc_path):
            if os.path.exists(p):
                os.remove(p)  # igual ao original: não precisa sobrescrever
            return False
        with open(p, "wb") as f:
            f.write(data)
        return True

    def editor_json(self, folder: str, name: str, default=None):
        p = os.path.join(self.mod_dir(folder), "_editor", name)
        if not os.path.exists(p):
            return default
        with open(p, encoding="utf-8") as f:
            return json.load(f)

    def save_editor_json(self, folder: str, name: str, value):
        d = os.path.join(self.mod_dir(folder), "_editor")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, name), "w", encoding="utf-8") as f:
            json.dump(value, f, indent=1, ensure_ascii=False)


# ---- metadados do mod (TOML simples, sem dependências) -----------------------
_META_KEYS = ("name", "author", "version", "description")


def _toml_str(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def write_mod_meta(d: str, meta: dict):
    with open(os.path.join(d, "mod.toml"), "w", encoding="utf-8") as f:
        f.write("# Metadados do mod. Os arquivos ao lado (mesmos caminhos do CD) substituem os originais.\n")
        for k in _META_KEYS:
            f.write(f"{k} = {_toml_str(str(meta.get(k, '')))}\n")


def read_mod_meta(d: str) -> dict:
    meta = {k: "" for k in _META_KEYS}
    p = os.path.join(d, "mod.toml")
    if os.path.exists(p):
        import tomllib
        with open(p, "rb") as f:
            meta.update({k: str(v) for k, v in tomllib.load(f).items() if k in _META_KEYS})
    meta["version"] = meta["version"] or "1.0.0"
    return meta


def iter_mod_files(d: str):
    """(caminho_no_cd, caminho_local) de cada arquivo do mod; ignora mod.toml e _editor/."""
    for root, dirs, files in os.walk(d):
        rel_root = os.path.relpath(root, d)
        dirs[:] = [x for x in dirs if not x.startswith("_") and not x.startswith(".")]
        for n in files:
            if rel_root == "." and n.lower() == "mod.toml":
                continue
            if n.startswith("."):
                continue
            rel = n if rel_root == "." else os.path.join(rel_root, n)
            yield rel.replace("\\", "/").upper(), os.path.join(root, n)


def safe_folder(name: str) -> str:
    s = re.sub(r"[^A-Za-z0-9_\- ]+", "", name).strip().replace(" ", "_")
    if not s:
        raise ValueError("nome de mod inválido")
    return s
