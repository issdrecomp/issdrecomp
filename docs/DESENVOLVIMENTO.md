# Desenvolvimento

Para quem quer entender ou modificar o port. Para **instalar e jogar**, siga o
[README](../README.md).

## Como o port funciona

```
disco (.cue/.bin) ──verificação de hashes──▶ SLES_005.11 (executável do PS1)
        │
        ▼
psxrecomp-game (recompilador) ──▶ generated/*.c           MIPS R3000A → C, instrução por instrução
        │
        ▼
runtime psxrecomp (GPU/SPU/CD/GTE/MDEC/SIO + OpenBIOS)
  + recomp-ui (launcher, controles, mods)
  + mods nativos (ISSDeluxeRecomp/mods/src)      ──CMake/clang──▶ ISSDeluxe_Recompiled(.exe)
```

- O C gerado **nunca** é editado à mão. As correções vão para a análise, a configuração
  (`game.toml`, `seeds/`) ou o runtime.
- Mods de dados (tradução, ModKit) são patches declarativos sobre o disco/executável.
  Mods de imagem e de jogabilidade são plugins em C ligados ao executável.
- Os submódulos recebem patches pequenos (`ISSDeluxeRecomp/mods/patches/<submódulo>-*.patch`),
  aplicados pelo setup. O `psxrecomp-htp1-bank0.patch` faz o posicionamento sub-pixel de
  sprites usado pelos mods, e o `psxrecomp-utf8-paths.patch` permite caminhos com acento no
  Windows. O setup desfaz os patches antes de `git submodule update` e os reaplica depois,
  para que uma atualização do submódulo não esbarre nas alterações locais.

## Estrutura do repositório

```
iss-deluxe/
├── setup.ps1 | setup.sh       gera e compila tudo a partir do seu disco
├── Install.bat | install.sh   instalador com janelas (EN/PT/ES): escolhe o jogo e roda o setup com barra de progresso
├── installer/                 janela do instalador no Windows (WinForms, aberta pelo Install.bat)
├── README.md                  guia de instalação
├── modkit/                    ISS ModKit (Python + interface web)
│   ├── ModKit.bat | modkit.sh
│   └── issmodkit/             leitura do ISO, formatos (TIM, PIC, ADPCM...), editores, construtor
├── ISSDeluxeRecomp/           projeto do jogo
│   ├── game.toml              identidade do disco, endereços, configuração do runtime
│   ├── CMakeLists.txt         build do executável + mods nativos
│   ├── seeds/                 funções conhecidas para o recompilador
│   ├── mods/                  mods nativos, shaders, HUD, tradução, pacotes pré-instalados
│   ├── psxrecomp/             submódulo: framework (recompilador + runtime)
│   ├── recomp-ui/             submódulo: launcher e interface
│   ├── generated/             C do jogo (criado pelo setup, NUNCA versionado)
│   ├── build-release/         executável compilado (criado pelo setup)
│   └── saves/                 memory cards (criado ao jogar)
├── disc/                      sua imagem do jogo (ignorada pelo git)
├── bios/                      BIOS opcional do seu console (ignorada pelo git)
├── modkit_data/               arquivos extraídos e mods em edição (ignorado pelo git)
└── docs/                      estudo das ferramentas, roteiro e registro de decisões
```

O setup também cria, fora do controle de versão: `setup.log`, `jogar.sh` (Linux/macOS)
ou `Jogar.bat` (Windows) e o atalho do sistema (`~/.local/share/applications/iss-deluxe-recomp.desktop`
no Linux, `ISS Deluxe Recomp.lnk` na Área de Trabalho do Windows).

## Comandos do dia a dia

Depois do setup, dentro de `ISSDeluxeRecomp/` (no Linux/macOS, troque `py` por `python3`
e `\` por `/`):

```powershell
# Recompilar depois de mexer em mods/src, CMakeLists.txt ou no runtime
py psxrecomp\psxrecomp_cli.py rebuild --config game.toml --project-root . `
   --build-dir build-release --target psx-runtime --exe-basename ISSDeluxe_Recompiled --no-pgo

# Gerar o C de novo depois de mudar seeds/ ou game.toml
py psxrecomp\psxrecomp_cli.py generate --config game.toml --project-root . `
   --disc "..\disc\International Superstar Soccer Deluxe (Europe).cue"

# Só conferir se um disco é o dump aceito (menos de 1 segundo)
py psxrecomp\psxrecomp_cli.py verify-disc --config game.toml --project-root . `
   --disc "..\disc\International Superstar Soccer Deluxe (Europe).cue"

# Regenerar o manifesto da tradução depois de editar mods/translations/ptbr.json
py mods\tools\build_ptbr_mod.py
```

ModKit pela linha de comando:

```powershell
cd modkit; py -m issmodkit extrair             # extrai o disco de novo
cd modkit; py -m issmodkit construir Meu_Mod   # gera o .psxmod e instala no port
```

No Windows, rode `chcp 65001` antes se o caminho tiver acentos. Mais detalhes sobre o
projeto do jogo em [ISSDeluxeRecomp/README.md](../ISSDeluxeRecomp/README.md), e sobre os
mods em [ISSDeluxeRecomp/mods/README.md](../ISSDeluxeRecomp/mods/README.md).

## Pacote para download (instalar sem Git)

Quem não usa Git baixa o `iss-deluxe-recomp.zip` da página de Releases. Ele é o projeto com
os submódulos e os patches já aplicados (cada submódulo leva um `.patches-applied` com a
lista, que o setup confere quando a pasta não tem `.git`). Não tem dado nenhum do jogo:
`installer/make_package.py` recusa disco, BIOS, C gerado, build, saves e dados do ModKit.

- **Publicar:** crie e envie uma tag, por exemplo `git tag v0.2.0 && git push origin v0.2.0`.
  O workflow `.github/workflows/package.yml` monta o zip e cria a Release com ele. O link
  `releases/latest/download/iss-deluxe-recomp.zip` (usado no README) sempre aponta para a
  mais nova. O texto da Release vem de `installer/release-notes.md`.
- **Testar sem publicar:** Actions → Package → *Run workflow* (o zip fica como artefato), ou
  localmente: `python3 installer/make_package.py dist/iss-deluxe-recomp.zip`. Localmente
  entram também os arquivos novos da raiz ainda não versionados (o script lista quais).

## Problemas de build menos comuns

| Sintoma | Causa provável e solução |
|---|---|
| `O patch ... não se aplica` | O submódulo está num commit diferente do esperado. Rode `git submodule update --init --recursive` na raiz e o setup de novo |
| Erro ao baixar o toolchain (Windows) | Sem internet ou GitHub bloqueado. Baixe `cmake-clang-v1-windows-x64.zip` e use `psxrecomp_cli.py ensure-toolchain --from-zip <zip>` |
| Aviso `CERTIFICATE_VERIFY_FAILED` ao baixar `tcc-0.9.27-win64-bin.zip` | O jogo compila assim mesmo, mas os overlays rodam interpretados. Baixe o zip manualmente para `ISSDeluxeRecomp/.cache/overlay-toolchain/` e rode o setup de novo |
| Caminhos longos no Windows | `git config --global core.longpaths true` (o setup já ativa no repositório) |
| `psxrecomp: ccache not found` | Só um aviso. Instale o `ccache` se for recompilar muitas vezes |

## Documentação e regras

- Framework: `ISSDeluxeRecomp/psxrecomp/docs/` (comece por `GETTING_STARTED.md` e
  `GAME_PROJECT_SETUP.md`).
- Histórico de decisões: [CONCLUSOES.md](CONCLUSOES.md). Roteiro: [ROTEIRO_ISS.md](ROTEIRO_ISS.md).
- **Nunca faça commit** de `disc/`, `bios/`, `modkit_data/`, `generated/`, memory cards ou
  dumps de RAM/VRAM. O `.gitignore` já bloqueia todos eles.
