/*
 * ISS Deluxe - reescrita da lista de desenho da partida.
 *
 * O jogo desenha a partida em 2D: o campo e um mapa de tiles 8x8 (blocos de
 * 256x256 -> metatiles de 32x32 -> tiles) numa janela fixa de 256x256, e os
 * jogadores, traves e o placar sao sprites. Tudo vai para uma unica lista
 * (ordering table) entregue a DrawOTag uma vez por quadro.
 *
 * Este modulo intercepta essa chamada e, so quando algum mod pede, monta uma
 * lista equivalente numa area propria (o jogo e a RAM dele nao sao tocados):
 *   - o campo e gerado de novo a partir do mapa, para a area que a visao pedir
 *     (camera afastada e/ou margens do widescreen);
 *   - os sprites do "mundo" sao reposicionados/escalados com arredondamento
 *     feito em coordenadas do campo (nao "nadam" em relacao ao gramado);
 *   - o placar/radar (HUD) e copiado como esta;
 *   - para o modo 2.5D, marca os pixels dos sprites (mascara) e publica a
 *     posicao dos pes de cada jogador e as caixas do HUD para os shaders.
 *
 * Com nenhum mod ligado a chamada passa direto, sem custo.
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "cpu_state.h"
#include "func_override.h"
#include "host_overlay.h"
#include "mod_plugins.h"

#include "iss_estadios.h"
#include "iss_mods.h"

/* ---- enderecos do jogo (SLES-00511) -------------------------------------- */
#define DRAWOTAG_FN   0x800F98A8u   /* DrawOTag(u_long *ot) da libgpu */
#define BG_BASE       0x801E1958u   /* 1a camada de cenario */
#define BG_STRIDE     0x0000803Cu
#define BG_LAYERS     3
#define BG_BUFIDX     0x8017FCC4u   /* 0/1: qual copia dos tiles esta em uso */
/* campos da camada */
#define BG_ENABLED    0x00
#define BG_SCROLL_X   0x0E
#define BG_SCROLL_Y   0x12
#define BG_MAP        0x28
#define BG_BLOCKS     0x2C
#define BG_META       0x30
#define BG_MAP_W      0x34
#define BG_MAP_H      0x36
#define BG_CLUT_Y     0x3A
#define BG_PRIMS      0x3C

#define SCREEN_W 256
#define SCREEN_H 240

IssSceneConfig g_iss_scene;

/* ---- area de saida ------------------------------------------------------- */
#define ARENA_WORDS (160u * 1024u)          /* por quadro; ha duas (alternadas) */
static uint32_t  s_arena;                   /* endereco de convidado (0 = sem) */
static uint32_t *s_out;                     /* montagem no host */
static uint32_t  s_len, s_node, s_base;
static int       s_overflow, s_flip;

static uint32_t rd32(uint32_t a) { return psx_mod_read_word(a); }
static uint32_t rd16(uint32_t a) { return psx_mod_read_half(a); }
static int      rd16s(uint32_t a) { return (int16_t)psx_mod_read_half(a); }

void iss_scene_alloc(void) {
    if (!s_arena) s_arena = psx_mod_alloc_texture_packet_memory(ARENA_WORDS * 4u * 2u, 4u);
    if (!s_out) s_out = (uint32_t *)malloc(ARENA_WORDS * 4u);
}

void iss_scene_session_reset(void) {
    s_arena = 0;                            /* a area e devolvida a cada sessao */
    (void)psx_mod_set_host_gpu_draw_range(0, 0, 0);
    (void)psx_mod_set_host_gpu_draw_range(1, 0, 0);
}

static void node_begin(void) { s_node = s_len; s_out[s_len++] = 0; }
static void node_end(void) {
    const uint32_t n = s_len - s_node - 1u;
    if (!n) { s_len = s_node; return; }
    s_out[s_node] = (n << 24) | ((s_base + s_len * 4u) & 0x00FFFFFFu);
}
static void put(const uint32_t *w, uint32_t n) {
    if (s_overflow) return;
    if (s_len + n + 8u > ARENA_WORDS) { s_overflow = 1; return; }
    if (s_len - s_node - 1u + n > 240u) { node_end(); node_begin(); }
    memcpy(s_out + s_len, w, n * 4u);
    s_len += n;
}
static void put1(uint32_t w) { put(&w, 1); }

/* Um triangulo texturizado com vertices fracionarios: no proprio (9 palavras)
 * seguido do sufixo HTP1 (magica, 3 pesos 1/z, 6 coordenadas float), que o
 * renderizador le logo apos o comando. O proximo no comeca depois do sufixo. */
static void put_tri(const uint32_t w[9], const float xyf[6]) {
    const float q[3] = { 1.0f, 1.0f, 1.0f };
    if (s_overflow) return;
    if (s_len + 28u > ARENA_WORDS) { s_overflow = 1; return; }
    node_end();
    s_out[s_len] = (9u << 24) | ((s_base + (s_len + 20u) * 4u) & 0x00FFFFFFu);
    memcpy(s_out + s_len + 1u, w, 36u);
    s_out[s_len + 10u] = 0x48545031u;
    memcpy(s_out + s_len + 11u, q, 12u);
    memcpy(s_out + s_len + 14u, xyf, 24u);
    s_len += 20u;
    node_begin();
}

/* ---- visao --------------------------------------------------------------- */
typedef struct {
    int sn, sd;         /* escala = sn/sd (1/1, 3/4, 5/8, 1/2) */
    int scx, scy;       /* rolagem da camada (canto superior esquerdo da tela) */
    int ox, oy;         /* tela = o + floor(mundo * sn / sd) */
    int wl, wt, wr, wb; /* janela visivel em pixels do campo */
} View;

static int fdiv(int a, int b) {
    int q = a / b;
    if ((a % b) != 0 && ((a < 0) != (b < 0))) q--;
    return q;
}
static int cdiv(int a, int b) { return -fdiv(-a, b); }
static int clampi(int v, int lo, int hi) { return v < lo ? lo : (v > hi ? hi : v); }
static int vx(const View *v, int x) { return v->ox + fdiv((x + v->scx) * v->sn, v->sd); }
static int vy(const View *v, int y) { return v->oy + fdiv((y + v->scy) * v->sn, v->sd); }
static float vxf(const View *v, int x) { return (float)v->ox + (float)((x + v->scx) * v->sn) / (float)v->sd; }
static float vyf(const View *v, int y) { return (float)v->oy + (float)((y + v->scy) * v->sn) / (float)v->sd; }
static int ifloor(float f) { int i = (int)f; return (float)i > f ? i - 1 : i; }
static uint32_t xy(int x, int y) { return ((uint32_t)x & 0xFFFFu) | (((uint32_t)y & 0xFFFFu) << 16); }
static int s11(uint32_t v) { v &= 0x7FFu; return (v & 0x400u) ? (int)v - 0x800 : (int)v; }

/* A visao de uma camada: centro = centro da tela do jogo, preso ao mapa para
 * a janela maior nao mostrar fora do desenho quando ha como evitar. */
static void view_for_layer(View *v, uint32_t bg, int sn, int sd, int margin) {
    const int mw = (int)rd16(bg + BG_MAP_W) * 256, mh = (int)rd16(bg + BG_MAP_H) * 256;
    const int hw = cdiv((SCREEN_W / 2 + margin) * sd, sn), hh = cdiv((SCREEN_H / 2) * sd, sn);
    int cx, cy;
    v->sn = sn; v->sd = sd;
    v->scx = rd16s(bg + BG_SCROLL_X); v->scy = rd16s(bg + BG_SCROLL_Y);
    cx = v->scx + SCREEN_W / 2; cy = v->scy + SCREEN_H / 2;
    if (sn != sd || margin) {
        cx = (2 * hw >= mw) ? mw / 2 : clampi(cx, hw, mw - hw);
        cy = (2 * hh >= mh) ? mh / 2 : clampi(cy, hh, mh - hh);
    }
    v->ox = SCREEN_W / 2 - fdiv(cx * sn, sd);
    v->oy = SCREEN_H / 2 - fdiv(cy * sn, sd);
    v->wl = cx - hw; v->wr = cx + hw; v->wt = cy - hh; v->wb = cy + hh;
}

/* Cara ou coroa: o mapa (2x3) so tem arte nas colunas de tiles 16..47, o que a tela 4:3
 * mostra. O estadio se repete sem emenda a cada 32 colunas; so o telao (linhas 68..88)
 * nao pode se repetir, e ali entram as 5 colunas de torcida entre um telao e outro. As
 * nuvens cortadas na beira da tela original (linhas 13..18) ganham o resto do desenho,
 * que existe em outra nuvem igual 5 linhas acima, ou saem. */
#define TOSS_COL0 16
#define TOSS_COLS 32
static int toss_map(uint32_t bg) { return rd16(bg + BG_MAP_W) == 2u && rd16(bg + BG_MAP_H) == 3u; }
static int toss_col(int tx, int *row) {
    static const uint8_t gap[5] = { 30, 31, 0, 1, 2 };
    const int c = tx - TOSS_COL0, ty = *row, edge = c - TOSS_COLS * fdiv(c, TOSS_COLS);
    if (edge < 2 && ty >= 13 && ty <= 15) { *row = ty - 5; return TOSS_COL0 + 11 + edge; }
    if (edge < 3 && ty >= 16 && ty <= 18) return TOSS_COL0 + 4;
    if (c >= 0 && c < TOSS_COLS) return tx;
    if (ty >= 68 && ty <= 88) {
        const int i = c < 0 ? c + 2 : c - 30;
        return TOSS_COL0 + gap[i - 5 * fdiv(i, 5)];
    }
    return TOSS_COL0 + edge;
}

/* ---- campo --------------------------------------------------------------- */
typedef struct { uint32_t map, blocks, meta; int mw, mh; } Tiles;
static uint32_t tile_at(const Tiles *m, int tx, int ty) {
    const uint32_t b = rd16(m->map + 2u * (uint32_t)((ty >> 5) * m->mw + (tx >> 5)));
    const uint32_t q = rd16(m->blocks + 2u * (b * 64u + (uint32_t)(((ty & 31) >> 2) * 8 + ((tx & 31) >> 2))));
    return rd16(m->meta + q * 32u + 2u * (uint32_t)((ty & 3) * 4 + (tx & 3)));
}

/* Estadio do mapa em uso, pelo hash do mapa e dos blocos; NULL = outro cenario. */
static const StadiumFill *stadium_of(const Tiles *m) {
    const uint32_t n = (uint32_t)(m->mw * m->mh);
    uint32_t h = 0x811C9DC5u;
    if (m->mh != 4 || m->mw < 11 || m->mw > 13) return NULL;
    for (uint32_t i = 0; i < n; i++) h = (h ^ rd16(m->map + 2u * i)) * 0x01000193u;
    for (uint32_t i = 0; i < n * 64u; i++) h = (h ^ rd16(m->blocks + 2u * i)) * 0x01000193u;
    for (size_t i = 0; i < sizeof kStadiums / sizeof kStadiums[0]; i++)
        for (int k = 0; k < 3; k++) if (kStadiums[i].hash[k] == h) return &kStadiums[i];
    return NULL;
}

static uint32_t dirt_tile(const Tiles *m, const StadiumFill *f, int tx, int ty) {
    const int off = f->dirt_step > 1 ? kDirtOff[ty & 7] : ty / f->dirt_n * 5;
    return tile_at(m, f->dirt_x + (tx + off) % f->dirt_w, f->dirt_y + f->dirt_step * (ty % f->dirt_n));
}

/* Ladrilho que entra no lugar de um vazio (0) ou da terra lisa; ver iss_estadios.h. */
static uint32_t fill_tile(const Tiles *m, const StadiumFill *f, int tx, int ty, uint32_t t) {
    if (t) return dirt_tile(m, f, tx, ty);
    for (int i = 0; i < f->nrules; i++) {
        const FillRule *r = &f->rules[i];
        if (tx < r->x0 || tx >= r->x1 || ty < r->y0 || ty >= r->y1) continue;
        switch (r->kind) {
        case FILL_SHIFT:
            t = tile_at(m, tx + r->a, ty + r->b);
            return t && t == f->solid ? dirt_tile(m, f, tx, ty) : t;
        case FILL_PATTERN:
            return tile_at(m, r->a + (tx - r->a) - r->c * fdiv(tx - r->a, r->c),
                           r->b + (ty - r->b) - r->d * fdiv(ty - r->b, r->d));
        case FILL_CROWD:
            return tile_at(m, 64 + (tx + kCrowdOff[ty % 12]) % (m->mw * 32 - 128), r->a);
        default:
            return dirt_tile(m, f, tx, ty);
        }
    }
    return 0;
}
static uint32_t tile_uv(uint32_t t) {
    return (((t >> 1) & 0x80u) + ((t & 0xFu) << 3)) | ((((t & 0xF0u) >> 1) + ((t & 0x200u) >> 2)) << 8);
}

static void emit_sprite_aligned(uint32_t flags, uint32_t color, float fx0, float fx1, float fy0, float fy1,
                                int uL, int uR, int vT, int vB, uint32_t clut, uint32_t tpage);

/* Cobre com gramado os recortes de kCutouts que estao na janela. */
static void emit_cutouts(const Tiles *m, const StadiumFill *f, const View *v, uint32_t tint,
                         uint32_t clut, uint32_t tpage) {
    for (size_t i = 0; i < sizeof kCutouts / sizeof kCutouts[0]; i++) {
        const int16_t *c = kCutouts[i];
        const int x = c[0] * 8 + c[2], y = c[1] * 8 + c[3];
        if (x + c[4] <= v->wl || x >= v->wr || y + c[5] <= v->wt || y >= v->wb) continue;
        const uint32_t uv = tile_uv(fill_tile(m, f, c[0], c[1], 0));
        const int u = (int)(uv & 0xFFu) + c[2], vv = (int)(uv >> 8) + c[3];
        if (v->sn == v->sd) {
            const uint32_t w[4] = { 0x64000000u | tint, xy(v->ox + x, v->oy + y),
                                    (uint32_t)u | ((uint32_t)vv << 8) | (clut << 16),
                                    (uint32_t)c[4] | ((uint32_t)c[5] << 16) };
            put(w, 4);
        } else {
            const float k = (float)v->sn / (float)v->sd;
            emit_sprite_aligned(0, tint, (float)v->ox + (float)x * k, (float)v->ox + (float)(x + c[4]) * k,
                                (float)v->oy + (float)y * k, (float)v->oy + (float)(y + c[5]) * k,
                                u, u + c[4], vv, vv + c[5], clut, tpage);
        }
    }
}

static void emit_bg(uint32_t bg, int sn, int sd, int margin, uint32_t e1) {
    View v;
    const uint32_t map = rd32(bg + BG_MAP), blocks = rd32(bg + BG_BLOCKS), meta = rd32(bg + BG_META);
    const int mw = (int)rd16(bg + BG_MAP_W), mh = (int)rd16(bg + BG_MAP_H);
    const uint32_t clut = (rd16(bg + BG_CLUT_Y) << 6) & 0xFFFFu;
    const uint32_t tpage = e1 & 0x1FFu;
    /* a cor (brilho) dos tiles vem dos tiles do proprio jogo: acompanha os fades */
    const uint32_t tint = rd32(bg + BG_PRIMS + (psx_mod_read_byte(BG_BUFIDX) & 1u) * 0x4000u + 4u) & 0x00FFFFFFu;
    const int ts = 8 * sn / sd;             /* lado do tile na tela */
    int tx0, tx1, ty0, ty1, last_cx = 0x7FFFFFFF, last_cy = 0x7FFFFFFF;
    uint32_t mptr = 0;
    const int toss = margin > 0 && toss_map(bg);
    const Tiles tiles = { map, blocks, meta, mw, mh };
    const StadiumFill *fill;
    if (!mw || !mh || !map || !blocks || !meta) return;
    fill = sn != sd || margin > 0 ? stadium_of(&tiles) : NULL;
    view_for_layer(&v, bg, sn, sd, margin);
    tx0 = fdiv(v.wl, 8); tx1 = fdiv(v.wr - 1, 8);
    ty0 = fdiv(v.wt, 8); ty1 = fdiv(v.wb - 1, 8);
    for (int ty = ty0; ty <= ty1; ty++) {
        const int wy0 = clampi(ty * 8, 0, mh * 256 - 8);
        const int sy = v.oy + fdiv(ty * 8 * sn, sd);
        for (int tx = tx0; tx <= tx1; tx++) {
            int row = wy0 >> 3;
            const int wx = clampi((toss ? toss_col(tx, &row) : tx) * 8, 0, mw * 256 - 8), wy = row * 8;
            const int sx = v.ox + fdiv(tx * 8 * sn, sd);
            uint32_t t, u, vv, w[9];
            if ((wx >> 5) != last_cx || (wy >> 5) != last_cy) {
                const uint32_t b = rd16(map + 2u * (uint32_t)((wy >> 8) * mw + (wx >> 8)));
                const uint32_t m = rd16(blocks + 2u * (b * 64u + (uint32_t)(((wy & 255) >> 5) * 8 + ((wx & 255) >> 5))));
                mptr = meta + m * 32u;
                last_cx = wx >> 5; last_cy = wy >> 5;
            }
            t = rd16(mptr + 2u * (uint32_t)(((wy & 31) >> 3) * 4 + ((wx & 31) >> 3)));
            if (fill && (!t || t == fill->solid)) t = fill_tile(&tiles, fill, wx >> 3, wy >> 3, t);
            u = tile_uv(t); vv = u >> 8; u &= 0xFFu;
            if (sn == sd) {
                w[0] = 0x74000000u | tint; w[1] = xy(sx, sy); w[2] = u | (vv << 8) | (clut << 16);
                put(w, 3);
            } else {
                const uint32_t u1 = u + 8u > 255u ? 255u : u + 8u, v1 = vv + 8u > 255u ? 255u : vv + 8u;
                w[0] = 0x2C000000u | tint;
                w[1] = xy(sx, sy);           w[2] = u | (vv << 8) | (clut << 16);
                w[3] = xy(sx + ts, sy);      w[4] = u1 | (vv << 8) | (tpage << 16);
                w[5] = xy(sx, sy + ts);      w[6] = u | (v1 << 8);
                w[7] = xy(sx + ts, sy + ts); w[8] = u1 | (v1 << 8);
                put(w, 9);
            }
        }
    }
    if (fill && fill->cutouts) emit_cutouts(&tiles, fill, &v, tint, clut, tpage);
    if (sn != sd) put1(e1);                 /* os quads trocam a pagina de textura */
}

/* ---- comandos GP0 -------------------------------------------------------- */
/* Palavras do comando; 0 = formato que este modulo nao reescreve. */
static uint32_t gp0_len(uint32_t cmd) {
    const uint32_t op = cmd >> 5;
    if (op == 1) {
        const uint32_t n = (cmd & 8u) ? 4u : 3u;
        uint32_t len = 1u + n * (1u + ((cmd & 4u) ? 1u : 0u));
        if (cmd & 0x10u) len += n - 1u;
        return len;
    }
    if (op == 2) return (cmd & 8u) ? 0u : ((cmd & 0x10u) ? 4u : 3u);
    if (op == 3) return 2u + ((cmd & 4u) ? 1u : 0u) + (((cmd >> 3) & 3u) == 0u ? 1u : 0u);
    if (cmd == 0x02u) return 3u;
    /* copia VRAM->VRAM (a chuva usa no meio da lista) e VRAM->CPU: passam como
     * estao. CPU->VRAM (0xA0) traz dados junto: nao reescrito. */
    if (cmd >= 0x80u && cmd < 0xA0u) return 4u;
    if (cmd >= 0xC0u && cmd < 0xE0u) return 3u;
    if (cmd >= 0xA0u && cmd < 0xC0u) return 0u;
    return 1u;
}

/* ---- caixas (jogadores para sombras, HUD para proteger) ------------------- */
typedef struct { int x0, y0, x1, y1, g; } Box;
#define MAX_BOXES 320
static Box s_world[MAX_BOXES], s_hud[MAX_BOXES], s_ring[MAX_BOXES];
static int s_nworld, s_nhud, s_nring;
/* Entrada da ordering table em que estamos: as pecas de um mesmo objeto
 * (jogador, trave) ficam juntas numa entrada, e as entradas sao separadas por
 * nos vazios. Agrupar por entrada evita juntar dois jogadores que se encostam
 * numa caixa so (a sombra de um deles sumia). */
static int s_group;

static void box_add(Box *list, int *n, int x0, int y0, int x1, int y1) {
    if (*n >= MAX_BOXES || x1 <= x0 || y1 <= y0) return;
    list[*n].x0 = x0; list[*n].y0 = y0; list[*n].x1 = x1; list[*n].y1 = y1;
    list[*n].g = s_group;
    (*n)++;
}

/* Circulo que marca o jogador selecionado: elipse de 32x16 feita de um
 * retangulo 16x16 e da metade espelhada, pagina de textura 8, paletas
 * 0x7940..0x7943 (a cor pisca trocando de paleta a cada quadro; medido nas
 * capturas da partida). Nao e parte do jogador: fica fora das caixas de sombra
 * e vai para o shader, que tira a faixa da elipse. */
static int is_ring(uint32_t tpage, uint32_t clut, int w, int h) {
    return (tpage & 0x9Fu) == 8u && (clut & 0xFFFCu) == 0x7940u && w == 16 && h == 16;
}
/* Junta caixas que se tocam (com folga `gap`); devolve quantas sobraram. */
static int box_cluster(Box *b, int n, int gap) {
    int merged = 1;
    while (merged) {
        merged = 0;
        for (int i = 0; i < n; i++)
            for (int j = i + 1; j < n; j++)
                if (b[i].x0 - gap <= b[j].x1 && b[j].x0 - gap <= b[i].x1 &&
                    b[i].y0 - gap <= b[j].y1 && b[j].y0 - gap <= b[i].y1) {
                    if (b[j].x0 < b[i].x0) b[i].x0 = b[j].x0;
                    if (b[j].y0 < b[i].y0) b[i].y0 = b[j].y0;
                    if (b[j].x1 > b[i].x1) b[i].x1 = b[j].x1;
                    if (b[j].y1 > b[i].y1) b[i].y1 = b[j].y1;
                    b[j] = b[--n];
                    j--; merged = 1;
                }
    }
    return n;
}

/* ---- sprites do mundo ---------------------------------------------------- */
/* Quad texturizado com cantos fracionarios, como dois triangulos. Os pedacos de
 * um jogador ficam todos na mesma grade (0,75 ou 0,5 pixel por texel): nada de
 * pixel fora do lugar entre cabeca, tronco e pernas. */
static void emit_quad_precise(uint32_t flags, const uint32_t col[4], const float px[4], const float py[4],
                              const uint32_t uv[4], uint32_t clut, uint32_t tpage) {
    static const int kTri[2][3] = { { 0, 1, 2 }, { 1, 3, 2 } };
    for (int t = 0; t < 2; t++) {
        uint32_t w[9];
        float f[6];
        for (int i = 0; i < 3; i++) {
            const int k = kTri[t][i];
            w[i * 3] = col[k] & 0x00FFFFFFu;
            w[i * 3 + 1] = xy(ifloor(px[k]), ifloor(py[k]));
            w[i * 3 + 2] = uv[k] & 0xFFFFu;
            f[i * 2] = px[k]; f[i * 2 + 1] = py[k];
        }
        w[0] |= (0x34u | (flags & 3u)) << 24;
        w[2] |= clut << 16;
        w[5] |= (tpage & 0x1FFu) << 16;
        put_tri(w, f);
    }
}

/* Sprite de eixos alinhados com a regra de amostragem do PS1. O PS1 le o texel
 * no canto superior esquerdo de cada pixel e trunca: numa copia direta
 * (u crescendo) o ultimo texel lido e uR-1; espelhada (u decrescendo), uL.
 * O renderizador amostra no centro e so compensa isso em triangulos afins;
 * os triangulos com sufixo HTP1 contam como perspectiva e ficam sem a
 * compensacao. Entao ela e feita aqui:
 *   - eixo espelhado: +1 nas duas pontas (uL=127,uR=111 vira 128..112, que
 *     cobre exatamente os texels 127..112). Sem isso o sprite inteiro anda um
 *     texel: entra uma coluna do sprite vizinho no atlas e some a ultima;
 *   - ponta em 256 (sprite encostado no fim da pagina, ou espelhado que comeca
 *     no texel 255): o UV do comando tem 8 bits, entao o ultimo texel vira uma
 *     faixa propria de UV constante 255 em vez de espremer 16 texels em 15.
 * a0/a1 sao os UV ideais nas bordas f0/f1 (0..256). */
typedef struct { float f0, f1; uint32_t a0, a1; } Seg;
static int axis_segs(float f0, float f1, int a0, int a1, Seg out[2]) {
    int n = 0;
    if (a0 < 0 || a1 < 0 || a0 > 256 || a1 > 256) {        /* a pagina da a volta: como antes */
        out[0].f0 = f0; out[0].f1 = f1;
        out[0].a0 = (uint32_t)clampi(a0, 0, 255); out[0].a1 = (uint32_t)clampi(a1, 0, 255);
        return 1;
    }
    if (a0 == a1) a0 = a1 = a0 > 255 ? 255 : a0;
    if (a0 != 256 && a1 != 256) {
        out[0].f0 = f0; out[0].f1 = f1; out[0].a0 = (uint32_t)a0; out[0].a1 = (uint32_t)a1;
        return 1;
    }
    /* divide no limite do texel 255 */
    const float t = (float)(255 - a0) / (float)(a1 - a0);
    const float fm = f0 + t * (f1 - f0);
    if (a1 == 256) {                                        /* direto: ... 255 | 255 */
        if (a0 < 255) { out[n].f0 = f0; out[n].f1 = fm; out[n].a0 = (uint32_t)a0; out[n].a1 = 255u; n++; }
        out[n].f0 = (a0 < 255) ? fm : f0; out[n].f1 = f1; out[n].a0 = 255u; out[n].a1 = 255u; n++;
    } else {                                                /* espelhado: 255 | 255 ... */
        const float t1 = 1.0f / (float)(a0 - a1), f1m = f0 + t1 * (f1 - f0);
        out[n].f0 = f0; out[n].f1 = (a1 < 255) ? f1m : f1; out[n].a0 = 255u; out[n].a1 = 255u; n++;
        if (a1 < 255) { out[n].f0 = f1m; out[n].f1 = f1; out[n].a0 = 255u; out[n].a1 = (uint32_t)a1; n++; }
    }
    return n;
}

static void emit_sprite_aligned(uint32_t flags, uint32_t color, float fx0, float fx1, float fy0, float fy1,
                                int uL, int uR, int vT, int vB, uint32_t clut, uint32_t tpage) {
    Seg sx[2], sy[2];
    if (uR < uL) { uL++; uR++; }
    if (vB < vT) { vT++; vB++; }
    const int nx = axis_segs(fx0, fx1, uL, uR, sx), ny = axis_segs(fy0, fy1, vT, vB, sy);
    const uint32_t col[4] = { color, color, color, color };
    for (int j = 0; j < ny; j++)
        for (int i = 0; i < nx; i++) {
            const float px[4] = { sx[i].f0, sx[i].f1, sx[i].f0, sx[i].f1 };
            const float py[4] = { sy[j].f0, sy[j].f0, sy[j].f1, sy[j].f1 };
            const uint32_t uv[4] = { sx[i].a0 | (sy[j].a0 << 8), sx[i].a1 | (sy[j].a0 << 8),
                                     sx[i].a0 | (sy[j].a1 << 8), sx[i].a1 | (sy[j].a1 << 8) };
            if (px[1] - px[0] <= 0.0f || py[2] - py[0] <= 0.0f) continue;
            emit_quad_precise(flags, col, px, py, uv, clut, tpage);
        }
}

/* Quad texturizado que e um retangulo com o UV acompanhando os eixos (os
 * jogadores virados vem assim: o mesmo desenho com u invertido)? Devolve as
 * bordas e os UV de cada borda. */
static int quad_aligned(const int x[4], const int y[4], const int u[4], const int vv[4],
                        int *xl, int *xr, int *yt, int *yb, int *uL, int *uR, int *vT, int *vB) {
    int x0 = x[0], x1 = x[0], y0 = y[0], y1 = y[0];
    for (int i = 1; i < 4; i++) {
        if (x[i] < x0) x0 = x[i];
        if (x[i] > x1) x1 = x[i];
        if (y[i] < y0) y0 = y[i];
        if (y[i] > y1) y1 = y[i];
    }
    if (x0 == x1 || y0 == y1) return 0;
    int ul = -1, ur = -1, vt = -1, vb = -1;
    for (int i = 0; i < 4; i++) {
        if (x[i] != x0 && x[i] != x1) return 0;
        if (y[i] != y0 && y[i] != y1) return 0;
        int *pu = x[i] == x0 ? &ul : &ur, *pv = y[i] == y0 ? &vt : &vb;
        if (*pu >= 0 && *pu != u[i]) return 0;
        if (*pv >= 0 && *pv != vv[i]) return 0;
        *pu = u[i]; *pv = vv[i];
    }
    if (ul < 0 || ur < 0 || vt < 0 || vb < 0) return 0;
    *xl = x0; *xr = x1; *yt = y0; *yb = y1; *uL = ul; *uR = ur; *vT = vt; *vB = vb;
    return 1;
}

static void emit_world(const uint32_t *w, uint32_t n, const View *v, uint32_t e1, int track) {
    const uint32_t cmd = w[0] >> 24, op = cmd >> 5;
    uint32_t o[12];
    if (op == 3) {                          /* retangulo / sprite */
        const int tex = (cmd & 4u) != 0;
        const uint32_t szk = (cmd >> 3) & 3u;
        const int x = s11(w[1]), y = s11(w[1] >> 16);
        int rw, rh;
        if (szk == 0) { rw = (int)(w[n - 1] & 0xFFFFu); rh = (int)(w[n - 1] >> 16); }
        else { rw = rh = szk == 1 ? 1 : (szk == 2 ? 8 : 16); }
        const int x0 = vx(v, x), y0 = vy(v, y), x1 = vx(v, x + rw), y1 = vy(v, y + rh);
        if (track && tex && !(cmd & 2u) && rw > 1 && rh > 1) {
            if (is_ring(e1, w[2] >> 16, rw, rh)) box_add(s_ring, &s_nring, x0, y0, x1, y1);
            else box_add(s_world, &s_nworld, x0, y0, x1, y1);
        }
        if (v->sn == v->sd) {
            memcpy(o, w, n * 4u);
            o[1] = xy(x0, y0);
            put(o, n);
        } else if (tex) {
            const int u = (int)(w[2] & 0xFFu), vv = (int)((w[2] >> 8) & 0xFFu);
            emit_sprite_aligned(cmd, w[0], vxf(v, x), vxf(v, x + rw), vyf(v, y), vyf(v, y + rh),
                                u, u + rw, vv, vv + rh, w[2] >> 16, e1);
            put1(e1);
        } else {
            o[0] = ((0x28u | (cmd & 3u)) << 24) | (w[0] & 0x00FFFFFFu);
            o[1] = xy(x0, y0); o[2] = xy(x1, y0); o[3] = xy(x0, y1); o[4] = xy(x1, y1);
            put(o, 5);
        }
        return;
    }
    if (op == 1 || op == 2) {               /* poligono / linha: move os vertices */
        const int tex = op == 1 && (cmd & 4u), gouraud = (cmd & 0x10u) != 0;
        const uint32_t nv = op == 2 ? 2u : ((cmd & 8u) ? 4u : 3u);
        uint32_t k = 1;
        int bx0 = 32767, by0 = 32767, bx1 = -32768, by1 = -32768;
        memcpy(o, w, n * 4u);
        for (uint32_t i = 0; i < nv; i++) {
            if (gouraud && i) k++;
            const int x = vx(v, s11(w[k])), y = vy(v, s11(w[k] >> 16));
            o[k] = xy(x, y);
            if (x < bx0) bx0 = x;
            if (x > bx1) bx1 = x;
            if (y < by0) by0 = y;
            if (y > by1) by1 = y;
            k += tex ? 2u : 1u;
        }
        if (track && tex && !(cmd & 2u)) {
            const uint32_t ptp = (w[(cmd & 0x10u) ? 5 : 4] >> 16), pclut = w[2] >> 16;
            /* tamanho no jogo (antes da escala da visao) */
            int gx0 = 32767, gy0 = 32767, gx1 = -32768, gy1 = -32768;
            for (uint32_t i = 0, kk = 1; i < nv; i++) {
                if (gouraud && i) kk++;
                const int gx = s11(w[kk]), gy = s11(w[kk] >> 16);
                if (gx < gx0) gx0 = gx;
                if (gx > gx1) gx1 = gx;
                if (gy < gy0) gy0 = gy;
                if (gy > gy1) gy1 = gy;
                kk += 2u;
            }
            if (is_ring(ptp, pclut, gx1 - gx0, gy1 - gy0)) box_add(s_ring, &s_nring, bx0, by0, bx1, by1);
            else box_add(s_world, &s_nworld, bx0, by0, bx1, by1);
        }
        if (tex && v->sn != v->sd) {
            uint32_t col[4], uv[4], clut = 0, tpage = 0;
            float px[4], py[4];
            k = 1;
            for (uint32_t i = 0; i < nv; i++) {
                col[i] = gouraud && i ? w[k - 0] : w[0];
                if (gouraud && i) { col[i] = w[k]; k++; }
                px[i] = vxf(v, s11(w[k])); py[i] = vyf(v, s11(w[k] >> 16));
                uv[i] = w[k + 1] & 0xFFFFu;
                if (i == 0) clut = w[k + 1] >> 16;
                if (i == 1) tpage = w[k + 1] >> 16;
                k += 2u;
            }
            if (nv == 3u) { col[3] = col[2]; px[3] = px[2]; py[3] = py[2]; uv[3] = uv[2]; }
            int qx[4], qy[4], qu[4], qv[4], xl, xr, yt, yb, uL, uR, vT, vB;
            k = 1;
            for (uint32_t i = 0; i < nv; i++) {
                if (gouraud && i) k++;
                qx[i] = s11(w[k]); qy[i] = s11(w[k] >> 16);
                qu[i] = (int)(w[k + 1] & 0xFFu); qv[i] = (int)((w[k + 1] >> 8) & 0xFFu);
                k += 2u;
            }
            if (nv == 4u && !gouraud && quad_aligned(qx, qy, qu, qv, &xl, &xr, &yt, &yb, &uL, &uR, &vT, &vB))
                emit_sprite_aligned(cmd, w[0], vxf(v, xl), vxf(v, xr), vyf(v, yt), vyf(v, yb),
                                    uL, uR, vT, vB, clut, tpage);
            else if (nv == 4u) emit_quad_precise(cmd, col, px, py, uv, clut, tpage);
            else {
                uint32_t t[9];
                float f[6];
                for (int i = 0; i < 3; i++) {
                    t[i * 3] = col[i] & 0x00FFFFFFu;
                    t[i * 3 + 1] = xy(ifloor(px[i]), ifloor(py[i]));
                    t[i * 3 + 2] = uv[i];
                    f[i * 2] = px[i]; f[i * 2 + 1] = py[i];
                }
                t[0] |= (0x34u | (cmd & 3u)) << 24;
                t[2] |= clut << 16;
                t[5] |= (tpage & 0x1FFu) << 16;
                put_tri(t, f);
            }
            put1(e1);
            return;
        }
        put(o, n);
        return;
    }
    put(w, n);
}

/* O HUD comeca no primeiro elemento sem textura (o fundo do radar e as barras
 * de nome) ou que usa a pagina de textura do placar. Dali ate o fim da lista
 * tudo e HUD: o jogo o desenha por ultimo, por cima do campo. */
static int hud_starts(const uint32_t *w, uint32_t e1) {
    const uint32_t cmd = w[0] >> 24, op = cmd >> 5;
    if (op == 3) return (cmd & 4u) ? ((e1 & 0x1Fu) == 7u || (e1 & 0x1Fu) == 6u) : 1;
    if (op == 1) {
        const uint32_t pg = (w[(cmd & 0x10u) ? 5 : 4] >> 16) & 0x1Fu;
        return (cmd & 4u) ? (pg == 7u || pg == 6u) : 1;
    }
    if (op == 2) return 1;
    return 0;
}

/* Caixa de um elemento do HUD (retangulo ou poligono); 0 = outro comando. */
static int hud_box(const uint32_t *w, uint32_t n, Box *b) {
    const uint32_t cmd = w[0] >> 24, op = cmd >> 5;
    if (op == 3) {
        const uint32_t szk = (cmd >> 3) & 3u;
        const int x = s11(w[1]), y = s11(w[1] >> 16);
        int rw, rh;
        if (szk == 0) { rw = (int)(w[n - 1] & 0xFFFFu); rh = (int)(w[n - 1] >> 16); }
        else { rw = rh = szk == 1 ? 1 : (szk == 2 ? 8 : 16); }
        b->x0 = x; b->y0 = y; b->x1 = x + rw; b->y1 = y + rh;
        return 1;
    }
    if (op == 1) {
        const int tex = (cmd & 4u) != 0, gouraud = (cmd & 0x10u) != 0;
        const uint32_t nv = (cmd & 8u) ? 4u : 3u;
        uint32_t k = 1;
        b->x0 = b->y0 = 32767; b->x1 = b->y1 = -32768;
        for (uint32_t i = 0; i < nv; i++) {
            if (gouraud && i) k++;
            const int x = s11(w[k]), y = s11(w[k] >> 16);
            if (x < b->x0) b->x0 = x;
            if (x > b->x1) b->x1 = x;
            if (y < b->y0) b->y0 = y;
            if (y > b->y1) b->y1 = y;
            k += tex ? 2u : 1u;
        }
        return 1;
    }
    return 0;
}

static void track_hud(const uint32_t *w, uint32_t n) {
    Box b;
    if (hud_box(w, n, &b)) box_add(s_hud, &s_nhud, b.x0, b.y0, b.x1, b.y1);
}

/* Elemento do HUD fixo da partida que o 2.5D esconde? O placar (bandeiras,
 * nomes das selecoes, gols) e o relogio ficam na faixa de cima (centro y < 44);
 * o radar (fundo translucido sem textura, linhas e pontos da pagina 7) e as
 * barras com nome/posicao/numero dos jogadores ficam na de baixo (centro
 * y >= 168). Ficam de fora: gotas e flocos de chuva/neve (sprites 0x75 da
 * pagina 7), escurecimentos de tela cheia (fades) e tudo que fica no meio da
 * tela (mensagens). Medido em capturas de partidas com sol, chuva e neve.
 * mask: 1 = faixa de cima (placar e relogio), 2 = de baixo (radar e nomes). */
static int hud_hidden(const uint32_t *w, uint32_t n, uint32_t e1, int mask) {
    const uint32_t cmd = w[0] >> 24;
    Box b;
    if (cmd == 0x75u && (e1 & 0x1Fu) == 7u) return 0;
    if (!hud_box(w, n, &b)) return 0;
    if (b.x1 - b.x0 >= 200 && b.y1 - b.y0 >= 160) return 0;
    const int cy = (b.y0 + b.y1) / 2;
    return ((mask & 1) && cy < 44) || ((mask & 2) && cy >= 168);
}

/* Hora da partida, sorteada pelo jogo (0x8008DA90: rand() % 3 nos amistosos;
 * 0x80034D74: tabela nos campeonatos) e lida pela tela de abertura
 * (0x8008F4D4: "TODAY'S GAME" se < 2, senao "TONIGHT'S GAME"; a hora sai da
 * tabela 13/16/19 em 0x8017D584). Vira a luz do 2.5D:
 *   0 = 13:00 -> meio-dia (1), 1 = 16:00 -> tarde (0), 2 = 19:00 -> noite (2). */
#define MATCH_TIME_IDX 0x8017FDD4u
static int scene_light(void) {
    static const int kLight[3] = { 1, 0, 2 };
    int t;
    if (g_iss_scene.hd2d_light >= 0) return g_iss_scene.hd2d_light;
    t = (int)(int16_t)psx_mod_read_half(MATCH_TIME_IDX);
    return t >= 0 && t <= 2 ? kLight[t] : 0;
}

/* O 2.5D nao usa a mascara de efeitos do renderizador (gl_postfx.inc). Medido
 * no jogo com uma cadeia de depuracao: so as primitivas sem textura mexem nela
 * (os sprites texturizados da partida nao acendem nem apagam a marca), e um
 * quad aditivo de tela cheia, que o mod usava, acendia a tela toda; as sombras
 * viravam retangulos. O formato dos jogadores sai da imagem, dentro da caixa
 * de cada sprite publicada em publish_uniforms (hd2d_shadow.glsl). */

/* Chuva e neve no widescreen: as gotas e flocos sao efeito de tela na area
 * 4:3; copias deslocadas de 256 pixels cobrem tambem as margens. */
static void emit_weather_wide(const uint32_t *w, uint32_t n, int margin) {
    uint32_t o[4];
    const int x = s11(w[1]), y = s11(w[1] >> 16);
    if (n > 4u) return;
    for (int dx = -SCREEN_W; dx <= SCREEN_W; dx += 2 * SCREEN_W) {
        const int nx = x + dx;
        if (nx + 8 <= -margin || nx >= SCREEN_W + margin) continue;
        memcpy(o, w, n * 4u);
        o[1] = xy(nx, y);
        put(o, n);
    }
}

/* O HUD e copiado como esta. Excecao no widescreen: o escurecimento dos fades
 * e esticado para cobrir tambem as margens. E todo elemento sem textura da
 * altura da tela que encosta numa borda da tela 4:3: um retangulo so da tela
 * inteira, ou as 32 faixas verticais de 8x240 (subtrativas) que o jogo usa ao
 * voltar para o campo (medido no replay depois do "TIME UP"); a faixa da
 * ponta cobre a margem do seu lado. */
static void emit_hud(const uint32_t *w, uint32_t n, int margin) {
    const uint32_t cmd = w[0] >> 24, op = cmd >> 5;
    uint32_t o[12];
    if (margin > 0 && op == 3 && !(cmd & 4u) && ((cmd >> 3) & 3u) == 0u) {
        const int x = s11(w[1]), y = s11(w[1] >> 16);
        const int rw = (int)(w[2] & 0xFFFFu), rh = (int)(w[2] >> 16);
        const int left = x <= 0, right = x + rw >= SCREEN_W;
        if ((left || right) && y <= 8 && y + rh >= SCREEN_H - 8) {
            o[0] = w[0]; o[1] = xy(left ? x - margin : x, y);
            o[2] = ((uint32_t)(rw + (left ? margin : 0) + (right ? margin : 0)) & 0xFFFFu) |
                   ((uint32_t)rh << 16);
            put(o, 3);
            psx_mod_counter_add("iss.scene.fade_ext", 1);
            return;
        }
    }
    if (margin > 0 && op == 1 && !(cmd & 4u) && (cmd & 8u)) {
        const int gouraud = (cmd & 0x10u) != 0;
        int minx = 32767, maxx = -32768, miny = 32767, maxy = -32768;
        uint32_t k = 1;
        for (uint32_t i = 0; i < 4u; i++) {
            if (gouraud && i) k++;
            const int x = s11(w[k]), y = s11(w[k] >> 16);
            if (x < minx) minx = x;
            if (x > maxx) maxx = x;
            if (y < miny) miny = y;
            if (y > maxy) maxy = y;
            k++;
        }
        if ((minx <= 0 || maxx >= SCREEN_W) && miny <= 8 && maxy >= SCREEN_H - 8) {
            memcpy(o, w, n * 4u);
            k = 1;
            for (uint32_t i = 0; i < 4u; i++) {
                if (gouraud && i) k++;
                const int x = s11(w[k]), y = s11(w[k] >> 16);
                o[k] = xy(x <= 0 ? x - margin : (x >= SCREEN_W ? x + margin : x), y);
                k++;
            }
            put(o, n);
            return;
        }
    }
    put(w, n);
}

/* Disputa de penaltis: o fundo e a torcida se repetem nas margens; o cobrador e o
 * goleiro contam como sprites do mundo e os textos e placas, como HUD (2.5D). */
#define PK_TAKER_ROW 240u                   /* paletas do cobrador: linhas 240..243 */
static void emit_penalty(const uint32_t *w, uint32_t n, uint32_t e1, int margin, int track) {
    const uint32_t cmd = w[0] >> 24, op = cmd >> 5;
    const int tex = (op == 3u || op == 1u) && (cmd & 4u);
    const uint32_t clut = tex ? w[2] >> 16 : 0u, row = clut >> 6;
    Box b;
    if (op == 3u && tex && (row == 505u || ((cmd >> 3 & 3u) == 0u && w[1] == 0u && w[3] == (256u | (240u << 16))))) {
        const int boxed = hud_box(w, n, &b);
        for (int dx = -SCREEN_W; boxed && dx <= SCREEN_W; dx += 2 * SCREEN_W) {
            uint32_t o[4];
            if (margin <= 0 || n > 4u || b.x1 + dx <= -margin || b.x0 + dx >= SCREEN_W + margin) continue;
            memcpy(o, w, n * 4u);
            o[1] = xy(b.x0 + dx, b.y0);
            put(o, n);
        }
        put(w, n);
        return;
    }
    if (track && hud_box(w, n, &b)) {
        const int taker = tex && (clut & 63u) >= 16u && (clut & 63u) < 32u && row >= PK_TAKER_ROW && row < PK_TAKER_ROW + 4u;
        const int keeper = tex && row >= 488u && row <= 496u && b.y0 >= 40 && b.y1 <= 160;
        const int cy = (b.y0 + b.y1) / 2;
        if (taker || keeper) {
            s_group = taker ? 1 : 2;
            box_add(s_world, &s_nworld, b.x0, b.y0, b.x1, b.y1);
        } else if (cy < 26 || cy >= 190) box_add(s_hud, &s_nhud, b.x0, b.y0, b.x1, b.y1);
    }
    (void)e1;
    emit_hud(w, n, margin);
}

/* Cara ou coroa: placas (paletas na linha 511) e torcida com bandeiras (502/503) sao
 * quads por cima do cenario e se repetem com ele nas margens. O relogio do telao usa as
 * mesmas paletas, mas fica dentro do telao, que nao se repete. */
static int emit_toss_prop(const uint32_t *w, uint32_t n, int margin) {
    const uint32_t cmd = w[0] >> 24, row = n == 9u ? w[2] >> 22 : 0u;
    int x0 = 0x7FFF, x1 = -0x8000;
    /* sombra do teto sobre a torcida: linhas translucidas da largura da tela */
    if ((cmd & 0xFCu) == 0x60u && n == 3u && margin > 0 && s11(w[1]) <= 0 && (w[2] & 0x3FFu) >= SCREEN_W - 1u) {
        const uint32_t o[3] = { w[0], xy(-margin, s11(w[1] >> 16)),
                                (uint32_t)(SCREEN_W + 2 * margin) | (w[2] & 0xFFFF0000u) };
        put(o, 3);
        return 1;
    }
    if ((cmd & 0xFCu) != 0x2Cu || (row != 511u && row != 502u && row != 503u)) return 0;
    for (int k = 1; k < 9; k += 2) {
        const int x = s11(w[k]);
        if (x < x0) x0 = x;
        if (x > x1) x1 = x;
    }
    const int wy = (int)(int16_t)(w[1] >> 16) + rd16s(BG_BASE + BG_SCROLL_Y);
    if (x0 >= 24 && x1 <= 240 && wy >= 552 && wy < 696) margin = 0;
    for (int dx = -SCREEN_W; dx <= SCREEN_W; dx += SCREEN_W) {
        uint32_t o[9];
        if (dx && (margin <= 0 || x1 + dx <= -margin || x0 + dx >= SCREEN_W + margin)) continue;
        memcpy(o, w, sizeof o);
        for (int k = 1; k < 9; k += 2) o[k] = (w[k] & 0xFFFF0000u) | ((uint32_t)(s11(w[k]) + dx) & 0xFFFFu);
        put(o, 9);
    }
    return 1;
}

static int cmp_box_area(const void *a, const void *b) {
    const Box *p = (const Box *)a, *q = (const Box *)b;
    const int pa = (p->x1 - p->x0) * (p->y1 - p->y0), qa = (q->x1 - q->x0) * (q->y1 - q->y0);
    return qa - pa;
}

static void publish_uniforms(int in_match, int sn, int sd, int margin) {
    static const char *const kE[7] = { "u_e0", "u_e1", "u_e2", "u_e3", "u_e4", "u_e5", "u_e6" };
    static const char *const kH[4] = { "u_hud0", "u_hud1", "u_hud2", "u_hud3" };
    float e[28], ring[2] = { 0.0f, 0.0f };
    int n;
    /* circulos de jogador selecionado: centro de cada um (no maximo 2, P1/P2),
     * no formato dos pes; vao em u_native.y/.z (ver hd2d_common.glsl) */
    n = (in_match && g_iss_scene.hd2d) ? box_cluster(s_ring, s_nring, 1) : 0;
    for (int i = 0, k = 0; i < n && k < 2; i++) {
        const int cx = (s_ring[i].x0 + s_ring[i].x1) / 2 + 128, cy = (s_ring[i].y0 + s_ring[i].y1) / 2 + 16;
        if (cx < 0 || cx > 511 || cy < 0 || cy > 511) continue;
        ring[k++] = (float)(cx + 512 * cy);
    }
    psx_host_set_post_uniform("u_native", (float)(SCREEN_W + 2 * margin), ring[0], ring[1],
                              (float)sn / (float)sd);
    if (!g_iss_scene.hd2d) return;
    const int light = scene_light();
    psx_host_set_post_uniform("u_scene", in_match ? 1.0f : 0.0f, (float)light,
                              (float)g_iss_scene.hd2d_strength * 0.01f, 0.0f);
    memset(e, 0, sizeof e);
    /* uma caixa por objeto: junta as pecas de cada entrada da ordering table
     * (dois jogadores na mesma entrada so se juntam se as pecas se tocam) */
    n = 0;
    if (in_match) {
        for (int a = 0; a < s_nworld;) {
            int b = a;
            while (b < s_nworld && s_world[b].g == s_world[a].g) b++;
            const int m = box_cluster(s_world + a, b - a, 3);
            memmove(s_world + n, s_world + a, (size_t)m * sizeof(Box));
            n += m;
            a = b;
        }
    }
    /* fora os grupos minimos (bola, marcadores): a sombra deles ja e do jogo.
     * O limite acompanha o zoom (no 2x um jogador parado de frente tem ~5 px). */
    const int min_w = 6 * sn / sd, min_h = 10 * sn / sd;
    for (int i = 0; i < n; i++)
        if (s_world[i].x1 - s_world[i].x0 < min_w || s_world[i].y1 - s_world[i].y0 < min_h) s_world[i--] = s_world[--n];
    /* fora da tela nao projeta nada visivel: nao ocupa vaga */
    for (int i = 0; i < n; i++)
        if (s_world[i].x1 < -margin - 16 || s_world[i].x0 > SCREEN_W + margin + 16 ||
            s_world[i].y1 < -16 || s_world[i].y0 > SCREEN_H + 16) s_world[i--] = s_world[--n];
    qsort(s_world, (size_t)n, sizeof(Box), cmp_box_area);
    /* os maiores primeiro (traves, jogadores proximos); cabe 27 */
    for (int i = 0, k = 0; i < n && k < 27; i++) {
        const Box *b = &s_world[i];
        const int fx = (b->x0 + b->x1) / 2 + 128, fy = b->y1 + 16;
        int hw = (b->x1 - b->x0 + 3) / 4;
        if (fx < 0 || fx > 511 || fy < 0 || fy > 511) continue;
        if (hw > 31) hw = 31;
        e[k++] = (float)(fx + 512 * fy + 262144 * hw);
    }
    e[27] = (float)light;                    /* lido pelo passo de sombras */
    for (int i = 0; i < 7; i++)
        psx_host_set_post_uniform(kE[i], e[i * 4], e[i * 4 + 1], e[i * 4 + 2], e[i * 4 + 3]);
    n = in_match ? box_cluster(s_hud, s_nhud, 12) : 0;
    qsort(s_hud, (size_t)n, sizeof(Box), cmp_box_area);
    for (int i = 0; i < 4; i++) {
        if (i < n) psx_host_set_post_uniform(kH[i], (float)s_hud[i].x0 - 6.0f, (float)s_hud[i].y0 - 6.0f,
                                             (float)s_hud[i].x1 + 6.0f, (float)s_hud[i].y1 + 6.0f);
        else psx_host_set_post_uniform(kH[i], 0.0f, 0.0f, 0.0f, 0.0f);
    }
}

/* Estamos numa partida? O campo e o unico cenario grande que rola. Durante os
 * fades o jogo desliga a marca "cenario ativo" mas continua desenhando o
 * campo, entao tambem vale "o campo estava na lista ha poucos quadros".
 * "Poucos quadros" conta vblanks, nao chamadas de DrawOTag: ao sair da partida
 * (fim de jogo, intervalo) o jogo apaga a tela e passa segundos carregando sem
 * chamar DrawOTag. Contando so chamadas, a folga congelava, a partida
 * "continuava" e o widescreen seguia mostrando nas margens o ultimo quadro do
 * campo ao lado do centro ja preto (medido saindo do "TIME UP": ~3 s). */
static uint32_t s_calls, s_bg_call;
static uint32_t s_vblanks, s_bg_vblank;
#define IN_MATCH_HOLD_VBLANKS 8u
void iss_scene_vblank_tick(void) { s_vblanks++; }
int iss_scene_in_match(void) {
    if (rd16(BG_BASE + BG_MAP_W) * rd16(BG_BASE + BG_MAP_H) < 8u || !rd32(BG_BASE + BG_MAP)) return 0;
    if (rd16(BG_BASE + BG_ENABLED) != 0) return 1;
    return s_bg_call && s_calls - s_bg_call <= 6u && s_vblanks - s_bg_vblank <= IN_MATCH_HOLD_VBLANKS;
}

/* Outras duas cenas de estadio usam os mesmos efeitos (widescreen, 2.5D, CRT), sem a
 * camera afastada e sem esconder o HUD:
 *   - cara ou coroa: a mesma camada de cenario do campo, com um mapa de 2x3 blocos
 *     (512x768), mais larga do que a tela;
 *   - disputa de penaltis: nao usa a camada. O fundo e um sprite de 256x240 em 8 bpp e
 *     logo depois vem a faixa da torcida, 256x40 (paleta na linha 505). Os dois se
 *     repetem sem emenda a cada 256 pixels, entao as margens mostram a repeticao. */
static uint32_t s_pk_vblank;
static int      s_pk_seen;
#define PK_CROWD_ROW 505u
static int toss_scene(void) {
    return toss_map(BG_BASE) && rd32(BG_BASE + BG_MAP) &&
           (rd16(BG_BASE + BG_ENABLED) != 0 ||
            (s_bg_call && s_calls - s_bg_call <= 6u && s_vblanks - s_bg_vblank <= IN_MATCH_HOLD_VBLANKS));
}
int iss_scene_kind(void) {
    if (iss_scene_in_match()) return ISS_SCENE_MATCH;
    if (toss_scene()) return ISS_SCENE_TOSS;
    if (s_pk_seen && s_vblanks - s_pk_vblank <= IN_MATCH_HOLD_VBLANKS) return ISS_SCENE_PENALTY;
    return ISS_SCENE_NONE;
}
static int is_pk_back(const uint32_t *w) {
    return (w[0] >> 24) == 0x64u && w[1] == 0u && w[3] == (256u | (240u << 16));
}
static int is_pk_crowd(const uint32_t *w) {
    return (w[0] >> 24) == 0x64u && w[1] == 0u && w[3] == (256u | (40u << 16)) && (w[2] >> 22) == PK_CROWD_ROW;
}
/* A lista e a dos penaltis? Os dois sprites do fundo sao os primeiros. */
static int pk_list(uint32_t addr) {
    int back = 0;
    for (int guard = 0, full = 0; guard < 4000 && full < 16; guard++) {
        const uint32_t tag = rd32(addr), n = tag >> 24, next = tag & 0x00FFFFFFu;
        if (n) full++;
        for (uint32_t k = 0; k + 4u <= n && k < 8u; k++) {
            uint32_t w[4];
            if ((rd32(addr + 4u + 4u * k) >> 24) != 0x64u) continue;
            for (uint32_t i = 0; i < 4u; i++) w[i] = rd32(addr + 4u + 4u * (k + i));
            if (is_pk_back(w)) back = 1;
            else if (back && is_pk_crowd(w)) return 1;
        }
        if (next == 0x00FFFFFFu) break;
        addr = 0x80000000u | next;
    }
    return 0;
}

static uint32_t s_dbg_base, s_dbg_len;
static View s_dbg_view;
/* Depuracao: "freeze" repete a ultima lista da partida em todo quadro (a
 * imagem fica parada enquanto o jogo segue), "thaw" volta ao normal. Serve para
 * capturar imagem e VRAM do mesmo quadro. Pedido pelo servidor de debug. */
static volatile int s_freeze_req;
static int s_frozen;
/* Depuracao: "zoom N" forca a distancia (0 = original, -1 volta a opcao);
 * "cap" guarda os comandos do mundo do proximo quadro, como o jogo os mandou
 * (palavra 0xE1xxxxxx em vigor + comando); "get K" devolve palavras a partir de K. */
static volatile int s_zoom_override = -1, s_cap_req, s_cap_all;
static uint32_t s_bail_word, s_bail_left;   /* ultimo comando que fez desistir */
#define CAP_WORDS 32768u
static uint32_t s_cap[CAP_WORDS], s_ncap;
static void cap_put_tag(uint32_t tag, uint32_t e1, const uint32_t *w, uint32_t n) {
    if (s_ncap + n + 2u > CAP_WORDS) return;
    s_cap[s_ncap++] = tag | n;
    s_cap[s_ncap++] = e1;
    memcpy(s_cap + s_ncap, w, n * 4u);
    s_ncap += n;
}
static void cap_put(uint32_t e1, const uint32_t *w, uint32_t n) {
    if (s_ncap + n + 2u > CAP_WORDS) return;
    s_cap[s_ncap++] = 0xC0DE0000u | n;
    s_cap[s_ncap++] = e1;
    memcpy(s_cap + s_ncap, w, n * 4u);
    s_ncap += n;
}
static int iss_scene_cmd(const char *args, char *reply, int cap) {
    if (args && !strcmp(args, "bail"))
        return snprintf(reply, (size_t)cap, "%08X left=%u", s_bail_word, s_bail_left) > 0;
    if (args && !strncmp(args, "zoom ", 5)) s_zoom_override = atoi(args + 5);
    if (args && !strcmp(args, "cap")) { s_ncap = 0; s_cap_req = 1; }
    if (args && !strcmp(args, "capall")) { s_ncap = 0; s_cap_req = 2; s_cap_all = 1; }
    if (args && !strncmp(args, "get ", 4)) {
        uint32_t k = (uint32_t)atoi(args + 4);
        int o = snprintf(reply, (size_t)cap, "%u:", s_ncap);
        for (; k < s_ncap && o + 10 < cap; k++) o += snprintf(reply + o, (size_t)(cap - o), "%08X", s_cap[k]);
        return 1;
    }
    if (args && !strcmp(args, "freeze")) s_freeze_req = 1;
    else if (args && !strcmp(args, "thaw")) s_freeze_req = 0;
    return snprintf(reply, (size_t)cap,
        "{\"base\":%u,\"words\":%u,\"sn\":%d,\"sd\":%d,\"ox\":%d,\"oy\":%d,\"scx\":%d,\"scy\":%d,"
        "\"match_time\":%d,\"light\":%d,\"hide_hud\":%d}",
        s_dbg_base, s_dbg_len, s_dbg_view.sn, s_dbg_view.sd, s_dbg_view.ox, s_dbg_view.oy,
        s_dbg_view.scx, s_dbg_view.scy, (int)(int16_t)psx_mod_read_half(MATCH_TIME_IDX),
        scene_light(), g_iss_scene.hd2d_hide_hud) > 0;
}

static int bg_layer_of(uint32_t addr) {
    if (addr < BG_BASE || addr >= BG_BASE + BG_STRIDE * BG_LAYERS) return -1;
    return (int)((addr - BG_BASE) / BG_STRIDE);
}

static int iss_draw_otag(struct CPUState *cpu) {
    static const int kSN[4] = { 1, 3, 5, 1 }, kSD[4] = { 1, 4, 8, 2 };
    const IssSceneConfig cfg = g_iss_scene;
    const int zsel = s_zoom_override >= 0 ? s_zoom_override : cfg.zoom;
    int zoom = zsel < 0 || zsel > 3 ? 0 : zsel;
    int margin = 0, kind, hud = 0, bg_done[BG_LAYERS] = { 0, 0, 0 };
    uint32_t addr, e1 = 0xE1000000u, guard = 0;
    View view;
    int capturing = 0;

    if (s_cap_req && iss_scene_in_match()) { capturing = 1; s_cap_req--; }
    int hide_mask = (cfg.hd2d && cfg.hd2d_hide_hud ? 3 : 0) | (cfg.hud_hide & 3);
    if (!zoom && !cfg.wide && !cfg.hd2d && !hide_mask && !capturing) return 0;
    s_calls++;
    if (s_freeze_req && s_frozen && s_dbg_base) {
        if (!iss_scene_kind()) return 0;
        (void)psx_mod_set_host_gpu_draw_range(0, s_dbg_base, s_dbg_len * 4u);
        cpu->gpr[4] = s_dbg_base;
        return 0;
    }
    s_frozen = 0;
    if (!iss_scene_in_match() && !toss_scene() && pk_list(cpu->gpr[4])) { s_pk_seen = 1; s_pk_vblank = s_vblanks; }
    kind = iss_scene_kind();
    const int pk = kind == ISS_SCENE_PENALTY;
    int pk_back = 0;
    if (kind != ISS_SCENE_MATCH) zoom = hide_mask = 0;
    if (cfg.wide && kind) margin = psx_mod_widescreen_view_x_margin();
    if (margin < 0) margin = 0;
    if (margin > 200) margin = 200;
    s_nworld = s_nhud = s_nring = 0;
    s_group = 0;
    if (!kind) { psx_mod_counter_add("iss.scene.not_match", 1); publish_uniforms(0, 1, 1, 0); return 0; }
    iss_scene_alloc();
    if (!s_arena || !s_out) return 0;

    const int sn = kSN[zoom], sd = kSD[zoom];
    view_for_layer(&view, BG_BASE, sn, sd, margin);
    s_flip ^= 1;
    s_base = s_arena + (s_flip ? ARENA_WORDS * 4u : 0u);
    s_len = 0; s_overflow = 0;
    node_begin();

    addr = cpu->gpr[4];
    while (guard++ < 20000u) {
        const uint32_t tag = rd32(addr);
        const uint32_t n = tag >> 24, next = tag & 0x00FFFFFFu;
        const int layer = pk ? -1 : bg_layer_of(addr);
        if (layer >= 0 && addr >= BG_BASE + BG_STRIDE * (uint32_t)layer + BG_PRIMS) {
            if (!bg_done[layer]) {
                bg_done[layer] = 1;
                if (layer == 0) { s_bg_call = s_calls; s_bg_vblank = s_vblanks; }
                emit_bg(BG_BASE + BG_STRIDE * (uint32_t)layer, sn, sd, margin, e1);
            }
        } else if (n) {
            uint32_t w[64], i = 0;
            if (n > 64u) { psx_mod_counter_add("iss.scene.bail_node", 1); return 0; }
            for (uint32_t k = 0; k < n; k++) w[k] = rd32(addr + 4u + 4u * k);
            while (i < n) {
                const uint32_t cmd = w[i] >> 24, len = gp0_len(cmd);
                if (!len || i + len > n) {
                    s_bail_word = w[i]; s_bail_left = n - i;
                    psx_mod_counter_add("iss.scene.bail_cmd", 1); return 0;
                }
                if (cmd == 0xE1u) e1 = w[i];
                /* Como no PS1, um poligono texturizado tambem troca a pagina de
                 * textura corrente (bits 0-8 e 11 do E1): os retangulos que vem
                 * depois sem E1 proprio usam a pagina do poligono. Sem isso ~12%
                 * das pecas dos jogadores saiam de outra pagina (pixels soltos). */
                if ((cmd >> 5) == 1u && (cmd & 4u))
                    e1 = (e1 & ~0x9FFu) | ((w[i + ((cmd & 0x10u) ? 5u : 4u)] >> 16) & 0x9FFu);
                if (pk) {
                    if (is_pk_back(w + i) && len == 4u) pk_back = 1;
                    if (cmd >= 0x20u && cmd < 0x80u) emit_penalty(w + i, len, e1, margin, cfg.hd2d);
                    else put(w + i, len);
                    i += len;
                    continue;
                }
                if (kind == ISS_SCENE_TOSS && emit_toss_prop(w + i, len, margin)) { i += len; continue; }
                if (!hud && bg_done[0] && cmd >= 0x20u && cmd < 0x80u && hud_starts(w + i, e1)) {
                    hud = 1;
                }
                if (hud || cmd < 0x20u || cmd >= 0x80u || !bg_done[0]) {
                    if (capturing && s_cap_all && cmd >= 0x20u && cmd < 0x80u)
                        cap_put_tag(hud ? 0xC0DF0000u : (s_cap_req ? 0xC0E00000u : 0xC0E10000u), e1, w + i, len);
                    if (hud && hide_mask && cmd >= 0x20u && cmd < 0x80u &&
                        hud_hidden(w + i, len, e1, hide_mask)) {
                        psx_mod_counter_add("iss.scene.hud_hidden", 1);
                        i += len;
                        continue;
                    }
                    if (hud && cmd == 0x75u && (e1 & 0x1Fu) == 7u) {   /* chuva / neve */
                        put(w + i, len);
                        if (margin > 0) emit_weather_wide(w + i, len, margin);
                        i += len;
                        continue;
                    }
                    if (hud && cfg.hd2d) track_hud(w + i, len);
                    if (hud || !bg_done[0]) emit_hud(w + i, len, margin);
                    else put(w + i, len);
                } else {
                    if (capturing) cap_put(e1, w + i, len);
                    emit_world(w + i, len, &view, e1, cfg.hd2d);
                }
                i += len;
            }
        }
        if (!n) s_group++;                   /* no vazio: proxima entrada da ordering table */
        if (next == 0x00FFFFFFu) break;
        addr = 0x80000000u | next;
    }
    node_end();
    if (s_overflow) { psx_mod_counter_add("iss.scene.bail_overflow", 1); return 0; }
    /* O jogo entrega uma segunda lista por quadro, sem o campo (e nela que vao
     * os escurecimentos de tela cheia). So interessa ao widescreen, para os
     * fades cobrirem tambem as margens; nos outros casos passa direto. */
    const int main_list = bg_done[0] || pk_back;
    if (!main_list && !margin) return 0;
    s_out[s_len++] = 0x00FFFFFFu;
    if (!psx_mod_write_gpu_draw_memory(s_base, s_out, s_len * 4u)) return 0;
    (void)psx_mod_set_host_gpu_draw_range(main_list ? 0u : 1u, s_base, s_len * 4u);
    if (main_list) {
        publish_uniforms(1, sn, sd, margin);
        s_dbg_base = s_base; s_dbg_len = s_len; s_dbg_view = view;
        if (s_freeze_req) s_frozen = 1;
    }
    cpu->gpr[4] = s_base;
    return 0;                                /* a DrawOTag original desenha a nova lista */
}

/* Testes "esta na tela original?" do jogo. Cada um e "(p + off) & 0xFFFF < lim"
 * sobre a posicao na tela original (256x240); com a visao maior eles cortam o
 * que a camera afastada / o widescreen mostram:
 *   - desenho (0x8001A95C..): pedaco de sprite fora nao e desenhado;
 *   - objetos (0x8004A6E8 e os lacos em 0x8004A764 e 0x8004A840, que rodam a
 *     cada quadro da partida): fora, o jogo marca o objeto (+0x28) e nao gera
 *     o quadro da animacao; o jogador aparece numa pose fixa;
 *   - 0x80027924: copia do teste de objetos usada fora da partida.
 * A janela vira a da visao atual mais a folga original de cada teste. So os
 * imediatos mudam (em 0x8004A7B4/8F8 o "addu a2,v0,zero" vira "addiu a2,v0,off"
 * para o y ganhar deslocamento); cada grupo so e tocado se todas as instrucoes
 * forem as originais ou as nossas. Sem zoom nem widescreen volta ao original. */
typedef struct { uint32_t addr, stock, base; } CullSite;
typedef struct {
    CullSite off, lim;        /* off pode ter addr 0: teste sem deslocamento */
    int axis;                 /* 0 = x, 1 = y */
    int lo, hi;               /* janela original: p em [lo, hi) */
} CullTest;
static const CullTest kCull[] = {
    /* desenho de pedaco de sprite */
    { { 0x8001A95Cu, 0x24420010u, 0x24420000u }, { 0x8001A964u, 0x2C420111u, 0x2C420000u }, 0, -16, 257 },
    { { 0x8001A978u, 0x24420010u, 0x24420000u }, { 0x8001A980u, 0x2C420101u, 0x2C420000u }, 1, -16, 241 },
    /* objetos fora da partida */
    { { 0x80027930u, 0x24420020u, 0x24420000u }, { 0x80027938u, 0x2C420140u, 0x2C420000u }, 0, -32, 288 },
    { { 0x8002794Cu, 0x24420020u, 0x24420000u }, { 0x80027954u, 0x2C420140u, 0x2C420000u }, 1, -32, 288 },
    /* jogadores (laco 0x8004A56C) e traves (0x8004A608): x e y dividiam o
     * limite em a3; o de x fica no "ori a3" e o y ganha um sltiu proprio */
    { { 0x8004A5B4u, 0x24830020u, 0x24830000u }, { 0x8004A580u, 0x34070140u, 0x34070000u }, 0, -32, 288 },
    { { 0x8004A5ACu, 0x24460020u, 0x24460000u }, { 0x8004A5D4u, 0x0047102Bu, 0x2C420000u }, 1, -32, 288 },
    { { 0x8004A650u, 0x24830020u, 0x24830000u }, { 0x8004A61Cu, 0x34070140u, 0x34070000u }, 0, -32, 288 },
    { { 0x8004A648u, 0x24460020u, 0x24460000u }, { 0x8004A670u, 0x0047102Bu, 0x2C420000u }, 1, -32, 288 },
    /* 3 objetos (0x8004A6E8): so x, o y nao tem onde por deslocamento */
    { { 0x8004A718u, 0x24A30040u, 0x24A30000u }, { 0x8004A724u, 0x2C630180u, 0x2C630000u }, 0, -64, 320 },
    /* laco 0x8004A764 */
    { { 0x8004A7ECu, 0x24430020u, 0x24430000u }, { 0x8004A774u, 0x340B0140u, 0x340B0000u }, 0, -32, 288 },
    { { 0x8004A7B4u, 0x00403021u, 0x24460000u }, { 0x8004A804u, 0x2C420140u, 0x2C420000u }, 1, 0, 320 },
    /* laco 0x8004A840 */
    { { 0x8004A930u, 0x24430020u, 0x24430000u }, { 0x8004A8B8u, 0x340B0140u, 0x340B0000u }, 0, -32, 288 },
    { { 0x8004A8F8u, 0x00403021u, 0x24460000u }, { 0x8004A948u, 0x2C420140u, 0x2C420000u }, 1, 0, 320 },
};
/* grupos que so podem ser trocados juntos (indices em kCull) */
static const int kCullGroup[][2] = { { 0, 2 }, { 2, 4 }, { 4, 6 }, { 6, 8 }, { 8, 9 }, { 9, 11 }, { 11, 13 } };

static int site_ours(const CullSite *s, uint32_t word) {
    return word == s->stock || (word & 0xFFFF0000u) == s->base;
}
static uint32_t site_word(const CullSite *s, int imm, int stock) {
    return stock ? s->stock : (s->base | ((uint32_t)imm & 0xFFFFu));
}

static int s_last_margin;
/* Janela visivel em pixels da tela original, no pior caso: a visao e centrada
 * na do jogo mas presa ao mapa, entao pode andar ate encostar uma borda. */
static void view_bounds(int *lx, int *rx, int *ly, int *ry) {
    static const int kSN[4] = { 1, 3, 5, 1 }, kSD[4] = { 1, 4, 8, 2 };
    const int kind = iss_scene_kind();
    /* cara ou coroa e penaltis nao tem camera afastada: com a faixa de profundidade dela
     * espremida, o numero do cobrador ia para tras da camisa */
    const int still = kind == ISS_SCENE_TOSS || kind == ISS_SCENE_PENALTY;
    const int z = still || g_iss_scene.zoom < 0 || g_iss_scene.zoom > 3 ? 0 : g_iss_scene.zoom;
    int margin = 0;
    if (g_iss_scene.wide) {
        margin = kind ? psx_mod_widescreen_view_x_margin() : 0;
        if (margin <= 0) margin = s_last_margin;    /* fora da partida mantem a ultima */
        if (margin > 200) margin = 200;
        s_last_margin = margin;
    }
    const int hw = cdiv((SCREEN_W / 2 + margin) * kSD[z], kSN[z]);
    const int hh = cdiv((SCREEN_H / 2) * kSD[z], kSN[z]);
    *lx = 2 * hw > SCREEN_W ? SCREEN_W - 2 * hw : 0;
    *rx = 2 * hw > SCREEN_W ? 2 * hw : SCREEN_W;
    *ly = 2 * hh > SCREEN_H ? SCREEN_H - 2 * hh : 0;
    *ry = 2 * hh > SCREEN_H ? 2 * hh : SCREEN_H;
}

/* Profundidade dos sprites. O montador (0x8001A540) escolhe a entrada da
 * ordering table com 0x8001B850(y): a tabela tem 384 entradas, o campo usa a 0,
 * placar e textos 353..368, e um y fora de 0..383 vai para a 383, junto com o
 * placar. Com a visao maior, jogador acima do topo da tela original (y < 0)
 * caia ali: era desenhado como HUD, sem escala, fora da tela, e sumia. Aqui o y
 * da janela visivel e espremido em 1..352 mantendo a ordem. So para objetos do
 * mundo desenhados pelo montador (o radar e o relogio tambem passam por ele, com
 * profundidade fixa de HUD); sem zoom nem widescreen nada muda. */
#define DEPTH_FN      0x8001B850u
#define DEPTH_FROM    0x8001A5FCu   /* retorno da chamada no montador */
#define WORLD_OBJ_LO  0x801C7F08u   /* jogadores, traves e objetos do campo...  */
#define WORLD_OBJ_HI  0x801CACF8u   /* ...daqui em diante: radar, relogio (HUD) */
static int s_dep_lo, s_dep_hi;      /* janela de y; lo == hi: desligado */
static int iss_depth(struct CPUState *cpu) {
    const int lo = s_dep_lo, hi = s_dep_hi;
    if (lo >= hi || cpu->gpr[31] != DEPTH_FROM) return 0;
    /* no montador s0 e o objeto; o HUD usa as entradas altas de proposito */
    if (cpu->gpr[16] < WORLD_OBJ_LO || cpu->gpr[16] >= WORLD_OBJ_HI) return 0;
    int y = (int16_t)(cpu->gpr[4] & 0xFFFFu);
    y = clampi(y, lo, hi - 1);
    cpu->gpr[4] = (uint32_t)(1 + (y - lo) * 352 / (hi - lo));
    return 0;                        /* a funcao original segue com o y ja na faixa */
}

/* Saida de campo na substituicao. Aqui o jogo usa a marca "fora da tela"
 * (+0x28) como regra, nao so para poupar animacao: a partida (parada no estado
 * 14) so volta quando ela aparece nos que estao saindo:
 *   - 0x80085D54: jogador substituido. Fora da tela, some e o jogo limpa o bit
 *     0x8000 de 0x8017FE0C e devolve o estado anterior a 0x80180688;
 *   - 0x800349E4: ultimo passo de quem mostra a placa. Fora da tela, some e o
 *     jogo limpa o bit 1 de 0x8017FE0C.
 * Os dois param logo depois da borda da tela original. Com a janela alargada
 * continuavam "na tela" e a partida nunca voltava. So nestas rotinas a marca
 * volta a valer pela janela original (as mesmas folgas dos testes do jogo). */
#define SUB_PLAYER_FN    0x80085D54u
#define SUB_OFFICIAL_FN  0x800349E4u
#define OBJ_X            0x1Au
#define OBJ_Y            0x1Eu
#define OBJ_OFFSCREEN    0x28u
static void mark_off_original_screen(uint32_t obj, int x0, int x1, int y0, int y1) {
    if (!g_iss_scene.zoom && !g_iss_scene.wide) return;
    const int x = rd16s(obj + OBJ_X), y = rd16s(obj + OBJ_Y);
    if ((x < x0 || x >= x1 || y < y0 || y >= y1) && !rd16(obj + OBJ_OFFSCREEN))
        psx_mod_write_half(obj + OBJ_OFFSCREEN, 1);
}
static int iss_sub_player_leaving(struct CPUState *cpu) {
    mark_off_original_screen(cpu->gpr[4], -32, 288, -32, 288);
    return 0;                        /* a rotina original segue */
}
static int iss_sub_official_leaving(struct CPUState *cpu) {
    mark_off_original_screen(cpu->gpr[4], -64, 320, 0, 320);
    return 0;
}

void iss_scene_widen_cull(void) {
    int lx, rx, ly, ry;
    if (!psx_mod_game_started()) return;
    const int stock = !g_iss_scene.zoom && !g_iss_scene.wide;
    view_bounds(&lx, &rx, &ly, &ry);
    /* mesma folga do teste dos jogadores (y em [-32, 288) na tela original) */
    if (stock || (ly - 32 >= 0 && ry + 48 <= 353)) { s_dep_lo = s_dep_hi = 0; }
    else { s_dep_lo = ly - 32; s_dep_hi = ry + 48; }
    for (size_t g = 0; g < sizeof kCullGroup / sizeof kCullGroup[0]; g++) {
        int ok = 1;
        for (int i = kCullGroup[g][0]; i < kCullGroup[g][1]; i++)
            if (!site_ours(&kCull[i].off, psx_mod_read_word(kCull[i].off.addr)) ||
                !site_ours(&kCull[i].lim, psx_mod_read_word(kCull[i].lim.addr))) ok = 0;
        if (!ok) continue;
        for (int i = kCullGroup[g][0]; i < kCullGroup[g][1]; i++) {
            const CullTest *t = &kCull[i];
            const int vlo = t->axis ? ly : lx, vhi = t->axis ? ry : rx;
            const int scr = t->axis ? SCREEN_H : SCREEN_W;
            /* folgas originais aplicadas a janela da visao */
            int lo = vlo + t->lo, hi = vhi + (t->hi - scr);
            if (hi - lo > 0x7FFF) hi = lo + 0x7FFF;
            const uint32_t off = site_word(&t->off, -lo, stock), lim = site_word(&t->lim, hi - lo, stock);
            if (psx_mod_read_word(t->off.addr) != off) psx_mod_write_code_word(t->off.addr, off);
            if (psx_mod_read_word(t->lim.addr) != lim) psx_mod_write_code_word(t->lim.addr, lim);
        }
    }
}

PSX_MOD_CONSTRUCTOR(iss_register_scene) {
    (void)psx_mod_register_command("iss.scene", iss_scene_cmd);
    static const uint32_t kGuard[2] = { 0x3C028016u, 0x9042BB32u };
    (void)func_override_add_guarded("iss.scene:draw-otag", DRAWOTAG_FN, iss_draw_otag, kGuard, 2, 0);
    static const uint32_t kDepthGuard[2] = { 0x3082FFFFu, 0x2C420180u };
    (void)func_override_add_guarded("iss.scene:depth", DEPTH_FN, iss_depth, kDepthGuard, 2, 0);
    static const uint32_t kSubPlayerGuard[4] = { 0x27BDFFE8u, 0xAFB00010u, 0x00808021u, 0xAFBF0014u };
    (void)func_override_add_guarded("iss.scene:sub-player", SUB_PLAYER_FN, iss_sub_player_leaving, kSubPlayerGuard, 4, 0);
    static const uint32_t kSubOfficialGuard[4] = { 0x27BDFFE8u, 0xAFBF0010u, 0x84820028u, 0x3C03801Du };
    (void)func_override_add_guarded("iss.scene:sub-official", SUB_OFFICIAL_FN, iss_sub_official_leaving, kSubOfficialGuard, 4, 0);
}
