# Mods do ISS Deluxe Recomp

Oito mods independentes, todos desligados por padrão. Ligue cada um na tela
**Mods** do launcher. Os visuais precisam do renderizador **OpenGL**.

| Pacote | O que faz | Opções |
|---|---|---|
| `iss.traducao-ptbr` | Menus, mensagens, treinos e cenários em português (336 textos) | — |
| `iss.camera-afastada` | Mostra mais campo durante a partida | Afastada (1,33x) ou Panorâmica (2x) |
| `iss.widescreen` | Tela larga sem esticar: mais campo nas laterais | 16:9, 21:9 ou acompanhar a janela |
| `iss.filtro-crt` | Sete imitações de tela de tubo | Preset, pré-visualização, intensidade, curvatura |
| `iss.hud-personalizada` | Placar/HUD montado no editor da aba HUD do ModKit, desenhado por cima de todos os efeitos | Layout do editor ou exemplo; o que esconder do HUD original; opacidade |
| `iss.modo-2-5d` | Foco seletivo, luz, sombras projetadas, fachos de luz, névoa, brilho; esconde placar, radar e nomes | Luz automática (hora da partida), tarde, meio-dia ou noite; placar e radar escondidos ou visíveis; intensidade |
| `iss.aprimoramento` | Imagem a 100/120/144/240 fps e cargas mais curtas sem acelerar o jogo | Taxa e quadros intermediários (adaptativa, linear, nítida); carregamento otimizado (liga/desliga) |
| `iss.times-novos` | Times criados no ModKit (elenco, atributos, uniformes, bandeira, nome, foto), escolhidos dentro do jogo | — (a escalação é feita no jogo, com SELECT) |

Todos funcionam juntos. Câmera, CRT, 2.5D e HUD aceitam troca de opção com o jogo
aberto; tradução, widescreen, taxa de quadros e carregamento valem a partir do
próximo início (a forma dos quadros intermediários muda com o jogo aberto).

## Onde fica cada coisa

```
mods/
  preloaded/packages/<id>/1.0.0/manifest.toml   pacotes (o build copia para mods/bundled)
  translations/ptbr.json                        tradução: {offset no SLES_005.11: texto}
  tools/build_ptbr_mod.py                       gera o manifesto da tradução
  src/iss_scene.c                               reescrita da lista de desenho da partida
  src/iss_mods.c                                plugins, opções e cadeia de shaders
  src/iss_hud.c, iss_hud_png.cpp                HUD personalizado (plugin iss.hud)
  src/iss_aprimoramento.c                       taxa de quadros e carregamento (iss.quadros, iss.carregamento)
  src/iss_times.c                               times novos (iss.times)
  src/hud/                                      fontes padrão e layout de exemplo (embutidos pelo CMake)
  tools/build_hud_font.py                       gera as fontes padrão (pixel font própria)
  src/shaders/*.glsl                            shaders (embutidos no executável pelo CMake)
```

A tradução é só dados: patches protegidos no executável, sem código. Os outros
quatro usam plugins em C ligados ao executável (`CMakeLists.txt`, bloco "Mods do
jogo"), então mudar `mods/src` exige recompilar. O C gerado não é tocado.

## Como funcionam

**Tradução.** Cada texto é trocado no mesmo espaço do original. O JSON guarda o
português com acentos; o gerador os remove porque a fonte do jogo só tem ASCII.
Para alterar um texto, edite `translations/ptbr.json` e rode
`python mods/tools/build_ptbr_mod.py`.

**Câmera e widescreen.** A partida é 2D: o campo é um mapa de tiles 8×8 e os
jogadores são sprites, tudo numa lista entregue a `DrawOTag` uma vez por quadro.
`iss_scene.c` intercepta essa chamada e monta uma lista equivalente: gera o
campo a partir do mapa para a área pedida, reposiciona e escala os sprites e
copia o placar como está. Os sprites seguem a regra de amostragem do PS1
(o texel é lido no canto do pixel): sprites espelhados (jogador virado) ganham
+1 no UV do eixo invertido e o último texel de um sprite que termina no fim da
página de textura vira uma faixa própria. Sem isso apareciam pixels do sprite
vizinho e sumia uma coluna/linha do jogador. A página de textura dos
retângulos é a efetiva da GPU: como no PS1, um polígono texturizado também
troca a página corrente, e um retângulo sem `E1` próprio usa a do polígono
anterior (cerca de 12% das peças dos jogadores dependem disso).

A RAM do jogo só muda nos testes "está na tela original?", alargados para a
área que a visão mostra (zoom + margem do widescreen, recalculada no vblank;
sem nenhum dos dois volta ao original):

| Teste | Endereços | Efeito fora da janela |
|---|---|---|
| desenho de pedaço de sprite | `0x8001A95C`–`0x8001A980` | não desenha |
| jogadores | `0x8004A56C` (laço) | marca `+0x28`: sem tick de animação (pose fixa) |
| traves / outros objetos | `0x8004A608`, `0x8004A6E8`, `0x8004A764`, `0x8004A840` | idem |
| objetos fora da partida | `0x80027924` | idem |

A profundidade dos sprites também é ajustada. O montador (`0x8001A540`)
escolhe a entrada da ordering table com `0x8001B850(y)`: são 384 entradas, o
campo usa a 0, placar e textos 353–368, e um y fora de 0–383 vai para a 383,
junto com o placar. Com a visão maior, um jogador acima do topo da tela
original caía ali, era tratado como HUD (sem escala) e sumia. Um override nessa
função espreme o y da janela visível em 1–352, mantendo a ordem, só para os
objetos do mundo (`0x801C7F08` até antes de `0x801CACF8`; dali em diante são
radar e relógio, que usam as entradas altas de propósito).

O campo `+0x28` do objeto é o que `0x800629B8`/`0x800620CC` consultam antes de
chamar o tick da animação (`0x800AF6F0`). Isso muda um dado que o jogo usa:
objetos visíveis só por causa do zoom/widescreen passam a animar, como os da
tela original.

Na substituição a marca `+0x28` é regra, não só economia de animação: a partida
fica parada (estado 14 em `0x80180688`) até o jogador que sai (`0x80085D54`) e
quem mostra a placa (`0x800349E4`) ficarem fora da tela. Eles param logo depois
da borda da tela original; com a janela alargada nunca "saíam", e a partida não
voltava. Dois overrides fazem só essas rotinas usarem a janela original. Por
isso, com a visão maior, os dois somem ainda dentro da imagem, no ponto em que
sairiam da tela original.

**CRT e 2.5D.** São cadeias de pós-processamento do renderizador. Para o 2.5D,
`iss_scene.c` publica a posição dos pés e a largura de cada jogador e as caixas
do que sobra do HUD; os shaders usam isso para projetar sombras e manter o HUD
nítido. Com os dois ligados, o tubo recebe a imagem já tratada pelo 2.5D.

**Cara ou coroa e pênaltis.** `iss_scene_kind()` diz qual cena de estádio está na tela; widescreen,
2.5D e a margem do CRT valem nas três, e a câmera afastada e o HUD escondido, só na partida.
- *Cara ou coroa:* mesma camada de cenário, com mapa de 2×3 blocos, mas arte só nos 256 pixels da
  tela original. O estádio se repete sem emenda a cada 256, e as margens mostram a repetição (o telão
  dá lugar à torcida). Placas, bandeiras e a sombra do teto são peças à parte e acompanham.
- *Pênaltis:* não usa a camada. A cena é reconhecida pelos dois primeiros sprites da lista (fundo de
  256×240 em 8 bpp e faixa da torcida com paleta na linha 505), que também se repetem sem emenda.
- *Cobrador:* paletas nas linhas 240-243 (2 × time + uniforme), prontas no disco. `iss.times` só refaz
  as peças cujas cores mudaram no time; o número da camisa vem de `0x8017F440`.

O formato do jogador sai da própria imagem (`hd2d_shadow.glsl`): dentro da
caixa de cada sprite, um pixel é do jogador quando a cor dele difere de todas
as amostras de gramado logo fora da caixa (mesma linha e alturas vizinhas dos
dois lados, para valer em campo listrado e em xadrez). A máscara de efeitos do
renderizador não serve: medido com uma cadeia de depuração, os sprites
texturizados da partida não acendem nem apagam a marca, e o quad aditivo de
tela cheia que o mod usava acendia a tela toda, o que transformava as sombras
em retângulos. A oclusão de contato é uma elipse sob os pés.

Cada sombra vem de um objeto: as peças de um jogador ficam juntas numa entrada
da ordering table (as entradas são separadas por nós vazios), e o mod junta as
peças por entrada, não por "caixas que se encostam" (antes, dois jogadores
encostados viravam uma caixa e a sombra de um deles sumia). O tamanho mínimo
das caixas acompanha o zoom, e as que estão fora da tela não ocupam vaga. O
círculo do jogador selecionado (página 8, paletas `0x7940`–`0x7943`, que
alternam para piscar, peças 16×16) fica fora das caixas; o centro dele vai em
`u_native.y/.z` e o shader tira a faixa da elipse da silhueta. As sombras e o
contato passam por um desfoque leve (`hd2d_shblur.glsl`), e a máscara do
sprite continua nítida.

Limites do renderizador para as cadeias: no máximo 8 `uniform` e 4 `input` por
passada. Acima disso a cadeia inteira não carrega e o 2.5D some sem aviso na
tela (só no log: `post effect ... not loaded`).

O 2.5D esconde por padrão o HUD fixo da partida: placar (bandeiras, seleções,
gols), relógio, radar e as barras com nome, posição e número dos jogadores. A
regra (`hud_hidden` em `iss_scene.c`) olha cada elemento depois do início do
HUD: some o que tem o centro na faixa de cima (y < 44) ou na de baixo
(y ≥ 168). Ficam as gotas e flocos (sprites `0x75` da página 7), os
escurecimentos de tela cheia e o que fica no meio da tela (mensagens). A opção
"Placar e radar → Visíveis" desliga isso.

A luz automática segue a hora da partida que o próprio jogo sorteia:
`0x8017FDD4` (meia-palavra) é o índice da hora (0 = 13h, 1 = 16h, 2 = 19h;
tabela em `0x8017D584`). Amistosos sorteiam com `rand() % 3` (`0x8008DA90`),
campeonatos usam uma tabela (`0x80034D74`), e a tela de abertura mostra
"TODAY'S GAME"/"TONIGHT'S GAME" com o mesmo índice (`0x8008F4D4`). O mod mapeia
13h → meio-dia, 16h → tarde e 19h → noite. `{"cmd":"mod_cmd","name":"iss.scene"}`
informa `match_time`, `light` e `hide_hud`.

## HUD personalizado

**Camada.** O plugin `iss.hud` (`src/iss_hud.c`) desenha na camada de HUD do
renderizador (`psx_host_set_hud_draw_cb`, `host_overlay.h`). O OpenGL chama essa
camada depois de compor a imagem final, ou seja, depois da cadeia de
pós-processamento (2.5D, CRT) e dos avisos do runtime, e antes do menu do
jogo. Por isso o HUD fica por cima de qualquer efeito de outro mod. Só funciona
no renderizador OpenGL; o Vulkan não chama essa camada.

**Dados do jogo** (medidos com o servidor de debug e conferidos escrevendo na RAM):

| Endereço | Conteúdo |
|---|---|
| `0x801C7BBC`, `0x801C7C54` | registros dos dois times (0x98 bytes): `+0` id da seleção (ordem da tabela de vozes: ITA, HOL, ENG…), `+2` gols |
| `0x801C7BC0` bit 15 | o time B aparece à esquerda no placar (o lado troca durante o jogo) |
| `0x8017FC64` | segundos que faltam (meia-palavra); `0x8002E078` imprime com `"%d:%02d"` |
| `0x8002D80C` | rotina que desenha o placar original |

`{time1}`/`{gols1}` são sempre o time da **esquerda** do placar original. O HUD
aparece quando o jogo chamou `0x8002D80C` nos últimos 6 vblanks (override que só
conta e deixa a função original rodar), com entrada e saída suaves; some nos
menus, telas de carga e onde o jogo esconde o placar. Esconder o placar
original reaproveita o filtro `hud_hidden` de `iss_scene.c` (faixa de cima e/ou
de baixo), agora independente do 2.5D (`g_iss_scene.hud_hide`).

**Layout.** `<pasta do exe>/hud/layout.json`, recarregado no vblank quando o
arquivo muda (o ModKit grava ali). Sem ele vale `src/hud/layout_padrao.json`.

```json
{"versao": 1, "area": "janela | 4:3 | 16:9",
 "times": [["ALE", "Alemanha"], ...],          // opcional: 42 pares sigla/nome
 "elementos": [                                // o primeiro fica atrás
   {"tipo": "retangulo", "ancora": "tl", "x": 24, "y": 20, "w": 420, "h": 52,
    "cor": "#0B1220E0", "raio": 10, "borda": 2, "cor_borda": "#FFFFFF26"},
   {"tipo": "texto", "ancora": "tl", "x": 40, "y": 35, "texto": "{time1} {gols1}-{gols2} {time2}",
    "fonte": "padrao_negrito", "tamanho": 22, "alinhar": "esquerda | centro | direita",
    "cor": "#FFFFFF", "contorno": "#000000", "sombra": "#00000080", "sombra_x": 2, "sombra_y": 2,
    "espacamento": 0},
   {"tipo": "imagem", "ancora": "tl", "x": 40, "y": 84, "w": 45, "h": 27, "src": "bandeiras/{time1}.png"}
 ]}
```

- Unidade = altura da janela / 720. `ancora` (`tl t tr l c r bl b br`) é o
  ponto da área de onde `x`/`y` são medidos, e o canto do elemento que fica
  nesse ponto é o mesmo (nos textos, o lado horizontal vem de `alinhar`).
  `tamanho` é a altura das maiúsculas. Todos aceitam `opacidade` (0–100) e
  `visivel`.
- Marcadores: `{time1}` `{time2}` (sigla), `{time1_nome}` `{time2_nome}`,
  `{gols1}` `{gols2}`, `{relogio}` (M:SS), `{min}`, `{seg}`. Em `src`, um
  marcador de time carrega uma imagem por seleção.
- Fontes: `padrao` e `padrao_negrito` (embutidas, pixel font própria gerada por
  `tools/build_hud_font.py`) ou `hud/fontes/<id>.json` + atlas PNG, que o
  ModKit gera a partir das fontes do sistema. No atlas, R = preenchimento e
  G = preenchimento + contorno; o jogo pinta cada canal com a cor do layout.
- Caminhos só dentro de `hud/` (sem `..`). Limites: 128 elementos, 12 fontes,
  160 imagens.
- Depuração: `{"cmd":"mod_cmd","name":"iss.hud"}` informa visibilidade, times,
  gols, relógio e o layout carregado; `"args":"reload"` recarrega.

**Conferido** (build de dev, 15/11/2026): placar sobre o 2.5D, troca de lado,
gols escritos na RAM, recarga ao vivo, área 4:3, fonte e bandeiras de `hud/`,
acentos, HUD escondido na seleção de estádio e no fim de jogo.

## Aprimoramento de jogo

Pacote `iss.aprimoramento`, plugins `iss.quadros` e `iss.carregamento`
(`src/iss_aprimoramento.c`). Não muda nada da RAM do jogo; usa só recursos do
runtime.

**Taxa de quadros.** A lógica do ISS PAL continua a 50 Hz. O apresentador
OpenGL do runtime (`psxrecomp/docs/FRAME_RATE.md`) mostra 100, 120, 144 ou
240 quadros por segundo e preenche os intervalos com misturas de dois quadros
do jogo. Não há movimento novo entre eles. A fonte é `FLIP` (conta só trocas
reais de buffer); na partida o ISS troca a cada vblank (`gl_interp`:
`flip_period 1`). Desliga o VSync (o manifesto declara `vsync = "off"`).
Quadros intermediários: adaptativa (padrão, menos rastro), linear ou nítida
(repete o último quadro). Vídeos FMV suspendem a interpolação.

**Carregamento otimizado** (revisto em 21/11/2026). A primeira versão ligava os
aceleradores genéricos do runtime e causava bugs. O turbo do host trata
qualquer leitura de dados como "carga". Durante a partida, o ISS lê a narração
(`SOUND/VO049.BIN`) do CD a cada poucos segundos, e cada leitura acelerava o
jogo inteiro por ~30 quadros: 617 quadros sem controle de velocidade em 40 s de
jogo, medidos com `load_transitions`. A velocidade global do CD também
alterava a narração.

A versão atual não acelera nada no relógio. O jogo roda a 50 Hz o tempo todo
e só encurta o trabalho das cargas do próprio jogo:

- **Leituras bloqueantes.** A `CdRead` da biblioteca (`0x8010FDF4`) é
  observada. O override recusa e o original roda. Só quando o chamador é um
  carregador verificado (CdRead seguida de CdReadSync) o CD entrega os setores
  sem a espera mecânica. No vblank, quando a leitura de dados para, o CD volta
  ao original. Chamadores, conferidos em execução contra os arquivos lidos:

  | Retorno | Função | Arquivos |
  |---|---|---|
  | `0x8001B828` | `0x8001B7D4` (Setloc, CdRead, CdReadSync) | WARNING.TIM, MODE, OPEN, COIN, COIN2, DATA, STAGE |
  | `0x800CB6CC` | `0x800CB4F8` (blocos CD → SPU) | SOUND/WAVE*.BIN |
  | `0x800CB814`, `0x800CB930` | `0x800CB730` | SOUND/COUNTRY* (nomes das seleções) |
  | `0x8010F99C` | CdSearchFile (`0x8010F02C`) | setor do diretório antes de cada arquivo |
  | `0x800F31E4` | narração da partida | **fica de fora** (VO049.BIN) |

  `0x800CBA78` e `0x800CBB88` (outros carregadores de som) não apareceram nos
  percursos testados e ficaram de fora. O carregador não pode ser envolvido:
  `0x800CB474`, chamado antes de cada carga, espera trocando de thread
  (`0x800F6300`). Um wrap com `func_override_call_original` nunca recebeu o
  retorno, e o resto do jogo rodou aninhado.
- **Descompressão PIC em tempo zero.** O miolo `0x8001E050`, chamado pelos
  dois decodificadores, só usa CPU e RAM (rotinas `0x8001E*`). Ele roda inteiro
  com `psx_mod_call_guest_uncharged_counted` (mesmo resultado na RAM, zero
  ciclos de máquina), com orçamento de 20 M ciclos. O envio à VRAM segue no
  tempo normal.
- **Observabilidade:** anel `resident_events` com `iss.carga.inicio` (o `lba` é
  o chamador), `iss.carga.fim` e `iss.carga.pic` (o `bytes` são os ciclos
  poupados). O inventário `func_override` mostra consultas e falhas de guarda.

Medido no build de dev (`cdrom_bursts`, o mesmo percurso com o mod desligado e
ligado: boot → savestate 5 → handicap → partida):

| Carga | Original | Otimizado |
|---|---|---|
| Logo → título (99 setores) | 40 quadros, 782 ms | 8 quadros, 156 ms |
| Entrada na partida, arquivos (371) | 198 quadros, 3938 ms | 32 quadros, 922 ms |
| Bancos de som antes do apito (232) | 93 quadros, 1844 ms | 21 quadros, 390 ms |
| Jogadores e estádio (347) | 130 quadros, 2594 ms | 44 quadros, 1078 ms (465 setores com as leituras vizinhas) |
| Vídeo de abertura (1680) | 560 quadros | 560 quadros (igual) |
| Narração (VO049) | ritmo original | ritmo original |

Turbo do host durante a partida: 0 quadros (antes: 617). Descompressões em
tempo zero: 51 no percurso, 136,9 M ciclos poupados (~4 s de PS1), nenhuma
cobrada de volta. As telas de seleção de estádio, handicap e a partida saíram
iguais às do original.

## Times novos

Pacote `iss.times-novos`, plugin `iss.times` (`src/iss_times.c`). Os times são
criados e as seleções editadas na aba **Times** do ModKit; **Aplicar no jogo**
grava `times/pack.bin` (formato `ISSTIME5`) na pasta do executável e liga o mod.
Sem esse arquivo o mod não faz nada.

**Edições de seleção.** São registros "fixos" (flag `TF_FIXED`, presos à vaga
da própria seleção): o ocupante padrão da vaga, no lugar da seleção original. Não
aparecem no SELECT das outras vagas e não podem ser movidos; no SELECT da própria
vaga, o ciclo é edição → times criados → edição. Sem letreiro próprio
(`TF_KEEP_BANNER`) a vaga mantém o quadro original da tabela de letreiros; sem
imagem própria o ModKit grava no pacote a bandeira, a foto e o nome pequeno
originais. `vagas.txt` só lista vagas com time criado.

**Página CRIADOS (22/11/2026).** O jogo conhece 42 times (36 seleções + 6
combinados) e todas as tabelas dele têm esse tamanho, então um time criado não
ganha o número 43: ele ocupa a vaga de um **combinado** (36–41). A tela de
escolha já tem uma 7ª página para os combinados (ALLSTAR), que só aparece com
eles liberados: o laço de R1/L1 (`0x80070460`) vai até a página `s1 + 5`, e
`s1 = 1` quando o bit `0x80` de `0x801DE984` está ligado e o modo
(`0x80180754`) não é 2 nem 3 (`0x80070320`). Com times criados no pacote, o
plugin liga esse bit **só enquanto a tela de escolha está aberta** (no painel,
uma vez por quadro) e devolve o valor original ao sair; também troca o título
"ALLSTAR" (texto em `0x8017D4CC`) por "CRIADOS" e o restaura. A página mostra os
times criados em ordem alfabética, repetidos até completar as 6 posições; com
mais de 6, **SELECT** sobre uma bandeira da página troca qual time criado ocupa
aquela posição (a escolha fica em `times/vagas.txt`, linhas `36..41=id`).
SELECT sobre uma seleção não faz nada. Como cada posição é um número de time
próprio, time criado × time criado funciona e as seleções ficam intactas.

Medido na página ALLSTAR: paletas das bandeiras 35, 33, 42, 41, 38, 37 e nomes
pequenos em (128,40), (192,72), (160,80), (224,72), (128,80), (160,72) do atlas
(posições 0–5). Os nomes dos jogadores dos combinados estão na mesma tabela de
RAM (`0x801CB098`, 42 × 180 bytes) e os atributos têm 42 entradas. As bandeiras
dos combinados vão para o depósito nas posições 36–41 e, na partida, para
(400,128)/(406,128): nos dois casos o plugin troca pela posição/número do time,
sem comparar conteúdo. Nos modos 2 e 3 a 7ª página não existe, então os times
criados não aparecem neles.

**Elencos das vagas 36–41.** Ao abrir a tela de escolha de times, o jogo
remonta os elencos dos combinados (nomes e atributos copiados de jogadores das
seleções) por cima do que o mod escreveu. Por isso o plugin confere essas vagas
a cada quadro e reescreve as que não batem com o time criado (contador
`rebuilt` no `mod_cmd iss.times`). Conferido em 22/11/2026: tela SELECT SQUAD
com o elenco do time criado.

**O que é trocado e onde:**

| Dado | Onde fica no jogo | Como o mod troca |
|---|---|---|
| Nomes dos 20 jogadores | RAM `0x801CB098` + vaga×180 (9 bytes cada), copiada do executável uma vez (`0x8001F160`, marca em `0x8017D304`) | escreve na RAM |
| Atributos | 7 bytes por jogador, ponteiros em `0x80119D48`; cópia compacta em `0x801FBBE0` + vaga×90 (9 bytes por dupla) | escreve nas duas |
| Letreiro grande | tabela `0x8011EFC4`, **indexada pela posição na tela de escolha**; cada entrada é um quadro de sprite | aponta para um quadro montado com a fonte 8×16 da página 512 (A–P = tiles `0x80`+, Q–Z e ponto = `0xA0`+), guardado na memória do mod |
| Bandeira (24×80, 4 bpp) | PIC decodificado para o depósito em (256,256) | troca os bytes na saída de `LoadImage` |
| Paleta da bandeira | 3 linhas de 16 paletas, VRAM y=509..511 | idem (só a paleta daquela vaga) |
| Nome pequeno 32×8 | metade direita do atlas de nomes, VRAM (672,0) | idem |
| Foto 96×72 | 24 faixas de 96×3, uma por quadro, em (896,80) | idem |
| Cores do uniforme | linha de 512 bytes (`OPEN/SMAE_B.DAT`, `COIN/COIN_K.DAT`) | idem |
| Acabamento do uniforme (gola/peito/ombros) | tabela `u16[42]` em `0x80117BE0`: tile-base dos 8 tiles fixos do time na página 0 da folha (0 = nenhum) | escreve o da seleção-base do ocupante, ou 0 com a flag `TF_NO_TRIM` (4); a vaga volta ao original quando o time sai. Não validado no jogo |

**Imagens.** Todas passam por `LoadImage` (`0x800F956C`). O override só observa
(recusa sempre, e a função original faz o envio no tempo normal): olha o
retângulo, compara os bytes que estão saindo da RAM com a imagem **original**
daquela vaga e, se a vaga tem um time novo, troca os bytes ali mesmo. Por
isso o `pack.bin` leva as imagens originais já decodificadas (tiradas do disco
do usuário pelo ModKit; o arquivo não deve ser distribuído). As cópias
VRAM→VRAM que o jogo faz depois (`MoveImage`, usado para montar o placar da
partida) já levam a imagem trocada, sem nenhum gancho a mais.

Nove bandeiras têm o mesmo desenho e só mudam na paleta (as tricolores), então
o conteúdo não basta para saber de quem é: vale a posição. No depósito da tela
de escolha, a posição dá a seleção (`0x8011F114`). Quando a partida abre sem
passar por essa tela (demonstração), as duas bandeiras vão direto para
(400,128) e (406,128), na ordem dos registros dos times (`0x801C7BBC`,
`0x801C7C54`). Faixas de foto repetidas (36 de 864) são resolvidas pelo time
sob o cursor.

**Troca com SELECT.** O painel do time (`0x8006F8D4`, chamado uma vez por
quadro na tela de escolha, `a0` = posição sob o cursor, lida de `gp+0x30AC`) é observado: ali o mod
lê o controle (`0x801FEDD8` + 8 por jogador; o jogo guarda os dois bytes
trocados, SELECT = `0x0100`), reescreve a RAM da vaga e reenvia bandeira,
paleta e nome pequeno para os lugares fixos da tela, depois de conferir que a
VRAM tem ali uma imagem conhecida. A foto é redecodificada pelo próprio jogo:
basta zerar a contagem das faixas (`0x8017D48C`).

**Savestates.** RAM e VRAM voltam com a escalação do momento em que o estado
foi salvo. Ao carregar, o mod lê a escalação de volta da RAM (o letreiro
aponta para o quadro do time; os nomes confirmam) e passa a valer essa.

**Uniformes de outro mod.** Se um mod de uniformes do ModKit trocou a linha de
cores de uma seleção, o que sai do disco não é mais a linha original. O
`pack.bin` leva também essas linhas ("Enviar para o jogo" as lê dos mods do
ModKit), para a vaga continuar reconhecida.

**Estampa sem espelho (27/12/2026).** O jogo espelha os quadros da direita para
o jogador virado para a esquerda. Para o desenho do ModKit não trocar de lado,
o plugin copia as linhas de cores 488/489 para 494/495 da VRAM, com um bit
diferente nas paletas listadas em `times/espelho.bin`, e aponta o jogador
espelhado para a cópia (`+0x0E` do objeto, antes do montador `0x8001A540`).
O pacote HD tem uma textura com o desenho invertido para essa paleta. Sem o
arquivo, ou com a área da VRAM ocupada (`ref` na depuração), nada muda.

**3ª aparência (28/12/2026).** Antes do montador `0x8001A540`, o plugin acha o jogador
do objeto pela camisa (`+0x82`) nos atributos da partida (ponteiros em `0x8011A57C`). Se o
7º byte tem o bit `0x20` e a linha do time tem essas cores, a coluna da paleta (`+0x0C`)
vira 32 (uniforme 1) ou 80 (uniforme 2). Goleiros (`+0x94` = 0) ficam de fora. Na depuração:
`look3=abcd` (time/uniforme com as cores na VRAM) e `n` (vezes em que foi usada).

**Aparência própria (28/12/2026).** `times/jogadores.bin` = `ISSJOG01`, u32 quantos times e,
por time, u32 chave + 20 × (u8 camisa − 1, u8 tem?, 6 × u16 cor). A chave está também na
coluna 6 da linha de cores do time (`4A4F 474F`, chave baixa, chave alta). O plugin monta a
paleta do jogador e a põe em linhas livres da VRAM (493, 491, 492 e 496; 8 vagas por linha,
cabeça em `c` e corpo em `c+8`), achadas pelo conteúdo; sai a que está há mais tempo sem uso.
O goleiro só usa a coluna 14, então `+0x0C` é calculado para dar a volta e cair na vaga. Os 4
bits baixos de `+0x0C`, que o jogo descarta, guardam time e uniforme (`8 | uniforme 2 << 2 | time`)
para o objeto voltar ao normal, inclusive depois de um savestate. Linha ocupada por outra coisa
não é usada; sem vaga, vale a aparência do time. Na depuração: `own` (times no arquivo), `src`
(registro de cada lado), `pool` (estado das 4 linhas: 1 = em uso, 2 = ocupada) e `full` (vezes sem vaga).

**Depuração:** `{"cmd":"mod_cmd","name":"iss.times"}` informa times carregados,
vagas ocupadas e quantas imagens de cada tipo foram reconhecidas;
`"args":"ring"` mostra os últimos envios (0 = não reconhecido, 1 bandeira,
2 foto, 3 uniforme, 4 paleta, 5 atlas, 9 bandeira ambígua); `"set <vaga> <time>"`
(−1 = seleção) e `"next"` (o mesmo que SELECT) trocam a escalação.

**Conferido** (build de dev, 22/11/2026, página CRIADOS): três times criados
repetidos nas 6 posições, título CRIADOS, L1 a partir da 1ª página, SELECT
trocando uma posição, Flamengo × outro time criado na partida (placar, uniformes,
nomes), bit e título restaurados ao sair da tela.

**Conferido** (build de dev, 21/11/2026, edições de seleção): Itália editada
(nome de jogador, bandeira em PNG, cor do cabelo) na tela de escolha com letreiro
e foto originais, ciclo edição → time criado → edição, nome na RAM e, na
partida, bandeira no placar e cabelo trocado nos jogadores da aparência 1.

**Conferido** (build de dev, 21/11/2026, times novos): tela de escolha (1P × CPU e
CPU × CPU), troca com SELECT, HANDICAP, TODAY'S GAME, partida (placar, nomes
dos jogadores, linha de cores na VRAM), dois times novos um contra o outro
(um deles numa vaga de bandeira tricolor), savestate salvo com uma escalação
e carregado com outra.

## Alteração no framework

`mods/patches/psxrecomp-htp1-bank0.patch` muda 5 linhas de
`psxrecomp/runtime/src/gpu.c`: o sufixo de vértices fracionários (HTP1) passa a
valer também para pacotes que usam a VRAM comum. A câmera afastada depende
disso para manter os pedaços de cada jogador na mesma grade; sem o patch eles
voltam a ser arredondados um a um. Reaplique-o ao atualizar o submódulo
(`git -C psxrecomp apply ../mods/patches/psxrecomp-htp1-bank0.patch`).

`mods/patches/recomp-ui-title-logo.patch` muda o cabeçalho do launcher
(`recomp-ui/src/common/backends/imgui/launcher_imgui.cpp`). Quando existe
`assets/img/title_logo.png` ao lado do executável, a logo é desenhada no lugar do
nome do jogo em texto, com no máximo 220×48 px. Sem o arquivo, o cabeçalho volta
ao texto. O `CMakeLists.txt` copia `launcher_assets/img/title_logo.png` para o build.
O ícone do executável e da janela vem de `assets/icone/` (`ISSDeluxe.ico` +
`psxrecomp.png`, nome que o runtime procura).

`mods/patches/psxrecomp-utf8-paths.patch` faz `runtime/check_generated_sources.cmake`
ler a lista de fontes como UTF-8. Sem ele, um caminho com acento (ex.: "Área de
Trabalho") é partido no "Á" e o build diz que o C gerado não existe. No Windows, o
`setup.ps1` também troca o console para UTF-8 (`chcp 65001`), porque o `cmd.exe` lê os
`.bat` do ninja na página de código do console.

O `setup.ps1`/`setup.sh` aplica todo `mods/patches/<submódulo>-*.patch` dentro do
submódulo correspondente (`psxrecomp` ou `recomp-ui`).

O sufixo HTP1 marca o triângulo como "perspectiva", e o renderizador então
não aplica a compensação de sprites espelhados que usa nos triângulos afins
(`runtime/src/gpu_uv.h`). Por isso `iss_scene.c` aplica essa compensação ele
mesmo.

## Limites conhecidos

- Times criados: no máximo 6 na página ao mesmo tempo (os outros entram com
  SELECT). Eles tomam o lugar dos combinados; quem já liberou os combinados no
  jogo deixa de vê-los com o mod ligado. A narração diz o nome do combinado
  dono da vaga. O letreiro grande aceita até 8 letras
  (A–Z e ponto). O desenho dos jogadores é o mesmo de todos os times (só as
  cores mudam); o uniforme de goleiro é o da seleção-modelo. Ligas, torneios,
  pênaltis, cenários e a tela de edição de jogadores não foram percorridos:
  telas que carreguem bandeiras por outro caminho podem mostrar a da seleção.
  Um savestate feito antes de reenviar o pacote pelo ModKit pode voltar com um
  time que mudou de posição no pacote; nesse caso vale a escalação atual.

- Taxa de quadros: os quadros intermediários são misturas, não posições novas
  dos jogadores; só no OpenGL; sem efeito no netplay. Acima da taxa do monitor
  não há ganho.
- Carregamento otimizado: validado em boot, menus e entrada na partida
  (amistoso). Liga, torneio, pênaltis e replay usam o mesmo carregador, mas
  não foram percorridos. Carregadores de som não vistos (`0x800CBA78`,
  `0x800CBB88`) ficam no tempo original.

- HUD personalizado: o primeiro/segundo tempo ainda não foi localizado (não há
  marcador para ele) e o nome do jogador com a bola continua só no HUD original.
  Os avisos do runtime (ex.: "savestate carregado") ficam por baixo do HUD.

- A tradução não tem acentos e não cobre textos que são imagens (logos, nomes
  das seleções no placar) nem a narração.
- Fora do mapa do estádio a câmera afastada repete a última faixa de tiles.
- As áreas que o jogo deixou sem desenho (a moldura de cor sólida em volta de cada estádio
  e a terra lisa do Japão, EUA, Espanha e Itália) são preenchidas com partes repetíveis do
  próprio estádio quando a câmera afastada ou o widescreen estão ligados. As regras ficam em
  `mods/src/iss_estadios.h`, só com coordenadas. O estádio é reconhecido pelo mapa de blocos:
  um mapa alterado por mod fica sem preenchimento; trocar só a textura não atrapalha.
- No widescreen o placar e o radar ficam na área central 4:3.
- O HUD é reconhecido pela página de textura do placar e por elementos sem
  textura. Chuva e neve conferidas com câmera afastada (2x) e com 2.5D.
- Chuva e neve: os flocos e gotas (sprites `0x75` da página 7) são efeito de
  tela e saem como HUD, sem escala; no widescreen são repetidas 256 pixels
  para cada lado e cobrem as margens. Elas não entram nas caixas protegidas
  do HUD (antes, agrupadas, viravam um retângulo sem efeito 2.5D). A
  chuva anima a textura com uma cópia VRAM→VRAM (`0x80`) no meio da lista: o
  mod não reconhecia esse comando, desistia daquele quadro e a imagem
  alternava entre afastada e original.
- Placar e radar escondidos: mensagens que o jogo desenhe nas faixas de cima
  ou de baixo da tela também somem. Pausa, gol e replay não foram conferidos
  (a partida de teste é CPU × CPU).
- Sombras: manchas de neve e linhas do campo dentro da caixa de um jogador
  contam como parte dele (recebem volume e projetam um pouco de sombra).
  Camisas da cor exata do gramado ficam sem sombra nesses pixels.
- O modo 2.5D é experimental: as sombras cobrem até 27 sprites por quadro e o
  placar é protegido por até 4 caixas (os elementos menores do HUD podem
  receber parte do efeito).
- Ferramenta de depuração: com o servidor de debug ligado,
  `{"cmd":"mod_cmd","name":"iss.scene","args":"freeze"}` repete a última lista
  da partida (`thaw` volta ao normal); sem argumento informa endereço e escala.
  `zoom N` força a distância (0 original, 1–3; `-1` volta à opção), `cap`
  guarda os comandos de mundo do próximo quadro como o jogo os mandou e
  `get K` devolve as palavras a partir de K (em hexa); `bail` mostra o último
  comando que fez o mod desistir de um quadro (contador `iss.scene.bail_cmd`); `capall` faz o mesmo
  nas duas listas do quadro, incluindo HUD (rótulo `C0DF`) e o que vem antes do
  campo (`C0E0`/`C0E1`).
- No servidor de debug os botões do `press`/`set_input` são ativos em nível
  baixo: `0xFFFF` é nada apertado (Start = `0xFFF7`).
- O `freeze` não funciona bem com widescreen ou depois de carregar um
  savestate: a lista repetida não bate mais com o estado e sai imagem quebrada.
