# Conclusões e guia de continuidade

Este documento traz o que foi decidido na fase de estudo do projeto **ISS Deluxe Recomp**
e o passo a passo para continuar o trabalho num PC com **Windows**.

- Objetivo: recompilar *International Superstar Soccer Deluxe* (PlayStation 1) para um
  executável nativo de PC, com **mods**, **controles modernos** e **otimizações**.
- Data do estudo: 14/11/2026.
- Situação: ambiente e repositório preparados. **Nada foi gerado nem compilado ainda**,
  porque faltam o dump do disco e o toolchain.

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
| BIOS `SCPH1001.BIN` do seu console | Opcional | Só serve para comparação; o padrão é a OpenBIOS |
| DuckStation | Recomendado | Emulador de referência, para comparar o comportamento com o original |
| Ghidra + plugin `ghidra_psx_ldr` | Recomendado | Engenharia reversa e exportação de seeds |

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
