/* ISS Deluxe - estado compartilhado dos mods do jogo (mods/src). */
#ifndef ISS_MODS_H
#define ISS_MODS_H

#ifdef __cplusplus
extern "C" {
#endif

typedef struct IssSceneConfig {
    int zoom;            /* 0 padrao, 1 = 1,33x, 2 = 1,6x, 3 = 2x mais longe */
    int wide;            /* widescreen: o campo ocupa as margens */
    int hd2d;            /* modo 2.5D ligado */
    int hd2d_light;      /* -1 automatica (hora da partida), 0 tarde, 1 meio-dia, 2 noite */
    int hd2d_strength;   /* 0..150 (%) */
    int hd2d_hide_hud;   /* esconde placar, relogio, radar e nomes durante a partida */
    int hud_hide;        /* HUD personalizado: 1 esconde placar e relogio originais,
                          * 2 radar e nomes, 3 os dois */
} IssSceneConfig;

extern IssSceneConfig g_iss_scene;

void iss_scene_alloc(void);
void iss_scene_session_reset(void);
int  iss_scene_in_match(void);
void iss_scene_widen_cull(void);
void iss_scene_vblank_tick(void);   /* uma vez por vblank (ver iss_mods.c) */

/* Fontes GLSL embutidas (geradas pelo CMake a partir de mods/src/shaders). */
typedef struct IssShaderFile { const char *name; const char *text; } IssShaderFile;
extern const IssShaderFile g_iss_shader_files[];
extern const int g_iss_shader_file_count;

/* Arquivos do HUD personalizado embutidos (gerados pelo CMake a partir de
 * mods/src/hud: fontes padrao e layout de exemplo). */
typedef struct IssEmbeddedFile { const char *name; const unsigned char *data; unsigned size; } IssEmbeddedFile;
extern const IssEmbeddedFile g_iss_hud_files[];
extern const int g_iss_hud_file_count;

#ifdef __cplusplus
}
#endif
#endif
