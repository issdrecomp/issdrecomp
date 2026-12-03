// ISS Deluxe - modo 2.5D: o que brilha (entrada do bloom).
void main() {
    vec3 c = textureLod(u_tex, v_uv, 0.0).rgb;
    float l = max(c.r, max(c.g, c.b));
    o = vec4(c * smoothstep(0.62, 0.98, l), 1.0);
}
