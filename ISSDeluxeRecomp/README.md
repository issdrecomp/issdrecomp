<p align="center">
  <img src="launcher_assets/img/title_logo.png" alt="ISS Deluxe Recomp" width="420">
</p>

# ISSDeluxeRecomp: projeto do jogo

Esta pasta é o projeto psxrecomp de **International Superstar Soccer Deluxe** (PS1, PAL,
SLES-00511): a configuração do recompilador, o build do executável e os mods nativos.

> Para instalar e jogar, siga o [README principal](../README.md). O `setup.ps1` /
> `setup.sh` da raiz faz todo o processo descrito aqui a partir do seu disco.

| | |
|---|---|
| Jogo | International Superstar Soccer Deluxe (Konami, 1997) |
| Região | PAL (Europa), SLES-00511 |
| Jogadores | 2 |
| Versão do port | ver [VERSION](VERSION) |
| Framework | [psxrecomp](https://github.com/mstan/psxrecomp) + [recomp-ui](https://github.com/RetroPortingToolKit/recomp-ui) (submódulos) |

## Conteúdo

| Caminho | Função |
|---|---|
| `game.toml` | Identidade do disco (hashes do `[prepare_disc]`), endereços do executável, opções do runtime |
| `game_options.toml` | Opções do jogo persistidas pelo runtime (vazio por enquanto) |
| `seeds/ghidra_funcs.txt` | Endereços de funções conhecidas, ponto de partida do recompilador |
| `symbols.toml` → `psx_symbols.h` | Nomes de funções (`PSX_FN_*`), gerados com `python tools/sync_symbols.py` |
| `CMakeLists.txt` | Build do `psx-runtime`, dos mods nativos, dos shaders e dos assets do launcher |
| `codegen_setup.c/.h` | Ligação com o assistente de configuração do runtime |
| `catalog_identity.json`, `disc_probe.json`, `.recomp.json` | Identidade do título, gerada pela sonda do disco |
| `mods/` | Mods nativos (C + shaders), pacotes pré-instalados, tradução e patches do framework. Ver [mods/README.md](mods/README.md) |
| `assets/icone/` | Ícone do executável (`ISSDeluxe.ico`) e da janela (`psxrecomp.png`) |
| `launcher_assets/img/title_logo.png` | Logo exibida no cabeçalho do launcher |
| `packaging/`, `scripts/package_*.sh` | Empacotamento de release do framework |
| `psxrecomp/`, `recomp-ui/` | Submódulos do framework |

Pastas criadas na sua máquina e **nunca versionadas**: `generated/` (C do jogo),
`build-release/` (executável), `disc/` (executável extraído do disco), `saves/`
(memory cards), `.cache/` e `toolchain/`.

## Compilar à mão

O setup faz tudo isto. Os comandos servem para quem está desenvolvendo, e devem ser
rodados dentro desta pasta. No Windows, rode `chcp 65001` antes se o caminho tiver
acentos.

```powershell
# Submódulos (na raiz do repositório) e patches do framework
git -C .. submodule update --init --recursive
git -C psxrecomp apply ..\mods\patches\psxrecomp-htp1-bank0.patch
git -C psxrecomp apply ..\mods\patches\psxrecomp-utf8-paths.patch
git -C recomp-ui apply ..\mods\patches\recomp-ui-title-logo.patch

# Gerar o C do jogo a partir do disco (confere os hashes)
py psxrecomp\psxrecomp_cli.py generate --config game.toml --project-root . `
   --disc "..\disc\International Superstar Soccer Deluxe (Europe).cue"

# Compilar (configura o CMake, compila e prepara o overlay_toolchain/)
py psxrecomp\psxrecomp_cli.py rebuild --config game.toml --project-root . `
   --build-dir build-release --target psx-runtime --exe-basename ISSDeluxe_Recompiled --no-pgo
```

Quando gerar de novo:
- depois de mudar `seeds/`, `game.toml` ou o commit do `psxrecomp`, rode o `generate`;
- depois de mudar `mods/src`, `CMakeLists.txt` ou um patch, basta o `rebuild`.

O C em `generated/` **nunca** é editado à mão. As correções vão para a análise (seeds,
símbolos), a configuração ou o runtime, este último por meio de um patch em `mods/patches/`.

## Patches do framework

As alterações nos submódulos ficam como patches, aplicados pelo setup. Cada arquivo
`mods/patches/<submódulo>-*.patch` é aplicado dentro do submódulo de mesmo nome.

| Patch | O que muda |
|---|---|
| `psxrecomp-htp1-bank0.patch` | Vértices fracionários (HTP1) também na VRAM comum, usados pela câmera afastada |
| `psxrecomp-utf8-paths.patch` | Build em caminhos com acento (ex.: "Área de Trabalho") |
| `recomp-ui-title-logo.patch` | Logo no lugar do nome do jogo no cabeçalho do launcher |

Detalhes em [mods/README.md](mods/README.md#alteração-no-framework). Ao atualizar um
submódulo, confira se os patches ainda se aplicam (`git apply --check`).

## Símbolos

O mapa de funções cresce aos poucos: edite `symbols.toml`, rode
`python tools/sync_symbols.py` e use as macros `PSX_FN_*` de `psx_symbols.h`. Veja
`psxrecomp/docs/SYMBOLS.md`.

## Commits dos submódulos

Os commits registrados para `psxrecomp` e `recomp-ui` no repositório são os que valem.
`framework_pins.txt` é só um registro do momento em que o projeto foi criado. Atualize
os submódulos de propósito, nunca acompanhando o `master`, e teste os patches depois.

## Legal

Você precisa ter o jogo original. Disco, BIOS, C gerado, executáveis compilados e
memory cards ficam só na sua máquina: o `.gitignore` os bloqueia e eles nunca devem
ser publicados. O port roda com o OpenBIOS (MIT), incluído no psxrecomp.
*International Superstar Soccer* é marca da Konami. Este projeto não tem ligação com
a Konami. Licenças dos componentes: ver a seção "Legal e licenças" do
[README principal](../README.md#12-legal-e-licenças).
