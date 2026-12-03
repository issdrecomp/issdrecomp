// ISS Deluxe - filtro CRT, passo final: o tubo (feixe, mascara de fosforo, vidro).
// Entradas: u_tex = saida do passo de sinal, u_glow = versao borrada dela,
//           u_orig = imagem sem filtro (para a tela dividida).
// (crt_common.glsl e colado antes deste arquivo.)
float g_gamma;

vec3 to_lin(vec3 c) { return pow(max(c, vec3(0.0)), vec3(g_gamma)); }

vec3 texel(vec2 ipos) {
    vec2 uv = (ipos + 0.5) / u_crtres.xy;
    if (uv.x < 0.0 || uv.x > 1.0 || uv.y < 0.0 || uv.y > 1.0) return vec3(0.0);
    return to_lin(textureLod(u_tex, uv, 0.0).rgb);
}

// uma linha de varredura: filtro gaussiano horizontal sobre os pixels nativos
vec3 scan_row(vec2 p, float row, float sharp) {
    float x0 = floor(p.x - 0.5);
    float f = p.x - 0.5 - x0;
    float k = mix(1.2, 9.0, sharp);
    float wa = exp2(-k * (f + 1.0) * (f + 1.0));
    float wb = exp2(-k * f * f);
    float wc = exp2(-k * (1.0 - f) * (1.0 - f));
    float wd = exp2(-k * (2.0 - f) * (2.0 - f));
    vec3 c = texel(vec2(x0 - 1.0, row)) * wa + texel(vec2(x0, row)) * wb +
             texel(vec2(x0 + 1.0, row)) * wc + texel(vec2(x0 + 2.0, row)) * wd;
    return c / (wa + wb + wc + wd);
}

float beam_w(float d, vec3 c, vec4 beam) {
    float l = max(c.r, max(c.g, c.b));
    float w = mix(beam.y, beam.z, l);
    return exp2(-(d * d) / (w * w));
}

vec3 phosphor_mask(vec2 fc, vec4 mask) {
    float type = mask.x;
    if (type < 0.5 || mask.y <= 0.0) return vec3(1.0);
    float sz = mask.z > 0.0 ? mask.z : max(1.0, floor(u_size.y / 1080.0 + 0.5));
    vec2 q = floor(fc / sz);
    vec3 m;
    if (type < 1.5) {            // grade de abertura: faixas verticais RGB
        float t = mod(q.x, 3.0);
        m = t < 0.5 ? vec3(1.0, 0.0, 0.0) : (t < 1.5 ? vec3(0.0, 1.0, 0.0) : vec3(0.0, 0.0, 1.0));
    } else if (type < 2.5) {     // slot mask: triades com linhas alternadas
        float col = floor(q.x / 3.0);
        float t = mod(q.x, 3.0);
        m = t < 0.5 ? vec3(1.0, 0.0, 0.0) : (t < 1.5 ? vec3(0.0, 1.0, 0.0) : vec3(0.0, 0.0, 1.0));
        float yy = mod(q.y + (mod(col, 2.0) < 0.5 ? 0.0 : 2.0), 4.0);
        if (yy < 0.5) m *= 0.0;
    } else {                     // mascara de pontos
        float t = mod(q.x + (mod(q.y, 2.0) < 0.5 ? 0.0 : 1.5), 3.0);
        m = t < 1.0 ? vec3(1.0, 0.0, 0.0) : (t < 2.0 ? vec3(0.0, 1.0, 0.0) : vec3(0.0, 0.0, 1.0));
    }
    return mix(vec3(1.0), m * 1.5 + 0.25, clamp(mask.y, 0.0, 1.0));
}

// numeros 1..9 em 3x5 (um bit por pixel, linha de cima primeiro)
float digit(int n, vec2 p) {
    if (p.x < 0.0 || p.x >= 3.0 || p.y < 0.0 || p.y >= 5.0) return 0.0;
    int rows[10] = int[10](0x7B6F, 0x2C97, 0x73E7, 0x73CF, 0x5BC9, 0x79CF, 0x79EF, 0x7249, 0x7BEF, 0x7BCF);
    int bit = 14 - (int(p.y) * 3 + int(p.x));
    return float((rows[clamp(n, 0, 9)] >> bit) & 1);
}

void main() {
    float sep;
    int id = crt_preset_at(v_uv, sep);
    int mode = int(u_sel.y + 0.5);
    vec3 outc;
    if (id < 0) {
        outc = textureLod(u_orig, v_uv, 0.0).rgb;
    } else {
        vec4 beam = P_BEAM[id], mask = P_MASK[id], shape = P_SHAPE[id], tone = P_TONE[id];
        float amt = u_sel.z;
        beam.x = clamp(beam.x * amt, 0.0, 1.0);
        mask.y = clamp(mask.y * amt, 0.0, 1.0);
        if (u_sel.w > -0.5) {
            if (u_sel.w < 0.5) shape.xy = vec2(0.0);
            else if (shape.x <= 0.0) shape.xy = vec2(0.10, 0.05);
        }
        if (mode != 0) shape.xy = vec2(0.0);   // a pre-visualizacao nao curva a tela
        g_gamma = tone.y;

        vec2 c = v_uv * 2.0 - 1.0;
        float k = shape.x;
        vec2 w = c * (1.0 + k * vec2(c.y * c.y, c.x * c.x) * 0.5) / (1.0 + k * 0.5);
        vec2 uv = w * 0.5 + 0.5;
        vec2 e = abs(w);
        float r = shape.y;
        float edge = (e.x <= 1.0 && e.y <= 1.0) ? 1.0 : 0.0;
        if (r > 0.0) {
            vec2 dq = max(e - (1.0 - r), 0.0);
            edge = 1.0 - smoothstep(r - 0.006, r + 0.002, length(dq));
        }

        vec2 p = uv * u_crtres.xy;
        float y0 = floor(p.y - 0.5);
        float fy = p.y - 0.5 - y0;
        vec3 a = scan_row(p, y0, beam.w);
        vec3 b = scan_row(p, y0 + 1.0, beam.w);
        float wa = beam_w(fy, a, beam), wb = beam_w(1.0 - fy, b, beam);
        vec3 lit = a * wa + b * wb;
        vec3 soft = mix(a, b, smoothstep(0.0, 1.0, fy));
        // com menos de ~3 px de janela por linha nao ha como desenhar o feixe
        float s = beam.x * smoothstep(1.6, 3.0, u_size.y / u_crtres.y);
        vec3 col = mix(soft, lit * (1.0 + 0.35 * s), s);

        col += to_lin(textureLod(u_glow, uv, 0.0).rgb) * shape.w;
        col *= phosphor_mask(gl_FragCoord.xy, mask) * mix(1.0, mask.w, clamp(amt, 0.0, 1.0));
        col *= clamp(1.0 - shape.z * dot(c, c) * 0.35, 0.0, 1.0);
        col *= 1.0 - tone.w * 0.04 * (0.5 + 0.5 * sin(u_time * 314.0));
        col = pow(max(col, vec3(0.0)), vec3(1.0 / 2.2));
        float l = dot(col, vec3(0.299, 0.587, 0.114));
        col = mix(vec3(l), col, tone.x);
        col += (hash12(gl_FragCoord.xy + fract(u_time) * 173.1) - 0.5) * tone.z * 0.12;
        outc = clamp(col, 0.0, 1.0) * edge;
    }
    if (mode == 2) {
        // numero do preset no alto de cada faixa (igual a lista de opcoes do mod)
        float cell = max(2.0, floor(u_size.y / 110.0));
        float stripw = u_size.x / float(CRT_PRESETS);
        vec2 fp = vec2(v_uv.x * u_size.x, (1.0 - v_uv.y) * u_size.y);
        vec2 org = vec2((float(id) + 0.5) * stripw - 1.5 * cell, 3.0 * cell);
        vec2 dp = (fp - org) / cell;
        if (dp.x > -1.0 && dp.x < 4.0 && dp.y > -1.0 && dp.y < 6.0)
            outc = mix(vec3(0.0), vec3(1.0, 0.92, 0.2), digit(id + 1, floor(dp)));
    }
    outc = mix(outc, vec3(0.0), sep);
    o = vec4(outc, 1.0);
}
