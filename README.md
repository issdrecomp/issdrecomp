# ISS Deluxe Recomp — workspace

Recompilação estática de **International Superstar Soccer Deluxe** (PlayStation 1) para PC
nativo, com mods, controles modernos e otimizações, usando o framework
[psxrecomp](https://github.com/RetroPortingToolKit/psxrecomp).

> Nenhum dado do jogo ou BIOS é versionado. Cada pessoa usa o dump do próprio disco.

## Estrutura

```
ps1recompiler/                 ← este repositório (workspace)
├── README.md
├── docs/
│   ├── CONCLUSOES.md          ← COMECE AQUI: decisões + passo a passo no Windows
│   ├── ESTUDO_FERRAMENTAS.md  comparação RecompOne × ps1-recomp × psxrecomp
│   └── ROTEIRO_ISS.md         fases do port e checklist
├── scripts/                   .ps1 = Windows · .sh = macOS/Linux
│   ├── check_env.ps1|.sh      verifica ferramentas, framework e disco
│   ├── bootstrap.ps1|.sh      clona/atualiza vendor/psxrecomp
│   └── new_port.ps1|.sh       roda o scaffold oficial → ISSDeluxeRecomp/
├── disc/                      SEU dump .cue + .bin   (gitignored)
├── bios/                      SCPH1001.BIN opcional  (gitignored)
├── vendor/psxrecomp/          framework (gitignored, via bootstrap.sh)
└── ISSDeluxeRecomp/           projeto do jogo, repositório git próprio (criado pelo scaffold)
```

## Passo a passo (Windows)

Pré-requisitos: Git for Windows, Python 3.11+ e o toolchain `cmake-clang-v1-windows-x64.zip`
extraído em `C:\RecompDev\Toolchain`. Detalhes em [docs/CONCLUSOES.md](docs/CONCLUSOES.md#6-passo-a-passo-no-windows).

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\bootstrap.ps1                          # baixa o framework
.\scripts\check_env.ps1                          # confere ferramentas + disc\*.cue
.\scripts\new_port.ps1 -Generate -EnableBuild    # cria ISSDeluxeRecomp\, gera e compila
```

No macOS/Linux, use os equivalentes `.sh` (`scripts/new_port.sh --generate --enable-build`).

## Como o pipeline funciona

```
disc/*.cue ──probe_disc.py──▶ game.toml + seeds/ghidra_funcs.txt   (identidade, EXE de boot, alvos de JAL)
                │
                ▼
     psxrecomp-game (emissor) ──▶ generated/*.c                    (MIPS R3000A → C, 1:1)
                │
                ▼
  runtime (GPU/SPU/CD/GTE/MDEC/SIO + OpenBIOS) ──CMake/clang──▶ executável nativo
                │
                ▼
     execução ──▶ overlays/código novo descoberto ──▶ mais seeds ──▶ gerar de novo
```

Os detalhes estão em [docs/ESTUDO_FERRAMENTAS.md](docs/ESTUDO_FERRAMENTAS.md) e as próximas
etapas em [docs/ROTEIRO_ISS.md](docs/ROTEIRO_ISS.md).
# iss
