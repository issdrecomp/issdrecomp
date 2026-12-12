#!/usr/bin/env python3
"""Builds the download package (iss-deluxe-recomp.zip): the project with its git submodules
and patches already applied, so people can install without Git.
Monta o pacote para download: o projeto com os submódulos e os patches já aplicados,
para instalar sem o Git.

Uso (na raiz do repositório, com os submódulos baixados):
    python3 installer/make_package.py dist/iss-deluxe-recomp.zip

O que entra: os arquivos versionados (git ls-files --recurse-submodules) e os arquivos
novos ainda não versionados da raiz que o .gitignore não ignora. Disco, BIOS, C gerado,
build, saves e dados do ModKit ficam de fora pelo .gitignore e, por garantia, por uma
lista de bloqueio: se algo assim aparecer, o pacote NÃO é gerado.

Dentro de cada submódulo vai um arquivo .patches-applied com os patches aplicados; o
setup.sh/setup.ps1 confere esse arquivo quando a pasta não tem .git.
"""
import os
import stat
import subprocess
import sys
import time
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = "ISSDeluxeRecomp"
SUBMODULES = ("psxrecomp", "recomp-ui")
TOP = "iss-deluxe"   # pasta de dentro do zip

# Nunca podem entrar: dados do jogo e coisas geradas a partir dele.
NEVER_EXT = (".cue", ".iso", ".img", ".chd", ".ecm", ".pbp")
FRAMEWORK = f"{GAME}/psxrecomp/"   # o framework traz a OpenBIOS (.bin) e memcards de teste
NEVER_EXT_OUTSIDE_FRAMEWORK = (".bin", ".mcd", ".log")
NEVER_DIRS = ("disc/", "bios/", "modkit_data/", f"{GAME}/generated/", f"{GAME}/saves/",
              f"{GAME}/build-", f"{GAME}/.cache/")
ALLOWED_IN_NEVER_DIRS = ("disc/README.md", "disc/.gitkeep", "bios/README.md", "bios/.gitkeep")


def git(*args, cwd=ROOT):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True,
                          text=True, encoding="utf-8").stdout


def die(msg):
    print(f"ERRO: {msg}", file=sys.stderr)
    sys.exit(1)


def apply_patches():
    """Aplica mods/patches/<submódulo>-*.patch; devolve {submódulo: [patches]}."""
    applied = {s: [] for s in SUBMODULES}
    pdir = os.path.join(ROOT, GAME, "mods", "patches")
    for name in sorted(os.listdir(pdir)):
        sub = next((s for s in SUBMODULES if name.startswith(s + "-")), None)
        if not sub or not name.endswith(".patch"):
            continue
        path = os.path.join(pdir, name)
        cwd = os.path.join(ROOT, GAME, sub)
        rev = subprocess.run(["git", "apply", "--reverse", "--check", path], cwd=cwd, capture_output=True)
        if rev.returncode == 0:
            print(f"  patch já aplicado: {name}")
        else:
            r = subprocess.run(["git", "apply", path], cwd=cwd, capture_output=True, text=True)
            if r.returncode != 0:
                die(f"o patch {name} não se aplica ao {sub}:\n{r.stderr}")
            print(f"  patch aplicado: {name}")
        applied[sub].append(name)
    return applied


def blocked(path):
    low = path.lower()
    if low.endswith(NEVER_EXT):
        return True
    if low.endswith(NEVER_EXT_OUTSIDE_FRAMEWORK) and not path.startswith(FRAMEWORK):
        return True
    if path in ALLOWED_IN_NEVER_DIRS:
        return False
    return any(path.startswith(d) for d in NEVER_DIRS)


def list_files():
    tracked = git("ls-files", "-z", "--recurse-submodules").split("\0")
    new = git("ls-files", "-z", "--others", "--exclude-standard").split("\0")
    new = [f for f in new if f and not f.startswith(f"{GAME}/")]
    if new:
        print("  arquivos ainda não versionados incluídos:", ", ".join(sorted(new)))
    files = sorted({f for f in tracked + new if f})
    bad = [f for f in files if blocked(f)]
    if bad:
        die("estes arquivos não podem ir no pacote (dados do jogo ou gerados):\n  " + "\n  ".join(bad))
    files = [f for f in files if os.path.isfile(os.path.join(ROOT, f))]
    check_encoding([f for f in files if not f.startswith(f"{GAME}/{SUBMODULES[0]}/")
                    and not f.startswith(f"{GAME}/{SUBMODULES[1]}/")])
    return files


BOM = b"\xef\xbb\xbf"


def check_encoding(files):
    """Os .ps1 rodam no Windows PowerShell 5.1: com acentos, precisam de UMA marca BOM.
    Duas marcas (BOM duplicada) fazem o PowerShell não reconhecer o <# do início e
    tratar o comentário como código ("Token inesperado"). Nenhum arquivo pode ter BOM dupla."""
    erros = []
    for f in files:
        with open(os.path.join(ROOT, f), "rb") as fh:
            data = fh.read()
        if data.startswith(BOM + BOM):
            erros.append(f"{f}: começa com a marca BOM duas vezes (deixe uma só)")
        elif f.lower().endswith(".ps1") and not data.startswith(BOM) and any(b > 127 for b in data):
            erros.append(f"{f}: tem acentos e não tem a marca BOM (o PowerShell 5.1 lê errado)")
    if erros:
        die("codificação errada:\n  " + "\n  ".join(erros))


def main():
    if len(sys.argv) != 2:
        die("uso: python3 installer/make_package.py <saída.zip>")
    out = os.path.abspath(sys.argv[1])
    for s in SUBMODULES:
        if not os.path.isfile(os.path.join(ROOT, GAME, s, ".git")) and \
           not os.path.isdir(os.path.join(ROOT, GAME, s, ".git")):
            die(f"o submódulo {s} não foi baixado. Rode: git submodule update --init --recursive")

    print("Aplicando os patches nos submódulos...")
    applied = apply_patches()
    print("Listando os arquivos...")
    files = list_files()

    os.makedirs(os.path.dirname(out), exist_ok=True)
    tmp = out + ".tmp"
    total = 0
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in files:
            full = os.path.join(ROOT, f)
            st = os.stat(full)
            info = zipfile.ZipInfo(f"{TOP}/{f}", time.localtime(st.st_mtime)[:6])
            info.compress_type = zipfile.ZIP_DEFLATED
            mode = 0o755 if st.st_mode & stat.S_IXUSR or f.endswith(".sh") else 0o644
            info.external_attr = (stat.S_IFREG | mode) << 16
            with open(full, "rb") as fh:
                data = fh.read()
            z.writestr(info, data)
            total += len(data)
        for sub, names in applied.items():
            info = zipfile.ZipInfo(f"{TOP}/{GAME}/{sub}/.patches-applied", time.localtime()[:6])
            info.external_attr = (stat.S_IFREG | 0o644) << 16
            z.writestr(info, "".join(n + "\n" for n in names))
    os.replace(tmp, out)
    print(f"Pacote pronto: {out}")
    print(f"  {len(files)} arquivos, {total / 1e6:.0f} MB sem compressão, "
          f"{os.path.getsize(out) / 1e6:.0f} MB compactado")


if __name__ == "__main__":
    main()
