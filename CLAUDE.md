# Contexto para sessões do Claude

- Objetivo: port de International Superstar Soccer Deluxe (PS1) para PC via **psxrecomp**
  (escolha justificada em docs/ESTUDO_FERRAMENTAS.md). Idioma do usuário: português.
- Este diretório é o *workspace*. O projeto do jogo fica em `ISSDeluxeRecomp/` (repositório
  git próprio); o framework é o submódulo `ISSDeluxeRecomp/psxrecomp/` (com o patch
  `ISSDeluxeRecomp/mods/patches/psxrecomp-htp1-bank0.patch`, aplicado pelo `setup`).
- Antes de mexer no projeto do jogo, leia `ISSDeluxeRecomp/psxrecomp/CLAUDE.md` e
  `ISSDeluxeRecomp/psxrecomp/docs/GAME_PROJECT_SETUP.md`. Regra central do framework: corrigir
  análise/config/runtime, **nunca** editar o C gerado à mão; baseline fiel antes de melhorias.
- Nunca versionar nem enviar para fora o disco, a BIOS, dumps de RAM/VRAM nem
  `ISSDeluxeRecomp/generated/` (C traduzido do jogo comercial). Quem clona roda
  `setup.ps1` / `setup.sh`, que gera tudo a partir do próprio disco.
- Máquina de desenvolvimento: **Windows** (scripts `.ps1`, toolchain cmake-clang em `..\Toolchain`).
  Os scripts `.sh` valem para macOS/Linux.
- Conclusões e decisões: docs/CONCLUSOES.md.
