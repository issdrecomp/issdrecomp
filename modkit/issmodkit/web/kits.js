"use strict";
// Editor de uniformes. Usa os auxiliares de app.js ($, api, guard, toast, mod, loaders).
// O molde (frente e costas, 14x29 px cada, tamanho real do jogo) vem do servidor junto com
// todos os quadros de animação; cada pixel de uniforme de um quadro aponta para um pixel do
// molde (vista, x, y) e para o tom (escuro/médio/claro) que o jogo usaria ali.
(() => {
  const CW = 60, CH = 68, AX = 29, AY = 51;           // célula da prévia e âncora do quadro
  const GROUPS = [["camisa", "Camisa", [0, 1, 2]], ["calcao", "Calção", [3, 4, 5]], ["meiao", "Meião", [6, null, 7]]];
  const TONES = ["escuro", "médio", "claro"];
  const K = {
    teams: [], designs: {}, frames: null, anims: {}, tpl: null, mask: null,
    D: [null, null], colors: Array(8).fill("#808080"), base: {},
    tool: "lapis", mode: "jogo", undo: [], redo: [], recent: [], dirty: false,
  };

  const hex2rgb = (h) => [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)];
  const rgb2hex = (r, g, b) => "#" + [r, g, b].map((v) => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, "0")).join("");
  const to15 = (h) => { const [r, g, b] = hex2rgb(h); const q = (v) => (v >> 3) << 3 | (v >> 5); return rgb2hex(q(r), q(g), q(b)); };
  const scale = (h, f) => { const [r, g, b] = hex2rgb(h); return to15(rgb2hex(r * f, g * f, b * f)); };
  const b64 = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
  const partOf = (m) => (m === 1 ? "camisa" : m === 2 ? "calcao" : m >= 3 ? "meiao" : null);

  // ---------------------------------------------------------------- dados
  loaders.uniformes = () => guard(async () => {
    const first = !K.frames;
    const r = await api("GET", "/api/kits?" + new URLSearchParams({ mod: mod() }));
    K.teams = r.teams; K.designs = r.designs;
    fillSelects();
    if (first) {
      $("#kt-info").textContent = "Carregando os quadros de animação…";
      const s = await api("GET", "/api/kits/sprites");
      K.tpl = s.template; K.anims = s.anims;
      K.mask = s.template.mask.map((row) => [...row].map(Number));
      K.frames = s.frames.map((f) => {
        const kit = b64(f.kit), n = kit.length / 5, km = new Array(n);
        for (let i = 0; i < n; i++) {
          const o = i * 5;
          km[i] = [kit[o] | kit[o + 1] << 8, kit[o + 2] >> 4, kit[o + 2] & 15, kit[o + 3], kit[o + 4]];
        }
        return { x: f.x, y: f.y, w: f.w, h: f.h, view: f.view, idx: b64(f.idx), km };
      });
      loadFromTeams();
      $("#kt-tpl-info").textContent = `Cada vista tem ${K.tpl.w}×${K.tpl.h} px: camisa ${K.tpl.parts.camisa[2]}×${K.tpl.parts.camisa[3]}, ` +
        `calção ${K.tpl.parts.calcao[2]}×${K.tpl.parts.calcao[3]} e meiões ${K.tpl.parts.meiao_e[2]}×${K.tpl.parts.meiao_e[3]}. ` +
        `No jogo a camisa ocupa ~10 px de tronco, o calção ~9×6 e cada meião ~4×7.`;
      startHero();
    }
    drawTemplates(); render();
  });

  function kitOptions() {
    return K.teams.flatMap((t) => [1, 2].map((tipo) =>
      `<option value="${t.index}:${tipo}">${esc(t.name)} — ${tipo}${t.edited[tipo] ? " (editado)" : ""}</option>`)).join("");
  }
  function fillSelects() {
    for (const id of ["#kt-src-camisa", "#kt-src-calcao", "#kt-src-meiao"]) {
      const s = $(id), cur = s.value; s.innerHTML = kitOptions(); if (cur) s.value = cur;
    }
    const st = $("#kt-slot-team"), cur = st.value;
    st.innerHTML = K.teams.map((t) => `<option value="${t.index}">${esc(t.name)}</option>`).join("");
    if (cur) st.value = cur;
    const names = Object.keys(K.designs);
    $("#kt-saved").innerHTML = names.length
      ? names.map((k) => { const d = K.designs[k]; const t = K.teams[d.team]; return `<option value="${esc(k)}">${esc(t ? t.name : k)} — uniforme ${d.tipo}</option>`; }).join("")
      : `<option value="">(nenhum salvo neste mod)</option>`;
  }
  const srcKit = (id) => { const [t, tipo] = $(id).value.split(":").map(Number); return { t, tipo, k: K.teams[t].kits[tipo] }; };

  // ---------------------------------------------------------------- molde
  function blank() { return K.mask.map((row) => row.map((m) => (m ? "#808080" : null))); }
  function fillPart(D, codes, color, rows) {
    for (let y = 0; y < K.tpl.h; y++) for (let x = 0; x < K.tpl.w; x++)
      if (codes.includes(K.mask[y][x]) && (!rows || rows.includes(y))) D[y][x] = color;
  }
  function loadFromTeams() {
    const c = srcKit("#kt-src-camisa"), h = srcKit("#kt-src-calcao"), m = srcKit("#kt-src-meiao");
    K.colors = [...c.k.slice(0, 3), ...h.k.slice(3, 6), ...m.k.slice(6, 8)];
    const sock = K.tpl.parts.meiao_e, ring = [sock[1], sock[1] + 1];   // faixa do meião = tons da camisa
    K.D = [0, 1].map(() => {
      const D = blank();
      fillPart(D, [1], K.colors[2]); fillPart(D, [2], K.colors[5]); fillPart(D, [3, 4], K.colors[7]);
      fillPart(D, [3, 4], K.colors[2], ring);
      return D;
    });
    K.base = { camisa: K.colors[2], calcao: K.colors[5], meiao: K.colors[7] };
    $("#kt-slot-team").value = String(c.t); $("#kt-slot-tipo").value = String(c.tipo);
    K.undo = []; K.redo = []; K.dirty = false;
    renderColors(); drawTemplates(); render();
  }
  $("#kt-load").onclick = () => { if (K.frames) loadFromTeams(); };
  $("#kt-open").onclick = () => {
    const d = K.designs[$("#kt-saved").value]; if (!d) return;
    K.D = [d.frente, d.costas].map((v) => v.map((r) => [...r]));
    K.colors = [...d.colors];
    K.base = {}; for (const [g] of GROUPS) K.base[g] = dominant(g);
    $("#kt-slot-team").value = String(d.team); $("#kt-slot-tipo").value = String(d.tipo);
    K.undo = []; K.redo = [];
    renderColors(); drawTemplates(); render();
  };

  function tzoom() { return +$("#kt-tzoom").value; }
  function drawTemplates() {
    if (!K.tpl) return;
    const z = tzoom(), W = K.tpl.w, H = K.tpl.h;
    for (const v of [0, 1]) {
      const cv = $("#kt-tpl-" + v), g = cv.getContext("2d");
      cv.width = W * z; cv.height = H * z;
      for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
        const c = K.D[v][y][x];
        if (c) { g.fillStyle = c; g.fillRect(x * z, y * z, z, z); }
        else { g.fillStyle = (x + y) % 2 ? "#3a3f4b" : "#30343e"; g.fillRect(x * z, y * z, z, z); }
      }
      g.strokeStyle = "rgba(0,0,0,.18)"; g.lineWidth = 1; g.beginPath();
      for (let x = 1; x < W; x++) { g.moveTo(x * z + .5, 0); g.lineTo(x * z + .5, H * z); }
      for (let y = 1; y < H; y++) { g.moveTo(0, y * z + .5); g.lineTo(W * z, y * z + .5); }
      g.stroke();
      // contorno de cada peça
      g.strokeStyle = "rgba(255,255,255,.75)"; g.lineWidth = 2; g.beginPath();
      for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
        const m = K.mask[y][x]; if (!m) continue;
        const at = (xx, yy) => (yy >= 0 && yy < H && xx >= 0 && xx < W ? K.mask[yy][xx] : 0);
        if (at(x, y - 1) !== m) { g.moveTo(x * z, y * z); g.lineTo(x * z + z, y * z); }
        if (at(x, y + 1) !== m) { g.moveTo(x * z, y * z + z); g.lineTo(x * z + z, y * z + z); }
        if (at(x - 1, y) !== m) { g.moveTo(x * z, y * z); g.lineTo(x * z, y * z + z); }
        if (at(x + 1, y) !== m) { g.moveTo(x * z + z, y * z); g.lineTo(x * z + z, y * z + z); }
      }
      g.stroke();
    }
  }

  function snapshot() {
    K.undo.push({ D: K.D.map((d) => d.map((r) => [...r])), colors: [...K.colors] });
    if (K.undo.length > 100) K.undo.shift();
    K.redo = [];
  }
  function restore(s) { K.D = s.D; K.colors = s.colors; renderColors(); drawTemplates(); render(); }
  $("#kt-undo").onclick = () => { const s = K.undo.pop(); if (s) { K.redo.push({ D: K.D, colors: K.colors }); restore(s); } };
  $("#kt-redo").onclick = () => { const s = K.redo.pop(); if (s) { K.undo.push({ D: K.D, colors: K.colors }); restore(s); } };
  $("#kt-copy").onclick = () => { snapshot(); K.D[1] = K.D[0].map((r) => [...r]); changed(); };

  function setPx(v, x, y, c) {
    if (!K.mask[y] || !K.mask[y][x]) return;
    K.D[v][y][x] = c;
    if ($("#kt-mirror").checked) { const mx = K.tpl.w - 1 - x; if (K.mask[y][mx]) K.D[v][y][mx] = c; }
  }
  function flood(v, x, y, c, whole) {
    const code = K.mask[y][x], from = K.D[v][y][x];
    if (!code) return;
    const sameGroup = (m) => (code >= 3 ? m >= 3 : m === code);
    if (whole) { fillPart(K.D[v], code >= 3 ? [3, 4] : [code], c); return; }
    if (from === c) return;
    const st = [[x, y]], seen = new Set();
    while (st.length) {
      const [px, py] = st.pop(), key = py * 64 + px;
      if (seen.has(key) || py < 0 || py >= K.tpl.h || px < 0 || px >= K.tpl.w) continue;
      seen.add(key);
      if (K.D[v][py][px] !== from || !sameGroup(K.mask[py][px])) continue;
      setPx(v, px, py, c);
      st.push([px + 1, py], [px - 1, py], [px, py + 1], [px, py - 1]);
    }
  }
  function useColor(c) {
    $("#kt-color").value = c;
    K.recent = [c, ...K.recent.filter((x) => x !== c)].slice(0, 10);
    $("#kt-recent").innerHTML = K.recent.map((x) => `<button data-c="${x}" style="background:${x}" title="${x}"></button>`).join("");
  }
  $("#kt-recent").onclick = (e) => { const c = e.target.dataset?.c; if (c) $("#kt-color").value = c; };
  $("#kt-tools").onclick = (e) => {
    const t = e.target.dataset?.tool; if (!t) return;
    K.tool = t; $$("#kt-tools button").forEach((b) => b.classList.toggle("on", b.dataset.tool === t));
  };
  $("#kt-tzoom").onchange = drawTemplates;

  for (const v of [0, 1]) {
    const cv = $("#kt-tpl-" + v);
    const cell = (e) => {
      const r = cv.getBoundingClientRect();
      return [Math.floor((e.clientX - r.left) / r.width * K.tpl.w), Math.floor((e.clientY - r.top) / r.height * K.tpl.h)];
    };
    let down = false;
    cv.addEventListener("pointerdown", (e) => {
      if (!K.tpl) return;
      const [x, y] = cell(e); if (!K.mask[y] || !K.mask[y][x]) return;
      const c = $("#kt-color").value;
      if (K.tool === "pipeta") { useColor(K.D[v][y][x]); return; }
      snapshot(); useColor(c);
      if (K.tool === "balde") { flood(v, x, y, c, e.shiftKey); changed(); return; }
      down = true; cv.setPointerCapture(e.pointerId); setPx(v, x, y, c); changed(true);
    });
    cv.addEventListener("pointermove", (e) => {
      if (!down) return;
      const [x, y] = cell(e); setPx(v, x, y, $("#kt-color").value); changed(true);
    });
    const up = () => { if (down) { down = false; changed(); } };
    cv.addEventListener("pointerup", up); cv.addEventListener("pointercancel", up);
  }
  document.addEventListener("keydown", (e) => {
    if (!$("#tab-uniformes").classList.contains("on") || /INPUT|SELECT|TEXTAREA/.test(e.target.tagName)) return;
    if (e.ctrlKey && e.key.toLowerCase() === "z") { e.preventDefault(); $("#kt-undo").click(); }
    else if (e.ctrlKey && e.key.toLowerCase() === "y") { e.preventDefault(); $("#kt-redo").click(); }
    else if (!e.ctrlKey && "lbi".includes(e.key.toLowerCase())) {
      const t = { l: "lapis", b: "balde", i: "pipeta" }[e.key.toLowerCase()];
      $(`#kt-tools button[data-tool=${t}]`).click();
    }
  });

  // ---------------------------------------------------------------- cores do jogo
  function dominant(group) {
    const codes = group === "camisa" ? [1] : group === "calcao" ? [2] : [3, 4];
    const ring = group === "meiao" ? [K.tpl.parts.meiao_e[1], K.tpl.parts.meiao_e[1] + 1] : [];
    const n = {};
    for (const D of K.D) for (let y = 0; y < K.tpl.h; y++) for (let x = 0; x < K.tpl.w; x++)
      if (codes.includes(K.mask[y][x]) && !ring.includes(y)) n[D[y][x]] = (n[D[y][x]] || 0) + 1;
    return Object.entries(n).sort((a, b) => b[1] - a[1])[0]?.[0] || "#808080";
  }
  function autoColors() {
    if (!$("#kt-auto").checked) return;
    const f = K.tpl.shade;
    for (const [g, , slots] of GROUPS) {
      const d = dominant(g);
      if (K.base[g] === d) continue;   // mantém os tons ajustados à mão enquanto a cor principal não mudar
      K.base[g] = d;
      const light = to15(d);
      if (g === "meiao") { K.colors[6] = scale(light, f.meiao[0]); K.colors[7] = light; }
      else { K.colors[slots[0]] = scale(light, f[g][0]); K.colors[slots[1]] = scale(light, f[g][1]); K.colors[slots[2]] = light; }
    }
    renderColors();
  }
  function renderColors() {
    let h = `<span></span>${TONES.map((t) => `<span class="tone">${t}</span>`).join("")}`;
    for (const [, label, slots] of GROUPS) {
      h += `<span class="lbl">${label}</span>` + slots.map((s) => (s === null ? "<span></span>"
        : `<input type="color" data-i="${s}" value="${K.colors[s]}" title="${label}: tom ${TONES[slots.indexOf(s)]}">`)).join("");
    }
    $("#kt-colors").innerHTML = h;
  }
  $("#kt-colors").addEventListener("input", (e) => {
    const i = e.target.dataset?.i; if (i === undefined) return;
    K.colors[+i] = to15(e.target.value); K.dirty = true; render();
  });
  $("#kt-colors").addEventListener("change", (e) => { if (e.target.dataset?.i !== undefined) renderColors(); });

  let pending = 0;
  function changed(light) {
    K.dirty = true;
    drawTemplates();
    if (!light) autoColors();
    cancelAnimationFrame(pending); pending = requestAnimationFrame(render);
  }

  // ---------------------------------------------------------------- prévia
  function palette() {
    const t = K.teams[+$("#kt-slot-team").value] || K.teams[0];
    const tipo = $("#kt-slot-tipo").value, skin = t.skin[tipo][+$("#kt-skin").value];
    const pal = skin.map((c) => (c ? hex2rgb(c) : null));
    for (let i = 0; i < 8; i++) pal[7 + i] = hex2rgb(K.colors[i]);
    return pal;
  }
  function paintFrame(img, W, ox, oy, f, pal) {
    const d = img.data, est = K.mode === "estampa", sh = K.tpl.shade;
    const kitc = est ? new Map(f.km.map(([pos, side, shade, tx, ty]) => {
      const c = K.D[side][ty][tx];
      return [pos, c ? kitColor(c, K.mask[ty][tx], shade, sh) : null];
    })) : null;
    for (let y = 0; y < f.h; y++) for (let x = 0; x < f.w; x++) {
      const p = y * f.w + x, i = f.idx[p]; if (!i) continue;
      const X = ox + AX + f.x + x, Y = oy + AY + f.y + y;
      if (X < ox || X >= ox + CW || Y < oy || Y >= oy + CH) continue;
      const c = (kitc && kitc.get(p)) || pal[i]; if (!c) continue;
      const o = (Y * W + X) * 4;
      d[o] = c[0]; d[o + 1] = c[1]; d[o + 2] = c[2]; d[o + 3] = 255;
    }
  }
  // Mesma regra do gerador de texturas (kits.kit_color): a cor clara de uma peça do jogo
  // usa os tons exatos do jogo; outras cores são escurecidas pelas proporções médias.
  const SLOTS = [["camisa", [0, 1, 2]], ["calcao", [3, 4, 5]], ["meiao", [6, 7, 7]]];
  function kitColor(hex, code, shade, sh) {
    const p = to15(hex);
    for (const [, s] of SLOTS) if (K.colors[s[2]] === p) return hex2rgb(K.colors[s[shade]]);
    const fac = sh[partOf(code)][shade] ?? 1, [r, g, b] = hex2rgb(hex);
    return [r * fac, g * fac, b * fac];
  }
  function visible() { const v = $("#kt-view").value; return K.frames.filter((f) => !v || f.view === v); }
  function render() {
    if (!K.frames) return;
    const list = visible(), z = +$("#kt-gzoom").value, wrap = $(".kit-grid-wrap");
    const cols = Math.max(1, Math.floor((wrap.clientWidth || 600) / (CW * z)));
    const rows = Math.ceil(list.length / cols), W = cols * CW, H = Math.max(1, rows) * CH;
    const cv = $("#kt-grid"); cv.width = W; cv.height = H; cv.style.width = W * z + "px"; cv.style.height = H * z + "px";
    const g = cv.getContext("2d"), img = g.createImageData(W, H), pal = palette();
    list.forEach((f, k) => paintFrame(img, W, (k % cols) * CW, Math.floor(k / cols) * CH, f, pal));
    g.putImageData(img, 0, 0);
    $("#kt-info").textContent = `${list.length} quadros de animação com este uniforme` +
      (K.mode === "estampa" ? ". Estampa: o que o jogo mostra no renderizador OpenGL, com as texturas HD."
        : ". Cores do jogo: o que aparece nos outros renderizadores (só as 8 cores).");
    drawHero();
  }
  let heroTick = 0;
  function drawHero() {
    if (!K.frames) return;
    const pal = palette();
    ["frente", "costas"].forEach((name, v) => {
      const seq = K.anims[name] || K.frames.map((f, i) => (f.view === name ? i : -1)).filter((i) => i >= 0).slice(0, 6);
      if (!seq.length) return;
      const f = K.frames[seq[heroTick % seq.length]], cv = $("#kt-hero-" + v), g = cv.getContext("2d");
      const img = g.createImageData(CW, CH);
      paintFrame(img, CW, 0, 0, f, pal);
      g.putImageData(img, 0, 0);
    });
  }
  function startHero() { setInterval(() => { if ($("#tab-uniformes").classList.contains("on")) { heroTick++; drawHero(); } }, 160); }
  $("#kt-mode").onclick = (e) => {
    const m = e.target.dataset?.mode; if (!m) return;
    K.mode = m; $$("#kt-mode button").forEach((b) => b.classList.toggle("on", b.dataset.mode === m)); render();
  };
  for (const id of ["#kt-skin", "#kt-view", "#kt-gzoom", "#kt-slot-team", "#kt-slot-tipo"]) $(id).addEventListener("change", render);
  addEventListener("resize", () => { if ($("#tab-uniformes").classList.contains("on")) render(); });

  // ---------------------------------------------------------------- salvar
  async function ensureMod() {
    if (mod()) return mod();
    const r = await api("POST", "/api/mods", { name: "Uniformes", author: "", description: "Uniformes editados no ModKit" });
    await refresh(); $("#mod").value = r.folder; try { localStorage.setItem("issmod.mod", r.folder); } catch {}
    toast("Criei o mod “Uniformes” para guardar os uniformes.");
    return r.folder;
  }
  $("#kt-save").onclick = () => guard(async () => {
    const m = await ensureMod();
    const team = +$("#kt-slot-team").value, tipo = +$("#kt-slot-tipo").value;
    const r = await api("POST", "/api/kits?" + new URLSearchParams({ mod: m }),
      { team, tipo, colors: K.colors, design: { frente: K.D[0], costas: K.D[1] } });
    K.dirty = false;
    toast(`Uniforme salvo em ${r.slot}. Use “Construir e instalar” para levar cores e estampa ao jogo.`, 5000);
    loaders.uniformes();
  });
  $("#kt-revert").onclick = () => guard(async () => {
    if (!needMod()) return;
    const team = +$("#kt-slot-team").value, tipo = +$("#kt-slot-tipo").value;
    await api("POST", "/api/kits/revert?" + new URLSearchParams({ mod: mod() }), { team, tipo });
    toast("Slot restaurado ao original."); loaders.uniformes();
  });
})();
