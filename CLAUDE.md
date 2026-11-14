# Contexto para sessões do Claude

- Objetivo: port de International Superstar Soccer Deluxe (PS1) para PC via **psxrecomp**
  (escolha justificada em docs/ESTUDO_FERRAMENTAS.md). Idioma do usuário: português.
- Este diretório é o *workspace*. O projeto do jogo fica em `ISSDeluxeRecomp/` (repositório
  git próprio, criado por `scripts/new_port.sh`); o framework de referência fica em `vendor/psxrecomp/`.
- Antes de mexer no projeto do jogo, leia `vendor/psxrecomp/CLAUDE.md` e
  `vendor/psxrecomp/docs/GAME_PROJECT_SETUP.md`. Regra central do framework: corrigir
  análise/config/runtime, **nunca** editar o C gerado à mão; baseline fiel antes de melhorias.
- Nunca versionar nem enviar para fora o disco, a BIOS ou dumps de RAM/VRAM.
- Máquina de desenvolvimento: **Windows** (scripts `.ps1`, toolchain cmake-clang em `..\Toolchain`).
  O estudo inicial foi feito num macOS; os scripts `.sh` continuam valendo para macOS/Linux.
- Conclusões e decisões: docs/CONCLUSOES.md.
