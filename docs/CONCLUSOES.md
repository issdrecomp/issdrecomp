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
  - substituição (27/12/2026): com a câmera afastada a partida não voltava depois da
    troca. O jogo espera o jogador que sai (`0x80085D54`) ficar fora da tela
    (`+0x28`), e ele para em x = -80, dentro da janela alargada. O mod usa a
    janela original só nessa rotina e na de quem mostra a placa (`0x800349E4`).
    Conferido em 1,33x e 2x, a partir do mesmo savestate, com e sem a correção.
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
    **Exceção (27/12/2026):** nos perfis côncavos (1950, 1958/66 e 1982, marcados com
    `"fundo"` em `redes.PROFILES`) o fundo e a barra de trás são desenhados. Neles a curva
    avança para dentro da boca do gol e, sem o fundo, o gol parecia aberto atrás (relato do
    usuário). A malha é espaçada em px de tela, senão os fios se juntam numa mancha.
    Custo: menos ondulações com desenho próprio (1950: 8 → 5; 1958: 9 → 6; 1982: 9 → 5 de
    28). Conferido numa partida com a rede de 1950; os outros 11 perfis não mudaram.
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

## 16. Instalação mais rápida e overlays nativos no Linux (13/12/2026)

- **Compilação:** o JumpThreadingPass do LLVM tomava ~76% do tempo de compilação dos 380
  shards do C gerado. `-mllvm -jump-threading-phi-threshold=0` (só 0 resolve; 4 a 32 não mudam
  nada) baixou a etapa [5/7] de 21 para 11 min (16 threads; CPU total de 19.165 s para
  9.747 s). Custo: ~1,4% a mais de `guest_work_ms` no benchmark headless
  (`PSX_BENCH_WINDOW=120:3120`, 3 rodadas A/B intercaladas), dentro do orçamento de quadro.
  Fica no `CMakeLists.txt` do jogo, só para clang; desliga com `-DISS_FAST_GEN_COMPILE=OFF`.
  `-O1` não foi medido.
- **Overlays no Linux:** o toolchain de overlays (`build-release/overlay_toolchain`) não era
  montado em pasta com espaço no nome, e todos os overlays rodavam interpretados (native=0).
  Três causas, corrigidas em `mods/patches/psxrecomp-overlay-toolchain-linux.patch`
  (`tools/release_stage.py`):
  - `make install-headers prefix=<caminho com espaço>` do musl: o prefix vai relativo.
  - O `CC` com espaço (clang do pacote portátil) entrava sem aspas no `config.mak` do tcc:
    passa por um script `cc` numa pasta temporária sem espaço.
  - O tcc 0.9.27 não grava `PT_GNU_STACK`, e o glibc 2.41+ recusa o `dlopen` ("cannot enable
    executable stack"): o `tccelf.c` é ajustado na montagem (anotado no `COPYING` do tcc).
  Resultado: com gcc, native=+5806 e interp=+0; com tcc forçado (`PSX_OVERLAY_BACKEND=tcc`),
  native=+36354 e interp=+1 a partir da 2ª execução.
- **Troca de ferramentas:** o `build-release` configurado com as ferramentas do sistema e
  depois com o pacote portátil mantinha `SDL3_DIR=/usr/lib/cmake/SDL3` e o teste de cabeçalho
  em cache, e o clang do pacote (que só vê o próprio sysroot) falhava. O `rebuild` agora grava
  `.psxrecomp-configure-stamp` e, se as ferramentas mudarem, apaga só `CMakeCache.txt` e
  `CMakeFiles/` (a pasta tem as configurações e o cache do jogador).
  Patch: `mods/patches/psxrecomp-toolchain-switch.patch` (`psxrecomp_cli.py`).
- **Não testado:** a flag de compilação no Windows (mesmo LLVM do clang portátil).


## Datas no futuro no pacote (v0.1.5, issue #8)

O zip não guarda fuso: o CI (UTC) grava a hora UTC, lida como hora local por quem extrai.
A oeste de UTC os fontes ficam no futuro e o ninja para com `manifest 'build.ninja' still
dirty after 100 tries`. `setup.ps1`/`setup.sh` trazem essas datas para agora na etapa [1/7].
Datar o pacote no passado não serve: ao extrair por cima de uma instalação, o ninja poderia
não recompilar o que mudou.

## Instalação "travada" depois de "Build files have been written" (v0.1.6)

- **Causa 1 (tela parada):** o `rebuild` do psxrecomp rodava o `cmake --build` com
  `subprocess.run(capture_output=True)` e só imprimia a saída no fim. Entre o fim da
  configuração e o fim da compilação (15 a 60 min) nada aparecia, e a barra "parte X de Y"
  do instalador nunca andava. Patch `mods/patches/psxrecomp-build-progress.patch`: a saída
  do ninja passa linha a linha.
- **Causa 2 (memória):** o `rebuild` usa `--parallel <núcleos>`. Medido num shard de 14 MB:
  clang `-O3` leva ~36 s e usa até ~470 MB de RAM. Com 8 a 16 núcleos num PC de 8 GB, a memória
  enche e o sistema passa a usar o disco. `setup.ps1`/`setup.sh` agora definem
  `CMAKE_BUILD_PARALLEL_LEVEL = min(núcleos, (RAM livre − 1 GB) / 0,7 GB)`, se ele não vier
  definido. `-O1` só reduz o tempo de compilação em ~18% no mesmo shard: não foi adotado.
- Testado de ponta a ponta no Linux (setup completo). O `setup.ps1` não foi executado no
  Windows antes da release.

## Estudo: compilar o código do jogo com tcc em vez de clang (14/12/2026)

Ideia: o jogador continua gerando o C a partir do próprio disco, mas compila com o tcc que
já vem no `overlay_toolchain` (poucos MB), sem baixar cmake/ninja/clang (~200 MB).
Teste no Linux, sem mudar nada no projeto (scripts e objetos ficaram fora do repositório):

| | clang -O3 (atual) | tcc 0.9.27 |
|---|---|---|
| Compilar os 381 arquivos do C gerado | ~13.700 s de CPU (11 min com 16 threads) | **23 s numa thread** |
| Memória por compilação | ~470 MB | 59 MB |
| Erros de compilação | 0 | 0 (com o shim de `__builtin_ctz` e includes sem BOM, como nos overlays) |
| `guest_work_ms` por quadro, janela 120:3120 (3 rodadas) | 10,6 ms | 13,0 ms (+22%) |
| `guest_work_ms` por quadro, janela 3120:12120 (2 rodadas A/B) | 13,7 ms | 16,4 ms (+20%) |

Os contadores do benchmark (`overlay_native`, `dirty_insns`) ficaram idênticos; não houve
comparação de imagem. O executável com tcc foi ligado à mão (objetos do tcc + clang++/lld).

**Conclusão: viável.** A instalação cairia de 15 a 60 min para poucos minutos (o [4/7] passa
a ser a etapa mais longa), sem estourar memória, com ~20% a mais de CPU por quadro. Para virar
instalador falta:
- **Windows:** o tcc do Windows não gera objetos que o `lld-link` aceite. O código do jogo
  teria de virar uma DLL carregada pelo runtime: gerar no modo overlay (tabela de callbacks,
  já usada pelos overlays) ou exportar os símbolos do executável para o tcc importar.
  Mudança no framework (patch grande no psxrecomp).
- **Runtime pré-compilado no CI** por sistema (o motor é código nosso), e o gerador
  (`psxrecomp-game`) também pré-compilado, para o jogador não precisar de compilador C++.
- **macOS:** o tcc 0.9.27 não gera Mach-O; o Mac continuaria com clang.
- Medir a folga de quadro num PC fraco: +20% pode tirar da velocidade cheia quem já está no
  limite. Uma saída é a opção "compilar otimizado" (clang) como passo opcional.
- **Folga real (medida depois):** o headless roda sem limite e infla a carga (há trechos a
  42–52 Hz mesmo com clang). No ritmo real (`--hidden-window`, áudio `dummy`, 4 min de
  tela-título e demonstração, Ryzen 7 5800H), o clang usa em média 393 e no pico 446 ms de
  CPU por segundo de jogo: folga de ~2,2x. Com o tcc (+20%), o pico iria a ~535 ms/s, folga
  de ~1,9x. Estimativa: velocidade cheia com clang em CPUs com ≥ ~45% do desempenho de um
  núcleo do 5800H, e com tcc em ≥ ~55%. Partida real (22 jogadores) não foi medida.

## Instalação com tcc: módulo do jogo (v0.2.0, 14/12/2026)

Decisão do estudo acima, implementada. O pacote de Windows e o de Linux trazem o
executável **sem o código do jogo** (montado no CI com `-DISS_GAME_MODULE=ON`). O setup gera
o C do disco do jogador e o compila com o tcc do `overlay_toolchain` num módulo
(`issd_jogo.dll` / `issd_jogo.so`, ~355 MB) que o executável carrega ao abrir. Arquivos em
`ISSDeluxeRecomp/modulo/`; plano em [PLANO_TCC.md](PLANO_TCC.md).

- **Fronteira:** o C gerado usa 48 símbolos do runtime (23 variáveis, 25 funções; lista em
  `iss_modulo.h`) e o runtime chama 5 funções do jogo. No módulo, cada símbolo vira um
  ponteiro (`#define nome (*iss_p_nome)`, cabeçalho injetado com `-include`), preenchido pelo
  executável depois do `SDL_LoadObject`. Mesmo mecanismo no Windows e no Linux. Importar os
  símbolos direto do executável (ELF) foi medido e não rende nada: ficou de fora.
- **Sem patch no build do framework:** `GEN_MARKER`/`GEN_FULL_GLOB` do CMake apontam para a
  ponte (`iss_modulo_dispatch.c`, `iss_modulo_carregador_0.c`) em vez do C gerado. O único
  patch novo é `psxrecomp-prebuilt-emitters.patch` (usa o gerador já compilado do pacote).
- **`g_psx_cps_mode`:** o dispatch gerado liga essa variável num construtor, e o tcc ignora
  `__attribute__((constructor))`. A ponte liga no executável. Sem isso os overlays eram
  compilados no modo errado.
- **Identidade:** hash dos cabeçalhos do runtime, patches, `iss_modulo.h` e pins vai gravado
  no executável e no módulo; se não bater, o executável avisa e não abre. O setup grava
  `issd_jogo.*.abi` (identidade + versão do port) e só refaz o módulo quando muda.
- **Fidelidade:** o mesmo C compilado em módulo com clang -O3 e com tcc deu execução
  **idêntica em 600 milhões de entradas no dispatch** (1200 pontos: hash da sequência de
  endereços + CRC da RAM, `ISS_MODULO_RESUMO`). Duas rodadas do tcc também são idênticas.
- **Custo medido no ritmo real** (`--hidden-window`, abertura e demonstração, Ryzen 7 5800H):
  clang estático 382 ms de CPU por segundo de jogo; módulo tcc 537 a 560 ms/s. **+40 a 45%**,
  mais que os +20% do headless do estudo. Mantém 50 Hz com folga de ~1,8x nessa máquina.
  Partida real (22 jogadores) não foi medida. Para PC fraco existe `--otimizado` /
  `-Otimizado` (fluxo antigo, clang).
- **Tempo de instalação (Linux, 16 threads, pacote limpo, sem rede):** 30 s no total;
  o módulo compila em 6 s. Pacote do Linux: 72 MB.
- **Rede de segurança:** depois de montar o módulo, o setup abre o jogo sem janela até 300 mil
  entradas no código do jogo (`ISS_MODULO_VERIFICA`). Se o tcc ou essa conferência falhar, o
  setup refaz sozinho com o clang.
- **Windows, o que foi e o que não foi testado:** o tcc de Windows (o mesmo zip fixado pelo
  framework) rodando no wine compilou os 381 arquivos reais do jogo e montou a DLL de 351 MB
  em 21 s; a DLL carrega, exporta `iss_modulo_api` e devolve as mesmas tabelas de funções do
  módulo do Linux. **Não foi testado:** o executável do Windows montado com
  `ISS_GAME_MODULE=ON` (só o CI compila) e o jogo rodando no Windows por esse caminho. O CI
  roda o autoteste (módulo de mentira montado pelo tcc, carregado pelo executável, com uma
  chamada real ao runtime) nos dois sistemas, com PATH limpo.
- **macOS:** continua no fluxo do clang (o tcc 0.9.27 não gera Mach-O).

## Código enxuto e IPO (v0.3.0, 19/12/2026)

Teste feito à parte (fora do projeto) e depois aplicado. Máquina: Ryzen 7 5800H, Linux.
CPU sempre medida em rodadas simultâneas, em ms de CPU por segundo de jogo (abertura e
demonstração, 240 s); só vale comparar dentro da mesma rodada.

- **`text_size` de 0x16F800 para 0x108000.** O código real termina em `0x80117B18`; o resto
  do executável (até `0x8017F800`) é dado. O gerador traduzia esses dados como 177 "funções"
  de ~138 KB cada: 95% do C gerado. Agora: C de 2,1 GB / 380 partes → **120 MB / 95 partes**;
  `generate` em ~1 s; módulo tcc de 372 MB → **28 MB** em segundos; executável estático de
  224 MB → 54 MB; instalação completa com clang ~1–2 min em 16 threads (antes 11–20 min).
  Três sementes caem na região de dados e são descartadas (`0x80142800`, `0x80142A2C`,
  `0x8017D5D4`). **CPU igual** (±3%): os dados traduzidos nunca rodavam.
- **Fidelidade:** o build completo tinha 55 entradas falsas no meio de funções reais (ex.:
  `0x800FB454`, `0x800FB7C8`) e não tinha o stub de BIOS `0x80117B08`, que rodava no
  interpretador. As entradas falsas mudam onde os blocos são cortados e, com isso, em que
  instrução uma interrupção é atendida (gravação do quadro 3393: `0x800FB6B4` no completo,
  `0x800FB82C` no enxuto). As instruções executadas são as mesmas, mas a execução não é
  bit a bit igual à da v0.2.x: numa rota fixa de controle, enxuto e completo divergem no
  quadro 3393 (perfil REFERENCE) e no 308 (ENHANCED). O mesmo build rodado duas vezes é
  idêntico nos 15.810 quadros.
- **Armadilha nos testes de fidelidade:** o jogo regrava o memory card a cada execução, então
  rodadas seguidas começam de estados diferentes. Para comparar, copie o mesmo cartão antes
  de cada execução.
- **IPO** (`PSX_RUNTIME_IPO`, ThinLTO): executável estático −13 a −16% de CPU; executável do
  pacote com módulo tcc −9 a −11% (o módulo não passa pelo LTO). Execução idêntica sem IPO
  nos 15.809 quadros da rota. Link completo: ~1 min, maior processo ~1,1 GB. O
  `CMakeLists.txt` do jogo liga sozinho quando `check_ipo_supported` aceita; senão segue sem
  ele.
- **Pacote 0.3.0 no Linux** (montado como no CI, instalado como jogador): etapas 1–7 sem o
  ModKit em 5 s; jogo a 50 Hz com 509 ms/s, contra 575 do módulo tcc da 0.2.1 na mesma rodada.
  `--otimizado`: 65 s.
- **Atualização na mesma pasta:** o `generate` não apaga partes que a versão nova não gera, e
  o módulo compila todo `.c` da pasta. O setup agora apaga `generated/` antes de gerar.
- **Descartado:** PGO dá −17 a −18%, mas o treino precisa do disco (o CI não tem) e o
  `libclang_rt.profile.a` não vem no pacote portátil. `idle_skip` com os dois pontos do v_wait
  piorou 5%. Compilar só o módulo com clang -O2 roda como o estático (+1,5%) em 17–31 s, mas
  o pacote não leva clang. GPU: 5% de uso a 1x e a 2x; não é o gargalo. Um recompilador novo
  não ajudaria: ~80% da CPU está no runtime, não no código do jogo.
- **Não testado:** Windows e macOS rodando o jogo (o CI só compila e roda o autoteste), ligas,
  torneios, pênaltis e save/load durante o jogo.

## Sem OpenGL 3.3 o jogo fechava sem mensagem (v0.3.1, 19/12/2026)

- **Sintoma** (teste no Windows 10, instalação da 0.3.0 completa): o Jogar.bat, o atalho e o
  .exe abriam e fechavam em segundos, sem janela. `psx_last_run_report.json`: SEH
  0xC0000005, leitura em 0x2C, quadro 0, em `launcher_backend_run` (offset 0x8C5D87).
- **Causa:** `ImGui_ImplOpenGL3_Init` falha quando o carregador imgl3w acha OpenGL < 2 (o 1.1
  genérico da Microsoft: sem driver de vídeo, VM sem 3D, Área de Trabalho Remota). O launcher
  não conferia o retorno; `ImGui_ImplOpenGL3_DestroyFontsTexture()` lia
  `bd->FontTexture` com `bd == NULL`. O mesmo pacote roda no Wine e no Linux (com GPU).
- **Correção:** `mods/patches/recomp-ui-opengl-check.patch` confere o Init e GL_VERSION >= 3.3;
  sem isso mostra uma janela (PT/EN/ES, com GL_VERSION/GL_RENDERER) e devolve
  `LNG_ACTION_QUIT`. `installer/opengl-check.ps1` faz o teste do SDL (contexto 3.3 core por
  `wglCreateContextAttribsARB`, janela escondida, processo separado); o instalador avisa e
  pergunta antes de instalar, e o `setup.ps1` avisa na etapa 1.
- **Fora daqui:** quando a criação do contexto já falha, o launcher é pulado
  (`RECOMP_LAUNCHER_RESULT_UNAVAILABLE`) e o runtime segue sem GL (não fecha); isso é do
  framework.

## Uniformes desenhados na aba Times; aba Uniformes retirada (19/12/2026)

- **Decisão:** o desenho do uniforme (molde 14×29 por vista, prévia animada, 8 cores) passou
  para cada uniforme do editor de times (`web/kitpaint.js`, componente). A aba Uniformes,
  que gravava cores e pintura num mod do disco, ficou redundante e saiu (`web/kits.js` e as
  rotas `/api/kits` GET/POST e `/api/kits/revert`). Mods antigos com uniformes pintados
  continuam valendo: a construção ainda gera as estampas deles.
- **Estampa dos times:** `team.json` guarda `estampas` (só com desenho além das cores). No
  "Aplicar no jogo", `novos_times.install_prints` gera as texturas HD em
  `replacements/modkit/times-novos/` com o hash da CLUT da `kit_line` (a linha que o plugin
  `iss.times` põe na VRAM) e liga o mod HD Texture Packs. Testado no ModKit (navegador e
  servidor); **não validado no jogo**.
- **Aviso:** `mods/patches/psxrecomp-hd-textures-aviso-uniformes.patch` põe na descrição do
  mod HD Texture Packs que, sem ele ligado, as camisas desenhadas não aparecem.
- **Redes renomeadas** (só o nome; ids mantidos para os mods salvos): Padrão FIFA → Copa de
  1990, Batistão 2020 → Copa de 2002, Vila Belmiro 2020 → Copa de 2006, "Copa de 1970
  (Guadalajara)" → Copa de 1970. A lista segue a ordem cronológica.

## Molde de braços abertos, acabamento do uniforme e prévia girando (19/12/2026)

- **Problema:** com cores e estampa novas, sobravam detalhes da seleção original (verde do
  Brasil; preto/vermelho/amarelo da Alemanha) e as mangas caídas do molde 14×29 recebiam
  pixels da beira do tronco; gola e punhos (índices 10–12) recebiam a pintura do calção.
- **Causa dos detalhes:** acabamento do uniforme = 8 tiles fixos por time na página 0 da
  folha, escolhidos pela tabela `u16[42]` em `0x80117BE0` (montador `0x8001A540`, peças
  0x6018–0x601F), com a paleta da cabeça. O número da camisa (0x6020–0x6025) usa o índice 12
  dessa paleta (verde no Brasil).
- **Decisão:** o plugin `iss.times` grava em `tab[vaga]` o acabamento da seleção-base do
  ocupante, ou 0 com `TF_NO_TRIM` (sem mudar o formato do `pack.bin`); vale em qualquer
  renderizador. O ModKit oferece acabamento original/nenhum e a cor do número. Molde novo
  20×29 com mangas horizontais; pinturas antigas convertidas na leitura.
- **Prévia:** o jogador gira nas 8 direções com a corrida do jogo (as direções 3–5 são as
  1, 0 e 7 espelhadas), com acabamento e número desenhados pelos tiles originais.
- **Não validado no jogo:** zerar `tab[vaga]` remover o acabamento na partida; uniforme 2
  nas colunas 3/4 da cabeça; texturas HD com o mapeamento novo das mangas.

## Estampa coesa entre as posições do jogador (27/12/2026)

- **Problema:** o mesmo desenho mudava de um quadro para outro: manga tomando o peito ou
  sumindo, faixa que não acompanhava o corpo inclinado, perfil com o miolo do peito esticado.
- **Causa:** o mapeamento esticava o molde na caixa da silhueta de cada quadro, que muda com
  braços e pernas. A folha não era o problema: quase todo quadro tem pixels só seus (só
  0,2% dos pixels de uniforme divergem de forma visível do quadro com que dividem a folha).
- **Decisão:** mapear pelos marcos do corpo (`kits._map_body`) e corrigir a vista pelas peças
  de número/acabamento (`kits.view_by_pieces`). Detalhes em `modkit/README.md`.
- **Conferido:** quadros de todas as vistas renderizados com faixa diagonal e listras; nenhum
  pixel de uniforme sem mapa; todos os pixels do molde aparecem em algum quadro; gola e
  punhos sempre nos mesmos pixels do molde.
- **Virado para a esquerda:** o jogo não tem esses quadros, espelha os da direita (bit 23 de
  `+0x14` do objeto; tabela de objetos em `0x801C7DF0`, 46 × 280 bytes), e o desenho
  assimétrico ia junto. **Decisão:** a textura HD é escolhida pela paleta, então o jogador
  espelhado usa uma cópia da paleta com um bit diferente e uma textura com o desenho invertido.
  - O plugin `iss.times` copia as linhas 488/489 da VRAM para 494/495 (livres; se houver
    outra coisa ali, ele não usa) e escolhe a linha em `+0x0E` antes do montador `0x8001A540`.
  - **Armadilha:** envolver o montador com `func_override_call_original` e restaurar `+0x0E`
    depois deixava objetos presos na cópia. Escrever e recusar o override é seguro.
- **Camisas lisas em alguns quadros** (achado ao testar isso no jogo), duas causas:
  - as linhas 120–127 da folha ficavam fora do pacote (70 quadros). Em 2.281 amostras numa
    partida elas não mudaram; agora saem como textura separada;
  - 37 quadros sem ponteiro no executável eram ignorados. Total: 995 (eram 958).
- **Validado no port (27/12/2026, OpenGL, Inglaterra × Inglaterra com faixa diagonal e mangas
  de cores diferentes):** quadros forçados nos dois sentidos mantêm faixa e mangas do mesmo
  lado do corpo; nenhuma camisa lisa em 155 fotos da partida; savestate salvo e carregado.
  **Não validado:** replay, pênaltis, cerimônia do cara ou coroa e a prévia num navegador.
- Quem já aplicou estampas precisa recompilar o jogo e usar "Aplicar no jogo" de novo.

## 3ª aparência por time (28/12/2026)

- **Decisão:** 3ª aparência nas colunas 2/5/10/13 da linha de cores (enchimento em todas as
  seleções), marcada com o bit `0x20` do 7º byte. O plugin `iss.times` escolhe a coluna.
- **Validado (build de dev, OpenGL, Inglaterra × Inglaterra com estampa):** só os jogadores de
  linha marcados mudam, nos dois uniformes e nos dois sentidos, com a estampa; savestate
  salvo e carregado; editor aberto no Chrome, marcação e gravação. Sem ninguém marcado, a linha
  de cores é idêntica à original. **Não validado:** substituição.

## Aparência própria por jogador (28/12/2026)

- **Decisão:** em vez de mais aparências por time, cada jogador pode ter a sua, com o plugin
  montando a paleta em campo em 4 linhas livres da VRAM (32 vagas para 22 jogadores, com a
  versão de estampa espelhada em vaga separada). Formato em `ISSDeluxeRecomp/mods/README.md`.
- **Descartado:** até 8 por time em linhas fixas. Gasta as mesmas linhas e ainda tem limite.
- **Validado (build de dev, OpenGL, Inglaterra × Inglaterra, 18 jogadores com cores próprias e
  estampa):** partida, gol, comemoração, replay, intervalo, 2º tempo, prorrogação e goleiros,
  inclusive nos pênaltis; as 4 linhas ficaram livres e nunca faltou vaga; savestate; editor no Chrome.
- O cobrador de pênalti, outro desenho, ficou de fora aqui e entrou em 29/12/2026 (abaixo).
- **Não validado:** substituição, copas e ligas, cara ou coroa, Windows e macOS.

## Mods no cara ou coroa e nos pênaltis (29/12/2026)

- **Causa:** widescreen e 2.5D só reconheciam o campo; nas outras duas cenas o cenário é outro. A
  estampa dos capitães não batia porque o jogo cobre parte da página da folha com paletas, e o
  cobrador de pênalti é outro desenho, com paletas prontas do disco.
- **Decisão:** margens preenchidas com a repetição do cenário a cada 256 pixels (sem emenda nas duas
  cenas), em vez de espelhar, que inverteria as letras das placas.
- **Validado (build de dev, OpenGL, 16:9 e 21:9, com e sem 2.5D e câmera afastada):** cara ou coroa da rolagem inicial
  à entrada em campo, de dia e de noite; várias cobranças dos dois times, com comemoração e erro;
  estampa, cores e aparência própria do cobrador. Sem edição, as paletas do cobrador ficam idênticas
  às originais; com os mods desligados, o cara ou coroa fica como no original.
- **Limites:** os capitães usam a 1ª aparência do time, como no jogo original. Na tela preta de
  carregamento as margens guardam um resto muito escuro da imagem anterior (já acontecia no fim da
  partida).
- **Não validado:** filtro CRT nessas cenas, copas, Windows e macOS.

## Áreas sem textura nos estádios com a câmera afastada (01/01/2027)

- **Causa:** o mapa de cada estádio (`STAGE/FLD_xxx`, 11 a 13 × 4 blocos) tem uma moldura do
  ladrilho 0, de cor sólida: 64 px à esquerda, 64 a 112 em cima, até 192 à direita e até 96 embaixo.
  À parte, a terra do Japão, EUA, Espanha e Itália é um único ladrilho liso, já no original.
- **Formato:** entrada 0 = largura e altura (1 byte cada), mapa e blocos de 8×8 metaladrilhos;
  entrada 1 = metaladrilhos de 4×4; entrada 2 = página PIC. Estádio em `0x80180280` (JAP, USA, SPA,
  ITA, ENG, GER, BRA, NIG) e variante em `0x80180718` (0 = `FLD_xxx2`, neve; 1 = `xxx0`; 2 = `xxx1`).
- **Decisão:** preencher com ladrilhos do próprio estádio, por uma tabela de coordenadas no plugin.
  Gramado repete a cada 8×8 ladrilhos (Nigéria 16×16); placas e muros continuam pelo período deles;
  acima do muro, a fileira de torcida é repetida com defasagem; a terra usa as faixas entre as raias
  (nos EUA, um trecho pontilhado que já existe). Não há textura nova nem mudança no disco.
- Na Alemanha, 26 ladrilhos de placas trazem a cor do vazio nos cantos; são recobertos com gramado.
- **Validado (build de dev, OpenGL, 16:9):** os 8 estádios nos quatro cantos em 2x; Alemanha e EUA
  também em 1,33x; neve na Alemanha e na Itália. Fora do jogo, nas variantes de sol e de neve, nenhum
  ladrilho vazio sobra. **Não validado:** 21:9, 2.5D e CRT junto com o preenchimento, Windows e macOS.
