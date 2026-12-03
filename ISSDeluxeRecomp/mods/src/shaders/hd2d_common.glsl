// ISS Deluxe - modo 2.5D: funcoes comuns.
//   u_native = x: largura visivel em pixels do jogo (256 + 2*margem do widescreen),
//              y, z: circulos de jogador selecionado (centro codificado como os
//                    pes em hd2d_shadow.glsl; 0 = nenhum), w: escala da camera
//   (o renderizador aceita ate 8 uniforms por passada: a altura, sempre 240, e
//   a margem, que sai da largura, nao ocupam espaco)
// Coordenadas "do jogo": pixels nativos, origem no canto superior esquerdo da
// area 4:3 original, y para baixo (as mesmas dos sprites).
const float NATIVE_H = 240.0;
vec2 native_size() { return vec2(u_native.x, NATIVE_H); }
float native_margin() { return (u_native.x - 256.0) * 0.5; }
vec2 to_game(vec2 uv) { return vec2(uv.x * u_native.x - native_margin(), (1.0 - uv.y) * NATIVE_H); }
vec2 to_uv(vec2 p) { return vec2((p.x + native_margin()) / u_native.x, 1.0 - p.y / NATIVE_H); }

// Para onde cai a sombra, em pixels por pixel de altura do sprite.
//   0 tarde (sol baixo, sombras longas)  1 meio-dia (curtas)  2 noite (refletores)
vec2 shadow_dir(int light, int which) {
    if (light == 1) return vec2(0.32, 0.22);
    if (light == 2) return which == 0 ? vec2(0.85, 0.26) : vec2(-0.85, 0.26);
    return vec2(1.05, 0.34);
}

float hash12(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
}
float vnoise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash12(i), hash12(i + vec2(1.0, 0.0)), f.x),
               mix(hash12(i + vec2(0.0, 1.0)), hash12(i + vec2(1.0, 1.0)), f.x), f.y);
}
