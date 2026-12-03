<p align="center">
  <img src="ISSDeluxeRecomp/launcher_assets/img/title_logo.png" alt="ISS Deluxe Recomp" width="560">
</p>

# ISS Deluxe Recomp

Port nativo para PC de **International Superstar Soccer Deluxe** (PlayStation 1, versão
europeia PAL, **SLES-00511**). Não é emulação: o código do jogo é recompilado
estaticamente de MIPS para C e compilado como um executável nativo, usando o framework
[psxrecomp](https://github.com/mstan/psxrecomp). A interface (launcher, controles,
tela de mods) vem do [recomp-ui](https://github.com/RetroPortingToolKit/recomp-ui).

O projeto inclui:

- **o port do jogo**, que roda em Windows, Linux e macOS;
- **oito mods nativos**: tradução PT-BR, widescreen, câmera afastada, filtros CRT,
  Modo 2.5D, 100–240 fps, HUD personalizado e times novos;
- **o ISS ModKit**, um editor de mods no navegador para times, uniformes, estádios,
  imagens, textos, áudio e HUD.

> ⚠️ **Nenhum dado do jogo é distribuído neste repositório.** Isso inclui o disco, a
> BIOS e o código do jogo traduzido para C. Você precisa ter o jogo original. O script
> de setup gera tudo **na sua máquina**, a partir do **seu** disco.

---

## Sumário

1. [Requisitos](#1-requisitos)
2. [Guia do disco: preparar a sua imagem](#2-guia-do-disco-preparar-a-sua-imagem)
3. [Instalação](#3-instalação)
4. [Primeira execução](#4-primeira-execução)
5. [Controles](#5-controles)
6. [Mods incluídos](#6-mods-incluídos)
7. [ISS ModKit](#7-iss-modkit)
8. [Como o port funciona](#8-como-o-port-funciona)
9. [Estrutura do repositório](#9-estrutura-do-repositório)
10. [Desenvolvimento](#10-desenvolvimento)
11. [Problemas comuns](#11-problemas-comuns)
12. [Legal e licenças](#12-legal-e-licenças)

---

## 1. Requisitos

| Item | Detalhe |
|---|---|
| Sistema | Windows 10/11 (principal), Linux ou macOS |
| [Git](https://git-scm.com/) | Para clonar o repositório e os submódulos |
| [Python 3.11+](https://www.python.org/) | Roda o gerador do psxrecomp e o ModKit (só biblioteca padrão) |
| Toolchain cmake-clang | **Baixado automaticamente** pelo setup (cache compartilhado em `%LOCALAPPDATA%\retcomm\toolchains`) |
| Disco | Imagem `.cue` + `.bin` do seu ISS Deluxe **PAL (SLES-00511)**. Veja a seção 2 |
| Espaço em disco | ~4 GB: imagem (270 MB), C gerado (~2 GB), build (~650 MB) e dados do ModKit (~100 MB) |
| Vídeo | OpenGL 3.3+ (os mods visuais precisam do renderizador OpenGL) |

BIOS **não** é necessária. O psxrecomp usa o [OpenBIOS](https://github.com/grumpycoders/pcsx-redux),
que é open source e já vem incluído.

---

## 2. Guia do disco: preparar a sua imagem

O setup só aceita **uma versão exata** do jogo, porque o código recompilado e todos os mods
são feitos para esse executável (`SLES_005.11`). Um disco diferente é recusado na
conferência de hashes.

### 2.1 Qual versão você precisa

| Campo | Valor esperado |
|---|---|
| Título | International Superstar Soccer Deluxe (Europe) |
| Serial | SLES-00511 (PAL) |
| Trilhas | 1 trilha de dados (MODE2/2352) |
| Tamanho do `.bin` | 282.240.000 bytes |
| MD5 | `952cd219e13ca39dba4097d5249590d6` |
| SHA-1 | `ffadb47cb54bb626caeac0fdfbc1f5bfcfb56b0d` |
| CRC32 | `135fc3d2` |

Esses valores são os do dump do [Redump](http://redump.org/), o padrão de preservação.
A versão americana (NTSC-U) e a japonesa **não** são compatíveis.

### 2.2 Criar a imagem a partir do seu CD

Use um leitor de CD/DVD e um programa que grave a imagem **em modo raw (2352 bytes por
setor)**, no formato `.bin` + `.cue`:

- **Windows:** [ImgBurn](https://www.imgburn.com/), em *Create image file from disc*, ou
  [DiscImageCreator](https://github.com/saramibreak/DiscImageCreator) (método do Redump):
  `DiscImageCreator.exe cd <letra> ISS.bin 8`
- **Linux:** `cdrdao read-cd --read-raw --datafile ISS.bin --device /dev/sr0 ISS.toc`
  seguido de `toc2cue ISS.toc ISS.cue`

Formatos que **não** servem diretamente:

| Você tem | O que fazer |
|---|---|
| `.iso` (2048 bytes/setor) | Não serve: perde dados do modo 2. Faça o dump de novo em raw |
| `.chd` | Converta: `chdman extractcd -i ISS.chd -o ISS.cue -ob ISS.bin` |
| `.ecm` | Converta com `unecm` para obter o `.bin` |
| Só o `.bin`, sem `.cue` | Crie um `.cue` com o conteúdo abaixo |

`.cue` de referência (o nome no `FILE` precisa ser **igual** ao nome do `.bin`):

```
FILE "International Superstar Soccer Deluxe (Europe).bin" BINARY
  TRACK 01 MODE2/2352
    INDEX 01 00:00:00
```

### 2.3 Conferir antes de instalar (opcional)

```powershell
# Windows
Get-FileHash -Algorithm MD5 "International Superstar Soccer Deluxe (Europe).bin"
```

```bash
# Linux / macOS
md5sum "International Superstar Soccer Deluxe (Europe).bin"   # macOS: md5
```

O resultado deve ser `952cd219e13ca39dba4097d5249590d6`. O setup também confere isso
sozinho.

### 2.4 Onde colocar os arquivos

Você pode deixar os arquivos onde quiser e informar o caminho ao setup, ou copiar os dois
para a pasta `disc/` do repositório:

```
iss-deluxe/
└── disc/
    ├── International Superstar Soccer Deluxe (Europe).cue
    └── International Superstar Soccer Deluxe (Europe).bin
```

O setup copia a imagem para `disc/` de qualquer jeito. Tudo nessa pasta é ignorado pelo
git e nunca é enviado.

---

## 3. Instalação

### Windows (PowerShell)

```powershell
git clone --recursive https://github.com/issdrecomp/issdrecomp.git iss-deluxe
cd iss-deluxe
Set-ExecutionPolicy -Scope Process Bypass
.\setup.ps1 -Disc "C:\Jogos\International Superstar Soccer Deluxe (Europe).cue"
```

Sem `-Disc`, o script usa o primeiro `.cue` em `disc\` ou abre uma janela para você
escolher o arquivo.

### Linux / macOS

```bash
git clone --recursive https://github.com/issdrecomp/issdrecomp.git iss-deluxe
cd iss-deluxe
./setup.sh "/caminho/International Superstar Soccer Deluxe (Europe).cue"
```

### O que o setup faz

| Etapa | Descrição |
|---|---|
| 1. Disco | Copia o `.cue` e os `.bin` que ele cita para `disc/` |
| 2. Framework | `git submodule update --init --recursive` (psxrecomp, recomp-ui) e aplica os patches de `ISSDeluxeRecomp/mods/patches/` |
| 3. Geração | Confere os hashes, extrai o `SLES_005.11` e traduz o jogo para C em `ISSDeluxeRecomp/generated/` |
| 4. Compilação | Compila `ISSDeluxeRecomp/build-release/ISSDeluxe_Recompiled.exe` |
| 5. ModKit | Grava `modkit_data/config.json` e extrai os arquivos do disco para `modkit_data/original/` |

A primeira execução leva de **10 a 30 minutos**, conforme o computador. Opções:

| PowerShell | Bash | Efeito |
|---|---|---|
| `-SemCompilar` | `--sem-compilar` | Só gera o C, sem compilar |
| `-SemModKit` | `--sem-modkit` | Não extrai os arquivos para o ModKit |

Para reinstalar depois de atualizar o repositório (`git pull`), rode o setup de novo.

---

## 4. Primeira execução

1. Abra `ISSDeluxeRecomp\build-release\ISSDeluxe_Recompiled.exe`.
2. O **launcher** aparece. Se ele pedir o disco, aponte para o `.cue` em `disc\`.
3. Configure os controles na página **Controls**, se quiser.
4. Ligue os mods desejados na página **Mods**. Todos vêm desligados.
5. Clique em **Play**.

Os memory cards (`card1.mcd`, `card2.mcd`) ficam na pasta `saves\` definida em
`memcard_dir` no `game.toml`. Em uma instalação de desenvolvimento, é `ISSDeluxeRecomp\saves\`.
Faça backup dela antes de apagar o projeto.

---

## 5. Controles

Gamepads (XInput/SDL) funcionam automaticamente. Padrão do teclado para o jogador 1, que
pode ser trocado no launcher (**Controls**) ou em `build-release/keybinds.ini`:

| PlayStation | Teclado | | PlayStation | Teclado |
|---|---|---|---|---|
| Direcional | Setas | | L1 / L2 | Q / Z |
| ✕ (Cross) | S | | R1 / R2 | E / C |
| ○ (Circle) | D | | L3 / R3 | T / Y |
| □ (Square) | A | | START | Enter |
| △ (Triangle) | W | | SELECT | Shift direito |

---

## 6. Mods incluídos

Ficam em `ISSDeluxeRecomp/mods/` e são ligados na tela **Mods** do launcher. Todos
funcionam juntos. Os mods visuais precisam do renderizador OpenGL.

| Mod | O que faz | Opções |
|---|---|---|
| **Tradução PT-BR** | Menus, mensagens, treinos e cenários em português (336 textos). A fonte do jogo não tem acentos e a narração continua em inglês | — |
| **Widescreen** | Tela larga sem esticar: mais campo nas laterais. Menus e vídeos continuam em 4:3 | 16:9, 21:9 ou acompanhar a janela |
| **Câmera afastada** | Mostra mais campo durante a partida, sem mudar as regras | Afastada (1,33x) ou panorâmica (2x) |
| **Filtros CRT** | Sete imitações de tela de tubo: scanlines, máscara de fósforo, curvatura e sinal composto | Preset, pré-visualização, intensidade, curvatura |
| **Modo 2.5D** | Profundidade no estilo HD-2D: foco seletivo, luz, sombras projetadas, fachos de luz, névoa e brilho | Luz automática, tarde, meio-dia ou noite; HUD visível ou não; intensidade |
| **Aprimoramento de jogo** | Imagem a 100/120/144/240 fps e carregamentos mais curtos. O jogo continua a 50 Hz | Taxa, interpolação (adaptativa, linear, nítida), carregamento otimizado |
| **HUD personalizado** | Troca o placar por um HUD montado na aba HUD do ModKit, desenhado por cima de todos os efeitos | Layout, o que esconder do HUD original, opacidade |
| **Times novos** | Seleções e times criados no ModKit: elenco, atributos, uniformes, bandeira, nome e foto | Na escolha de times, aperte SELECT sobre uma bandeira |

Câmera, CRT, 2.5D e HUD aceitam trocar de opção com o jogo aberto. Tradução,
widescreen e taxa de quadros valem a partir do próximo início.

O funcionamento interno de cada mod (endereços, shaders, plugins) está documentado em
[ISSDeluxeRecomp/mods/README.md](ISSDeluxeRecomp/mods/README.md).

---

## 7. ISS ModKit

Editor de mods que roda no navegador. Tudo fica local, num servidor em `127.0.0.1:8765`.
Não precisa instalar nada além do Python.

```powershell
modkit\ModKit.bat                              # Windows: abre o editor no navegador
./modkit/modkit.sh                             # Linux / macOS
cd modkit; py -m issmodkit extrair             # extrai o disco de novo
cd modkit; py -m issmodkit construir Meu_Mod   # gera o .psxmod e instala no port
```

| Aba | O que edita |
|---|---|
| **Times** | Seleções e times criados: nomes, jogadores, atributos, aparência, bandeira, foto |
| **Uniformes** | Camisas, calções e meias de cada seleção |
| **Estádios** | Texturas do campo e do estádio, trave e rede, tipos de rede históricos (Copas de 1930 a 1994) |
| **Imagens** | Telas e texturas do disco (TIM/PIC), com importação de PNG |
| **Textos** | Textos do executável, no mesmo espaço do original |
| **Áudio** | Narração e efeitos (ADPCM/XA), com transcrições |
| **HUD** | Editor visual do placar usado pelo mod *HUD personalizado* |
| **Disco e mods** | Caminho do disco, lista de mods, baixar/enviar arquivos originais |

Um mod é uma pasta em `modkit_data/mods/<Nome>/` com arquivos no mesmo formato e caminho
do CD. O botão **Aplicar no jogo** converte essa pasta em um pacote `.psxmod`, que o
psxrecomp aplica sobre o disco original **sem alterá-lo**, e instala o pacote no port.
Detalhes, formatos descobertos e pendências estão em [modkit/README.md](modkit/README.md).

---

## 8. Como o port funciona

```
disco (.cue/.bin) ──verificação de hashes──▶ SLES_005.11 (executável do PS1)
        │
        ▼
psxrecomp-game (recompilador) ──▶ generated/*.c           MIPS R3000A → C, instrução por instrução
        │
        ▼
runtime psxrecomp (GPU/SPU/CD/GTE/MDEC/SIO + OpenBIOS)
  + recomp-ui (launcher, controles, mods)
  + mods nativos (ISSDeluxeRecomp/mods/src)      ──CMake/clang──▶ ISSDeluxe_Recompiled.exe
```

- O C gerado **nunca** é editado à mão. As correções vão para a análise, a configuração
  (`game.toml`, `seeds/`) ou o runtime.
- Mods de dados (tradução, ModKit) são patches declarativos sobre o disco/executável.
  Mods de imagem e de jogabilidade são plugins em C ligados ao executável.
- O submódulo `psxrecomp` recebe um patch pequeno
  (`mods/patches/psxrecomp-htp1-bank0.patch`), aplicado pelo setup, para o
  posicionamento sub-pixel de sprites usado pelos mods.

---

## 9. Estrutura do repositório

```
iss-deluxe/
├── setup.ps1 | setup.sh       gera e compila tudo a partir do seu disco
├── README.md                  este arquivo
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
│   └── build-release/         executável compilado (criado pelo setup)
├── disc/                      sua imagem do jogo (ignorada pelo git)
├── bios/                      BIOS opcional do seu console (ignorada pelo git)
├── modkit_data/               arquivos extraídos e mods em edição (ignorado pelo git)
└── docs/                      estudo das ferramentas, roteiro e registro de decisões
```

---

## 10. Desenvolvimento

Depois do setup, os comandos do dia a dia (dentro de `ISSDeluxeRecomp/`):

```powershell
# Recompilar depois de mexer em mods/src, CMakeLists.txt ou no runtime
py psxrecomp\psxrecomp_cli.py rebuild --config game.toml --project-root . `
   --build-dir build-release --target psx-runtime --exe-basename ISSDeluxe_Recompiled --no-pgo

# Gerar o C de novo depois de mudar seeds/ ou game.toml
py psxrecomp\psxrecomp_cli.py generate --config game.toml --project-root . `
   --disc "..\disc\International Superstar Soccer Deluxe (Europe).cue"

# Regenerar o manifesto da tradução depois de editar mods/translations/ptbr.json
py mods\tools\build_ptbr_mod.py
```

Documentação do framework: `ISSDeluxeRecomp/psxrecomp/docs/` (comece por
`GETTING_STARTED.md` e `GAME_PROJECT_SETUP.md`). O histórico de decisões do projeto está
em [docs/CONCLUSOES.md](docs/CONCLUSOES.md), e o roteiro em
[docs/ROTEIRO_ISS.md](docs/ROTEIRO_ISS.md).

**Nunca faça commit** de `disc/`, `bios/`, `modkit_data/`, `generated/`, memory cards ou
dumps de RAM/VRAM. O `.gitignore` já bloqueia todos eles.

---

## 11. Problemas comuns

| Sintoma | Causa provável e solução |
|---|---|
| `disc verification failure` (código 3) | A imagem não é o dump PAL esperado. Confira o MD5 (seção 2.3). Versão NTSC, `.iso` ou dump com erro de leitura não servem |
| `O .cue cita '...', mas o arquivo não existe` | O nome no `FILE` do `.cue` não bate com o nome do `.bin`. Corrija o `.cue` |
| `Python 3.11+ não encontrado` | Instale o Python marcando *Add to PATH* ou use o launcher `py` |
| `O patch ... não se aplica` | O submódulo `psxrecomp` está em outro commit. Rode `git submodule update --init --recursive` dentro de `ISSDeluxeRecomp/` |
| Erro ao baixar o toolchain | Sem internet ou GitHub bloqueado. Baixe `cmake-clang-v1-windows-x64.zip` e use `psxrecomp_cli.py ensure-toolchain --from-zip <zip>` |
| `Recompiled game code is MISSING` ou `O sistema não pode encontrar o caminho` numa pasta com acento | Rode pelo `setup.ps1`, que aplica `psxrecomp-utf8-paths.patch` e usa `chcp 65001`. Para compilar à mão, rode `chcp 65001` antes no mesmo console |
| Aviso `CERTIFICATE_VERIFY_FAILED` ao baixar `tcc-0.9.27-win64-bin.zip` | O jogo compila assim mesmo, mas os overlays rodam interpretados. Baixe o zip manualmente e coloque em `ISSDeluxeRecomp/.cache/overlay-toolchain/`, depois rode o setup de novo |
| Caminhos longos no Windows | `git config --global core.longpaths true` (o setup já ativa no repositório) |
| Mods visuais não aparecem | Troque o renderizador para OpenGL no launcher |
| ModKit diz "Configure o caminho do .cue" | Rode o setup de novo ou ajuste o caminho na aba **Disco e mods** |

---

## 12. Legal e licenças

- Este projeto **não contém** nenhum dado, código ou imagem do jogo original. Para usar,
  você precisa ter uma cópia legítima de *International Superstar Soccer Deluxe* e fazer
  o dump do seu próprio disco.
- *International Superstar Soccer* é marca da Konami. Este projeto não tem ligação com a
  Konami nem é endossado por ela.
- Não distribua o conteúdo de `generated/`, `build-release/`, `disc/` ou `modkit_data/`.
  Eles contêm material derivado do jogo.
- [psxrecomp](https://github.com/mstan/psxrecomp): **PolyForm Noncommercial 1.0.0**.
  Uso comercial não é permitido.
- [recomp-ui](https://github.com/RetroPortingToolKit/recomp-ui): veja `ISSDeluxeRecomp/recomp-ui/LICENSE`.
- OpenBIOS e bibliotecas de terceiros: veja `ISSDeluxeRecomp/psxrecomp/THIRD_PARTY_ATTRIBUTION.md`.
#   i s s d r e c o m p  
 