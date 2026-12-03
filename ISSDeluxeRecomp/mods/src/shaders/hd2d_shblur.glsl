// ISS Deluxe - modo 2.5D: desfoque leve das sombras (uma direcao por passada).
// Entrada u_tex = saida de hd2d_shadow.glsl. Desfoca r (sombra projetada) e
// b (contato); g (mascara do sprite) passa nitida, porque o volume e a borda
// iluminada dos jogadores dependem dela. Mesmo kernel do builtin:blur.
void main() {
    vec2 d = u_dir * u_rcp;
    vec4 c0 = textureLod(u_tex, v_uv, 0.0);
    vec2 c = c0.rb * 0.2270270;
    c += (textureLod(u_tex, v_uv + d * 1.3846154, 0.0).rb + textureLod(u_tex, v_uv - d * 1.3846154, 0.0).rb) * 0.3162162;
    c += (textureLod(u_tex, v_uv + d * 3.2307692, 0.0).rb + textureLod(u_tex, v_uv - d * 3.2307692, 0.0).rb) * 0.0702703;
    o = vec4(c.x, c0.g, c.y, 1.0);
}
