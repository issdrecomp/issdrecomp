// ISS Deluxe - filtro CRT, passo 1: sinal de video (composto / antena / VHS).
// Entrada: u_tex = imagem do jogo. Saida: imagem "transmitida" (ainda sem o tubo).
// (crt_common.glsl e colado antes deste arquivo.)
const mat3 RGB2YIQ = mat3(0.299, 0.596, 0.211, 0.587, -0.274, -0.523, 0.114, -0.322, 0.312);
const mat3 YIQ2RGB = mat3(1.0, 1.0, 1.0, 0.956, -0.272, -1.106, 0.621, -0.647, 1.703);

vec3 yiq_at(vec2 uv) {
    return RGB2YIQ * textureLod(u_tex, clamp(uv, vec2(0.0), vec2(1.0)), 0.0).rgb;
}

void main() {
    float edge;
    int id = crt_preset_at(v_uv, edge);
    if (id < 0) { o = vec4(textureLod(u_tex, v_uv, 0.0).rgb, 1.0); return; }
    vec4 sig = P_SIG[id], sig2 = P_SIG2[id];
    if (sig.x + sig.y + sig.z + sig.w + sig2.x + sig2.y <= 0.0 && sig2.z == 1.0) {
        o = vec4(textureLod(u_tex, v_uv, 0.0).rgb, 1.0);
        return;
    }
    vec2 uv = v_uv;
    float line = floor(uv.y * u_crtres.y);
    // VHS: cada linha treme um pouco na horizontal
    if (sig2.x > 0.0) {
        float t = floor(u_time * 50.0);
        float j = hash12(vec2(line, t)) - 0.5;
        float slow = sin(uv.y * 7.0 + u_time * 1.7) * 0.5;
        uv.x += (j * 0.6 + slow) * sig2.x / u_crtres.x;
    }
    float px = 1.0 / u_crtres.x;
    vec3 c0 = yiq_at(uv);
    float y = c0.x;
    vec2 iq = c0.yz;
    // luma: nucleo estreito
    if (sig.y > 0.0) {
        float r = sig.y * px;
        y = c0.x * 0.4 + (yiq_at(uv + vec2(r, 0.0)).x + yiq_at(uv - vec2(r, 0.0)).x) * 0.3;
    }
    // croma: nucleo largo (banda estreita do video composto), puxado para a direita
    if (sig.x > 0.0) {
        float r = sig.x * px;
        vec2 acc = iq * 0.20;
        acc += (yiq_at(uv + vec2(r * 0.33, 0.0)).yz + yiq_at(uv - vec2(r * 0.33, 0.0)).yz) * 0.16;
        acc += (yiq_at(uv + vec2(r * 0.66, 0.0)).yz + yiq_at(uv - vec2(r * 0.66, 0.0)).yz) * 0.14;
        acc += (yiq_at(uv + vec2(r, 0.0)).yz + yiq_at(uv - vec2(r * 1.4, 0.0)).yz) * 0.10;
        iq = acc;
    }
    // franja de cor nas bordas de luma (artefato do video composto)
    if (sig2.y > 0.0) {
        float e = yiq_at(uv + vec2(px, 0.0)).x - yiq_at(uv - vec2(px, 0.0)).x;
        float ph = 3.14159265 * (uv.x * u_crtres.x + line * 0.5 + floor(u_time * 25.0) * 0.5);
        iq += vec2(cos(ph), sin(ph)) * e * sig2.y * 0.35;
    }
    // fantasma: copia fraca deslocada
    if (sig.w > 0.0)
        y = mix(y, yiq_at(uv - vec2(6.0 * px, 0.0)).x, sig.w * 0.35);
    iq *= sig2.z;
    // ruido
    if (sig.z > 0.0) {
        float n = hash12(gl_FragCoord.xy + fract(u_time) * 311.7) - 0.5;
        y += n * sig.z * 0.25;
        iq += (vec2(hash12(gl_FragCoord.yx + fract(u_time) * 97.3), n + 0.5) - 0.5) * sig.z * 0.10;
    }
    o = vec4(clamp(YIQ2RGB * vec3(y, iq), 0.0, 1.0), 1.0);
}
