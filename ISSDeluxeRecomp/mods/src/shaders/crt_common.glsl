// ISS Deluxe - filtro CRT: tabela de presets e pre-visualizacao (comum aos dois passos).
//   u_crtres.xy = resolucao nativa do jogo (ex.: 256x240)
//   u_sel = x: preset (0..N-1), y: pre-visualizacao (0 desligada, 1 tela dividida
//           original|filtro, 2 faixas com todos os presets), z: intensidade (1 = 100%),
//           w: curvatura (-1 a do preset, 0 desligada, 1 ligada)
#define CRT_PRESETS 7
// forca das scanlines, largura minima e maxima do feixe, nitidez horizontal
const vec4 P_BEAM[CRT_PRESETS] = vec4[CRT_PRESETS](
    vec4(0.55, 0.38, 0.62, 0.35),   // 1 TV de tubo (video composto)
    vec4(0.70, 0.32, 0.55, 0.70),   // 2 Trinitron (RGB)
    vec4(0.90, 0.26, 0.42, 0.90),   // 3 Monitor profissional (PVM)
    vec4(0.80, 0.30, 0.60, 0.55),   // 4 Fliperama
    vec4(0.35, 0.45, 0.70, 0.20),   // 5 VHS / antena
    vec4(0.45, 0.42, 0.60, 0.95),   // 6 Scanlines leves
    vec4(0.30, 0.45, 0.62, 0.85));  // 7 Monitor de PC
// tipo de mascara (0 nenhuma, 1 grade, 2 slot, 3 pontos), forca, tamanho (0 auto), ganho
const vec4 P_MASK[CRT_PRESETS] = vec4[CRT_PRESETS](
    vec4(2.0, 0.35, 0.0, 1.12),
    vec4(1.0, 0.40, 0.0, 1.10),
    vec4(1.0, 0.25, 0.0, 1.05),
    vec4(2.0, 0.50, 0.0, 1.18),
    vec4(2.0, 0.25, 0.0, 1.08),
    vec4(0.0, 0.00, 0.0, 1.00),
    vec4(3.0, 0.30, 0.0, 1.08));
// curvatura, raio do canto, vinheta, halacao
const vec4 P_SHAPE[CRT_PRESETS] = vec4[CRT_PRESETS](
    vec4(0.12, 0.06, 0.60, 0.18),
    vec4(0.04, 0.03, 0.30, 0.12),
    vec4(0.00, 0.00, 0.10, 0.06),
    vec4(0.16, 0.08, 0.70, 0.22),
    vec4(0.14, 0.07, 0.80, 0.25),
    vec4(0.00, 0.00, 0.00, 0.00),
    vec4(0.03, 0.02, 0.20, 0.08));
// saturacao, gama do tubo, ruido, cintilacao
const vec4 P_TONE[CRT_PRESETS] = vec4[CRT_PRESETS](
    vec4(1.08, 2.40, 0.03, 0.30),
    vec4(1.10, 2.40, 0.00, 0.00),
    vec4(1.00, 2.30, 0.00, 0.00),
    vec4(1.20, 2.50, 0.02, 0.20),
    vec4(0.95, 2.30, 0.08, 0.60),
    vec4(1.00, 2.20, 0.00, 0.00),
    vec4(1.00, 2.25, 0.00, 0.00));
// sinal: borrao de croma, borrao de luma, ruido, fantasma
const vec4 P_SIG[CRT_PRESETS] = vec4[CRT_PRESETS](
    vec4(3.0, 0.6, 0.04, 0.0),
    vec4(0.0, 0.0, 0.00, 0.0),
    vec4(0.0, 0.0, 0.00, 0.0),
    vec4(1.2, 0.3, 0.02, 0.0),
    vec4(5.0, 1.2, 0.25, 0.5),
    vec4(0.0, 0.0, 0.00, 0.0),
    vec4(0.0, 0.0, 0.00, 0.0));
// sinal: ondulacao (VHS), franja de cor, saturacao do sinal
const vec4 P_SIG2[CRT_PRESETS] = vec4[CRT_PRESETS](
    vec4(0.0, 0.5, 1.05, 0.0),
    vec4(0.0, 0.0, 1.00, 0.0),
    vec4(0.0, 0.0, 1.00, 0.0),
    vec4(0.0, 0.2, 1.00, 0.0),
    vec4(1.2, 0.8, 0.90, 0.0),
    vec4(0.0, 0.0, 1.00, 0.0),
    vec4(0.0, 0.0, 1.00, 0.0));

// Preset em vigor neste pixel; -1 = mostrar a imagem original (lado esquerdo da
// tela dividida). `edge` recebe 1 sobre as linhas divisorias.
int crt_preset_at(vec2 uv, out float edge) {
    edge = 0.0;
    int mode = int(u_sel.y + 0.5);
    int sel = clamp(int(u_sel.x + 0.5), 0, CRT_PRESETS - 1);
    float px = 1.5 / u_size.x;
    if (mode == 1) {
        if (abs(uv.x - 0.5) < px) edge = 1.0;
        return uv.x < 0.5 ? -1 : sel;
    }
    if (mode == 2) {
        float f = uv.x * float(CRT_PRESETS);
        float d = abs(f - floor(f + 0.5)) / float(CRT_PRESETS);
        if (d < px && f > 0.5 && f < float(CRT_PRESETS) - 0.5) edge = 1.0;
        return clamp(int(f), 0, CRT_PRESETS - 1);
    }
    return sel;
}

float hash12(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
}
