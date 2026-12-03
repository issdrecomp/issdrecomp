/*
 * iss.aprimoramento: taxa de quadros alta e carregamento otimizado.
 *
 * Taxa de quadros. O ISS PAL roda a logica a 50 Hz; isso nao muda. O
 * apresentador OpenGL do runtime (docs/FRAME_RATE.md) mostra a imagem a 100,
 * 120, 144 ou 240 Hz e preenche os intervalos misturando dois quadros
 * completos do jogo. A fonte FLIP conta so as trocas reais de buffer, entao um
 * trecho que o jogo atualiza a 25 Hz tambem e misturado por inteiro. Nenhum
 * dado da RAM, do VRAM, do audio ou dos timers do jogo e alterado.
 *
 * Carregamento. Nada e acelerado no relogio: o jogo roda a 50 Hz o tempo todo
 * (sem o turbo generico do runtime, que tratava a narracao lida do CD durante
 * a partida como "carga" e acelerava o jogo aos trancos). O que muda e o
 * trabalho das cargas do proprio jogo:
 *  - leituras bloqueantes do jogo: a CdRead da biblioteca (0x8010FDF4) e
 *    observada, e so quando quem chama e um carregador do jogo verificado
 *    (lista kLoaderCallers: arquivos, bancos de efeitos, nomes das selecoes,
 *    diretorio do CD) o CD entrega os setores sem a espera mecanica, ate a
 *    leitura parar. A narracao da partida (VO049.BIN, chamador 0x800F31E4),
 *    a musica e os videos nunca entram: o CD deles e o original. O override
 *    so observa (recusa e o original roda): o jogo troca de thread durante as
 *    cargas, entao envolver a chamada nao e seguro; o fim da janela e visto
 *    no vblank;
 *  - miolo da descompressao das imagens PIC (0x8001E050, chamado pelos dois
 *    decodificadores): codigo do proprio jogo, so CPU e RAM, rodado inteiro
 *    com o mesmo resultado, mas em tempo zero de maquina. O envio a VRAM e o
 *    resto dos decodificadores seguem no tempo normal. Com orcamento: se
 *    passar dele, o tempo volta a ser cobrado (nada trava).
 * Cada servico fica no anel do runtime (TCP resident_events, op "iss.carga.*").
 */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#include "cdrom.h"
#include "cpu_state.h"
#include "func_override.h"
#include "mod_plugins.h"
#include "mod_resident.h"

#define PKG "iss.aprimoramento"

static void opt(const char *feature, const char *id, char *out, unsigned size) {
    out[0] = '\0';
    (void)psx_mod_option_value(PKG, feature, id, out, size);
}

/* ---- taxa de quadros ------------------------------------------------------ */
static uint32_t blend_from_value(const char *v) {
    if (strcmp(v, "linear") == 0) return PSX_MOD_FRAME_INTERPOLATION_LINEAR;
    if (strcmp(v, "nitida") == 0) return PSX_MOD_FRAME_INTERPOLATION_HOLD;
    return PSX_MOD_FRAME_INTERPOLATION_MOTION_ADAPTIVE;
}

static uint32_t fps_from_option(void) {
    char v[32];
    opt("quadros", "fps", v, sizeof v);
    switch (v[0] ? strtol(v, NULL, 10) : 120) {
    case 100: return 100u;
    case 144: return 144u;
    case 240: return 240u;
    default:  return 120u;
    }
}

static void quadros_activate(void) {
    char v[32];
    opt("quadros", "suavizacao", v, sizeof v);
    (void)psx_mod_set_frame_interpolation_source(PSX_MOD_FRAME_SOURCE_FLIP);
    (void)psx_mod_set_frame_interpolation_blend(blend_from_value(v));
    (void)psx_mod_set_frame_interpolation(fps_from_option());
}

/* So a suavizacao muda com o jogo aberto; a taxa vale no proximo inicio. */
static int quadros_changed(const char *id, const char *value) {
    if (!id || strcmp(id, "suavizacao") != 0 || !value) return 0;
    return psx_mod_set_frame_interpolation_blend(blend_from_value(value)) ? 1 : 0;
}

/* ---- carregamento --------------------------------------------------------- */
#define ISS_CDREAD_FN   0x8010FDF4u    /* CdRead da biblioteca PsyQ */
#define ISS_PIC_CORE_FN 0x8001E050u    /* miolo da descompressao PIC */
#define ISS_CD_INSTANT  0              /* divisor 0 = agendador instantaneo */
#define ISS_CD_BUDGET   32             /* setores por quadro no instantaneo */
/* Fecha a janela mesmo sem ver a leitura terminar (~6 s): nunca deixa o CD
 * rapido preso. */
#define ISS_WINDOW_MAX_VBLANKS 300
/* Teto de ciclos para uma descompressao em tempo zero (~0,6 s de maquina). */
#define ISS_PIC_BUDGET  20000000u

static int s_on;            /* recurso ativo nesta sessao */
static int s_window;        /* CD rapido: entre a entrada do carregador e o fim da leitura */
static int s_window_vblanks;
static int s_window_read;   /* a leitura da janela ja comecou */
static int s_in_pic;        /* guarda de reentrada */

static void window_close(void) {
    s_window = 0;
    cdrom_set_speed(1);
    psx_resident_record("iss.carga.fim", UINT32_MAX, 0, (uint32_t)s_window_vblanks, 1);
}

/* Retornos de CdRead dos carregadores bloqueantes (CdRead + CdReadSync),
 * conferidos em execucao contra os arquivos lidos (mods/README.md). */
static const uint32_t kLoaderCallers[] = {
    0x8001B828u,  /* 0x8001B7D4: arquivos (TIM, MODE, OPEN, COIN, DATA, STAGE) */
    0x800CB6CCu,  /* 0x800CB4F8: bancos de efeitos SOUND/WAVE*.BIN */
    0x800CB814u,  /* 0x800CB730: nomes das selecoes SOUND/COUNTRY* */
    0x800CB930u,  /* 0x800CB730: idem, segunda selecao */
    0x8010F99Cu,  /* CdSearchFile: setor do diretorio antes de cada arquivo */
};

static int is_loader_caller(uint32_t ra) {
    for (unsigned i = 0; i < sizeof kLoaderCallers / sizeof kLoaderCallers[0]; i++)
        if (kLoaderCallers[i] == ra) return 1;
    return 0;
}

/* Observa a CdRead e recusa: o original roda como sempre. */
static int cdread_observe(CPUState *cpu) {
    if (!s_on || !is_loader_caller(cpu->gpr[31])) return 0;
    s_window = 1;
    s_window_vblanks = 0;
    s_window_read = 0;
    cdrom_set_speed(ISS_CD_INSTANT);
    psx_resident_record("iss.carga.inicio", UINT32_MAX, cpu->gpr[31], cpu->gpr[4], 1);
    return 0;
}

static void carregamento_vblank(void) {
    if (!s_window) return;
    s_window_vblanks++;
    const int reading = cdrom_data_read_active();
    if (reading) s_window_read = 1;
    if ((s_window_read && !reading) || s_window_vblanks >= ISS_WINDOW_MAX_VBLANKS)
        window_close();
}

static int pic_core(CPUState *cpu) {
    if (!s_on || s_in_pic) return 0;
    s_in_pic = 1;
    int charged = 0;
    uint64_t counted = 0;
    const uint32_t v0 = psx_mod_call_guest_uncharged_counted(
        cpu, ISS_PIC_CORE_FN, cpu->gpr[31], cpu->gpr[4], cpu->gpr[5],
        cpu->gpr[6], cpu->gpr[7], ISS_PIC_BUDGET, &charged, &counted);
    s_in_pic = 0;
    cpu->gpr[2] = v0;
    psx_resident_record("iss.carga.pic", UINT32_MAX, 0,
                        counted > UINT32_MAX ? UINT32_MAX : (uint32_t)counted,
                        !charged);
    return 1;
}

static void carregamento_activate(void) {
    s_on = 1;
    cdrom_set_instant_rate(ISS_CD_BUDGET);
}

static void carregamento_reset(void) {
    s_on = 0;
    s_window = 0;
    s_in_pic = 0;
}

/* Savestates guardam a velocidade do CD (e nunca caem dentro de uma janela
 * aberta de forma util). Volta ao original: so o carregador a acelera. Um save
 * da versao anterior do mod (CD rapido o tempo todo) tambem fica certo. */
static void carregamento_restored(void) {
    if (!s_on) return;
    s_window = 0;
    cdrom_set_game_speed(1);
    cdrom_set_speed(1);
}

PSX_MOD_CONSTRUCTOR(iss_register_aprimoramento) {
    (void)psx_mod_register_activation_plugin("iss.quadros", quadros_activate);
    (void)psx_mod_register_option_changed_plugin("iss.quadros", quadros_changed);

    (void)psx_mod_register_activation_plugin("iss.carregamento",
                                             carregamento_activate);
    (void)psx_mod_register_session_reset_plugin("iss.carregamento",
                                                carregamento_reset);
    (void)psx_mod_register_vblank_plugin("iss.carregamento", carregamento_vblank);
    (void)psx_mod_register_savestate_plugin("iss.carregamento",
                                            carregamento_restored);

    /* Guardas: as primeiras instrucoes de cada funcao no SLES_005.11. */
    static const uint32_t kCdRead[4]  = { 0x27BDFFE8u, 0x3C028016u, 0x24420DC8u, 0xAFBF0010u };
    static const uint32_t kPicCore[4] = { 0x8F830014u, 0x27BDFFE0u, 0xAFBF0018u, 0xAFB10014u };
    /* A CdRead so e observada (recusa sempre): credito 0, o original cobra o
     * proprio tempo. O miolo PIC e substituido pela chamada sem custo. */
    (void)func_override_add_guarded("iss.carga:cdread", ISS_CDREAD_FN, cdread_observe,
                                    kCdRead, 4, 0);
    (void)func_override_add_guarded("iss.carga:pic", ISS_PIC_CORE_FN, pic_core,
                                    kPicCore, 4, FO_CREDIT_SELF);
}
