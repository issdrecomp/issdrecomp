# Roteiro — International Superstar Soccer Deluxe (PS1) → PC

## Fase 0 — Ambiente (agora)
- [ ] Windows: Git for Windows, Python ≥ 3.11, toolchain `cmake-clang-v1-windows-x64.zip` em `..\Toolchain`
- [ ] `.\scripts\bootstrap.ps1`
- [ ] Copiar o dump do disco para `disc\`
- [ ] `.\scripts\check_env.ps1` todo verde

## Fase 1 — Scaffold e primeira geração
- [ ] `.\scripts\new_port.ps1`: cria `ISSDeluxeRecomp/`, identifica o disco (serial, EXE de boot,
      hashes) e gera as seeds a partir dos JALs
- [ ] Registrar em `docs/DISCO.md` o serial, a região e os hashes que o probe encontrou
- [ ] `.\scripts\new_port.ps1 -Generate -EnableBuild` (ou dentro do projeto:
      `psxrecomp_cli.py generate` + `rebuild`)
- [ ] Primeiro boot: logos da Konami → FMV → menu

## Fase 2 — Baseline fiel (o mais demorado)
Meta: **boot → menu → partida amistosa completa → replay**, comparando com o DuckStation.
- Pontos de atenção prováveis no ISS:
  - **Overlays**: menus, partida e replay costumam ser módulos carregados do CD. Rodar,
    capturar overlays e realimentar as seeds/AOT (`docs/AOT_SHARDING.md`, `FUNCTION_DISCOVERY.md`).
  - **Tabelas de função / dispatch indireto** (IA dos jogadores, máquinas de estado):
    lacunas de descoberta aparecem no log e viram seeds novas.
  - **FMV (MDEC)** na abertura, **XA/CD-DA** na narração e na música.
  - **Multitap** (até 8 jogadores) e cartão de memória.
- Toda correção vai para a configuração/análise ou para o runtime, nunca para o C gerado à mão.

## Fase 3 — Controles
- Mapear o controle digital/analógico do ISS para gamepads modernos (SDL3), remapeamento,
  multitap local para vários controles. Ver `vendor/psxrecomp/docs/CONTROLLER_MODE.md`.

## Fase 4 — Otimizações e melhorias visuais
- Resolução interna maior / supersampling, PGXP, texturas sem distorção de perspectiva
- Widescreen (16:9) para o campo 3D, o que exige ajuste de projeção e de culling específico do jogo
- 60 fps onde a lógica permitir, loading acelerado, PGO

## Fase 5 — Mods
- Pacotes `.psxmod`: elencos/nomes atualizados (patch de dados no disco), uniformes
  (texturas HD), tradução PT-BR (`docs/STRING_TRANSLATION.md`), substituição de funções
  (ex.: dificuldade da IA, tempo de partida).
- Documentar endereços de memória/estruturas descobertos em `ISSDeluxeRecomp/symbols.toml`.

## Ferramentas de apoio recomendadas
- **DuckStation** (emulador de referência, com debugger) para comparar comportamento
- **Ghidra** + plugin `ghidra_psx_ldr` para engenharia reversa e exportar seeds
