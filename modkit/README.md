# ISS ModKit

Editor de mods do **International Superstar Soccer Deluxe** (PS1 PAL, SLES-00511) para o
port psxrecomp. Ele roda no navegador, mas tudo fica local (servidor em `127.0.0.1`).
Usa só a biblioteca padrão do Python 3.11+, sem nada para instalar.

```powershell
modkit\ModKit.bat            # Windows: abre http://127.0.0.1:8765 no navegador
python -m issmodkit          # (de dentro de modkit\) mesmo efeito
python -m issmodkit extrair  # só extrai o disco
python -m issmodkit construir Meu_Mod   # gera o .psxmod e instala no port
```

## Como funciona um mod

Um mod é uma **pasta com arquivos no mesmo formato e no mesmo caminho do CD**. Todo
arquivo da pasta com o mesmo nome de um original **substitui** esse original no jogo.

```
modkit_data/                      (fora do git: tem dados do jogo)
  original/                       arquivos extraídos do seu disco + _index.json
  mods/Traducao_PT-BR/
    mod.toml                      nome, autor, versão, descrição
    SLES_005.11                   executável com textos/nomes editados
    SOUND/COUNTRY1/BRA.BIN        narração "Brasil" regravada
    STAGE/FLD_BRA0.DAT            estádio com textura nova
    _editor/                      dados dos editores (ignorado na construção)
  transcricoes.json               transcrições dos áudios originais
  build/<id>-<versão>.psxmod      pacote pronto para distribuir
```

Os editores gravam esses arquivos para você. Também dá para editar com outras
ferramentas: na aba **Disco e mods**, em "Arquivos do disco", baixe o original, edite e
envie de volta para o mod.

O psxrecomp não troca arquivos por nome. Ele aplica operações sobre o disco original,
sem alterá-lo. O botão **Aplicar no jogo** (no topo) faz essa tradução e também envia
os times da aba Times:

| Situação | O que o construtor gera |
|---|---|
| Arquivo cabe nos setores do original | overlay `disc_user` no mesmo LBA |
| Arquivo maior que o original | overlay na área livre de `ZZZZMIN3.PAD` (27 MB de enchimento no fim do disco) e o arquivo passa a apontar para lá |
| LBA ou tamanho mudou | patch do registro de diretório ISO9660 e das cópias `CdlFILE` do executável (sons e músicas) |
| `SLES_005.11` | patches `main_exe`: o código é recompilado, então só dados mudam, com o mesmo tamanho |
| `.STR` (vídeo/XA) | ainda não suportado |

O pacote é instalado em `<port>\mods\installed\` e ativado no `mods\state.toml`. Ele
pode ser desligado na tela de Mods do launcher.

**Validado no port (14/11/2026):**
- `WARNING.TIM` editado e realocado (maior que o original) aparece na tela de aviso.
- O texto "STADIUM SELECT" trocado aparece na seleção de estádio.

## Editores

**Trave e rede do gol** (`rawpages.py`): não é PIC nem TIM. É uma página de textura
256×256 de 4 bpp gravada crua em `STAGE/A_PLAY2.DAT` +0x18000 (32.768 bytes, 128 bytes por
linha), com cópia idêntica em `STAGE/A_TOSS.DAT` +0x8000; vai para a VRAM em (448,256). Tem
a trave e a rede prontas em várias perspectivas e outras figuras. A paleta (16 cores, só
tons de cinza/bege e um azul) fica no `SLES_005.11` +0x1656A4 (RAM `0x80174EA4`). "Importar"
usa essa paleta; "Importar com paleta nova" calcula 16 cores da imagem e grava no executável
do mod. As duas cópias são gravadas juntas. Conferido no jogo (21/11/2026): rede vermelha
com paleta nova na partida.

**Tipo de rede** (`redes.py`, cartão no topo da aba Estádios): redesenha o gol com um dos
perfis das Copas (1930, 1934/38/54, 1950, 1958/66, 1962, 1970, 1974, 1978, 1982, 1986, 1994,
Padrão FIFA, Vila Belmiro 2020, Batistão 2020) ou volta ao original. O gol é desenhado em 3D
na projeção do jogo, cortado em peças 8×8/16×16 (as repetidas são reaproveitadas, com
espelhamento) e gravado como página `trave` + quadros e tabela de animação no `SLES_005.11`
do mod. Só o desenho muda; a colisão da bola é a do jogo. A paleta não é mexida: uma rede
colorida com "paleta nova" continua valendo. A profundidade dos perfis fica em 75% da
figura de referência (os quadros com endereço fixo não comportam mais). Conferido no jogo
(21/11/2026): rede de 1930 no gol de baixo, com jogadores e goleiro na frente.

A interface (`web/`) tem estas abas, nesta ordem: Times (página inicial), Uniformes,
Estádios, Imagens, Textos, Áudio, HUD e Disco e mods (configuração do disco e da pasta do
port, criação de mods e lista de arquivos do disco). Tema escuro por padrão, com botão para
o claro; as fontes de pixel vêm do Google Fonts e, sem internet, caem nas do sistema.

| Aba | O que faz | Formato |
|---|---|---|
| Textos | Menus, mensagens e cenários do executável | ASCII no lugar; limite = tamanho original + enchimento de alinhamento; acentos viram ASCII (a fonte não tem acentos); `_` = espaço nos cenários |
| Áudio | Narração (`VO049.BIN`, 1.164 clipes), nomes das seleções (`COUNTRY*`, 2 variantes cada), efeitos (`WAVE*`) | SPU-ADPCM; cada clipe com duração, posição, transcrição e trechos com tempo; WAV substituto (qualquer taxa, mono/estéreo) é reamostrado, codificado e gravado no lugar, com no máximo a duração original |
| Times | Lista das 36 seleções (com a bandeira, na ordem da tela de escolha), dos times criados (selo "criado") e dos 6 combinados (ainda não editáveis). Clicar abre o editor: elenco (nome, camisa, posição, aparência = pele e cor do cabelo, penteado, 9 habilidades), nome/letreiro/nome curto, bandeira e foto em PNG, dois uniformes e as duas aparências do time. Também cria times novos a partir de uma seleção-modelo | tudo vai para o jogo pelo mod `iss.times-novos` (`<pasta do port>\times\pack.bin`), não pelo `.psxmod`. Seleção editada = registro "fixo" `sel_<sigla>`; time criado = registro comum. Ficam em `modkit_data/novos_times/<id>/` (`team.json`, `bandeira.png`, `foto.png`) |
| Uniformes | Molde de frente e costas no tamanho real (14×29 px por vista) para pintar; prévia nos 958 quadros de animação do jogador; parte de camisa, calção e meião de qualquer seleção; grava no slot escolhido (seleção + uniforme 1/2) | 8 cores por uniforme em `COIN/COIN_K.DAT` e `OPEN/SMAE_B.DAT`; a pintura fica em `_editor/uniformes.json` e vira texturas HD ao construir (estampa no OpenGL) |
| Estádios | Trave e rede do gol (comum a todos os estádios) e uma linha por estádio com as 3 variantes lado a lado; nome editável. A trave e a rede também aparecem em Imagens, dentro de `STAGE/A_PLAY2.DAT` | PIC 8 bpp 256×256 em `STAGE/FLD_*.DAT`. O jogo não tem nomes de estádio em texto: o nome é um rótulo do ModKit (`config.json`, `stadium_names`) |
| Imagens | Todas as 9.605 imagens do jogo numa página só, agrupadas pelo `.DAT` (279 arquivos), com índice lateral, filtro por arquivo ou tamanho (`24x80`) e "só as editadas". As miniaturas de cada arquivo são criadas quando ele chega perto da tela; clicar abre o painel com exportar/importar/original | PIC (X68000) dentro dos contêineres `.DAT` e TIM |
| Disco e mods | Disco, pasta do port, criar mod, lista de mods e "Arquivos do disco" (baixar/enviar qualquer arquivo) | — |
| HUD | Editor visual do placar do mod `iss.hud-personalizada`: painéis, textos com placar/relógio/seleções, imagens (bandeiras por seleção), fontes geradas a partir das fontes do sistema | grava direto em `<pasta do port>\hud\` (`layout.json`, `fontes\`, imagens); não entra no `.psxmod` e não exige extrair o disco |

A aba **Times** não gera pacote. Editar uma seleção cria um registro "fixo":
ele passa a ser o ocupante padrão da vaga dela, e o que não for editado continua
original (bandeira, foto, letreiro e nome curto originais). Os times criados ficam numa página própria da tela de escolha do jogo,
**CRIADOS**, no lugar dos 6 combinados (R1/L1 chega nela): com menos de 6 eles se
repetem para completar a página; com mais, SELECT sobre uma bandeira da página
troca o time daquela posição. Time criado × time criado funciona, e nenhuma
seleção sai do jogo. O `pack.bin` leva, além dos times, as imagens originais das 36 seleções
já decodificadas, que o plugin usa para reconhecer cada imagem quando o jogo a
envia para a VRAM. Ele sai do seu disco e não deve ser distribuído. **Aplicar no
jogo** grava o pacote e liga o mod `iss.times-novos` no `state.toml`; reinicie o
jogo. Detalhes em `ISSDeluxeRecomp/mods/README.md` ("Times novos").

**Aparência dos jogadores.** O 7º byte de cada jogador tem o bit `0x10`, que
escolhe uma de duas aparências do time, e um penteado nos 4 bits baixos (0 =
padrão; 1–15 = desenhos especiais, usados por 37 dos 720 jogadores). Cada
aparência é pele (5 tons) + cor do cabelo, nos índices 1–6 da paleta do uniforme
(colunas 8/11 e 0/3 para a 1ª, 9/12 e 1/4 para a 2ª). Por isso a cor do cabelo é
por time e aparência, não por jogador. O editor oferece os 19 tons de pele que
existem no jogo. Conferido na partida (21/11/2026): cabelo trocado aparece nos
jogadores da aparência 1.

A aba **HUD** não gera pacote: o mod `iss.hud-personalizada` já vem com o port e lê
`hud\layout.json` da pasta do executável, recarregando com o jogo aberto. Ligue o mod na
tela de Mods do launcher. Formato do layout em `ISSDeluxeRecomp/mods/README.md`.

Transcrição automática (opcional, local): `py -m pip install faster-whisper`. O modelo é
baixado uma vez e o áudio não sai da máquina. Sem isso, a transcrição é digitada no
editor.

A taxa do áudio de voz foi estimada em 22.050 Hz pela frequência da voz do narrador. Se
o original soar rápido ou lento demais, ajuste a taxa do banco na aba Áudio.

## Formatos descobertos

- **Contêiner `.DAT`:** `u32 N`, `u32 offsets[N]` (relativos ao início), dados. Pode ser
  aninhado. Entradas alinhadas em 4 bytes.
- **Imagens:** formato **PIC do X68000**.
  - Cabeçalho: `"PIC"`, texto livre até 0x1A, bytes até 0x00, depois `u16be` reservado,
    profundidade (4, 8, 15 ou 16), largura e altura.
  - Paleta G5R5B5I1 (só em 4/8 bpp).
  - Corpo: comprimentos com prefixo unário, cache de 128 cores e cadeias verticais.
  - Rotinas no executável: `0x8001dac4` e `0x8001dbe4` (decodificação), `0x8001de80`
    (cabeçalho).
  - Codec em `issmodkit/pic.py`, verificado nas 1.736 imagens do disco, com ida e volta
    pixel a pixel.
- **Áudio:** SPU-ADPCM puro; os clipes são separados pela flag de fim (bit 0 do byte de
  flags).
- **Jogadores:** tabela de ponteiros com 36×20 entradas no executável, gravada de trás
  para a frente por time. Nomes em duas tabelas de campos fixos.
- **Cores dos uniformes:** `COIN/COIN_K.DAT` = `OPEN/SMAE_B.DAT` (o jogo monta o nome em
  tempo de execução e lê o arquivo quando precisa; a tabela não fica na RAM). As entradas
  4–7 formam uma linha de CLUT de 512 bytes por seleção (16 paletas × 16 cores), na ordem
  do elenco. Na partida as linhas vão para a VRAM y=488/489.
  - Colunas 8/9 = uniforme 1 (pele clara/escura); 11/12 = uniforme 2; 0/1/3/4 = cabeça.
  - Índices 7–9 = camisa (escuro, médio, claro), 10–12 = calção, 13–14 = meião, 15 = sombra.
    A faixa do meião usa os tons da camisa.
  - Os tons médio e escuro valem, em média, 0,86 e 0,65 do claro.
  - Conferido no port em 15/11/2026: a CLUT da partida e os jogadores na tela saíram com as
    cores do mod.
- **Sprites dos jogadores:** `STAGE/A_PLAY0..2.DAT` = folhas 4 bpp lineares de 256 px
  (páginas de 256×256; as páginas 0–7 ficam na VRAM em tpage 8–15). Todos os times usam os
  mesmos pixels e só a CLUT muda, por isso o formato original não aceita listras nem
  desenhos por time.
  - Quadros definidos no executável (0x80160000–0x80178000): `N` e N partes
    `flags, dx, dy, tile[, tile_hi]`. Flags: bit 5 = parte de 4 bytes, bit 4 = 16×16,
    bits 6/7 = espelhamento, bits 0–3 = coluna da CLUT.
  - Tile no estilo SNES (16 caracteres 8×8 por linha, bit 8 = u+128, bit 9 = v+128,
    tile>>10 = página). Montador: `0x8001A540`.
  - Direção de cada quadro: tabelas de 8 ponteiros (0 = direita, 2 = de frente,
    6 = de costas).
- **Estampa (texturas HD):** "Construir e instalar" grava, para cada uniforme pintado,
  substituições `texpage-P4-<hash da folha>-<hash da CLUT>-64x256-0-<y>-256x<h>-P0-15.png`
  em `<port>\mods\texture-packs\SLES-00511\replacements\modkit\<pacote>\` e liga o mod
  *HD Texture Packs*. Hash = XXH3-64 (`issmodkit/xxh3.py`, conferido com os vetores do
  psxrecomp).
  - Cada página vira dois retângulos (linhas 0–119 e 128–255), porque o jogo reescreve
    as linhas 120–127 das páginas 12–15 na partida.
  - A CLUT entra no hash: a estampa só aparece com as cores daquele uniforme. Cada slot
    gera as duas variações de pele.
  - Cada pixel da folha mostra um único pixel do molde (o mais votado entre os quadros
    que o usam). A prévia "Estampa" usa o mesmo mapa.
  - Só no renderizador OpenGL. Se o mod for desligado no launcher, as texturas continuam
    na pasta, mas só valem quando a paleta do time bate. Uma estampa feita sobre as cores
    originais vale também sem o mod.

- **Seleções (21/11/2026, conferido no port):**
  - Ordem das telas: `0x8011F114` (`u16[42]`, posição na tela de escolha → seleção).
  - Bandeira: PIC 24×80 4 bpp (4 quadros tremulando + 1 reto, índice 0 transparente) em
    `OPEN/OPEN_2.DAT`, entrada 8 + posição. A paleta fica à parte: `MODE/MODE_3.DAT`
    entradas 11–13 (e `MODE_F.DAT` 4–6), três linhas de 16 paletas que vão para a VRAM
    y=509–511. Índice da paleta de cada seleção: `CLUT_INDEX` em `novos_times.py`.
    Nove bandeiras têm o mesmo desenho e só mudam na paleta.
  - Nome pequeno (placar, tela de escolha): 32×8 px na metade direita do atlas 256×128,
    `MODE/MODE_1.DAT` entrada 18 (PIC 128×128 4 bpp), posições em `LABEL_UV`. Paleta
    comum: fundo em degradê (índices 8→3), letras no índice 14.
  - Letreiro grande: quadro de sprite (mesmo formato dos jogadores) na tabela
    `0x8011EFC4`, indexada pela posição na tela. Usa a fonte 8×16 da página 512.
  - Foto: 24 faixas PIC 96×3 de 16 bits por seleção, `OPEN/OPEN_3..8.DAT` (uma página de
    6 seleções por arquivo), entrada 8 + posição na página. Os diretórios dos outros
    modos (`PK`, `S_LEAG`, `S_TOU`, `TRAINING`, `WORLD`, `INTER`) têm cópias dos mesmos
    arquivos. `SELECT/TEAM.DAT` não é lido pela tela de escolha.
  - Atributos: 7 bytes por jogador (ponteiros em `0x80119D48`): 8 nibbles de atributo
    (1–9), posição (nibble alto do 5º byte: 1 goleiro, 2 defesa, 3 defesa/meio, 4 meio,
    5 meio/ataque, 6 ataque) + 9º atributo, número da camisa − 1, aparência.
  - Elenco: a ordem da tabela de ponteiros é a ordem do time (o 1º é o goleiro titular),
    igual à dos atributos. O número da camisa vem do registro de atributos.

## Pendências (precisam de mais engenharia reversa)

- **Nome da seleção:** é desenhado como imagem; falta achar qual entrada e como é composto.
- **Uniforme de goleiro:** fica em outra linha/coluna, ainda não mapeada.
- **Atributos dos jogadores:** falta saber qual dos nove é velocidade, chute etc., e
  conferir no jogo o byte de aparência (pele/cabelo).
- **Narração do nome do time novo:** o jogo fala o nome da seleção dona da vaga.
- **Nomes de jogador mais longos que o campo:** exigiria repontear a tabela de ponteiros.
- **Áudio substituto mais longo que o original:** exigiria achar a tabela de posições dos
  clipes.
- **Músicas `SOUND/BGM/*.PCM`:** estéreo, com outro cabeçalho. Ainda não editáveis.
- **Vídeos `.STR`:** Form 2/XA, não suportados pelos overlays `disc_user`.
