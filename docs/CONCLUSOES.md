# Conclusões e guia de continuidade

Este documento traz o que foi decidido na fase de estudo do projeto **ISS Deluxe Recomp**
e o passo a passo para continuar o trabalho num PC com **Windows**.

- Objetivo: recompilar *International Superstar Soccer Deluxe* (PlayStation 1) para um
  executável nativo de PC, com **mods**, **controles modernos** e **otimizações**.
- Data do estudo: 14/11/2026.
- Situação (14/11/2026): ambiente completo no Windows. Projeto `ISSDeluxeRecomp\` criado,
  C gerado e commitado, e **`ISSDeluxe_Recompiled.exe` compilado** em
  `ISSDeluxeRecomp\build-release\`. Próximo passo: primeiro boot (marco 1). Detalhes na seção 5.1.

---

## 1. Decisão: usar o psxrecomp

Avaliamos três frameworks de recompilação estática de PS1. A comparação completa está em
[ESTUDO_FERRAMENTAS.md](ESTUDO_FERRAMENTAS.md).

| Framework | Veredito | Motivo principal |
|---|---|---|
| [RetroPortingToolKit/psxrecomp](https://github.com/RetroPortingToolKit/psxrecomp) | ✅ **Adotado** | Beta, com 6+ jogos comerciais rodando de ponta a ponta; já traz mods, controles, widescreen, resolução alta e texturas HD; tem fallback para código ainda não descoberto; roda no Windows |
| [PS1Recomp/ps1-recomp](https://github.com/PS1Recomp/ps1-recomp) | ❌ Só como referência | Projeto de TCC; só o Crash Bandicoot está validado; o MDEC (vídeos FMV) está incompleto |
| [BlackLabelHQ/RecompOne](https://github.com/BlackLabelHQ/RecompOne) | ❌ Descartado | Os autores declaram que não aceitam nem dão suporte a ports feitos com auxílio de IA; ainda não há nenhum port de referência |

Versão do psxrecomp estudada: commit `b263b85` (10/11/2026).

## 2. Como o processo funciona

Na recompilação estática, o código MIPS do jogo é **traduzido para C antes da execução**
e compilado como um programa nativo comum. Um emulador, em vez disso, interpreta as
instruções enquanto o jogo roda.

```
disco (.cue/.bin)
   │ probe_disc.py: serial, executável de boot, hashes, seeds (alvos de JAL)
   ▼
game.toml + seeds/ghidra_funcs.txt
   │ psxrecomp-game: MIPS R3000A → C, uma instrução por linha
   ▼
generated/*.c
   │ CMake + clang: liga ao runtime (GPU, SPU, CD-ROM, GTE, MDEC, controles, OpenBIOS)
   ▼
ISSDeluxeRecomp.exe
   │ execução: overlays e código novo encontrados → novas seeds → gerar de novo
   └──────────────────────────────────────────────────────────────▶ (ciclo)
```

Pontos-chave:

- **Exemplo de tradução:** `lw t0, 0x10(sp)` vira `ctx->t0 = mem_read32(ctx->sp + 0x10);`.
- **Seeds:** endereços de funções que o recompilador precisa conhecer. A primeira leva vem
  dos `JAL` do executável; o resto aparece ao rodar o jogo ou analisá-lo no Ghidra.
- **Overlays:** código que o jogo carrega do CD durante a execução. O psxrecomp captura
  esses blocos, compila e guarda em cache. O que ainda não foi coberto roda num
  interpretador, então o jogo não trava, só fica mais lento nesse trecho.
- **BIOS:** o padrão é a OpenBIOS (open source, já inclusa). Não é preciso ter a BIOS
  da Sony.
- **Regra do framework:** o C gerado nunca é editado à mão. Correções vão para a
  configuração (`game.toml`, seeds, símbolos) ou para o runtime.
- **Ordem obrigatória:** primeiro o jogo precisa rodar **igual ao original**. Só depois
  entram as melhorias específicas do ISS.

## 3. Como os pedidos do projeto se encaixam no framework

| Pedido | Recurso do psxrecomp | Documentação (em `vendor/psxrecomp/`) |
|---|---|---|
| Mods | Pacotes `.psxmod`: patches no executável e nos dados do disco, overlays de assets, substituição de funções em C, plugins | `psxmod.md`, `docs/MOD_PACKAGES.md`, `docs/MOD_FUNCTION_REPLACEMENTS.md` |
| Tradução PT-BR | Tabelas TOML recarregadas com o jogo rodando, usando as fontes do próprio jogo | `docs/STRING_TRANSLATION.md` |
| Controles | SDL3, gamepads modernos, modo analógico, multitap, netplay | `docs/CONTROLLER_MODE.md`, `docs/NETPLAY.md` |
| Otimizações/visual | Renderização via OpenGL/Vulkan, supersampling, PGXP, correção de perspectiva, widescreen, texturas HD, PGO, loading acelerado | `docs/ENHANCEMENTS.md`, `docs/HD_TEXTURE_PACKS.md`, `docs/PERFORMANCE_CAMPAIGN.md` |

## 4. Riscos específicos do ISS Deluxe

Ainda são hipóteses; só dá para confirmar com o disco em mãos.

1. **Overlays:** menus, partida e replay provavelmente são módulos separados no CD. É aí
   que vai a maior parte do trabalho de cobertura.
2. **Dispatch indireto:** a IA dos jogadores e as máquinas de estado costumam usar tabelas
   de ponteiros de função, que a varredura de `JAL` não enxerga. Esses endereços vão
   aparecer no log e precisam virar seeds.
3. **FMV e áudio:** a abertura em vídeo (MDEC) e a narração e música (XA/CD-DA) exigem
   que o dump tenha **todas as trilhas**.
4. **Multitap:** o jogo aceita até 8 jogadores, então o multitap precisa ser validado.
5. **Widescreen em 3D:** exige ajustar a projeção e o culling do campo; isso é trabalho
   específico do jogo, na fase de melhorias.

## 5. O que é preciso fornecer

| Item | Obrigatório | Observações |
|---|---|---|
| Dump do **seu** disco do ISS Deluxe (`.cue` + todos os `.bin`) | ✅ | Formato Redump, multi-track completo. Vai em `disc\`. **Nunca vai para o GitHub.** Informe a região (NTSC-U ou PAL) |
| Git for Windows | ✅ | Durante a instalação, deixe a opção *"Checkout as-is, commit Unix-style"* ou confie no `.gitattributes` do repositório |
| Python **3.11+** (python.org) | ✅ | Marque *"Add python.exe to PATH"* e desative os aliases da Microsoft Store para `python.exe` |
| Toolchain `cmake-clang-v1-windows-x64.zip` | ✅ | Baixe em [RetroPorting-Toolchains/releases](https://github.com/RetroPortingToolKit/RetroPorting-Toolchains/releases/latest). Traz cmake, ninja e clang; basta extrair, sem instalador |
| BIOS do seu console | Opcional | Só serve para comparação; o padrão é a OpenBIOS. **O disco é PAL, então a BIOS de referência é europeia (SCPH-5502/7002)**, não a `SCPH1001` (NTSC-U) |
| DuckStation | Recomendado | Emulador de referência, para comparar o comportamento com o original |
| Ghidra + plugin `ghidra_psx_ldr` | Recomendado | Engenharia reversa e exportação de seeds |

### 5.1 Situação nesta máquina (Windows, 14/11/2026)

Nada disso vai para o git; são caminhos locais.

| Item | Onde | Situação |
|---|---|---|
| Disco | `disc\International Superstar Soccer Deluxe (Europe).cue/.bin` | ✅ Verificado (detalhes abaixo) |
| Toolchain | `E:\Apps\Toolchain` (cmake 3.31.12, ninja 1.13.2, clang 22.1.8) | ✅ Achado pelo `check_env.ps1` |
| Python | 3.14.6 | ✅ |
| Framework | `vendor\psxrecomp` @ `b263b85` (mesmo commit estudado) | ✅ |
| DuckStation | `D:\RetroBat\emulators\duckstation\duckstation-qt-x64-ReleaseLTCG.exe` | ✅ Usado do lugar, **não** copiado para o repositório (instalação portátil gerida pelo RetroBat) |
| BIOS PAL de referência | `D:\RetroBat\bios\scph5502.bin` | ✅ Só para o DuckStation; o port usa a OpenBIOS |
| Ghidra 12.2 | `E:\Apps\Ghidra\ghidra_12.2_PUBLIC` | ✅ Plugin `ghidra_psx_ldr` 2026.11.08 em `Ghidra\Extensions`; usa o JDK 25 portátil em `E:\Apps\Ghidra\jdk-25.0.5+8` (`JAVA_HOME_OVERRIDE` em `support\launch.properties`), sem mexer no Java 21 do sistema |

**Disco verificado:**

- Serial **SLES-00511** (PAL); licença "Sony Computer Entertainment Europe"; EXE marcado "for Europe area".
- **Uma única trilha** (MODE2/2352), 120.000 setores, igual ao tamanho de volume do ISO.
  O EDC dos 120.000 setores confere; nenhum setor corrompido.
- Hashes da imagem: CRC32 `135FC3D2` · MD5 `952cd219e13ca39dba4097d5249590d6` ·
  SHA1 `ffadb47cb54bb626caeac0fdfbc1f5bfcfb56b0d` (ainda não conferidos contra o Redump).
- Boot: `SYSTEM.CNF` → `SLES_005.11` (PS-X EXE, entrada `0x8001827C`, carga em `0x80010000`,
  1.505.280 bytes).
- **Não há CD-DA.** Isso resolve o risco 3: o áudio está dentro da trilha de dados
  (FMVs `MOVIE\*.STR` e `LOGO15XA.STR` com XA, músicas `SOUND\BGM\*.PCM`, narração
  `SOUND\VO049.BIN`, nomes de seleções em `SOUND\COUNTRY*`). O aviso de "single-TRACK dump"
  do `probe_disc.py` é esperado neste jogo.
- Candidatos a overlay de código: `SELECT\*.DAT` (`MAIN`, `SHIAI` = "partida", `S_LEAG`,
  `S_TOU`, `WORLD`, `TRAINING`, `OPTION`, `PK`, `SCENARIO`...).

**Primeira geração e build (14/11/2026):**

- `generate`: 380 shards, ~73 milhões de linhas (**~2,1 GB de C**), 7.285 entradas na tabela
  de dispatch; 383 avisos de opcode reservado (dados lidos como código, esperado). No git,
  comprime para ~222 MB.
- Build: ~20 min com 16 núcleos; executável de ~200 MB. Vulkan saiu como stub (sem Vulkan
  SDK); o backend OpenGL é o usado.
- Problemas encontrados e contornos:
  1. **`setup_project.ps1` trava no `git add generated`** no PowerShell 5.1 (a saída de
     erro inundada de avisos LF→CRLF). Contorno: encerrar e rodar `git add`/`commit` pelo
     bash. No repositório do jogo ficou `core.autocrlf=false` e `core.safecrlf=false`.
  2. **Download do `tcc` falha por certificado SSL expirado** no Python. Contorno: baixar
     com `curl` para `ISSDeluxeRecomp\.cache\overlay-toolchain\` (SHA256 confere com o fixado
     em `release_stage.py`) e rodar o `rebuild` de novo. Sem isso os overlays rodam
     interpretados.
  3. O README do jogo saiu com badges apontando para `RetroPortingToolKit/ISSDeluxeRecomp`
     (dono padrão do scaffold). Corrigir para o usuário/organização real antes de publicar.
- **Primeiro boot (14/11/2026, OpenGL, RTX 3050, OpenBIOS):** aviso antipirataria →
  logo Konami → tela-título "PRESS START" (~26 s) → NOW LOADING → MODE SELECT → 1P vs CPU →
  seleção de times → STADIUM SELECT. Sem travamentos; a região PAL foi detectada (50 Hz).
  Numa segunda sessão, com a tela-título parada, o **FMV de abertura rodou inteiro** e em
  seguida a **partida de demonstração (attract)**; depois o usuário entrou no jogo pelo
  teclado. **Marco 1 (logos → FMV → menu) atingido.**
- **Comparação de boot com o DuckStation** (BIOS PAL `scph5502`, `-fastboot`, velocidade de CD
  real), capturas da janela com carimbo de tempo a cada ~0,28 s, sem entrada:

  | Trecho | DuckStation | Port |
  |---|---|---|
  | Aviso antipirataria | 2,0 s | 2,0 s |
  | Animação 3D da Konami | 4,2 s | 4,0 s |
  | Logo Konami | 6,3 s | 6,3 s |
  | Tela preta (carga) até a tela-título | **8,8 s** | **7,6 s** |
  | Tela-título até o início do FMV | igual (mesmo nº de capturas) | igual |

  Conteúdo das telas idêntico (aviso, logos, título, FMV, demonstração). Única divergência:
  **o port carrega ~1,2 s (~14%) mais rápido** na carga entre o logo e o título. A aceleração
  de carga (`psx.enhancement.fast-loading` / `cd-speed`) está desligada por padrão, então a
  causa provável é a temporização de CD-ROM/agendamento do runtime. Pela regra do framework,
  isso se corrige no núcleo, não com ajuste específico do jogo; investigar com um build de
  desenvolvimento (servidor de debug).
- Controles de teclado: definidos em `build-release\keybinds.ini` (e controle em
  `input.ini`). Padrão do arquivo: setas = direcional, Enter = Start, Shift direito = Select,
  X = ✕, S = ○, Z = □, A = △, Q = L1, W = R1, E = L2, R = R2. O usuário observou no jogo
  D = ○, A = □, W = △, o que diverge do arquivo; conferir.
- O build de release vem com `PSX_NO_DEBUG_TOOLS` (sem o servidor TCP de debug na porta
  4370). Para depurar será preciso um build de desenvolvimento.
- Decisão em aberto: commitar 2 GB de C no GitHub é pesado. Avaliar antes de publicar
  (Git LFS, ou só commitar em releases).

Decisões em aberto:
- **Número de jogadores:** o padrão é 2. Aumente para até 8 quando o multitap for validado.
- **Repositório do jogo no GitHub:** veja a seção 7.

## 6. Passo a passo no Windows

Use uma pasta com caminho **curto**, porque o código gerado tem caminhos longos. Exemplo:

```text
C:\RecompDev\
  Toolchain\            ← conteúdo do cmake-clang-v1-windows-x64.zip (contém bin\cmake.exe)
  ps1recompiler\        ← clone deste repositório
```

Os scripts procuram o toolchain automaticamente em `..\Toolchain`.

No PowerShell:

```powershell
# 0. Preparar o git e clonar este repositório
git config --global core.longpaths true
cd C:\RecompDev
git clone https://github.com/<seu-usuario>/<este-repo>.git ps1recompiler
cd ps1recompiler
Set-ExecutionPolicy -Scope Process Bypass     # permite rodar os .ps1 nesta sessão

# 1. Baixar o framework (vai para vendor\, fora do git)
.\scripts\bootstrap.ps1

# 2. Copiar o .cue e os .bin para disc\ e conferir tudo
.\scripts\check_env.ps1

# 3. Criar o projeto do jogo, gerar o C e compilar
.\scripts\new_port.ps1 -Generate -EnableBuild
```

O executável fica em `ISSDeluxeRecomp\build-release\`. Na primeira execução, selecione
o mesmo `.cue`.

Ciclo de desenvolvimento, dentro de `ISSDeluxeRecomp\`:

```powershell
py psxrecomp\psxrecomp_cli.py generate --config game.toml --project-root . --disc <caminho-do-cue>
py psxrecomp\psxrecomp_cli.py rebuild  --config game.toml --project-root . --build-dir build-release --no-pgo
```

Se algo falhar, anote **o comando exato, a mensagem de erro e a etapa**. A tabela de
problemas comuns está em `vendor\psxrecomp\docs\GETTING_STARTED.md`.

## 7. Organização dos repositórios

O scaffold do psxrecomp **cria um repositório git próprio** para o jogo, com `psxrecomp` e
`recomp-ui` como submódulos fixados em commits específicos. Por isso usamos dois
repositórios:

| Repositório | Conteúdo | Situação |
|---|---|---|
| **Este (workspace)** | Documentação, scripts e roteiro | Vai para o GitHub agora |
| **ISSDeluxeRecomp** | `game.toml`, seeds, símbolos, mods, `generated/` (o C gerado **é** commitado, porque o CI de release compila a partir dele) | Criado pelo `new_port.ps1`; publique depois com `-CreateGithub` ou com `git remote add` + `push` |

A pasta `ISSDeluxeRecomp/` está no `.gitignore` deste repositório para que um não
interfira no outro.

**Nunca devem ir para nenhum dos dois:** imagens de disco, BIOS, dumps de RAM/VRAM e
capturas que contenham dados do jogo. O `.gitignore` já bloqueia `*.bin`, `*.cue`,
`*.iso`, `*.img` e `*.chd`.

## 8. Próximos marcos

1. Primeiro boot: logos → FMV → menu principal.
2. Jogo igual ao original: um amistoso completo e um replay, conferidos contra o DuckStation.
3. Controles: gamepads, remapeamento, multitap.
4. Melhorias: resolução interna, PGXP, widescreen, loading rápido.
5. Mods: elencos atualizados, uniformes HD, tradução PT-BR.

O detalhamento de cada fase está em [ROTEIRO_ISS.md](ROTEIRO_ISS.md).

## 10. Mods do jogo (14/11/2026)

Cinco pacotes em `ISSDeluxeRecomp\mods\preloaded\packages`, desligados por padrão.
Detalhes em [ISSDeluxeRecomp/mods/README.md](../ISSDeluxeRecomp/mods/README.md).

| Pacote | Como é feito | Situação |
|---|---|---|
| `iss.traducao-ptbr` | 336 patches `main_exe` protegidos, gerados de `mods/translations/ptbr.json` | HUD da partida conferido no jogo; menus não conferidos na tela |
| `iss.camera-afastada` | Plugin: regenera o campo e escala os sprites (1,33x e 2x) | Conferido no jogo |
| `iss.widescreen` | Plugin + native-wide do framework (16:9, 21:9, janela) | 16:9 conferido; 21:9 não |
| `iss.filtro-crt` | 7 presets em GLSL, tela dividida e faixas numeradas | Conferido no jogo |
| `iss.modo-2-5d` | Shaders + máscara de sprites e sombras projetadas | Conferido (tarde e noite); experimental |

- Os cinco ligados juntos rodam a 50 fps no build de release (RTX 3050).
- **Descobertas sobre o jogo:**
  - a partida é 2D: campo em tiles 8×8 (mapa de blocos 256×256 → metatiles 32×32),
    jogadores e placar em sprites, numa lista única entregue a `DrawOTag` (`0x800F98A8`);
  - camada de cenário em `0x801E1958`; rolagem em `+0x0E`/`+0x12`;
  - o teste de sprite na tela fica em `0x8001A95C`–`0x8001A980`;
  - jogadores: objetos de 280 bytes em `0x801C7F08`+ (`+4` quadro, `+0x1A/+0x1E`
    posição na tela, `+0x28` "fora da tela"). O laço `0x8004A56C` calcula `+0x28`
    (`x+32<320`, `y+32<320`), e com ele ≠ 0 o tick da animação (`0x800AF6F0`)
    é pulado. A função `0x80027924` (alvo do patch antigo) não roda na partida;
  - correção de 14/11/2026: câmera afastada com animação e pixels corretos
    (UV de sprite espelhado e fim de página; testes de tela pela visão real).
    Medido no build de dev com 2x + 16:9.
  - profundidade: `0x8001B850(y)` escolhe a entrada da ordering table (384
    entradas; campo na 0, HUD em 353–368). Com y fora de 0–383 o jogo usa 383, e
    com a câmera afastada os jogadores acima da tela original sumiam. O mod
    remapeia o y dos objetos do mundo (de 49–74 sumidos em 100 quadros para 0).
  - chuva: a lista traz uma cópia VRAM→VRAM (`0x80`, anima a textura das gotas);
    o mod desistia desses quadros e a câmera piscava entre afastada e normal.
    Corrigido; chuva e neve conferidas no 2x.
  - Savestates de teste (pasta `saves/`, fora do git; no menu F7 aparecem com
    +1): 5 = seleção de estádio de um CPU × CPU, 6 = partida com chuva,
    4 = partida com neve. No servidor de debug o `press` precisa de
    `pad_type: 0` (digital) e botões ativos em nível baixo.
  - os textos passam por uma fila em `0x801FEE38` (funções `0x80019820` e `0x80019860`).
  - hora da partida: índice em `0x8017FDD4` (0 = 13h, 1 = 16h, 2 = 19h; tabela em
    `0x8017D584`), sorteado com `rand() % 3` nos amistosos (`0x8008DA90`). O 2.5D
    usa esse índice para a luz automática (13h meio-dia, 16h tarde, 19h noite).
    Os savestates 6 (chuva) e 4 (neve) são 13h e 19h.
  - 2.5D esconde placar, relógio, radar e nomes (faixas y < 44 e y ≥ 168 do HUD),
    mantendo chuva/neve, fades e mensagens do meio da tela (14/11/2026).
  - máscara de efeitos do renderizador na partida (15/11/2026): os sprites
    texturizados não acendem nem apagam a marca; só primitivas sem textura
    mexem nela. O quad aditivo de tela cheia do 2.5D acendia tudo e as sombras
    saíam retangulares. Agora o formato do jogador sai da imagem, por
    comparação com o gramado em volta da caixa de cada sprite. Chuva/neve
    deixaram de virar caixa protegida do HUD e cobrem as margens do widescreen.
  - sombras (15/11/2026): agrupamento por entrada da ordering table (dois
    jogadores encostados não dividem mais uma caixa), círculo de seleção
    (página 8, paletas `0x7940`–`0x7943` piscando) fora da silhueta, desfoque
    leve. Cadeias de pós-processamento: no máximo 8 uniforms e 4 inputs por
    passada, senão a cadeia não carrega.
  - transições no widescreen (15/11/2026): ao sair da partida o jogo desliga a
    camada do campo e passa ~3 s carregando **sem chamar `DrawOTag`**; a folga do
    "estamos na partida?" contava chamadas de `DrawOTag`, congelava, e as margens
    ficavam com o último quadro do campo ao lado do centro preto. A folga agora é
    contada em vblanks (8). O fade de volta ao campo são 32 faixas verticais
    8×240 subtrativas (não um retângulo de tela cheia); as faixas das pontas
    passam a cobrir a margem do seu lado. Teste: savestate 7 (fim de jogo,
    "TIME UP"): saída aos ~9 s e volta ao campo (replay) aos ~23 s.
- **Build de desenvolvimento:** `ISSDeluxeRecomp\build-dev` (com `-DPSX_DEBUG_TOOLS=ON`),
  usado para captura de GPU e rastreio de escrita. Pode ser apagado.
- **Atenção:** o mod de teste `iss.user.teste_modkit` troca o mesmo texto
  ("STADIUM SELECT") que a tradução. Com os dois ligados o jogo recusa iniciar.
- **Pendente:** acentos (exige glifos novos na fonte), textos em imagem, chuva/neve
  com câmera afastada, placar ancorado nas bordas no widescreen.

## 9. ModKit: ferramenta de mods (14/11/2026)

Editor em `modkit/` (Python só com a biblioteca padrão, interface no navegador local).
Detalhes de uso e formatos em [modkit/README.md](../modkit/README.md).

- **Mod = pasta com arquivos no formato e caminho do CD.** Um arquivo com o mesmo nome
  substitui o original. O construtor converte a pasta num `.psxmod`:
  - overlay `disc_user` no mesmo LBA quando cabe;
  - realocação para `ZZZZMIN3.PAD` (27 MB livres no fim do disco) quando não cabe;
  - patch do diretório ISO e das `CdlFILE` pré-preenchidas do executável;
  - `SLES_005.11` vira patches `main_exe`.
- **Validado no port:**
  - `WARNING.TIM` maior que o original, realocado, aparece no jogo;
  - texto do executável trocado ("STADIUM SELECT" → "ESTADIOS") aparece na seleção de
    estádio.
- **Formatos confirmados:**
  - contêiner `.DAT` (N + offsets);
  - imagens no formato **PIC do X68000** (codec com ida e volta verificada nas 1.736
    imagens);
  - áudio SPU-ADPCM (narração com 1.164 clipes);
  - elencos: 36 seleções × 20 jogadores numa tabela de ponteiros do executável.
- **Pendente:**
  - nome gráfico das seleções;
  - CLUT das bandeiras e ligação bandeira/foto ↔ seleção;
  - músicas BGM e vídeos `.STR`;
  - áudio ou nome mais longo que o original.

## 10. HUD personalizado (15/11/2026)

Mod `iss.hud-personalizada` (plugin `iss.hud`, `ISSDeluxeRecomp/mods/src/iss_hud.c`) e aba
**HUD** no ModKit (`modkit/issmodkit/hud.py`, `web/hud.js`). Detalhes e formato do layout
em `ISSDeluxeRecomp/mods/README.md`.

- **Por cima de tudo:** desenha na camada de HUD do runtime (`psx_host_set_hud_draw_cb`),
  chamada pelo OpenGL depois da cadeia de pós-processamento. Efeitos de outros mods (2.5D,
  CRT) ficam embaixo. Conferido com o 2.5D ligado.
- **Dados achados na RAM:** times em `0x801C7BBC`/`0x801C7C54` (`+0` id na ordem da tabela de
  vozes, `+2` gols), troca de lado no bit 15 de `0x801C7BC0`, relógio regressivo em segundos
  em `0x8017FC64`, rotina do placar `0x8002D80C` (strings `"%2d-%d"`, `"%d:%02d"`).
- **Editor:** prévia com arrastar/redimensionar, âncoras (o HUD acompanha 4:3, 16:9, 21:9),
  marcadores `{time1}`, `{gols1}`, `{relogio}`…, fontes do sistema convertidas em atlas no
  navegador, imagens por seleção, siglas/nomes editáveis. Grava em `<port>\hud\`.
- **Fonte padrão** própria (5×7 com acentos), sem fonte de terceiros: `mods/tools/build_hud_font.py`.
- **Atenção na engenharia reversa:** escrever em lote zeros→1 na faixa `0x8017F400` derrubou a
  emulação (ADEL na BIOS); escrita pontual é segura.
- **Pendente:** 1º/2º tempo, nome do jogador com a bola, prova do "assar" de fontes num navegador
  (a geração no jogo foi testada com atlas no mesmo formato).

## 11. Uniformes (15/11/2026)

Aba **Uniformes** no ModKit (`modkit/issmodkit/kits.py`, `web/kits.js`). Formatos em
[modkit/README.md](../modkit/README.md#formatos-descobertos).

- **Cores:** tabela em `COIN/COIN_K.DAT` = `OPEN/SMAE_B.DAT`, com uma linha de CLUT por seleção.
  Uniforme = 8 cores (camisa ×3, calção ×3, meião ×2). Na partida, as linhas vão para a VRAM
  y=488/489. O menu TEAM COLORS lê as cores da própria VRAM (`0x80097140`) e monta a CLUT em
  `0x8009838C`.
- **Validado no port:** um mod com todas as seleções em magenta/ciano/amarelo, carregado
  na seleção de estádio (savestate 5), entrou na partida com essas cores.
- **Sprites:** todos os times usam os mesmos pixels (`STAGE/A_PLAY0..2.DAT`). Os quadros
  vêm do executável (montador `0x8001A540`, 958 quadros com uniforme).
  - 865 quadros têm a direção dada pelas tabelas do jogo; os outros 93 são estimados.
  - Medidas na tela: tronco da camisa ~10 px, calção ~9×6, meião ~4×7 por perna.
- **Decisão:** no formato original só as cores vão para o jogo. A estampa vai como
  texturas HD do psxrecomp, identificadas pela paleta do time (só no OpenGL).
- **Etapa 2: estampa no jogo.**
  - Substituições `texpage` P4 por página de sprite (linhas 0–119 e 128–255), com
    XXH3-64 próprio em `modkit/issmodkit/xxh3.py`.
  - As páginas 8–11 da VRAM são idênticas às folhas; nas 12–15, as linhas 120–127 mudam
    na partida.
  - Validado no port com o savestate 6 (Inglaterra uniforme 1, listrada): 92
    substituições carregadas, 0 ambíguas, 17.116 desenhos aplicados e a imagem em alta
    resolução com a estampa.
- **Atenção (corrigido em 15/11/2026):** os pacotes do ModKit saíam com
  `save_compatibility = "isolated"`. Com isso, o runtime exige SHA-256 de todo recurso do
  plano (`mod_runtime_savestate_scope`), e o recurso de diretório do HD Texture Packs não
  tem hash.
  - Resultado: mod do ModKit + HD Texture Packs fazia o jogo se recusar a abrir
    ("Isolated save states require a verified content plan").
  - Correção: o ModKit passou a gerar `"shared"`, como os mods de conteúdo do port
    (`iss.traducao-ptbr`).
  - Lacuna no framework (para relatar upstream): um recurso só de apresentação, como a
    pasta de texturas, não deveria impedir a identidade "isolated".
  - Com `"shared"`, os savestates usam os slots normais.

## 12. Aprimoramento de jogo: taxa de quadros e carregamento (15/11/2026)

Mod `iss.aprimoramento` (`ISSDeluxeRecomp/mods/src/iss_aprimoramento.c`), desligado por
padrão. Detalhes e medições em `ISSDeluxeRecomp/mods/README.md` ("Aprimoramento de jogo").

- **Taxa de quadros (100/120/144/240 fps):** usa o apresentador OpenGL do runtime
  (`psx_mod_set_frame_interpolation`, fonte FLIP). A lógica continua a 50 Hz; os quadros
  intermediários são misturas de dois quadros do jogo (adaptativa, linear ou nítida).
  **Decisão:** não usar `psx_mod_set_native_vblank_rate`, que acelera a máquina inteira.
  Movimento novo de verdade exigiria *render passes* com posições interpoladas de campo e
  sprites em `iss_scene.c`, o que fica como trabalho futuro.
- **Carregamento (revisto em 21/11/2026):** a 1ª versão (turbo do host + CD rápido global)
  causava bugs. O detector genérico do runtime tratava a narração lida do CD durante a
  partida (`VO049.BIN`) como carga e acelerava o jogo aos trancos: 617 quadros sem controle
  em 40 s. **Decisão:** nada de acelerar o relógio. O mod passou a ser um adaptador do
  próprio ISS:
  - CD sem espera mecânica só nas leituras bloqueantes dos carregadores do jogo (`CdRead`
    observada e filtrada pelo chamador; a narração fica de fora);
  - descompressão PIC (`0x8001E050`) em tempo zero de máquina, com o código original.
- **Medido (dev, mesmo percurso, mod desligado × ligado):** entrada na partida de 3,9 s para
  0,9 s; bancos de som de 1,8 s para 0,4 s; logo → título de 782 para 156 ms. O vídeo e a
  narração ficaram idênticos ao original, e o turbo na partida ficou em zero.
- **Armadilha:** o ISS troca de thread durante as cargas (`0x800CB474` → `0x800F6300`).
  Envolver o carregador com `func_override_call_original` aninhou o jogo inteiro na chamada.
  Só observar (override que recusa) mais o fim da janela no vblank é seguro.
- **Validado:** boot → título → menus → savestate 5 → handicap → partida, telas iguais às
  do original. **Não validado:** liga, torneio, pênaltis, replay.

## 13. Times novos (21/11/2026)

Mod `iss.times-novos` (`ISSDeluxeRecomp/mods/src/iss_times.c`) e aba **Times novos** no
ModKit (`modkit/issmodkit/novos_times.py`, `web/novos.js`). Detalhes em
`ISSDeluxeRecomp/mods/README.md` ("Times novos").

- **Decisão: vagas, não números novos.** O jogo tem 42 times fixos em dezenas de tabelas
  (elencos de 36, atributos de 42, ordem das telas, campeonatos, laços com esses limites
  no código). Estender tudo para 43+ exigiria achar e redirecionar cada acesso, e um
  esquecido lê lixo. Em vez disso, um time novo **ocupa a vaga de uma seleção** enquanto
  está escalado e a seleção volta quando ele sai. O jogo vê sempre números de 0 a 41.
  Limite prático: até 64 times novos no pacote, 36 em campo ao mesmo tempo.
- **Escolha dentro do jogo:** SELECT sobre a bandeira, na tela de escolha de times, passa
  pela seleção original e por cada time novo. L2/R2 já são usados pelo jogo (pulam de
  região).
- **Imagens trocadas pelo conteúdo.** Os mesmos arquivos de bandeiras e fotos existem em
  cópias por modo de jogo (`OPEN`, `PK`, `S_LEAG`, `WORLD`...). Em vez de um gancho por
  tela ou por arquivo, o plugin observa `LoadImage` (`0x800F956C`), reconhece a imagem
  original pelos bytes que estão saindo da RAM e troca ali. O placar da partida é montado
  com cópias VRAM→VRAM e herda a troca. O ModKit decodifica os originais do disco do
  usuário e os grava em `times/pack.bin` (não distribuir).
- **Achados:**
  - a tela de escolha é uma só para os modos testados (painel `0x8006F8D4`);
  - a tabela de letreiros é indexada pela posição na tela, não pelo número da seleção;
  - o jogo guarda os bytes do controle trocados (`0x801FEDD8`: SELECT = `0x0100`);
  - `SELECT/TEAM.DAT` (usado pela aba Times antiga) não é lido pela tela de escolha;
  - a ordem do elenco na tabela de ponteiros é a do time (goleiro primeiro), e não
    invertida como a aba Times mostrava. Corrigido em `teams.py`.
- **Armadilha:** os savestates são recusados depois de recompilar o executável. Os de teste
  citados na seção 10 precisam ser refeitos.
- **Validado:** escolha, troca com SELECT, pré-jogo, partida em andamento (placar, nomes,
  cores), dois times novos um contra o outro, savestate. **Não validado:** ligas,
  torneios, pênaltis, cenários, edição de jogadores, o build de release (compilado, não
  percorrido) e a aba do ModKit no navegador (as rotas foram testadas por HTTP).
- **Pendente:** narração do nome do time, nomes dos nove atributos, uniforme de goleiro,
  estampa por time (texturas HD, como na aba Uniformes).

## 14. ModKit redesenhado e edição das seleções (21/11/2026)

- **Interface nova** (`modkit/issmodkit/web/`): Times vira a página inicial, com a lista de
  todas as equipes e um editor por equipe (elenco com nome, camisa, posição, aparência,
  penteado e 9 habilidades; nome, letreiro, nome curto; bandeira e foto em PNG; uniformes;
  aparências). Estádios agrupados por linha (3 variantes) com nome editável; Imagens mostra
  as 9.605 imagens numa página, agrupadas por `.DAT`; a antiga tela inicial virou a última
  aba ("Disco e mods"), com a lista de arquivos. Visual retrô (fonte de pixel, amarelo de
  placar, linhas de varredura) com componentes atuais; tema claro opcional.
- **Seleções editadas pelo mod `iss.times-novos`, não por arquivos do disco.** Decisão: as
  bandeiras aparecem em 27 arquivos, o atlas de nomes em 5, as fotos em vários e as paletas
  em pelo menos 3; trocar arquivo por arquivo seria frágil e incompleto. O plugin já
  substitui por conteúdo em `LoadImage` (venha de onde vier), então a edição de uma seleção
  virou um registro "fixo" no `pack.bin` (formato `ISSTIME4`, flags por registro).
- **Pele e cabelo**: bit `0x10` do 7º byte = 2ª aparência do time; 4 bits baixos =
  penteado especial. A cor vem da paleta do uniforme (índices 1–6), por time e aparência.
  Conferido na partida.
- **Nomes de estádio**: não há texto no executável (só "STADIUM SELECT"); o nome editável é
  um rótulo do ModKit.
- Não identificado ainda: o significado das 9 habilidades (H1–H9) e o desenho de cada
  penteado especial.

## 15. Tipos de rede do gol (21/11/2026)

Cartão **Tipo de rede** na aba Estádios do ModKit (`modkit/issmodkit/redes.py`). São 14 perfis
das Copas mais o original. O resultado vai no `.psxmod`: página `trave` + quadros e tabela no
`SLES_005.11`.

- **Como o gol é desenhado:** sprite de peças da página 17 (VRAM (448,256), CLUT coluna 14).
  - Gol de cima ("A"): quadro parado `0x8016CD70`. Como no original, mostra só o teto (trecho
    quase horizontal, até ~37°, que sai do alto do poste) e as laterais; o fundo e a barra de
    trás no chão ficam de fora. A barra chegou a ser desenhada, mas ela passa reta pela corda
    da lateral e, nos perfis de borda côncava (1950, 1958, 1982), parecia faltar um pedaço da
    rede (relato do usuário, 29/11/2026). **Motivo (29/11/2026):** nessa vista a projeção do jogo olha o fundo
    de cima para baixo a ~45°. Um fundo inclinado perto disso (1930: 64 px de queda em 48 de
    profundidade) fica de perfil e vira uma faixa de ~7 px colada ao travessão, que parece um
    travessão duplo. Foram comparadas três saídas (geométrica, oculta e rede com folga); o
    usuário escolheu a oculta. A versão anterior chamava de "teto" qualquer trecho com
    inclinação até ~63° e por isso desenhava essa faixa na 1930.
  - Gol de baixo ("B"): quadro parado `0x8016D428`, com o fundo visível.
  - A lateral do lado de lá de cada gol é **outro objeto**: `0x8016CE64` (A) e `0x8016D578` (B).
  - 28 quadros de rede ondulando, apontados pela tabela de animação `0x8011C54C` (pares
    duração/quadro). No B são 12 pontos de impacto no fundo, em grade, mais um na lateral.
  - Projeção oblíqua: altura 64 px, largura do gol (−96,−96) na diagonal, profundidade na
    horizontal. O original tem 37 px de profundidade em cima e 60 no chão.
- **Endereços fixos:** o código recompilado cita direto 6 quadros (os 2 parados, as 2 laterais
  do fundo, `0x8016FFE0` e `0x80170188`). Eles não podem mudar de lugar, e isso limita o
  tamanho: o gol A parado tem no máximo 244 bytes, o B 336. Os outros quadros mudam de lugar
  livremente dentro dos ~13,7 KB da região, e a tabela é reescrita.
- **Decisão:** profundidade dos perfis em 75% da figura, igual para todos (mantém a proporção
  entre eles). Em tamanho real Batistão, 1994, 1986 e 1950 não cabiam nos 336 bytes.
- **Decisão:** as ondulações originais também usam a "página 19", que é uma área que o jogo
  recarrega durante a partida (na demonstração ela tinha jogadores). Os quadros novos usam só
  as ~400 células 8×8 que eram exclusivas do gol na página 17. Por isso 2 a 11 das 28
  ondulações (conforme o perfil) ganham desenho próprio; as outras reaproveitam a mais próxima.
- **Validado no port (build de dev, demonstração):** rede de 1930 no gol de baixo, com o poste e
  a lateral do lado de lá no lugar e jogadores e goleiro passando na frente. Gol de cima com o
  fundo oculto: os quadros gravados no mod (1930) foram decodificados como o jogo lê e batem
  pixel a pixel com o desenho; no jogo ele ainda não apareceu numa captura com essa versão.
- **Não validado:** rede balançando num gol de verdade, build de release,
  a tela do cara ou coroa (`A_TOSS.DAT` tem cópia da página), interface no navegador (as rotas
  foram testadas por HTTP).
- **Para os testes:** o build de dev aceita `--no-launcher` (sem isso o servidor de debug não
  sobe) e está com `iss.camera-afastada` em "longe", por isso as capturas mostram o gol pela
  metade do tamanho. As capturas da demonstração saem pelo comando `screenshot` do servidor de
  debug, sem precisar de savestate.

## 15. Página de times criados (22/11/2026)

- Problema: com os times criados ocupando vagas de seleção, SELECT numa vaga já
  escolhida pelo outro jogador trocava os dois times, e não dava para jogar time
  criado × time criado.
- Decisão: usar a 7ª página que o jogo já tem para os combinados (ALLSTAR),
  liberada pelo bit `0x80` de `0x801DE984` (lido em `0x80070320`). O plugin liga o
  bit só com a tela de escolha aberta, troca o título por "CRIADOS" e põe os times
  criados nas vagas 36–41, repetidos até completar as 6 posições. A página tem 6
  posições (3×2), não 8. Formato do pacote: `ISSTIME5`.
- Correção: o jogo remonta os elencos dos combinados ao abrir a tela de escolha,
  apagando os nomes e atributos dos times criados. O plugin agora confere as
  vagas 36–41 a cada quadro e as reescreve quando o jogo as troca.
