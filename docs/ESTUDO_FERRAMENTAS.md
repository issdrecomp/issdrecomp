# Estudo das ferramentas de recompilação estática de PS1

Revisões estudadas (novembro de 2026):

| Repositório | Commit | Linguagem gerada | Maturidade |
|---|---|---|---|
| [BlackLabelHQ/RecompOne](https://github.com/BlackLabelHQ/RecompOne) | `e9ec460` (07/11/2026) | C# (.NET 10) | Inicial, um mantenedor só |
| [PS1Recomp/ps1-recomp](https://github.com/PS1Recomp/ps1-recomp) | `c68c664` (08/11/2026) | C++20 | Acadêmico (TCC), 1 jogo validado (Crash Bandicoot) |
| [RetroPortingToolKit/psxrecomp](https://github.com/RetroPortingToolKit/psxrecomp) | `b263b85` (10/11/2026) | C (C99) | **Beta**, 6+ ports públicos (Mega Man X4/X5/X6, Tomba 1/2, Ape Escape) |

## Como a recompilação estática funciona (comum às três)

1. **Ler o executável do disco**: o `SYSTEM.CNF` do CD diz qual é o executável de boot
   (ex.: `SLUS_xxx.xx`), que é um *PS-X EXE*: um cabeçalho + código MIPS R3000A
   carregado num endereço fixo da RAM.
2. **Descobrir funções**: a partir do entry point, dos alvos de `JAL`, de tabelas de
   salto e de *seeds* (listas de endereços vindas de Ghidra ou de execuções anteriores),
   o analisador delimita cada função.
3. **Traduzir instrução por instrução**: cada instrução MIPS vira uma linha de C/C++/C#
   operando sobre um `CpuContext` (registradores) e uma interface de memória.
   `addiu t0,t0,0x10` → `ctx->t0 = ctx->t0 + 0x10;`
   `lw t0,0x10(sp)` → `ctx->t0 = mem_read32(ctx->sp + 0x10);`
   O resultado é compilado pelo compilador nativo (clang/gcc/MSVC), com otimização total.
4. **Runtime de hardware**: o código gerado é linkado a uma biblioteca que simula o
   resto do console — BIOS, GPU, SPU (som), CD-ROM, DMA, timers, GTE (coprocessador 3D),
   MDEC (vídeos FMV) e controles — e entrega tudo via SDL/OpenGL/Vulkan.
5. **Overlays**: muitos jogos carregam código extra do CD durante o jogo. Esse código
   não está no executável de boot; ou ele é descoberto e compilado antes (AOT), ou cai
   num interpretador/compilação tardia.

A vantagem sobre um emulador: o código do jogo vira código nativo de verdade, o que
permite **substituir funções por versões em C**, mudar resolução/aspecto, aplicar mods
no nível do código e otimizar.

## Comparação

### RecompOne (C#)
- Pipeline: `RecompOne.Recompiler` (parser PS-X EXE/ELF, detector de funções, tabelas
  de salto, matcher de assinaturas do SDK) → código C# → `RecompOne.Runtime`
  (inclui sistema de *asset packs* para substituir texturas/áudio e um "ModHub").
- Não precisa de BIOS da Sony.
- **Ponto decisivo:** o README declara que o projeto **não aceita nem dá suporte a ports
  feitos com auxílio de IA**. Como este trabalho é feito com o Claude, usar o RecompOne
  vai contra a política dos autores. Além disso, ainda não tem nenhum port público
  de referência.

### ps1-recomp (C++)
- Pipeline: `ps1Analyzer` (ISO/ELF → `game_config.toml`, detecção de funções da PsyQ por
  hash SHA-256) → `ps1Recomp` (MIPS → C++) → `ps1Runtime` (SDL2 + OpenGL).
- Diferencial: as funções da PsyQ (SDK da Sony) são identificadas por hash e trocadas
  por implementações nativas (HLE).
- Tem um estúdio GUI (ImGui) e integração com o Ghidra.
- Limitação: o próprio README diz que *"não é um emulador geral"*; só o Crash
  Bandicoot é validado, o Rayman não desenha nada sem patches, e o MDEC (FMV) está
  incompleto. O ISS Deluxe usa FMV na abertura, então isso já seria um problema.

### psxrecomp (C) ← **escolhido**
- Pipeline: `probe_disc.py` (identidade do disco, seeds de JAL) → `psxrecomp-game`
  (emissor MIPS→C) → C gerado em `generated/` → runtime compartilhado (CMake) →
  executável nativo. Também recompila a BIOS (OpenBIOS por padrão, open source).
- **Overlays**: captura em tempo de execução, compilação AOT e cache. Código ainda não
  coberto cai num interpretador, então o jogo não trava por falta de cobertura.
- Já traz o que pedimos:
  - **Mods:** pacotes `.psxmod` (patches no executável/disco, overlays de assets,
    substituição de funções, plugins confiáveis). Ver `psxmod.md`,
    `docs/MOD_PACKAGES.md` e `docs/MOD_FUNCTION_REPLACEMENTS.md`.
  - **Controles:** SDL3, gamepads modernos, modo analógico, remapeamento
    (`docs/CONTROLLER_MODE.md`), multitap e até netplay com rollback.
  - **Otimizações/melhorias:** renderização em GPU (OpenGL/Vulkan), supersampling,
    widescreen adaptativo, PGXP (sem polígonos tremendo), correção de perspectiva de
    textura, pacotes de texturas HD, PGO e redução do tempo de loading
    (`docs/ENHANCEMENTS.md`, `docs/HD_TEXTURE_PACKS.md`, `docs/PERFORMANCE_CAMPAIGN.md`).
- Tem scaffold oficial (`tools/new_project_layout/setup_project.sh`) que cria o
  repositório do jogo, e roda em macOS (Intel e Apple Silicon), Linux e Windows.
- O próprio repositório tem `CLAUDE.md`/`AGENTS.md`: o fluxo com IA é previsto.
- Filosofia importante: primeiro rodar **fiel ao original**, sem hacks por jogo. As
  melhorias por jogo (widescreen, loading rápido etc.) só entram **depois** que o
  baseline funciona.

## Conclusão

Usaremos o **psxrecomp**: é o único com vários jogos comerciais rodando de ponta a ponta,
fallback para o código não descoberto, e mods, controles e otimizações já prontos no
framework. O ps1-recomp fica como referência acadêmica (a detecção de PsyQ por hash é
interessante) e o RecompOne fica descartado por causa da política sobre IA.
