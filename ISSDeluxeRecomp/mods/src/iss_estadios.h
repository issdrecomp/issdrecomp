/*
 * Preenchimento das areas dos estadios que o jogo deixou sem desenho.
 *
 * Os mapas (STAGE/FLD_xxx) tem uma moldura de ladrilhos 0, de cor solida, que a tela
 * original nao mostrava e a camera afastada mostra; e a terra de quatro estadios e um unico
 * ladrilho liso. Aqui so ha coordenadas (em ladrilhos 8x8 do mapa): de onde copiar cada area
 * dentro do proprio estadio. Vale a primeira regra que contem o ladrilho.
 *   FILL_SHIFT    origem = destino + (a, b): continua placas, muros e a beira do gramado
 *   FILL_PATTERN  janela (a, b, c, d) repetida com a fase do desenho (gramado, raias)
 *   FILL_CROWD    fileira de torcida do alto do muro (linha a), defasada a cada linha
 *   FILL_DIRT     terra com textura (campos dirt_*)
 * O estadio e reconhecido pelo hash do mapa e dos blocos, um por variante (as duas de sol e
 * chuva costumam ser iguais; a de neve tem outro). Mapa desconhecido fica como esta.
 */
#ifndef ISS_ESTADIOS_H
#define ISS_ESTADIOS_H
#include <stdint.h>

enum { FILL_SHIFT, FILL_PATTERN, FILL_CROWD, FILL_DIRT };
typedef struct { int16_t x0, y0, x1, y1, kind, a, b, c, d; } FillRule;
typedef struct {
    uint32_t hash[3];
    uint16_t solid;                          /* ladrilho de terra lisa; 0 = nao ha */
    uint8_t dirt_x, dirt_w, dirt_y, dirt_step, dirt_n;
    uint8_t cutouts;                         /* usa kCutouts */
    const FillRule *rules;
    int nrules;
} StadiumFill;

/* Japao */
static const FillRule kFillJAP[] = {
    {   0,   0, 352,  12, FILL_CROWD, 12, 0, 0, 0 },
    {   0,  12,   8,  20, FILL_SHIFT, 256, 0, 0, 0 },
    {   0,  20,   8,  24, FILL_SHIFT, 320, 0, 0, 0 },
    {   0,  24,   8,  84, FILL_SHIFT, 16, 16, 0, 0 },
    {   0, 104,   8, 116, FILL_SHIFT, 8, 0, 0, 0 },
    { 328,  12, 352,  24, FILL_SHIFT, -32, 0, 0, 0 },
    { 328,  72, 352, 104, FILL_SHIFT, -24, -24, 0, 0 },
    { 328, 104, 352, 116, FILL_PATTERN, 16, 104, 16, 12 },
    {   0, 116, 352, 128, FILL_PATTERN, 16, 108, 16, 8 },
    {   0,  24, 352, 104, FILL_DIRT, 0, 0, 0, 0 },
};
/* EUA */
static const FillRule kFillUSA[] = {
    {   0,  12,   8,  20, FILL_SHIFT, 76, 0, 0, 0 },
    {   0, 106,   8, 120, FILL_SHIFT, 8, 0, 0, 0 },
    { 340,  12, 352,  20, FILL_SHIFT, -16, 0, 0, 0 },
    { 340, 108, 352, 111, FILL_SHIFT, -96, -92, 0, 0 },
    { 340, 107, 343, 108, FILL_PATTERN, 16, 106, 16, 14 },
    { 349, 107, 352, 108, FILL_PATTERN, 16, 106, 16, 14 },
    { 340,  88, 352, 108, FILL_SHIFT, -68, -68, 0, 0 },
    { 340, 106, 352, 120, FILL_PATTERN, 16, 106, 16, 14 },
    {   0, 120, 352, 128, FILL_PATTERN, 16, 112, 16, 8 },
    {   0,   0, 352, 106, FILL_DIRT, 0, 0, 0, 0 },
};
/* Espanha */
static const FillRule kFillSPA[] = {
    {   0,   0, 384,   8, FILL_PATTERN, 280, 8, 16, 4 },
    {   0,   8,   8,  16, FILL_SHIFT, 64, 0, 0, 0 },
    {   0,  16,   8,  36, FILL_SHIFT, 24, 24, 0, 0 },
    {   0, 112,   8, 128, FILL_SHIFT, 8, 0, 0, 0 },
    { 368,   8, 384,  16, FILL_SHIFT, -16, 0, 0, 0 },
    { 368,  80, 384, 112, FILL_SHIFT, -24, -24, 0, 0 },
    { 368, 112, 384, 128, FILL_SHIFT, -64, 0, 0, 0 },
    {   0,  16, 384, 112, FILL_DIRT, 0, 0, 0, 0 },
};
/* Italia */
static const FillRule kFillITA[] = {
    {   0,   0, 384,   8, FILL_CROWD, 8, 0, 0, 0 },
    {   0,   8,   8,  22, FILL_SHIFT, 68, 0, 0, 0 },
    {   0,  22,   8,  36, FILL_SHIFT, 56, 56, 0, 0 },
    {   0, 106,   8, 122, FILL_SHIFT, 8, 0, 0, 0 },
    { 368,   8, 384,  22, FILL_SHIFT, -16, 0, 0, 0 },
    { 368,  80, 384,  92, FILL_SHIFT, -52, -52, 0, 0 },
    { 368,  92, 384, 106, FILL_SHIFT, -60, -60, 0, 0 },
    { 368, 106, 384, 122, FILL_SHIFT, -72, 0, 0, 0 },
    {   0, 122, 384, 128, FILL_PATTERN, 16, 116, 16, 6 },
    {   0,  22, 384, 106, FILL_DIRT, 0, 0, 0, 0 },
};
/* Inglaterra */
static const FillRule kFillENG[] = {
    {   0,   0, 352,  12, FILL_CROWD, 12, 0, 0, 0 },
    {   0,  12,   8,  18, FILL_SHIFT, 64, 0, 0, 0 },
    {   0,   0, 352, 128, FILL_PATTERN, 222, 93, 8, 8 },
};
/* Alemanha */
static const FillRule kFillGER[] = {
    {   0,  26,   8,  40, FILL_SHIFT, 48, 48, 0, 0 },
    {   0,   0, 352, 128, FILL_PATTERN, 224, 80, 8, 8 },
};
/* Brasil */
static const FillRule kFillBRA[] = {
    {   0,   0, 352, 128, FILL_PATTERN, 336, 114, 8, 8 },
};
/* Nigeria */
static const FillRule kFillNIG[] = {
    {   0,   0, 416,   8, FILL_CROWD, 8, 0, 0, 0 },
    {   0,   8,   8,  13, FILL_SHIFT, 128, 0, 0, 0 },
    { 392,   8, 416,  13, FILL_PATTERN, 384, 8, 8, 5 },
    {   0,   0, 416, 128, FILL_PATTERN, 210, 91, 16, 16 },
};

static const StadiumFill kStadiums[] = {
    { { 0x78527998u, 0x78527998u, 0xC80DD122u }, 135, 8, 16, 106, 4, 3, 0, kFillJAP, (int)(sizeof kFillJAP / sizeof kFillJAP[0]) },
    { { 0x700CBB9Au, 0x700CBB9Au, 0x491C555Bu }, 5, 32, 16, 76, 1, 8, 0, kFillUSA, (int)(sizeof kFillUSA / sizeof kFillUSA[0]) },
    { { 0xBE814452u, 0xBE814452u, 0x7AE0AF28u }, 273, 8, 16, 114, 2, 7, 0, kFillSPA, (int)(sizeof kFillSPA / sizeof kFillSPA[0]) },
    { { 0x9CCCF167u, 0x9CCCF167u, 0x7F877D07u }, 124, 8, 16, 108, 2, 7, 0, kFillITA, (int)(sizeof kFillITA / sizeof kFillITA[0]) },
    { { 0x56CCD838u, 0x56CCD838u, 0xE713693Cu }, 0, 0, 1, 0, 1, 1, 0, kFillENG, (int)(sizeof kFillENG / sizeof kFillENG[0]) },
    { { 0x2A258958u, 0x2A258958u, 0xD2D062F3u }, 0, 0, 1, 0, 1, 1, 1, kFillGER, (int)(sizeof kFillGER / sizeof kFillGER[0]) },
    { { 0x47574A29u, 0x47574A29u, 0xB57FEC79u }, 0, 0, 1, 0, 1, 1, 0, kFillBRA, (int)(sizeof kFillBRA / sizeof kFillBRA[0]) },
    { { 0x649BF819u, 0x649BF819u, 0x66F4DF00u }, 0, 0, 1, 0, 1, 1, 0, kFillNIG, (int)(sizeof kFillNIG / sizeof kFillNIG[0]) },
};

/* defasagens por linha: terra e torcida sem repeticao alinhada */
static const uint8_t kDirtOff[8] = { 0, 5, 2, 7, 3, 6, 1, 4 };
static const uint8_t kCrowdOff[12] = { 0, 4, 1, 6, 2, 7, 3, 5, 1, 6, 3, 0 };

/* Alemanha: placas que passam da beira do gramado trazem a cor do vazio nos cantos. Recortes
 * em pixels dentro do ladrilho (tx, ty, x, y, largura, altura), cobertos com gramado. */
static const int16_t kCutouts[][6] = {
    { 106, 14, 0, 0, 8, 7 }, { 106, 14, 5, 7, 3, 1 }, { 106, 14, 0, 7, 1, 1 }, { 162, 14, 0, 0, 8, 7 },
    { 162, 14, 0, 7, 3, 1 }, { 162, 14, 7, 7, 1, 1 }, { 258, 14, 6, 0, 2, 8 }, { 258, 14, 0, 0, 1, 8 },
    { 260, 14, 6, 0, 2, 8 }, { 260, 14, 0, 0, 1, 8 }, { 262, 14, 6, 0, 2, 8 }, { 262, 14, 0, 0, 1, 8 },
    { 264, 14, 6, 0, 2, 8 }, { 264, 14, 0, 0, 1, 8 }, { 102, 15, 0, 0, 8, 6 }, { 102, 15, 0, 6, 5, 1 },
    { 102, 15, 0, 7, 1, 1 }, { 103, 15, 0, 0, 8, 4 }, { 103, 15, 0, 4, 5, 1 }, { 103, 15, 0, 5, 1, 1 },
    { 104, 15, 0, 0, 8, 2 }, { 104, 15, 0, 2, 5, 1 }, { 104, 15, 0, 3, 1, 1 }, { 105, 15, 0, 0, 5, 1 },
    { 105, 15, 0, 1, 1, 1 }, { 106, 15, 7, 0, 1, 5 }, { 106, 15, 6, 0, 1, 2 }, { 109, 15, 0, 0, 5, 8 },
    { 109, 15, 5, 0, 2, 3 }, { 109, 15, 5, 3, 1, 3 }, { 123, 15, 4, 0, 4, 8 }, { 123, 15, 3, 0, 1, 4 },
    { 127, 15, 0, 0, 5, 8 }, { 127, 15, 5, 0, 2, 3 }, { 127, 15, 5, 3, 1, 3 }, { 143, 15, 4, 0, 4, 8 },
    { 143, 15, 3, 0, 1, 4 }, { 145, 15, 0, 0, 5, 8 }, { 145, 15, 5, 0, 2, 3 }, { 145, 15, 5, 3, 1, 3 },
    { 159, 15, 4, 0, 4, 8 }, { 159, 15, 3, 0, 1, 4 }, { 162, 15, 0, 0, 1, 5 }, { 162, 15, 1, 0, 1, 2 },
    { 163, 15, 3, 0, 5, 1 }, { 163, 15, 7, 1, 1, 1 }, { 164, 15, 0, 0, 8, 2 }, { 164, 15, 3, 2, 5, 1 },
    { 164, 15, 7, 3, 1, 1 }, { 165, 15, 0, 0, 8, 4 }, { 165, 15, 3, 4, 5, 1 }, { 165, 15, 7, 5, 1, 1 },
    { 166, 15, 0, 0, 8, 6 }, { 166, 15, 3, 6, 5, 1 }, { 166, 15, 7, 7, 1, 1 }, { 258, 15, 6, 0, 2, 8 },
    { 258, 15, 0, 0, 1, 8 }, { 260, 15, 6, 0, 2, 8 }, { 260, 15, 0, 0, 1, 8 }, { 262, 15, 6, 0, 2, 8 },
    { 262, 15, 0, 0, 1, 8 }, { 264, 15, 6, 0, 2, 8 }, { 264, 15, 0, 0, 1, 8 },
};

#endif
