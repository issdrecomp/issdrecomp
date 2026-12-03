// ISS Deluxe - modo 2.5D, composicao final.
// Entradas: u_tex = imagem do jogo, u_blur = imagem desfocada (meia resolucao),
//           u_bloom = brilho espalhado, u_sh = sombras/mascara (hd2d_shadow.glsl;
//           sombra e contato ja com desfoque leve de hd2d_shblur.glsl, mascara nitida).
//   u_scene = x: 1 durante a partida, y: luz (0 tarde, 1 meio-dia, 2 noite),
//             z: intensidade (1 = 100%)
//   u_hud0..3 = caixas do placar/radar em pixels do jogo (x0, y0, x1, y1): ficam intactas
// (hd2d_common.glsl e colado antes deste arquivo.)

// 1 no miolo da caixa, caindo a 0 em 5 pixels ate a borda (sem degrau visivel)
float box_w(vec2 p, vec4 b) {
    if (b.z <= b.x) return 0.0;
    vec2 d = min(p - b.xy, b.zw - p);
    return clamp(min(d.x, d.y) / 5.0, 0.0, 1.0);
}

void main() {
    vec3 src = textureLod(u_tex, v_uv, 0.0).rgb;
    vec2 P = to_game(v_uv);
    if (u_scene.x < 0.5) { o = vec4(src, 1.0); return; }
    // dentro das caixas do placar/radar: so a luz ambiente e a cor (que variam
    // devagar e nao deixam borda); nada de desfoque, sombra, volume ou fachos
    float world = 1.0 - max(max(box_w(P, u_hud0), box_w(P, u_hud1)), max(box_w(P, u_hud2), box_w(P, u_hud3)));
    int light = int(u_scene.y + 0.5);
    float k = clamp(u_scene.z, 0.0, 1.5);
    vec4 sh = textureLod(u_sh, v_uv, 0.0);
    float spr = smoothstep(0.35, 0.65, sh.g) * world;
    // profundidade aparente: a camera olha o campo de cima e de lado, entao o
    // alto da tela esta longe e a base esta perto (0 perto .. 1 longe)
    float depth = 1.0 - P.y / NATIVE_H;

    // --- profundidade de campo (tilt-shift): nitido na faixa central ---------
    float coc = smoothstep(0.17, 0.50, abs(depth - 0.44)) * min(k, 1.0) * world;
    vec2 r = coc * 5.0 / u_size;
    vec3 blur = textureLod(u_blur, v_uv, 0.0).rgb * 0.4;
    blur += (textureLod(u_blur, v_uv + vec2(r.x, r.y), 0.0).rgb + textureLod(u_blur, v_uv + vec2(-r.x, r.y), 0.0).rgb +
             textureLod(u_blur, v_uv + vec2(r.x, -r.y), 0.0).rgb + textureLod(u_blur, v_uv + vec2(-r.x, -r.y), 0.0).rgb) * 0.15;
    vec3 col = mix(src, blur, coc * 0.9);

    // --- luz ------------------------------------------------------------------
    vec3 sun = light == 1 ? vec3(1.06, 1.04, 0.98) : (light == 2 ? vec3(0.95, 1.0, 1.12) : vec3(1.16, 1.0, 0.78));
    vec3 amb = light == 1 ? vec3(0.90, 0.95, 1.02) : (light == 2 ? vec3(0.42, 0.50, 0.74) : vec3(0.74, 0.80, 0.98));
    vec2 L = shadow_dir(light, 0);
    vec2 sc = P / native_size();
    // a luz vem do lado oposto ao da sombra: clareia de la para ca
    float sweep = clamp(0.62 - dot(sc - 0.5, normalize(L)) * 0.55, 0.0, 1.0);
    if (light == 2) {
        // refletores: pocas de luz vindas dos quatro cantos
        float pool = 0.0;
        pool += exp(-3.5 * length(sc - vec2(0.10, 0.08)));
        pool += exp(-3.5 * length(sc - vec2(0.90, 0.08)));
        pool += exp(-3.8 * length(sc - vec2(0.08, 0.96)));
        pool += exp(-3.8 * length(sc - vec2(0.92, 0.96)));
        sweep = clamp(0.22 + pool * 0.60, 0.0, 1.0);
    }
    vec3 lit = mix(amb, sun, sweep);

    // sombras projetadas no gramado (mais fracas sobre outros sprites)
    float shadow = sh.r * mix(1.0, 0.35, spr) * world;
    float contact = sh.b * (1.0 - spr) * 0.5 * world;
    vec3 shade_tint = light == 2 ? vec3(0.50, 0.52, 0.66) : vec3(0.46, 0.50, 0.62);
    lit *= mix(vec3(1.0), shade_tint, clamp(shadow * 0.85 + contact, 0.0, 1.0));

    // volume nos sprites: a borda virada para a luz acende, a oposta escurece
    vec2 step_uv = normalize(L) * 1.6 * u_native.w / native_size() * vec2(1.0, -1.0);
    float toward = textureLod(u_sh, v_uv - step_uv, 0.0).g;   // vizinho no lado da luz
    float away = textureLod(u_sh, v_uv + step_uv, 0.0).g;
    float rim = clamp(sh.g - toward, 0.0, 1.0) * spr;
    float core = clamp(sh.g - away, 0.0, 1.0) * spr;
    lit += sun * rim * 0.55;
    lit *= 1.0 - core * 0.30;

    col *= mix(vec3(1.0), lit, min(k, 1.0) * mix(0.35, 1.0, world));

    // --- fachos de luz ---------------------------------------------------------
    if (light != 1) {
        float q = (sc.x * 1.0 + sc.y * (light == 2 ? 0.0 : 0.55)) * 7.0;
        float beam = vnoise(vec2(q, u_time * 0.05)) * vnoise(vec2(q * 2.3 + 4.0, u_time * 0.08));
        beam = pow(beam, 1.6) * (0.35 + 0.65 * depth);
        col += sun * beam * (light == 2 ? 0.10 : 0.16) * k * (1.0 - 0.6 * spr) * world;
    }

    // --- nevoa de distancia, brilho, cor ---------------------------------------
    vec3 haze = light == 2 ? vec3(0.10, 0.13, 0.22) : (light == 1 ? vec3(0.82, 0.90, 1.0) : vec3(1.0, 0.86, 0.66));
    col = mix(col, haze, depth * depth * 0.20 * min(k, 1.0) * world);
    col += textureLod(u_bloom, v_uv, 0.0).rgb * (light == 2 ? 0.55 : 0.38) * k * world;

    float lum = dot(col, vec3(0.299, 0.587, 0.114));
    col = mix(vec3(lum), col, 1.0 + 0.14 * k);                       // saturacao
    col = mix(col, col * col * (3.0 - 2.0 * col), 0.22 * min(k, 1.0)); // contraste suave
    vec2 vc = v_uv - 0.5;
    col *= 1.0 - dot(vc, vc) * 0.55 * min(k, 1.0);                   // vinheta
    col += (hash12(gl_FragCoord.xy + fract(u_time) * 91.7) - 0.5) * 0.012;
    o = vec4(clamp(col, 0.0, 1.0), 1.0);
}
