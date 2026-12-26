/*
 * ISS Deluxe - HUD personalizado (plugin iss.hud).
 *
 * Desenha um placar/HUD montado pelo jogador (editor na aba HUD do ModKit) na
 * camada de HUD do renderizador (psx_host_set_hud_draw_cb). Essa camada roda
 * depois que a imagem do jogo ja passou pela cadeia de pos-processamento
 * (2.5D, filtros CRT etc.), entao o HUD fica por cima de todos os efeitos.
 *
 * Dados da partida (SLES-00511, medidos com o servidor de debug):
 *   0x801C7BBC / 0x801C7C54  registros dos dois times (0x98 bytes cada):
 *                            +0 id da selecao (ordem da tabela de vozes:
 *                            ITA, HOL, ENG...), +2 gols
 *   0x801C7BC0 bit 15        o time B aparece a esquerda no placar original
 *   0x8017FC64               segundos que faltam (relogio "M:SS", 0x8002E078)
 *   0x8002D80C               desenha o placar original; o HUD aparece quando o
 *                            jogo chama essa funcao (nao aparece em replays,
 *                            menus e telas de carga)
 *
 * Layout: <pasta do exe>/hud/layout.json, recarregado quando o arquivo muda.
 * Sem ele vale o layout embutido (mods/src/hud/layout_padrao.json).
 * Formato: ver mods/README.md, secao "HUD personalizado".
 *
 * Fios: o estado da partida e lido no vblank (thread principal); o layout e
 * carregado ali e entregue ao desenho, que roda na thread do contexto GL e e
 * o unico dono dos objetos GL.
 */
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>

#ifdef _WIN32
#include <windows.h>
#elif defined(__APPLE__)
#include <unistd.h>
#include <mach-o/dyld.h>
#else
#include <unistd.h>
#endif

#include "psx_sdl.h"
#if defined(PSX_SDL3)
#include <SDL3/SDL_opengl.h>
#else
#include <SDL_opengl.h>
#endif

#include "cpu_state.h"
#include "func_override.h"
#include "host_overlay.h"
#include "mod_plugins.h"

#include "iss_mods.h"

#ifndef APIENTRY
#define APIENTRY
#endif

#define PKG_HUD "iss.hud-personalizada"

/* ---- enderecos do jogo ---------------------------------------------------- */
#define TEAM_A        0x801C7BBCu
#define TEAM_B        0x801C7C54u
#define TEAM_SWAP     0x801C7BC0u
#define CLOCK_SECS    0x8017FC64u
#define SCORE_DRAW_FN 0x8002D80Cu
#define NTEAMS        42

static const char *const kTeamCode[NTEAMS] = {
    "ITA", "HOL", "ING", "NOR", "ESP", "IRL", "POR", "DIN", "ALE", "FRA", "BEL", "SUE",
    "ROM", "BUL", "RUS", "SUI", "GRE", "CRO", "AUT", "GAL", "ESC", "IRN", "TCH", "POL",
    "JAP", "COR", "TUR", "NIG", "CAM", "MAR", "BRA", "ARG", "COL", "MEX", "EUA", "URU",
    "WSS", "ESA", "ESB", "ASS", "AFS", "SAS",
};
static const char *const kTeamName[NTEAMS] = {
    "Itália", "Holanda", "Inglaterra", "Noruega", "Espanha", "Irlanda", "Portugal", "Dinamarca",
    "Alemanha", "França", "Bélgica", "Suécia", "Romênia", "Bulgária", "Rússia", "Suíça",
    "Grécia", "Croácia", "Áustria", "País de Gales", "Escócia", "Irlanda do Norte", "Rep. Tcheca",
    "Polônia", "Japão", "Coreia do Sul", "Turquia", "Nigéria", "Camarões", "Marrocos", "Brasil",
    "Argentina", "Colômbia", "México", "EUA", "Uruguai", "Combinado WSS", "Combinado ESA",
    "Combinado ESB", "Combinado ASS", "Combinado AFS", "Combinado SAS",
};

unsigned char *iss_hud_decode_png(const unsigned char *data, size_t size, int *w, int *h);

/* ==== JSON minimo ========================================================== */
enum { J_NULL, J_BOOL, J_NUM, J_STR, J_ARR, J_OBJ };
typedef struct JNode {
    int type;
    double num;
    char *str;           /* J_STR */
    char *key;           /* chave quando filho de objeto */
    struct JNode *child, *next;
} JNode;

typedef struct { const char *p, *end; int depth; } JParser;

static void jfree(JNode *n) {
    while (n) {
        JNode *nx = n->next;
        jfree(n->child);
        free(n->str);
        free(n->key);
        free(n);
        n = nx;
    }
}
static void jws(JParser *ps) {
    while (ps->p < ps->end && (*ps->p == ' ' || *ps->p == '\t' || *ps->p == '\n' || *ps->p == '\r')) ps->p++;
}
static int utf8_put(char *o, unsigned cp) {
    if (cp < 0x80) { o[0] = (char)cp; return 1; }
    if (cp < 0x800) { o[0] = (char)(0xC0 | (cp >> 6)); o[1] = (char)(0x80 | (cp & 0x3F)); return 2; }
    if (cp < 0x10000) {
        o[0] = (char)(0xE0 | (cp >> 12)); o[1] = (char)(0x80 | ((cp >> 6) & 0x3F));
        o[2] = (char)(0x80 | (cp & 0x3F)); return 3;
    }
    o[0] = (char)(0xF0 | (cp >> 18)); o[1] = (char)(0x80 | ((cp >> 12) & 0x3F));
    o[2] = (char)(0x80 | ((cp >> 6) & 0x3F)); o[3] = (char)(0x80 | (cp & 0x3F)); return 4;
}
static int hex4(const char *s, unsigned *v) {
    *v = 0;
    for (int i = 0; i < 4; i++) {
        char c = s[i];
        *v <<= 4;
        if (c >= '0' && c <= '9') *v |= (unsigned)(c - '0');
        else if (c >= 'a' && c <= 'f') *v |= (unsigned)(c - 'a' + 10);
        else if (c >= 'A' && c <= 'F') *v |= (unsigned)(c - 'A' + 10);
        else return 0;
    }
    return 1;
}
static char *jstring(JParser *ps) {
    if (ps->p >= ps->end || *ps->p != '"') return NULL;
    ps->p++;
    const char *s = ps->p;
    size_t cap = 16;
    while (s < ps->end && *s != '"') { if (*s == '\\') s++; s++; cap++; }
    char *out = (char *)malloc(cap + 8), *o = out;
    if (!out) return NULL;
    while (ps->p < ps->end && *ps->p != '"') {
        char c = *ps->p++;
        if (c != '\\') { *o++ = c; continue; }
        if (ps->p >= ps->end) break;
        c = *ps->p++;
        switch (c) {
        case 'n': *o++ = '\n'; break;
        case 't': *o++ = '\t'; break;
        case 'r': *o++ = '\r'; break;
        case 'b': *o++ = '\b'; break;
        case 'f': *o++ = '\f'; break;
        case 'u': {
            unsigned cp, lo;
            if (ps->end - ps->p < 4 || !hex4(ps->p, &cp)) { free(out); return NULL; }
            ps->p += 4;
            if (cp >= 0xD800 && cp < 0xDC00 && ps->end - ps->p >= 6 && ps->p[0] == '\\' && ps->p[1] == 'u' &&
                hex4(ps->p + 2, &lo) && lo >= 0xDC00 && lo < 0xE000) {
                cp = 0x10000 + ((cp - 0xD800) << 10) + (lo - 0xDC00);
                ps->p += 6;
            }
            o += utf8_put(o, cp);
            break;
        }
        default: *o++ = c; break;
        }
    }
    if (ps->p >= ps->end) { free(out); return NULL; }
    ps->p++;
    *o = '\0';
    return out;
}
static JNode *jvalue(JParser *ps);
static JNode *jnew(int t) { JNode *n = (JNode *)calloc(1, sizeof(JNode)); if (n) n->type = t; return n; }
static JNode *jvalue(JParser *ps) {
    jws(ps);
    if (ps->p >= ps->end || ++ps->depth > 64) return NULL;
    JNode *n = NULL;
    char c = *ps->p;
    if (c == '{' || c == '[') {
        const int obj = c == '{';
        JNode *tail = NULL;
        n = jnew(obj ? J_OBJ : J_ARR);
        if (!n) return NULL;
        ps->p++;
        jws(ps);
        if (ps->p < ps->end && *ps->p == (obj ? '}' : ']')) { ps->p++; ps->depth--; return n; }
        for (;;) {
            char *key = NULL;
            if (obj) {
                jws(ps);
                key = jstring(ps);
                jws(ps);
                if (!key || ps->p >= ps->end || *ps->p != ':') { free(key); jfree(n); return NULL; }
                ps->p++;
            }
            JNode *v = jvalue(ps);
            if (!v) { free(key); jfree(n); return NULL; }
            v->key = key;
            if (tail) tail->next = v; else n->child = v;
            tail = v;
            jws(ps);
            if (ps->p < ps->end && *ps->p == ',') { ps->p++; continue; }
            if (ps->p < ps->end && *ps->p == (obj ? '}' : ']')) { ps->p++; break; }
            jfree(n);
            return NULL;
        }
    } else if (c == '"') {
        n = jnew(J_STR);
        if (n && !(n->str = jstring(ps))) { free(n); n = NULL; }
    } else if (!strncmp(ps->p, "true", 4) || !strncmp(ps->p, "false", 5)) {
        n = jnew(J_BOOL);
        if (n) n->num = c == 't';
        ps->p += c == 't' ? 4 : 5;
    } else if (!strncmp(ps->p, "null", 4)) {
        n = jnew(J_NULL);
        ps->p += 4;
    } else {
        char buf[64];
        size_t k = 0;
        while (ps->p < ps->end && k < sizeof buf - 1 && *ps->p && strchr("+-0123456789.eE", *ps->p)) buf[k++] = *ps->p++;
        buf[k] = '\0';
        if (!k) return NULL;
        n = jnew(J_NUM);
        if (n) n->num = strtod(buf, NULL);
    }
    ps->depth--;
    return n;
}
static JNode *jparse(const char *text, size_t len) {
    JParser ps = { text, text + len, 0 };
    if (len >= 3 && (unsigned char)text[0] == 0xEF && (unsigned char)text[1] == 0xBB && (unsigned char)text[2] == 0xBF)
        ps.p += 3;
    return jvalue(&ps);
}
static const JNode *jget(const JNode *o, const char *key) {
    if (!o || o->type != J_OBJ) return NULL;
    for (const JNode *c = o->child; c; c = c->next) if (c->key && !strcmp(c->key, key)) return c;
    return NULL;
}
static double jnum(const JNode *o, const char *key, double def) {
    const JNode *n = jget(o, key);
    return n && (n->type == J_NUM || n->type == J_BOOL) ? n->num : def;
}
static const char *jstr(const JNode *o, const char *key, const char *def) {
    const JNode *n = jget(o, key);
    return n && n->type == J_STR ? n->str : def;
}

/* ==== arquivos ============================================================= */
static int exe_dir(char *out, size_t cap) {
#ifdef _WIN32
    DWORD n = GetModuleFileNameA(NULL, out, (DWORD)cap);
    if (!n || n >= cap) return 0;
#elif defined(__APPLE__)
    uint32_t size = (uint32_t)cap;
    if (_NSGetExecutablePath(out, &size) != 0) return 0;
    char resolved[4096];
    if (realpath(out, resolved)) snprintf(out, cap, "%s", resolved);
#else
    ssize_t n = readlink("/proc/self/exe", out, cap - 1);
    if (n <= 0) return 0;
    out[n] = '\0';
#endif
    for (char *p = out + strlen(out); p > out; p--)
        if (p[-1] == '/' || p[-1] == '\\') { p[-1] = '\0'; return 1; }
    return 0;
}
static unsigned char *read_file(const char *path, size_t *size) {
    FILE *f = fopen(path, "rb");
    if (!f) return NULL;
    fseek(f, 0, SEEK_END);
    long n = ftell(f);
    fseek(f, 0, SEEK_SET);
    if (n < 0 || n > 64L * 1024L * 1024L) { fclose(f); return NULL; }
    unsigned char *buf = (unsigned char *)malloc((size_t)n + 1);
    if (buf && fread(buf, 1, (size_t)n, f) != (size_t)n) { free(buf); buf = NULL; }
    fclose(f);
    if (buf) { buf[n] = 0; *size = (size_t)n; }
    return buf;
}
static const IssEmbeddedFile *embedded(const char *name) {
    for (int i = 0; i < g_iss_hud_file_count; i++)
        if (!strcmp(g_iss_hud_files[i].name, name)) return &g_iss_hud_files[i];
    return NULL;
}
/* Caminho relativo seguro dentro de hud/ (sem "..", sem caminho absoluto). */
static int safe_rel(const char *rel) {
    if (!rel[0] || rel[0] == '/' || rel[0] == '\\' || strchr(rel, ':')) return 0;
    return strstr(rel, "..") == NULL;
}

/* ==== layout =============================================================== */
typedef struct { float r, g, b, a; } Col;
typedef struct { int x, y, w, h, ox, oy, adv; unsigned cp; } Glyph;
typedef struct {
    char id[48];
    float cap, line;
    int linear;
    int aw, ah;
    unsigned char *rgba;
    unsigned tex;
    Glyph *g;
    int ng;
} HudFont;
typedef struct {
    char path[200];
    int w, h;
    unsigned char *rgba;
    unsigned tex;
} HudImage;
enum { EL_RECT, EL_TEXT, EL_IMAGE };
typedef struct {
    int type, ax, ay, align, font, visible;
    float x, y, w, h, radius, border, size, spacing, opacity, shx, shy;
    Col color, border_color, outline, shadow;
    char text[256];
} HudEl;
#define MAX_FONTS 12
#define MAX_IMAGES 160
#define MAX_ELEMENTS 128
typedef struct HudLayout {
    int area;                    /* 0 janela, 1 4:3 central, 2 16:9 central */
    HudEl el[MAX_ELEMENTS];
    int nel;
    HudFont font[MAX_FONTS];
    int nfont;
    HudImage img[MAX_IMAGES];
    int nimg;
    char code[NTEAMS][16], name[NTEAMS][48];
    char src[64];                /* de onde veio (para o comando de depuracao) */
} HudLayout;

static void layout_free_cpu(HudLayout *L) {
    if (!L) return;
    for (int i = 0; i < L->nfont; i++) { free(L->font[i].rgba); free(L->font[i].g); }
    for (int i = 0; i < L->nimg; i++) free(L->img[i].rgba);
    free(L);
}

static Col parse_col(const char *s, Col def) {
    Col c = def;
    unsigned v[4] = { 0, 0, 0, 255 };
    size_t n;
    if (!s || s[0] != '#') return def;
    n = strlen(s + 1);
    if (n != 6 && n != 8) return def;
    for (size_t i = 0; i < n / 2; i++) {
        unsigned x = 0;
        for (int k = 0; k < 2; k++) {
            char ch = s[1 + i * 2 + k];
            x <<= 4;
            if (ch >= '0' && ch <= '9') x |= (unsigned)(ch - '0');
            else if (ch >= 'a' && ch <= 'f') x |= (unsigned)(ch - 'a' + 10);
            else if (ch >= 'A' && ch <= 'F') x |= (unsigned)(ch - 'A' + 10);
            else return def;
        }
        v[i] = x;
    }
    c.r = v[0] / 255.0f; c.g = v[1] / 255.0f; c.b = v[2] / 255.0f; c.a = v[3] / 255.0f;
    return c;
}

/* Fonte: JSON de metricas + atlas PNG (R = preenchimento, G = com contorno). */
static int font_load(HudFont *f, const char *id, const char *hud_dir) {
    char path[1200];
    unsigned char *json = NULL, *png = NULL;
    size_t jn = 0, pn = 0;
    int own_json = 0, own_png = 0, ok = 0;
    JNode *root = NULL;
    memset(f, 0, sizeof *f);
    snprintf(f->id, sizeof f->id, "%s", id);
    if (!safe_rel(id)) return 0;
    snprintf(path, sizeof path, "%s.json", id);
    const IssEmbeddedFile *ej = embedded(path);
    if (hud_dir) {
        snprintf(path, sizeof path, "%s/fontes/%s.json", hud_dir, id);
        if ((json = read_file(path, &jn))) own_json = 1;
    }
    if (!json && ej) { json = (unsigned char *)ej->data; jn = ej->size; }
    if (!json || !(root = jparse((const char *)json, jn))) goto done;
    const char *atlas = jstr(root, "atlas", "");
    if (!safe_rel(atlas)) goto done;
    if (own_json) {
        snprintf(path, sizeof path, "%s/fontes/%s", hud_dir, atlas);
        if ((png = read_file(path, &pn))) own_png = 1;
    } else {
        const IssEmbeddedFile *ep = embedded(atlas);
        if (ep) { png = (unsigned char *)ep->data; pn = ep->size; }
    }
    if (!png || !(f->rgba = iss_hud_decode_png(png, pn, &f->aw, &f->ah))) goto done;
    f->cap = (float)jnum(root, "tamanho", 0);
    f->line = (float)jnum(root, "linha", f->cap * 1.5);
    f->linear = strcmp(jstr(root, "filtro", "linear"), "nearest") != 0;
    const JNode *gl = jget(root, "glifos");
    if (f->cap <= 0 || !gl || gl->type != J_OBJ) goto done;
    int n = 0;
    for (const JNode *c = gl->child; c; c = c->next) n++;
    f->g = (Glyph *)calloc((size_t)(n ? n : 1), sizeof(Glyph));
    if (!f->g) goto done;
    for (const JNode *c = gl->child; c; c = c->next) {
        int v[7] = { 0 }, k = 0;
        if (c->type != J_ARR || !c->key) continue;
        for (const JNode *e = c->child; e && k < 7; e = e->next) v[k++] = (int)e->num;
        if (k < 7) continue;
        Glyph *g = &f->g[f->ng++];
        g->cp = (unsigned)strtoul(c->key, NULL, 10);
        g->x = v[0]; g->y = v[1]; g->w = v[2]; g->h = v[3]; g->ox = v[4]; g->oy = v[5]; g->adv = v[6];
    }
    ok = f->ng > 0;
done:
    jfree(root);
    if (own_json) free(json);
    if (own_png) free(png);
    if (!ok) { free(f->rgba); free(f->g); f->rgba = NULL; f->g = NULL; f->ng = 0; }
    return ok;
}
static int layout_font(HudLayout *L, const char *id, const char *hud_dir) {
    for (int i = 0; i < L->nfont; i++) if (!strcmp(L->font[i].id, id)) return L->font[i].rgba ? i : 0;
    if (L->nfont >= MAX_FONTS) return 0;
    if (!font_load(&L->font[L->nfont], id, hud_dir)) {
        fprintf(stdout, "iss.hud: fonte '%s' nao carregou; usando a padrao\n", id);
        L->nfont++;   /* fica registrada (vazia) para nao tentar de novo */
        return 0;
    }
    return L->nfont++;
}
static void layout_image(HudLayout *L, const char *rel, const char *hud_dir) {
    char path[1200];
    size_t n = 0;
    if (!hud_dir || !safe_rel(rel) || L->nimg >= MAX_IMAGES) return;
    for (int i = 0; i < L->nimg; i++) if (!strcmp(L->img[i].path, rel)) return;
    snprintf(path, sizeof path, "%s/%s", hud_dir, rel);
    unsigned char *png = read_file(path, &n);
    if (!png) return;
    HudImage *im = &L->img[L->nimg];
    memset(im, 0, sizeof *im);
    snprintf(im->path, sizeof im->path, "%s", rel);
    im->rgba = iss_hud_decode_png(png, n, &im->w, &im->h);
    free(png);
    if (im->rgba) L->nimg++;
}

/* Troca {time1}, {gols2}... pelos valores. data = NULL usa exemplo. */
typedef struct { int visible, t1, t2, g1, g2, clock; } HudData;
static void expand(const HudLayout *L, const char *tpl, const HudData *d, char *out, size_t cap) {
    size_t o = 0;
    while (*tpl && o + 1 < cap) {
        if (*tpl == '{') {
            const char *e = strchr(tpl, '}');
            if (e && e - tpl < 24) {
                char key[24], val[64];
                size_t kn = (size_t)(e - tpl - 1);
                memcpy(key, tpl + 1, kn);
                key[kn] = '\0';
                val[0] = '\0';
                const int t1 = d->t1, t2 = d->t2;
                int known = 1;
                if (!strcmp(key, "time1")) snprintf(val, sizeof val, "%s", t1 >= 0 && t1 < NTEAMS ? L->code[t1] : "???");
                else if (!strcmp(key, "time2")) snprintf(val, sizeof val, "%s", t2 >= 0 && t2 < NTEAMS ? L->code[t2] : "???");
                else if (!strcmp(key, "time1_nome")) snprintf(val, sizeof val, "%s", t1 >= 0 && t1 < NTEAMS ? L->name[t1] : "?");
                else if (!strcmp(key, "time2_nome")) snprintf(val, sizeof val, "%s", t2 >= 0 && t2 < NTEAMS ? L->name[t2] : "?");
                else if (!strcmp(key, "gols1")) snprintf(val, sizeof val, "%d", d->g1);
                else if (!strcmp(key, "gols2")) snprintf(val, sizeof val, "%d", d->g2);
                else if (!strcmp(key, "relogio")) snprintf(val, sizeof val, "%d:%02d", d->clock / 60, d->clock % 60);
                else if (!strcmp(key, "min")) snprintf(val, sizeof val, "%d", d->clock / 60);
                else if (!strcmp(key, "seg")) snprintf(val, sizeof val, "%02d", d->clock % 60);
                else known = 0;
                if (known) {
                    for (const char *v = val; *v && o + 1 < cap; v++) out[o++] = *v;
                    tpl = e + 1;
                    continue;
                }
            }
        }
        out[o++] = *tpl++;
    }
    out[o] = '\0';
}

static int anchor_of(const char *a, int *ax, int *ay) {
    static const char *const k[9] = { "tl", "t", "tr", "l", "c", "r", "bl", "b", "br" };
    for (int i = 0; i < 9; i++)
        if (!strcmp(a, k[i])) { *ax = i % 3; *ay = i / 3; return 1; }
    *ax = *ay = 0;
    return 0;
}

static HudLayout *layout_build(const char *text, size_t len, const char *hud_dir, const char *src) {
    JNode *root = jparse(text, len);
    HudLayout *L;
    if (!root || root->type != J_OBJ) { jfree(root); return NULL; }
    L = (HudLayout *)calloc(1, sizeof *L);
    if (!L) { jfree(root); return NULL; }
    snprintf(L->src, sizeof L->src, "%s", src);
    const char *area = jstr(root, "area", "janela");
    L->area = !strcmp(area, "4:3") ? 1 : (!strcmp(area, "16:9") ? 2 : 0);
    for (int t = 0; t < NTEAMS; t++) {
        snprintf(L->code[t], sizeof L->code[t], "%s", kTeamCode[t]);
        snprintf(L->name[t], sizeof L->name[t], "%s", kTeamName[t]);
    }
    const JNode *teams = jget(root, "times");
    if (teams && teams->type == J_ARR) {
        int t = 0;
        for (const JNode *e = teams->child; e && t < NTEAMS; e = e->next, t++) {
            if (e->type != J_ARR || !e->child) continue;
            if (e->child->type == J_STR && e->child->str[0]) snprintf(L->code[t], sizeof L->code[t], "%s", e->child->str);
            if (e->child->next && e->child->next->type == J_STR && e->child->next->str[0])
                snprintf(L->name[t], sizeof L->name[t], "%s", e->child->next->str);
        }
    }
    (void)layout_font(L, "padrao", hud_dir);   /* indice 0 = reserva */
    const JNode *els = jget(root, "elementos");
    for (const JNode *e = els && els->type == J_ARR ? els->child : NULL; e && L->nel < MAX_ELEMENTS; e = e->next) {
        HudEl *el = &L->el[L->nel];
        const char *tp = jstr(e, "tipo", "");
        memset(el, 0, sizeof *el);
        if (!strcmp(tp, "retangulo")) el->type = EL_RECT;
        else if (!strcmp(tp, "texto")) el->type = EL_TEXT;
        else if (!strcmp(tp, "imagem")) el->type = EL_IMAGE;
        else continue;
        el->visible = jnum(e, "visivel", 1) != 0;
        (void)anchor_of(jstr(e, "ancora", "tl"), &el->ax, &el->ay);
        el->x = (float)jnum(e, "x", 0);
        el->y = (float)jnum(e, "y", 0);
        el->w = (float)jnum(e, "w", 100);
        el->h = (float)jnum(e, "h", 40);
        el->opacity = (float)jnum(e, "opacidade", 100) / 100.0f;
        el->color = parse_col(jstr(e, "cor", NULL), (Col){ 1, 1, 1, 1 });
        if (el->type == EL_RECT) {
            el->radius = (float)jnum(e, "raio", 0);
            el->border = (float)jnum(e, "borda", 0);
            el->border_color = parse_col(jstr(e, "cor_borda", NULL), (Col){ 1, 1, 1, 0 });
        } else if (el->type == EL_TEXT) {
            const char *al = jstr(e, "alinhar", "esquerda");
            el->align = !strcmp(al, "centro") ? 1 : (!strcmp(al, "direita") ? 2 : 0);
            el->size = (float)jnum(e, "tamanho", 24);
            el->spacing = (float)jnum(e, "espacamento", 0);
            el->outline = parse_col(jstr(e, "contorno", NULL), (Col){ 0, 0, 0, 1 });
            el->shadow = parse_col(jstr(e, "sombra", NULL), (Col){ 0, 0, 0, 0 });
            el->shx = (float)jnum(e, "sombra_x", 2);
            el->shy = (float)jnum(e, "sombra_y", 2);
            el->font = layout_font(L, jstr(e, "fonte", "padrao"), hud_dir);
            snprintf(el->text, sizeof el->text, "%s", jstr(e, "texto", ""));
        } else {
            const char *s = jstr(e, "src", "");
            snprintf(el->text, sizeof el->text, "%s", s);
            if (strstr(s, "{time")) {
                /* uma imagem por selecao, ex.: bandeiras/{time1}.png */
                for (int t = 0; t < NTEAMS; t++) {
                    char rel[256];
                    HudData d = { 1, t, t, 0, 0, 0 };
                    expand(L, s, &d, rel, sizeof rel);
                    layout_image(L, rel, hud_dir);
                }
            } else {
                layout_image(L, s, hud_dir);
            }
        }
        L->nel++;
    }
    jfree(root);
    return L;
}

/* ==== estado compartilhado ================================================= */
static SDL_mutex *s_mx;
static HudLayout *s_pending;      /* carregado no vblank, ainda nao visto pelo desenho */
static HudData s_data;            /* copia do estado da partida */
static float s_fade;              /* 0..1 */
static float s_opacity = 1.0f;    /* opcao do mod */
static int s_on, s_use_file = 1;
static char s_layout_path[1200], s_hud_dir[1100], s_status[160];
static long long s_layout_mtime = -1;
static unsigned s_vblank, s_score_seen, s_score_calls, s_score_calls_prev;
static volatile unsigned s_draw_frames;
static unsigned s_draw_seen_frames, s_draw_last_vblank, s_reregister_vblank;

static void lock(void) { if (s_mx) SDL_LockMutex(s_mx); }
static void unlock(void) { if (s_mx) SDL_UnlockMutex(s_mx); }

static long long file_mtime(const char *path) {
    struct stat st;
    if (stat(path, &st) != 0) return -1;
    return (long long)st.st_mtime * 1000LL + (long long)st.st_size % 1000;
}

static void post_layout(HudLayout *L) {
    lock();
    if (s_pending) layout_free_cpu(s_pending);   /* nunca chegou ao GL */
    s_pending = L;
    unlock();
}

static void load_layout(void) {
    HudLayout *L = NULL;
    const char *dir = s_hud_dir[0] ? s_hud_dir : NULL;
    if (s_use_file && s_layout_path[0]) {
        size_t n = 0;
        unsigned char *txt = read_file(s_layout_path, &n);
        if (txt) {
            L = layout_build((const char *)txt, n, dir, "hud/layout.json");
            free(txt);
            if (!L) fprintf(stdout, "iss.hud: hud/layout.json invalido; usando o layout padrao\n");
        }
    }
    if (!L) {
        const IssEmbeddedFile *e = embedded("layout_padrao.json");
        if (e) L = layout_build((const char *)e->data, e->size, dir, "padrao");
    }
    if (L) {
        snprintf(s_status, sizeof s_status, "%s: %d elementos, %d fontes, %d imagens",
                 L->src, L->nel, L->nfont, L->nimg);
        fprintf(stdout, "iss.hud: layout %s\n", s_status);
        post_layout(L);
    }
}

/* ==== desenho (thread do GL) =============================================== */
typedef GLuint (APIENTRY *PFN_CreateShader)(GLenum);
typedef void   (APIENTRY *PFN_ShaderSource)(GLuint, GLsizei, const char *const *, const GLint *);
typedef void   (APIENTRY *PFN_CompileShader)(GLuint);
typedef void   (APIENTRY *PFN_GetShaderiv)(GLuint, GLenum, GLint *);
typedef void   (APIENTRY *PFN_GetShaderInfoLog)(GLuint, GLsizei, GLsizei *, char *);
typedef void   (APIENTRY *PFN_DeleteShader)(GLuint);
typedef GLuint (APIENTRY *PFN_CreateProgram)(void);
typedef void   (APIENTRY *PFN_AttachShader)(GLuint, GLuint);
typedef void   (APIENTRY *PFN_BindAttribLocation)(GLuint, GLuint, const char *);
typedef void   (APIENTRY *PFN_LinkProgram)(GLuint);
typedef void   (APIENTRY *PFN_GetProgramiv)(GLuint, GLenum, GLint *);
typedef void   (APIENTRY *PFN_UseProgram)(GLuint);
typedef GLint  (APIENTRY *PFN_GetUniformLocation)(GLuint, const char *);
typedef void   (APIENTRY *PFN_Uniform1i)(GLint, GLint);
typedef void   (APIENTRY *PFN_Uniform2f)(GLint, GLfloat, GLfloat);
typedef void   (APIENTRY *PFN_GenBuffers)(GLsizei, GLuint *);
typedef void   (APIENTRY *PFN_BindBuffer)(GLenum, GLuint);
typedef void   (APIENTRY *PFN_BufferData)(GLenum, ptrdiff_t, const void *, GLenum);
typedef void   (APIENTRY *PFN_GenVertexArrays)(GLsizei, GLuint *);
typedef void   (APIENTRY *PFN_BindVertexArray)(GLuint);
typedef void   (APIENTRY *PFN_EnableVertexAttribArray)(GLuint);
typedef void   (APIENTRY *PFN_VertexAttribPointer)(GLuint, GLint, GLenum, GLboolean, GLsizei, const void *);
typedef void   (APIENTRY *PFN_ActiveTexture)(GLenum);
typedef void   (APIENTRY *PFN_BlendFuncSeparate)(GLenum, GLenum, GLenum, GLenum);
typedef void   (APIENTRY *PFN_BlendEquationSeparate)(GLenum, GLenum);
typedef void   (APIENTRY *PFN_GenerateMipmap)(GLenum);

static struct {
    PFN_CreateShader CreateShader; PFN_ShaderSource ShaderSource; PFN_CompileShader CompileShader;
    PFN_GetShaderiv GetShaderiv; PFN_GetShaderInfoLog GetShaderInfoLog; PFN_DeleteShader DeleteShader;
    PFN_CreateProgram CreateProgram; PFN_AttachShader AttachShader; PFN_BindAttribLocation BindAttribLocation;
    PFN_LinkProgram LinkProgram; PFN_GetProgramiv GetProgramiv; PFN_UseProgram UseProgram;
    PFN_GetUniformLocation GetUniformLocation; PFN_Uniform1i Uniform1i; PFN_Uniform2f Uniform2f;
    PFN_GenBuffers GenBuffers; PFN_BindBuffer BindBuffer; PFN_BufferData BufferData;
    PFN_GenVertexArrays GenVertexArrays; PFN_BindVertexArray BindVertexArray;
    PFN_EnableVertexAttribArray EnableVertexAttribArray; PFN_VertexAttribPointer VertexAttribPointer;
    PFN_ActiveTexture ActiveTexture; PFN_BlendFuncSeparate BlendFuncSeparate;
    PFN_BlendEquationSeparate BlendEquationSeparate; PFN_GenerateMipmap GenerateMipmap;
} gl;

#define HGL_ARRAY_BUFFER          0x8892
#define HGL_STREAM_DRAW           0x88E0
#define HGL_FRAGMENT_SHADER       0x8B30
#define HGL_VERTEX_SHADER         0x8B31
#define HGL_COMPILE_STATUS        0x8B81
#define HGL_LINK_STATUS           0x8B82
#define HGL_TEXTURE0              0x84C0
#define HGL_ACTIVE_TEXTURE        0x84E0
#define HGL_CURRENT_PROGRAM       0x8B8D
#define HGL_ARRAY_BUFFER_BINDING  0x8894
#define HGL_VERTEX_ARRAY_BINDING  0x85B5
#define HGL_BLEND_DST_RGB         0x80C8
#define HGL_BLEND_SRC_RGB         0x80C9
#define HGL_BLEND_DST_ALPHA       0x80CA
#define HGL_BLEND_SRC_ALPHA       0x80CB
#define HGL_BLEND_EQUATION_RGB    0x8009
#define HGL_BLEND_EQUATION_ALPHA  0x883D
#define HGL_FUNC_ADD              0x8006
#define HGL_UNPACK_ROW_LENGTH     0x0CF2
#define HGL_UNPACK_SKIP_ROWS      0x0CF3
#define HGL_UNPACK_SKIP_PIXELS    0x0CF4
#define HGL_CLAMP_TO_EDGE         0x812F
#define HGL_LINEAR_MIPMAP_LINEAR  0x2703
#define HGL_FRAMEBUFFER_SRGB      0x8DB9

static const char kVS[] =
    "#version 330 core\n"
    "layout(location=0) in vec2 a_pos; layout(location=1) in vec2 a_uv;\n"
    "layout(location=2) in vec4 a_col; layout(location=3) in vec4 a_col2;\n"
    "layout(location=4) in vec4 a_rect; layout(location=5) in float a_kind;\n"
    "uniform vec2 u_vp;\n"
    "out vec2 v_uv; out vec4 v_col; out vec4 v_col2; flat out vec4 v_rect; flat out float v_kind;\n"
    "void main() {\n"
    "  v_uv = a_uv; v_col = a_col; v_col2 = a_col2; v_rect = a_rect; v_kind = a_kind;\n"
    "  gl_Position = vec4(a_pos.x / u_vp.x * 2.0 - 1.0, 1.0 - a_pos.y / u_vp.y * 2.0, 0.0, 1.0);\n"
    "}\n";
/* Saida em alfa pre-multiplicado (blend ONE, ONE_MINUS_SRC_ALPHA).
 * kind 0 imagem, 1 texto (R preenchimento, G com contorno), 2/3 sombra do
 * texto (sem/com contorno), 4 retangulo arredondado com borda (SDF). */
static const char kFS[] =
    "#version 330 core\n"
    "in vec2 v_uv; in vec4 v_col; in vec4 v_col2; flat in vec4 v_rect; flat in float v_kind;\n"
    "uniform sampler2D u_tex; out vec4 o;\n"
    "void main() {\n"
    "  if (v_kind < 0.5) { vec4 t = texture(u_tex, v_uv); float a = t.a * v_col.a; o = vec4(t.rgb * v_col.rgb * a, a); return; }\n"
    "  if (v_kind < 1.5) { vec4 t = texture(u_tex, v_uv);\n"
    "    float fa = t.r * v_col.a; float oa = clamp(t.g - t.r, 0.0, 1.0) * v_col2.a;\n"
    "    o = vec4(v_col.rgb * fa + v_col2.rgb * oa, fa + oa); return; }\n"
    "  if (v_kind < 3.5) { vec4 t = texture(u_tex, v_uv); float a = (v_kind < 2.5 ? t.r : t.g) * v_col.a;\n"
    "    o = vec4(v_col.rgb * a, a); return; }\n"
    "  vec2 hs = v_rect.xy; float r = min(v_rect.z, min(hs.x, hs.y)); float b = v_rect.w;\n"
    "  vec2 q = abs(v_uv) - (hs - vec2(r));\n"
    "  float d = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r;\n"
    "  float outer = clamp(0.5 - d, 0.0, 1.0);\n"
    "  float inner = b > 0.0 ? clamp(0.5 - (d + b), 0.0, 1.0) : outer;\n"
    "  float fa = inner * v_col.a; float ba = max(outer - inner, 0.0) * v_col2.a;\n"
    "  o = vec4(v_col.rgb * fa + v_col2.rgb * ba, fa + ba);\n"
    "}\n";

#define VFLOATS 17
static GLuint s_prog, s_vao, s_vbo;
static GLint s_u_vp, s_u_tex;
static int s_gl_ok = -1;          /* -1 nao tentou, 0 falhou, 1 pronto */
static void *s_gl_ctx;
static HudLayout *s_cur;          /* layout em uso pelo desenho */
static float *s_v;
static size_t s_nv, s_capv;

static int gl_load(void) {
#define L(n) if (!(*(void **)&gl.n = (void *)SDL_GL_GetProcAddress("gl" #n))) return 0
    L(CreateShader); L(ShaderSource); L(CompileShader); L(GetShaderiv); L(GetShaderInfoLog); L(DeleteShader);
    L(CreateProgram); L(AttachShader); L(BindAttribLocation); L(LinkProgram); L(GetProgramiv); L(UseProgram);
    L(GetUniformLocation); L(Uniform1i); L(Uniform2f); L(GenBuffers); L(BindBuffer); L(BufferData);
    L(GenVertexArrays); L(BindVertexArray); L(EnableVertexAttribArray); L(VertexAttribPointer);
    L(ActiveTexture); L(BlendFuncSeparate); L(BlendEquationSeparate); L(GenerateMipmap);
#undef L
    return 1;
}
static GLuint compile(GLenum type, const char *src) {
    GLuint sh = gl.CreateShader(type);
    GLint ok = 0;
    gl.ShaderSource(sh, 1, &src, NULL);
    gl.CompileShader(sh);
    gl.GetShaderiv(sh, HGL_COMPILE_STATUS, &ok);
    if (!ok) {
        char log[1024];
        gl.GetShaderInfoLog(sh, sizeof log, NULL, log);
        fprintf(stdout, "iss.hud: shader nao compilou: %s\n", log);
        gl.DeleteShader(sh);
        return 0;
    }
    return sh;
}
static int gl_init(void) {
    GLuint vs, fs;
    GLint ok = 0, prev_vao = 0, prev_buf = 0;
    if (!gl_load()) { fprintf(stdout, "iss.hud: funcoes OpenGL ausentes\n"); return 0; }
    if (!(vs = compile(HGL_VERTEX_SHADER, kVS))) return 0;
    if (!(fs = compile(HGL_FRAGMENT_SHADER, kFS))) { gl.DeleteShader(vs); return 0; }
    s_prog = gl.CreateProgram();
    gl.AttachShader(s_prog, vs);
    gl.AttachShader(s_prog, fs);
    gl.LinkProgram(s_prog);
    gl.DeleteShader(vs);
    gl.DeleteShader(fs);
    gl.GetProgramiv(s_prog, HGL_LINK_STATUS, &ok);
    if (!ok) { fprintf(stdout, "iss.hud: programa nao ligou\n"); return 0; }
    s_u_vp = gl.GetUniformLocation(s_prog, "u_vp");
    s_u_tex = gl.GetUniformLocation(s_prog, "u_tex");
    glGetIntegerv(HGL_VERTEX_ARRAY_BINDING, &prev_vao);
    glGetIntegerv(HGL_ARRAY_BUFFER_BINDING, &prev_buf);
    gl.GenVertexArrays(1, &s_vao);
    gl.GenBuffers(1, &s_vbo);
    gl.BindVertexArray(s_vao);
    gl.BindBuffer(HGL_ARRAY_BUFFER, s_vbo);
    {
        static const int comps[6] = { 2, 2, 4, 4, 4, 1 };
        size_t off = 0;
        for (GLuint i = 0; i < 6; i++) {
            gl.EnableVertexAttribArray(i);
            gl.VertexAttribPointer(i, comps[i], GL_FLOAT, GL_FALSE, VFLOATS * sizeof(float), (const void *)(off * sizeof(float)));
            off += (size_t)comps[i];
        }
    }
    gl.BindVertexArray((GLuint)prev_vao);
    gl.BindBuffer(HGL_ARRAY_BUFFER, (GLuint)prev_buf);
    return 1;
}

static void upload(unsigned *tex, const unsigned char *rgba, int w, int h, int linear) {
    GLint rl = 0, sr = 0, sp = 0, al = 4;
    glGetIntegerv(HGL_UNPACK_ROW_LENGTH, &rl);
    glGetIntegerv(HGL_UNPACK_SKIP_ROWS, &sr);
    glGetIntegerv(HGL_UNPACK_SKIP_PIXELS, &sp);
    glGetIntegerv(GL_UNPACK_ALIGNMENT, &al);
    glPixelStorei(HGL_UNPACK_ROW_LENGTH, 0);
    glPixelStorei(HGL_UNPACK_SKIP_ROWS, 0);
    glPixelStorei(HGL_UNPACK_SKIP_PIXELS, 0);
    glPixelStorei(GL_UNPACK_ALIGNMENT, 4);
    glGenTextures(1, (GLuint *)tex);
    glBindTexture(GL_TEXTURE_2D, *tex);
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, w, h, 0, GL_RGBA, GL_UNSIGNED_BYTE, rgba);
    if (linear) {
        gl.GenerateMipmap(GL_TEXTURE_2D);
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, HGL_LINEAR_MIPMAP_LINEAR);
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
    } else {
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
    }
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, HGL_CLAMP_TO_EDGE);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, HGL_CLAMP_TO_EDGE);
    glPixelStorei(HGL_UNPACK_ROW_LENGTH, rl);
    glPixelStorei(HGL_UNPACK_SKIP_ROWS, sr);
    glPixelStorei(HGL_UNPACK_SKIP_PIXELS, sp);
    glPixelStorei(GL_UNPACK_ALIGNMENT, al);
}
static void layout_free_gl(HudLayout *L, int ctx_alive) {
    if (!L) return;
    for (int i = 0; i < L->nfont; i++) {
        if (L->font[i].tex && ctx_alive) glDeleteTextures(1, (GLuint *)&L->font[i].tex);
        L->font[i].tex = 0;
    }
    for (int i = 0; i < L->nimg; i++) {
        if (L->img[i].tex && ctx_alive) glDeleteTextures(1, (GLuint *)&L->img[i].tex);
        L->img[i].tex = 0;
    }
}

static void vpush(float x, float y, float u, float v, Col c, Col c2, const float rect[4], float kind) {
    if (s_nv + VFLOATS > s_capv) {
        size_t nc = s_capv ? s_capv * 2 : 4096;
        float *nv = (float *)realloc(s_v, nc * sizeof(float));
        if (!nv) return;
        s_v = nv;
        s_capv = nc;
    }
    float *p = s_v + s_nv;
    p[0] = x; p[1] = y; p[2] = u; p[3] = v;
    p[4] = c.r; p[5] = c.g; p[6] = c.b; p[7] = c.a;
    p[8] = c2.r; p[9] = c2.g; p[10] = c2.b; p[11] = c2.a;
    p[12] = rect[0]; p[13] = rect[1]; p[14] = rect[2]; p[15] = rect[3];
    p[16] = kind;
    s_nv += VFLOATS;
}
static void quad(float x0, float y0, float x1, float y1, float u0, float v0, float u1, float v1,
                 Col c, Col c2, const float rect[4], float kind) {
    vpush(x0, y0, u0, v0, c, c2, rect, kind); vpush(x1, y0, u1, v0, c, c2, rect, kind);
    vpush(x1, y1, u1, v1, c, c2, rect, kind); vpush(x0, y0, u0, v0, c, c2, rect, kind);
    vpush(x1, y1, u1, v1, c, c2, rect, kind); vpush(x0, y1, u0, v1, c, c2, rect, kind);
}
static unsigned s_batch_tex;
static void flush(void) {
    if (!s_nv) return;
    glBindTexture(GL_TEXTURE_2D, s_batch_tex);
    gl.BufferData(HGL_ARRAY_BUFFER, (ptrdiff_t)(s_nv * sizeof(float)), s_v, HGL_STREAM_DRAW);
    glDrawArrays(GL_TRIANGLES, 0, (GLsizei)(s_nv / VFLOATS));
    s_nv = 0;
}
static void use_tex(unsigned tex) {
    if (tex != s_batch_tex) { flush(); s_batch_tex = tex; }
}

static unsigned utf8_next(const char **ps) {
    const unsigned char *s = (const unsigned char *)*ps;
    unsigned cp = s[0];
    int n = 0;
    if (cp < 0x80) n = 0;
    else if ((cp & 0xE0) == 0xC0) { cp &= 0x1F; n = 1; }
    else if ((cp & 0xF0) == 0xE0) { cp &= 0x0F; n = 2; }
    else if ((cp & 0xF8) == 0xF0) { cp &= 0x07; n = 3; }
    else { *ps += 1; return '?'; }
    for (int i = 1; i <= n; i++) {
        if ((s[i] & 0xC0) != 0x80) { *ps += i; return '?'; }
        cp = (cp << 6) | (s[i] & 0x3Fu);
    }
    *ps += n + 1;
    return cp;
}
static const Glyph *glyph(const HudFont *f, unsigned cp) {
    for (int i = 0; i < f->ng; i++) if (f->g[i].cp == cp) return &f->g[i];
    if (cp != '?') return glyph(f, '?');
    return NULL;
}
static float text_width(const HudFont *f, const char *s, float sc, float spacing) {
    float w = 0;
    int n = 0;
    while (*s) {
        const Glyph *g = glyph(f, utf8_next(&s));
        if (g) { w += (float)g->adv * sc + spacing; n++; }
    }
    return n ? w - spacing : 0;
}
static Col mula(Col c, float a) { c.a *= a; return c; }

static void draw_text(const HudLayout *L, const HudEl *el, const HudData *d, float ax, float ay, float u, float alpha) {
    char txt[512];
    const HudFont *f = &L->font[el->font];
    if (!f->rgba || !f->tex) f = &L->font[0];
    if (!f->rgba || !f->tex || f->cap <= 0) return;
    expand(L, el->text, d, txt, sizeof txt);
    const float sc = el->size * u / f->cap, sp = el->spacing * u;
    const float bw = text_width(f, txt, sc, sp), bh = el->size * u;
    const float bx = ax + el->x * u - bw * 0.5f * (float)el->align;
    const float by = ay + el->y * u - bh * 0.5f * (float)el->ay;
    static const float zero[4] = { 0, 0, 0, 0 };
    const float iw = 1.0f / (float)f->aw, ih = 1.0f / (float)f->ah;
    use_tex(f->tex);
    for (int pass = el->shadow.a > 0 ? 0 : 1; pass < 2; pass++) {
        const char *s = txt;
        float pen = bx;
        const float dx = pass ? 0 : el->shx * u, dy = pass ? 0 : el->shy * u;
        const Col c = pass ? mula(el->color, alpha) : mula(el->shadow, alpha);
        const Col c2 = mula(el->outline, alpha);
        const float kind = pass ? 1.0f : (el->outline.a > 0 ? 3.0f : 2.0f);
        while (*s) {
            const Glyph *g = glyph(f, utf8_next(&s));
            if (!g) continue;
            if (g->w > 0 && g->h > 0) {
                const float x0 = pen + (float)g->ox * sc + dx, y0 = by + (float)g->oy * sc + dy;
                quad(x0, y0, x0 + (float)g->w * sc, y0 + (float)g->h * sc,
                     (float)g->x * iw, (float)g->y * ih, (float)(g->x + g->w) * iw, (float)(g->y + g->h) * ih,
                     c, c2, zero, kind);
            }
            pen += (float)g->adv * sc + sp;
        }
    }
}

static void hud_draw(int ww, int wh, void *ctx) {
    (void)ctx;
    HudLayout *nl;
    HudData d;
    float fade;
    lock();
    nl = s_pending;
    s_pending = NULL;
    d = s_data;
    fade = s_fade * s_opacity;
    unlock();
    s_draw_frames++;
    void *cur_ctx = SDL_GL_GetCurrentContext();
    if (s_gl_ok == 1 && cur_ctx != s_gl_ctx) {
        /* contexto novo (renderizador reiniciado): os nomes GL antigos morreram */
        layout_free_gl(s_cur, 0);
        s_gl_ok = -1;
    }
    if (nl) {
        layout_free_gl(s_cur, s_gl_ok == 1);
        layout_free_cpu(s_cur);
        s_cur = nl;
    }
    if (!s_cur || fade <= 0.001f || ww <= 0 || wh <= 0) return;
    if (s_gl_ok < 0) { s_gl_ok = gl_init(); s_gl_ctx = cur_ctx; }
    if (s_gl_ok != 1) return;

    /* estado GL do renderizador */
    GLint prog = 0, vao = 0, buf = 0, act = 0, tex = 0, vp[4], bsr = 0, bdr = 0, bsa = 0, bda = 0, ber = 0, bea = 0;
    const GLboolean blend = glIsEnabled(GL_BLEND), scis = glIsEnabled(GL_SCISSOR_TEST), depth = glIsEnabled(GL_DEPTH_TEST),
                    cull = glIsEnabled(GL_CULL_FACE), sten = glIsEnabled(GL_STENCIL_TEST),
                    srgb = glIsEnabled(HGL_FRAMEBUFFER_SRGB);
    glGetIntegerv(HGL_CURRENT_PROGRAM, &prog);
    glGetIntegerv(HGL_VERTEX_ARRAY_BINDING, &vao);
    glGetIntegerv(HGL_ARRAY_BUFFER_BINDING, &buf);
    glGetIntegerv(HGL_ACTIVE_TEXTURE, &act);
    gl.ActiveTexture(HGL_TEXTURE0);
    glGetIntegerv(GL_TEXTURE_BINDING_2D, &tex);
    glGetIntegerv(GL_VIEWPORT, vp);
    glGetIntegerv(HGL_BLEND_SRC_RGB, &bsr); glGetIntegerv(HGL_BLEND_DST_RGB, &bdr);
    glGetIntegerv(HGL_BLEND_SRC_ALPHA, &bsa); glGetIntegerv(HGL_BLEND_DST_ALPHA, &bda);
    glGetIntegerv(HGL_BLEND_EQUATION_RGB, &ber); glGetIntegerv(HGL_BLEND_EQUATION_ALPHA, &bea);

    HudLayout *L = s_cur;
    for (int i = 0; i < L->nfont; i++)
        if (L->font[i].rgba && !L->font[i].tex) upload(&L->font[i].tex, L->font[i].rgba, L->font[i].aw, L->font[i].ah, L->font[i].linear);
    for (int i = 0; i < L->nimg; i++)
        if (L->img[i].rgba && !L->img[i].tex) upload(&L->img[i].tex, L->img[i].rgba, L->img[i].w, L->img[i].h, 1);

    glViewport(0, 0, ww, wh);
    glDisable(GL_SCISSOR_TEST); glDisable(GL_DEPTH_TEST); glDisable(GL_CULL_FACE); glDisable(GL_STENCIL_TEST);
    glDisable(HGL_FRAMEBUFFER_SRGB);
    glEnable(GL_BLEND);
    gl.BlendEquationSeparate(HGL_FUNC_ADD, HGL_FUNC_ADD);
    gl.BlendFuncSeparate(GL_ONE, GL_ONE_MINUS_SRC_ALPHA, GL_ONE, GL_ONE_MINUS_SRC_ALPHA);
    gl.UseProgram(s_prog);
    gl.Uniform2f(s_u_vp, (float)ww, (float)wh);
    gl.Uniform1i(s_u_tex, 0);
    gl.BindVertexArray(s_vao);
    gl.BindBuffer(HGL_ARRAY_BUFFER, s_vbo);
    s_nv = 0;
    s_batch_tex = 0;

    /* area: janela inteira ou faixa central 4:3 / 16:9; 1 unidade = altura/720 */
    float aw = (float)ww, ah = (float)wh, ax0 = 0;
    if (L->area) {
        const float want = ah * (L->area == 1 ? 4.0f / 3.0f : 16.0f / 9.0f);
        if (want < aw) { ax0 = (aw - want) * 0.5f; aw = want; }
    }
    const float u = ah / 720.0f;
    for (int i = 0; i < L->nel; i++) {
        const HudEl *el = &L->el[i];
        if (!el->visible || el->opacity <= 0) continue;
        const float alpha = fade * el->opacity;
        const float ax = ax0 + aw * 0.5f * (float)el->ax, ay = ah * 0.5f * (float)el->ay;
        if (el->type == EL_TEXT) { draw_text(L, el, &d, ax, ay, u, alpha); continue; }
        const float bw = el->w * u, bh = el->h * u;
        const float x0 = ax + el->x * u - bw * 0.5f * (float)el->ax, y0 = ay + el->y * u - bh * 0.5f * (float)el->ay;
        if (el->type == EL_RECT) {
            const float r[4] = { bw * 0.5f, bh * 0.5f, el->radius * u, el->border * u };
            use_tex(s_batch_tex);   /* nao usa textura: mantem o lote */
            quad(x0 - 1, y0 - 1, x0 + bw + 1, y0 + bh + 1, -bw * 0.5f - 1, -bh * 0.5f - 1, bw * 0.5f + 1, bh * 0.5f + 1,
                 mula(el->color, alpha), mula(el->border_color, alpha), r, 4.0f);
        } else {
            char rel[256];
            const HudImage *im = NULL;
            expand(L, el->text, &d, rel, sizeof rel);
            for (int k = 0; k < L->nimg; k++) if (!strcmp(L->img[k].path, rel)) { im = &L->img[k]; break; }
            if (!im || !im->tex) continue;
            static const float zero[4] = { 0, 0, 0, 0 };
            Col tint = el->color;
            use_tex(im->tex);
            quad(x0, y0, x0 + bw, y0 + bh, 0, 0, 1, 1, mula(tint, alpha), tint, zero, 0.0f);
        }
    }
    flush();

    gl.BindVertexArray((GLuint)vao);
    gl.BindBuffer(HGL_ARRAY_BUFFER, (GLuint)buf);
    gl.UseProgram((GLuint)prog);
    glBindTexture(GL_TEXTURE_2D, (GLuint)tex);
    gl.ActiveTexture((GLenum)act);
    glViewport(vp[0], vp[1], vp[2], vp[3]);
    gl.BlendFuncSeparate((GLenum)bsr, (GLenum)bdr, (GLenum)bsa, (GLenum)bda);
    gl.BlendEquationSeparate((GLenum)ber, (GLenum)bea);
    if (blend) glEnable(GL_BLEND); else glDisable(GL_BLEND);
    if (scis) glEnable(GL_SCISSOR_TEST);
    if (depth) glEnable(GL_DEPTH_TEST);
    if (cull) glEnable(GL_CULL_FACE);
    if (sten) glEnable(GL_STENCIL_TEST);
    if (srgb) glEnable(HGL_FRAMEBUFFER_SRGB);
}

/* ==== jogo (thread principal) ============================================== */
/* O jogo chamou a rotina do placar: o HUD da partida esta na tela. Nao muda
 * nada no jogo; so conta (a funcao original segue). */
static int score_draw_seen(struct CPUState *cpu) {
    (void)cpu;
    s_score_calls++;
    return 0;
}

static void read_game(void) {
    HudData d;
    const unsigned swap = psx_mod_read_half(TEAM_SWAP) & 0x8000u;
    const uint32_t left = swap ? TEAM_B : TEAM_A, right = swap ? TEAM_A : TEAM_B;
    d.t1 = (int16_t)psx_mod_read_half(left);
    d.t2 = (int16_t)psx_mod_read_half(right);
    d.g1 = (int16_t)psx_mod_read_half(left + 2u);
    d.g2 = (int16_t)psx_mod_read_half(right + 2u);
    d.clock = psx_mod_read_half(CLOCK_SECS);
    if (d.g1 < 0 || d.g1 > 99) d.g1 = 0;
    if (d.g2 < 0 || d.g2 > 99) d.g2 = 0;
    if (d.clock > 99 * 60) d.clock = 0;
    s_vblank++;
    if (s_score_calls != s_score_calls_prev) { s_score_calls_prev = s_score_calls; s_score_seen = s_vblank; }
    d.visible = s_on && iss_scene_in_match() && s_score_seen && s_vblank - s_score_seen <= 6u;
    lock();
    s_data = d;
    s_fade += d.visible ? 0.125f : -0.125f;
    if (s_fade < 0) s_fade = 0;
    if (s_fade > 1) s_fade = 1;
    unlock();
}

static void hud_paths(void) {
    char dir[1024];
    s_hud_dir[0] = s_layout_path[0] = '\0';
    if (!exe_dir(dir, sizeof dir)) return;
    snprintf(s_hud_dir, sizeof s_hud_dir, "%s/hud", dir);
    snprintf(s_layout_path, sizeof s_layout_path, "%s/layout.json", s_hud_dir);
}

static void hud_read_options(void) {
    char v[32];
    v[0] = '\0';
    (void)psx_mod_option_value(PKG_HUD, "hud", "layout", v, sizeof v);
    s_use_file = strcmp(v, "padrao") != 0;
    v[0] = '\0';
    (void)psx_mod_option_value(PKG_HUD, "hud", "original", v, sizeof v);
    g_iss_scene.hud_hide = !strcmp(v, "nada") ? 0 : (!strcmp(v, "tudo") ? 3 : 1);
    v[0] = '\0';
    (void)psx_mod_option_value(PKG_HUD, "hud", "opacidade", v, sizeof v);
    s_opacity = v[0] ? (float)atoi(v) / 100.0f : 1.0f;
    if (s_opacity < 0) s_opacity = 0;
    if (s_opacity > 1) s_opacity = 1;
}

static void hud_activate(void) {
    if (!s_mx) s_mx = SDL_CreateMutex();
    s_on = 1;
    hud_paths();
    hud_read_options();
    s_layout_mtime = file_mtime(s_layout_path);
    load_layout();
    iss_scene_alloc();
    psx_host_set_hud_draw_cb(hud_draw, NULL);
    s_draw_last_vblank = s_vblank;
}
static int hud_changed(const char *id, const char *value) {
    (void)value;
    const int old_file = s_use_file;
    hud_read_options();
    if (id && !strcmp(id, "layout") && old_file != s_use_file) load_layout();
    return 1;
}
static void hud_reset(void) {
    s_on = 0;
    g_iss_scene.hud_hide = 0;
    lock();
    s_fade = 0;
    unlock();
    iss_scene_session_reset();
}
static void hud_vblank(void) {
    if (!s_on) return;
    if (!g_iss_scene.wide && !g_iss_scene.zoom && !g_iss_scene.hd2d) iss_scene_vblank_tick();
    read_game();
    /* recarrega o layout quando o editor grava (confere a cada ~0,5 s) */
    if ((s_vblank & 31u) == 0 && s_use_file) {
        const long long m = file_mtime(s_layout_path);
        if (m != s_layout_mtime) { s_layout_mtime = m; load_layout(); }
    }
    /* o renderizador apaga o registro quando reinicia o GL: registra de novo
     * se o desenho parou de ser chamado (no maximo a cada ~4 s) */
    if (s_draw_frames != s_draw_seen_frames) { s_draw_seen_frames = s_draw_frames; s_draw_last_vblank = s_vblank; }
    else if (s_vblank - s_draw_last_vblank > 120u && s_vblank - s_reregister_vblank > 240u) {
        s_reregister_vblank = s_vblank;
        psx_host_set_hud_draw_cb(hud_draw, NULL);
    }
}

static int iss_hud_cmd(const char *args, char *reply, int cap) {
    HudData d;
    if (args && !strcmp(args, "reload")) load_layout();
    lock();
    d = s_data;
    unlock();
    return snprintf(reply, (size_t)cap,
        "{\"on\":%d,\"visible\":%d,\"fade\":%.2f,\"time1\":%d,\"time2\":%d,\"gols1\":%d,\"gols2\":%d,"
        "\"relogio\":%d,\"placar_chamadas\":%u,\"draws\":%u,\"hide\":%d,\"layout\":\"%s\"}",
        s_on, d.visible, (double)s_fade, d.t1, d.t2, d.g1, d.g2, d.clock, s_score_calls, s_draw_frames,
        g_iss_scene.hud_hide, s_status) > 0;
}

PSX_MOD_CONSTRUCTOR(iss_register_hud) {
    (void)psx_mod_register_activation_plugin("iss.hud", hud_activate);
    (void)psx_mod_register_option_changed_plugin("iss.hud", hud_changed);
    (void)psx_mod_register_session_reset_plugin("iss.hud", hud_reset);
    (void)psx_mod_register_vblank_plugin("iss.hud", hud_vblank);
    (void)psx_mod_register_command("iss.hud", iss_hud_cmd);
    /* ADDIU sp,sp,-112 ; ORI a0,zero,0x162 */
    static const uint32_t kGuard[2] = { 0x27BDFF90u, 0x34040162u };
    (void)func_override_add_guarded("iss.hud:score-seen", SCORE_DRAW_FN, score_draw_seen, kGuard, 2, 0);
}
