/*
 * ISS Deluxe - plugins dos mods do jogo.
 *
 *   iss.camera      camera afastada (2 niveis)
 *   iss.widescreen  widescreen sem esticar: mais campo nas laterais
 *   iss.crt         filtros CRT com presets e pre-visualizacao
 *   iss.hd2d        modo 2.5D (profundidade de campo, luz, sombras, brilho)
 *
 * Cada plugin so guarda o que o jogador escolheu; quem age e iss_scene.c (a
 * lista de desenho da partida) e a cadeia de pos-processamento montada aqui.
 * CRT e 2.5D dividem a unica cadeia de shader do renderizador: quando os dois
 * estao ligados, o tubo recebe a imagem ja tratada pelo 2.5D.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifdef _WIN32
#include <direct.h>
#include <windows.h>
#elif defined(__APPLE__)
#include <sys/stat.h>
#include <unistd.h>
#include <mach-o/dyld.h>
#else
#include <sys/stat.h>
#include <unistd.h>
#endif

#include "host_enhancements.h"
#include "host_overlay.h"
#include "mod_plugins.h"

#include "iss_mods.h"

#define PKG_CAMERA "iss.camera-afastada"
#define PKG_WIDE   "iss.widescreen"
#define PKG_CRT    "iss.filtro-crt"
#define PKG_HD2D   "iss.modo-2-5d"

typedef struct {
    int on, preset, preview, intensity, curvature;
} CrtConfig;
static CrtConfig s_crt;
static int s_wide_aspect;       /* 0 = 16:9, 1 = 21:9, 2 = acompanha a janela */

static void opt(const char *pkg, const char *feature, const char *id, char *out, unsigned size) {
    out[0] = '\0';
    (void)psx_mod_option_value(pkg, feature, id, out, size);
}
static int opt_int(const char *pkg, const char *feature, const char *id, int fallback) {
    char v[32];
    opt(pkg, feature, id, v, sizeof v);
    return v[0] ? atoi(v) : fallback;
}

/* ---- cadeia de pos-processamento ------------------------------------------ */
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
static void make_dir(const char *path) {
#ifdef _WIN32
    (void)_mkdir(path);
#else
    (void)mkdir(path, 0755);
#endif
}
static int write_text(const char *path, const char *a, const char *b) {
    FILE *f = fopen(path, "wb");
    if (!f) return 0;
    if (a) fputs(a, f);
    if (b) fputs(b, f);
    fclose(f);
    return 1;
}
static const char *shader_text(const char *name) {
    for (int i = 0; i < g_iss_shader_file_count; i++)
        if (!strcmp(g_iss_shader_files[i].name, name)) return g_iss_shader_files[i].text;
    return "";
}

static const char kHd2dPasses[] =
    /* sombras projetadas pelos sprites, mascara dos sprites e contato */
    "pass shadow\n  shader hd2d_shadow.glsl\n  input u_src source\n  scale 0.5\n"
    /* ate 8 uniforms por passada (limite do renderizador) */
    "  uniform u_native 256 0 0 1\n"
    "  uniform u_e0 0 0 0 0\n  uniform u_e1 0 0 0 0\n  uniform u_e2 0 0 0 0\n  uniform u_e3 0 0 0 0\n"
    "  uniform u_e4 0 0 0 0\n  uniform u_e5 0 0 0 0\n  uniform u_e6 0 0 0 0\n"
    /* desfoque leve das sombras (r) e do contato (b); a mascara (g) fica nitida */
    "pass sh_h\n  shader hd2d_shblur.glsl\n  input u_tex shadow\n  scale 0.5\n  uniform u_dir 1 0\n"
    "pass sh_v\n  shader hd2d_shblur.glsl\n  input u_tex previous\n  scale 0.5\n  uniform u_dir 0 1\n"
    /* brilho (bloom) */
    "pass bright\n  shader hd2d_bright.glsl\n  input u_tex source_down\n  scale 0.25\n  format rgba16f\n"
    "pass bh1\n  shader builtin:blur\n  input u_tex previous\n  scale 0.25\n  format rgba16f\n  uniform u_dir 1 0\n"
    "pass bv1\n  shader builtin:blur\n  input u_tex previous\n  scale 0.25\n  format rgba16f\n  uniform u_dir 0 1\n"
    "pass bh2\n  shader builtin:blur\n  input u_tex previous\n  scale 0.25\n  format rgba16f\n  uniform u_dir 2.5 0\n"
    "pass bv2\n  shader builtin:blur\n  input u_tex previous\n  scale 0.25\n  format rgba16f\n  uniform u_dir 0 2.5\n"
    /* desfoque para a profundidade de campo */
    "pass dh\n  shader builtin:blur\n  input u_tex source_down\n  scale 0.5\n  uniform u_dir 1.6 0\n"
    "pass dv\n  shader builtin:blur\n  input u_tex previous\n  scale 0.5\n  uniform u_dir 0 1.6\n"
    /* composicao */
    "pass hd\n  shader hd2d_compose.glsl\n  input u_tex source\n  input u_blur dv\n  input u_bloom bv2\n"
    "  input u_sh sh_v\n"
    "  uniform u_native 256 0 0 1\n  uniform u_scene 0 0 1 0\n"
    "  uniform u_hud0 0 0 0 0\n  uniform u_hud1 0 0 0 0\n  uniform u_hud2 0 0 0 0\n  uniform u_hud3 0 0 0 0\n";

/* Escreve os shaders e o preset ao lado do executavel e pede a cadeia ao
 * renderizador. Sem CRT nem 2.5D, devolve a cadeia ao padrao do jogo. */
static void post_apply(void) {
    char dir[1024], path[1200], pfx[8192];
    PsxHostEnhRequests cur;
    const int hd = g_iss_scene.hd2d, crt = s_crt.on;
    int n;
    psx_host_enh_requests(&cur);
    if (!hd && !crt) {
        if (cur.post_shader_mode == 1 && strstr(cur.post_shader, "iss_post"))
            psx_host_enh_request_post(cur.post_antialiasing, cur.post_bloom, cur.post_bloom_pct,
                                      PSX_HOST_ENH_DEFAULT, "");
        return;
    }
    if (!exe_dir(dir, sizeof dir)) return;
    snprintf(path, sizeof path, "%s/cache", dir); make_dir(path);
    snprintf(path, sizeof path, "%s/cache/iss_post", dir); make_dir(path);
    snprintf(path, sizeof path, "%s/cache/iss_post/crt_signal.glsl", dir);
    write_text(path, shader_text("crt_common.glsl"), shader_text("crt_signal.glsl"));
    snprintf(path, sizeof path, "%s/cache/iss_post/crt_tube.glsl", dir);
    write_text(path, shader_text("crt_common.glsl"), shader_text("crt_tube.glsl"));
    snprintf(path, sizeof path, "%s/cache/iss_post/hd2d_shadow.glsl", dir);
    write_text(path, shader_text("hd2d_common.glsl"), shader_text("hd2d_shadow.glsl"));
    snprintf(path, sizeof path, "%s/cache/iss_post/hd2d_shblur.glsl", dir);
    write_text(path, shader_text("hd2d_shblur.glsl"), NULL);
    snprintf(path, sizeof path, "%s/cache/iss_post/hd2d_bright.glsl", dir);
    write_text(path, shader_text("hd2d_bright.glsl"), NULL);
    snprintf(path, sizeof path, "%s/cache/iss_post/hd2d_compose.glsl", dir);
    write_text(path, shader_text("hd2d_common.glsl"), shader_text("hd2d_compose.glsl"));

    n = snprintf(pfx, sizeof pfx, "pfx 1\n# Gerado pelos mods do ISS Deluxe (iss_mods.c). Nao edite.\n");
    if (hd) n += snprintf(pfx + n, sizeof pfx - (size_t)n, "%s", kHd2dPasses);
    if (crt) {
        const char *src = hd ? "hd" : "source";
        n += snprintf(pfx + n, sizeof pfx - (size_t)n,
            "pass sig\n  shader crt_signal.glsl\n  input u_tex %s\n"
            "  uniform u_crtres 256 240 0 0\n  uniform u_sel %d %d %.3f %d\n"
            "pass gh\n  shader builtin:blur\n  input u_tex previous\n  scale 0.25\n  uniform u_dir 1.5 0\n"
            "pass gv\n  shader builtin:blur\n  input u_tex previous\n  scale 0.25\n  uniform u_dir 0 1.5\n"
            "pass tube\n  shader crt_tube.glsl\n  input u_tex sig\n  input u_glow gv\n  input u_orig %s\n"
            "  uniform u_crtres 256 240 0 0\n  uniform u_sel %d %d %.3f %d\n",
            src, s_crt.preset, s_crt.preview, (double)s_crt.intensity * 0.01, s_crt.curvature,
            src, s_crt.preset, s_crt.preview, (double)s_crt.intensity * 0.01, s_crt.curvature);
    }
    /* nome novo a cada mudanca: o renderizador recarrega quando o caminho muda */
    static int s_serial;
    snprintf(path, sizeof path, "%s/cache/iss_post/iss_post_%d.pfx", dir, (s_serial++) & 1);
    if (!write_text(path, pfx, NULL)) return;
    psx_host_enh_request_post(cur.post_antialiasing, cur.post_bloom,
                              cur.post_bloom_pct ? cur.post_bloom_pct : 25, 1, path);
}

/* ---- camera afastada ------------------------------------------------------ */
static void camera_read(void) {
    char v[32];
    opt(PKG_CAMERA, "camera", "distancia", v, sizeof v);
    g_iss_scene.zoom = !strcmp(v, "longe") ? 3 : (!strcmp(v, "media") ? 2 : 1);
}
static void camera_activate(void) { camera_read(); iss_scene_alloc(); }
static int camera_changed(const char *id, const char *value) { (void)id; (void)value; camera_read(); return 1; }
static void camera_reset(void) { g_iss_scene.zoom = 0; iss_scene_session_reset(); }

/* ---- widescreen ----------------------------------------------------------- */
static int wide_scene(void) { return g_iss_scene.wide && iss_scene_in_match(); }
static void wide_activate(void) {
    char v[32];
    opt(PKG_WIDE, "widescreen", "proporcao", v, sizeof v);
    s_wide_aspect = !strcmp(v, "21:9") ? 1 : (!strcmp(v, "janela") ? 2 : 0);
    if (s_wide_aspect == 1) (void)psx_mod_set_fixed_display_aspect(64, 27);
    else if (s_wide_aspect == 2) {
        (void)psx_mod_set_fixed_display_aspect(16, 9);
        (void)psx_mod_set_adaptive_display_aspect(0, 0);
    } else (void)psx_mod_set_fixed_display_aspect(16, 9);
    psx_mod_set_world_scene_predicate(wide_scene);
    g_iss_scene.wide = 1;
    iss_scene_alloc();
}
static void wide_reset(void) { g_iss_scene.wide = 0; iss_scene_session_reset(); }

/* ---- filtro CRT ----------------------------------------------------------- */
static void crt_read(void) {
    char v[32];
    s_crt.on = 1;
    s_crt.preset = opt_int(PKG_CRT, "crt", "preset", 1) - 1;
    if (s_crt.preset < 0 || s_crt.preset > 6) s_crt.preset = 0;
    opt(PKG_CRT, "crt", "previa", v, sizeof v);
    s_crt.preview = !strcmp(v, "dividida") ? 1 : (!strcmp(v, "todos") ? 2 : 0);
    s_crt.intensity = opt_int(PKG_CRT, "crt", "intensidade", 100);
    opt(PKG_CRT, "crt", "curvatura", v, sizeof v);
    s_crt.curvature = !strcmp(v, "ligada") ? 1 : (!strcmp(v, "desligada") ? 0 : -1);
}
static void crt_activate(void) { crt_read(); post_apply(); }
static int crt_changed(const char *id, const char *value) {
    (void)id; (void)value;
    crt_read(); post_apply();
    return psx_host_enh_apply_live();
}
static void crt_reset(void) { s_crt.on = 0; }
/* A resolucao que o jogo exibe muda entre telas (256, 320...): as scanlines e
 * o filtro horizontal acompanham. */
static void crt_vblank(void) {
    const unsigned w = psx_mod_display_width(), h = psx_mod_display_height();
    int margin = 0;
    if (!w || !h) return;
    if (g_iss_scene.wide && iss_scene_in_match()) margin = psx_mod_widescreen_view_x_margin();
    if (margin < 0) margin = 0;
    psx_host_set_post_uniform("u_crtres", (float)((int)w + 2 * margin), (float)h, 0.0f, 0.0f);
}

/* ---- modo 2.5D ------------------------------------------------------------ */
static void hd2d_read(void) {
    char v[32];
    g_iss_scene.hd2d = 1;
    opt(PKG_HD2D, "hd2d", "luz", v, sizeof v);
    g_iss_scene.hd2d_light = !strcmp(v, "meio-dia") ? 1 : (!strcmp(v, "noite") ? 2 : (!strcmp(v, "tarde") ? 0 : -1));
    g_iss_scene.hd2d_strength = opt_int(PKG_HD2D, "hd2d", "intensidade", 100);
    opt(PKG_HD2D, "hd2d", "hud", v, sizeof v);
    g_iss_scene.hd2d_hide_hud = strcmp(v, "visivel") != 0;
}
static void hd2d_activate(void) { hd2d_read(); iss_scene_alloc(); post_apply(); }
static int hd2d_changed(const char *id, const char *value) { (void)id; (void)value; hd2d_read(); return 1; }
static void hd2d_reset(void) { g_iss_scene.hd2d = 0; iss_scene_session_reset(); }

/* ---- relogio de quadros --------------------------------------------------- */
/* iss_scene conta vblanks (folga do "estamos na partida?"). Cada plugin ativo
 * recebe o vblank; so um deles avanca o relogio, para nao contar em dobro:
 * widescreen, senao camera, senao 2.5D. */
static void camera_vblank(void) {
    if (!g_iss_scene.wide) iss_scene_vblank_tick();
    iss_scene_widen_cull();
}
static void wide_vblank(void) {
    iss_scene_vblank_tick();
    iss_scene_widen_cull();
}
static void hd2d_vblank(void) {
    if (!g_iss_scene.wide && !g_iss_scene.zoom) iss_scene_vblank_tick();
}

PSX_MOD_CONSTRUCTOR(iss_register_mods) {
    (void)psx_mod_register_activation_plugin("iss.camera", camera_activate);
    (void)psx_mod_register_option_changed_plugin("iss.camera", camera_changed);
    (void)psx_mod_register_session_reset_plugin("iss.camera", camera_reset);
    (void)psx_mod_register_vblank_plugin("iss.camera", camera_vblank);
    (void)psx_mod_register_savestate_plugin("iss.camera", iss_scene_widen_cull);

    (void)psx_mod_register_activation_plugin("iss.widescreen", wide_activate);
    (void)psx_mod_register_session_reset_plugin("iss.widescreen", wide_reset);
    (void)psx_mod_register_vblank_plugin("iss.widescreen", wide_vblank);
    (void)psx_mod_register_savestate_plugin("iss.widescreen", iss_scene_widen_cull);

    (void)psx_mod_register_activation_plugin("iss.crt", crt_activate);
    (void)psx_mod_register_option_changed_plugin("iss.crt", crt_changed);
    (void)psx_mod_register_session_reset_plugin("iss.crt", crt_reset);
    (void)psx_mod_register_vblank_plugin("iss.crt", crt_vblank);

    (void)psx_mod_register_activation_plugin("iss.hd2d", hd2d_activate);
    (void)psx_mod_register_option_changed_plugin("iss.hd2d", hd2d_changed);
    (void)psx_mod_register_session_reset_plugin("iss.hd2d", hd2d_reset);
    (void)psx_mod_register_vblank_plugin("iss.hd2d", hd2d_vblank);
}
