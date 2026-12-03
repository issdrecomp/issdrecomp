// ISS Deluxe - modo 2.5D, passo de sombras.
// Entrada: u_src = imagem do jogo.
// u_e0..u_e6 = ate 27 "pes" de sprites, um por componente:
//   valor = (x + 128) + 512 * (y + 16) + 262144 * (meia largura / 2)
// O ultimo componente (u_e6.w) traz a iluminacao (0 tarde, 1 meio-dia, 2 noite).
// Saida: r = sombra projetada, g = mascara de sprite (suave), b = oclusao de contato.
// (hd2d_common.glsl e colado antes deste arquivo.)
//
// O formato do jogador sai da propria imagem: dentro da caixa de cada sprite
// (pes, meia largura e ate hmax de altura), um pixel e do jogador quando a cor
// dele difere do gramado da mesma linha logo a esquerda e a direita da caixa
// (as faixas do campo mantem a cor ao longo da linha). A mascara de efeitos do
// renderizador nao serve aqui: os sprites texturizados da partida nao mexem
// nela (medido com uma cadeia de depuracao; ver iss_scene.c).

vec3 src_at(vec2 p) { return textureLod(u_src, to_uv(p), 0.0).rgb; }

// 1 = pixel do sprite cuja caixa e (F, hw), 0 = gramado. O gramado de
// referencia sao amostras logo fora da caixa: na mesma linha (faixas) e em
// alturas diferentes nos dois lados (o xadrez diagonal tem dois tons, e o pixel
// e gramado se for parecido com qualquer um deles).
// Faixa da elipse do circulo de jogador selecionado (32x16 no jogo). O centro
// vem em u_native.y / u_native.z: (x + 128) + 512 * (y + 16), 0 = nenhum.
float ring_band(vec2 p, float code) {
    if (code < 1.0) return 0.0;
    float fy = floor(code / 512.0);
    vec2 c = vec2(code - fy * 512.0 - 128.0, fy - 16.0);
    vec2 h = vec2(16.0, 8.0) * u_native.w;
    float e = length((p - c) / h);
    return (e > 0.55 && e < 1.15) ? 1.0 : 0.0;
}

float key(vec2 p, vec2 F, float hw, float hmax) {
    if (max(ring_band(p, u_native.y), ring_band(p, u_native.z)) > 0.5) return 0.0;
    vec3 c = src_at(p);
    float xl = F.x - hw - 2.5, xr = F.x + hw + 2.5;
    float d = min(length(c - src_at(vec2(xl, p.y))), length(c - src_at(vec2(xr, p.y))));
    d = min(d, length(c - src_at(vec2(xl, p.y - 4.0))));
    d = min(d, length(c - src_at(vec2(xr, p.y - 4.0))));
    d = min(d, length(c - src_at(vec2(xl, p.y + 4.0))));
    d = min(d, length(c - src_at(vec2(xr, p.y + 4.0))));
    d = min(d, length(c - src_at(vec2(F.x - hw * 0.5, F.y - hmax - 2.5))));
    d = min(d, length(c - src_at(vec2(F.x + hw * 0.5, F.y - hmax - 2.5))));
    return smoothstep(0.09, 0.18, d);
}

vec3 decode(float code) {
    float hw = floor(code / 262144.0);
    float r = code - hw * 262144.0;
    float fy = floor(r / 512.0);
    return vec3(r - fy * 512.0 - 128.0, fy - 16.0, hw * 2.0 + 3.0);
}

// sombra que o sprite `code` projeta no ponto P do gramado
float ent_shadow(float code, vec2 P, vec2 L, float hmax) {
    if (code < 1.0) return 0.0;
    vec3 e = decode(code);
    vec2 F = e.xy;
    float hw = e.z;
    float h = (P.y - F.y) / L.y;         // altura do ponto do sprite cuja sombra cai aqui
    if (h < 0.0 || h > hmax) return 0.0;
    float sx = P.x - h * L.x;            // coluna desse ponto
    if (abs(sx - F.x) > hw) return 0.0;
    float m = key(vec2(sx, F.y - h - 0.5), F, hw, hmax);
    return m * (1.0 - 0.45 * h / hmax);
}

// mascara do sprite em P e oclusao de contato (elipse sob os pes)
vec2 ent_body(float code, vec2 P, float hmax) {
    if (code < 1.0) return vec2(0.0);
    vec3 e = decode(code);
    vec2 F = e.xy;
    float hw = e.z;
    vec2 q = (P - F - vec2(0.0, 0.5)) / vec2(hw * 0.75 + 1.5, 2.0 + 1.5 * u_native.w);
    float ao = exp(-dot(q, q));
    float m = 0.0;
    if (abs(P.x - F.x) <= hw && P.y <= F.y + 0.5 && P.y >= F.y - hmax) m = key(P, F, hw, hmax);
    return vec2(m, ao);
}

void main() {
    vec4 E[7] = vec4[7](u_e0, u_e1, u_e2, u_e3, u_e4, u_e5, u_e6);
    vec2 P = to_game(v_uv);
    int light = int(u_e6.w + 0.5);
    float hmax = 52.0 * u_native.w;
    vec2 L0 = shadow_dir(light, 0), L1 = shadow_dir(light, 1);
    float s0 = 0.0, s1 = 0.0, m = 0.0, ao = 0.0;
    for (int i = 0; i < 7; i++) {
        for (int k = 0; k < 4; k++) {
            if (i == 6 && k == 3) break;          // u_e6.w e a iluminacao
            float code = E[i][k];
            s0 = max(s0, ent_shadow(code, P, L0, hmax));
            if (light == 2) s1 = max(s1, ent_shadow(code, P, L1, hmax));
            vec2 b = ent_body(code, P, hmax);
            m = max(m, b.x);
            ao = max(ao, b.y);
        }
    }
    float s = light == 2 ? 0.6 * s0 + 0.6 * s1 : s0;
    o = vec4(clamp(s, 0.0, 1.0), m, ao * 0.8, 1.0);
}
