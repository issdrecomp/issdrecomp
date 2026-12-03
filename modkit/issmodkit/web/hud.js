"use strict";
// Editor do HUD personalizado (mod iss.hud-personalizada). Usa os auxiliares de app.js.
// O desenho aqui segue as mesmas regras do plugin (ISSDeluxeRecomp/mods/src/iss_hud.c):
// 1 unidade = altura da tela / 720; o ponto (x, y) do elemento é medido a partir da
// âncora escolhida, e o canto/borda do elemento que fica nesse ponto é o mesmo da âncora
// (nos textos, o lado horizontal vem do alinhamento).
(() => {
  const H = 720;
  const ANCHORS = [["tl", "Superior esquerda"], ["t", "Superior centro"], ["tr", "Superior direita"],
    ["l", "Meio esquerda"], ["c", "Centro"], ["r", "Meio direita"],
    ["bl", "Inferior esquerda"], ["b", "Inferior centro"], ["br", "Inferior direita"]];
  const TOKENS = [["{time1}", "sigla do time da esquerda"], ["{time2}", "sigla do time da direita"],
    ["{time1_nome}", "nome do time da esquerda"], ["{time2_nome}", "nome do time da direita"],
    ["{gols1}", "gols do time da esquerda"], ["{gols2}", "gols do time da direita"],
    ["{relogio}", "tempo que falta (M:SS)"], ["{min}", "minutos que faltam"], ["{seg}", "segundos (2 dígitos)"]];
  const TYPE_NAME = { texto: "Texto", retangulo: "Retângulo", imagem: "Imagem" };
  const FONT_CHARS = [...Array(95)].map((_, i) => String.fromCharCode(32 + i))
    .concat([..."ÁÀÂÃÉÊÍÓÔÕÚÜÇáàâãéêíóôõúüçºª×·"]);

  const S = {
    st: null, layout: null, sel: -1, fonts: {}, masks: {}, tints: new Map(), imgs: {},
    aspect: "16:9", grid: true, bg: null, drag: null, dirty: false, boxes: [],
    sample: { t1: 30, t2: 31, g1: 2, g2: 1, clock: 135 },
  };
  const cv = () => $("#hud-canvas");
  const W = () => ({ "16:9": 1280, "4:3": 960, "21:9": 1680 })[S.aspect] || 1280;
  const anc = (a) => { const i = Math.max(0, ANCHORS.findIndex((x) => x[0] === a)); return [i % 3, Math.floor(i / 3)]; };
  const ALIGN = { esquerda: 0, centro: 1, direita: 2 };
  const clone = (o) => JSON.parse(JSON.stringify(o));
  const num = (v, d) => (Number.isFinite(+v) ? +v : d);

  // ---------------------------------------------------------------- cores
  function parseCol(s, def = [1, 1, 1, 1]) {
    const m = /^#([0-9a-f]{6})([0-9a-f]{2})?$/i.exec(s || "");
    if (!m) return def;
    const v = parseInt(m[1], 16);
    return [(v >> 16) / 255, ((v >> 8) & 255) / 255, (v & 255) / 255, m[2] ? parseInt(m[2], 16) / 255 : 1];
  }
  const css = (c, a = 1) => `rgba(${Math.round(c[0] * 255)},${Math.round(c[1] * 255)},${Math.round(c[2] * 255)},${c[3] * a})`;
  const hex6 = (s) => (/^#[0-9a-f]{6}/i.exec(s || "") || ["#ffffff"])[0];
  const alphaPct = (s) => Math.round(parseCol(s)[3] * 100);
  const withAlpha = (h, pct) => h + Math.round(Math.max(0, Math.min(100, pct)) * 2.55).toString(16).padStart(2, "0").toUpperCase();

  // ---------------------------------------------------------------- dados de exemplo
  function teams() {
    const t = S.st.teams.map(([c, n]) => [c, n]);
    (S.layout.times || []).forEach((p, i) => { if (t[i] && p) { if (p[0]) t[i][0] = p[0]; if (p[1]) t[i][1] = p[1]; } });
    return t;
  }
  function expand(tpl, sample = S.sample) {
    const t = teams(), c = sample.clock;
    const v = {
      time1: t[sample.t1]?.[0] ?? "???", time2: t[sample.t2]?.[0] ?? "???",
      time1_nome: t[sample.t1]?.[1] ?? "?", time2_nome: t[sample.t2]?.[1] ?? "?",
      gols1: sample.g1, gols2: sample.g2, relogio: `${Math.floor(c / 60)}:${String(c % 60).padStart(2, "0")}`,
      min: Math.floor(c / 60), seg: String(c % 60).padStart(2, "0"),
    };
    return String(tpl || "").replace(/\{([a-z0-9_]+)\}/g, (m, k) => (k in v ? String(v[k]) : m));
  }

  // ---------------------------------------------------------------- fontes e imagens
  const fileUrl = (rel) => "/api/hud/file?" + qs({ path: rel, v: S.st?.stamp || 0 });
  function loadImage(url) {
    return new Promise((res) => { const im = new Image(); im.onload = () => res(im); im.onerror = () => res(null); im.src = url; });
  }
  async function loadFontMasks(id) {
    const meta = S.fonts[id];
    if (!meta || S.masks[id]) return;
    S.masks[id] = "loading";
    const im = await loadImage(fileUrl("fontes/" + meta.atlas));
    if (!im) { S.masks[id] = null; return; }
    const w = im.width, h = im.height;
    const c = document.createElement("canvas"); c.width = w; c.height = h;
    const x = c.getContext("2d", { willReadFrequently: true });
    x.drawImage(im, 0, 0);
    const src = x.getImageData(0, 0, w, h).data;
    const mk = (fn) => {
      const o = document.createElement("canvas"); o.width = w; o.height = h;
      const ox = o.getContext("2d"); const d = ox.createImageData(w, h);
      for (let i = 0; i < w * h; i++) { d.data[i * 4] = d.data[i * 4 + 1] = d.data[i * 4 + 2] = 255; d.data[i * 4 + 3] = fn(src[i * 4], src[i * 4 + 1]); }
      ox.putImageData(d, 0, 0); return o;
    };
    S.masks[id] = { fill: mk((r) => r), outline: mk((r, g) => Math.max(0, g - r)), shape: mk((r, g) => g) };
    S.tints.clear();
    render();
  }
  function tinted(id, kind, col) {
    const key = `${id}|${kind}|${col}`;
    let t = S.tints.get(key);
    if (t) return t;
    const m = S.masks[id];
    if (!m || m === "loading") return null;
    const src = m[kind];
    t = document.createElement("canvas"); t.width = src.width; t.height = src.height;
    const x = t.getContext("2d");
    x.drawImage(src, 0, 0);
    x.globalCompositeOperation = "source-in";
    x.fillStyle = col; x.fillRect(0, 0, t.width, t.height);
    if (S.tints.size > 200) S.tints.clear();
    S.tints.set(key, t);
    return t;
  }
  async function loadImg(rel) {
    if (rel in S.imgs) return;
    S.imgs[rel] = null;
    S.imgs[rel] = await loadImage(fileUrl(rel));
    render();
  }

  // ---------------------------------------------------------------- desenho
  function area() {
    const w = W();
    const a = S.layout.area;
    const want = a === "4:3" ? H * 4 / 3 : a === "16:9" ? H * 16 / 9 : w;
    const aw = Math.min(w, want);
    return { x: (w - aw) / 2, w: aw };
  }
  function fontOf(el) {
    const id = S.fonts[el.fonte] && S.masks[el.fonte] !== null ? el.fonte : "padrao";
    return [id, S.fonts[id]];
  }
  function textBox(el, ax, ay) {
    const [id, f] = fontOf(el);
    if (!f) return null;
    const txt = expand(el.texto);
    const size = num(el.tamanho, 24), sc = size / f.tamanho, sp = num(el.espacamento, 0);
    let w = 0, n = 0;
    for (const ch of txt) { const g = f.glifos[ch.codePointAt(0)] || f.glifos[63]; if (g) { w += g[6] * sc + sp; n++; } }
    if (n) w -= sp;
    const al = ALIGN[el.alinhar] ?? 0, [, ayi] = anc(el.ancora);
    return { id, f, txt, sc, sp, x: ax + num(el.x, 0) - w * 0.5 * al, y: ay + num(el.y, 0) - size * 0.5 * ayi, w, h: size };
  }
  function elBox(el, i) {
    const A = area(), [axi, ayi] = anc(el.ancora);
    const ax = A.x + A.w * 0.5 * axi, ay = H * 0.5 * ayi;
    if (el.tipo === "texto") return textBox(el, ax, ay);
    const w = num(el.w, 100), h = num(el.h, 40);
    return { x: ax + num(el.x, 0) - w * 0.5 * axi, y: ay + num(el.y, 0) - h * 0.5 * ayi, w, h };
  }
  function rrect(_, ctx, a, b, w, h, r) {
    r = Math.max(0, Math.min(r, w / 2, h / 2));
    ctx.moveTo(a + r, b); ctx.arcTo(a + w, b, a + w, b + h, r); ctx.arcTo(a + w, b + h, a, b + h, r);
    ctx.arcTo(a, b + h, a, b, r); ctx.arcTo(a, b, a + w, b, r); ctx.closePath();
  }
  function drawBackground(ctx, w) {
    if (S.bg) { ctx.drawImage(S.bg, 0, 0, w, H); return; }
    for (let i = 0; i < 12; i++) { ctx.fillStyle = i % 2 ? "#2f8f3e" : "#38a148"; ctx.fillRect(0, i * 60, w, 60); }
    ctx.strokeStyle = "rgba(255,255,255,.75)"; ctx.lineWidth = 4;
    ctx.beginPath(); ctx.arc(w / 2, H / 2, 110, 0, Math.PI * 2); ctx.moveTo(w / 2, 0); ctx.lineTo(w / 2, H); ctx.stroke();
    if (w > 960) {
      ctx.save(); ctx.setLineDash([10, 8]); ctx.strokeStyle = "rgba(255,255,255,.35)"; ctx.lineWidth = 2;
      ctx.strokeRect((w - 960) / 2, 1, 960, H - 2);
      ctx.fillStyle = "rgba(255,255,255,.5)"; ctx.font = "16px system-ui"; ctx.fillText("imagem 4:3 do jogo", (w - 960) / 2 + 8, H - 10);
      ctx.restore();
    }
  }
  function render() {
    const c = cv();
    if (!c || !S.layout) return;
    const w = W();
    if (c.width !== w) { c.width = w; c.height = H; }
    const ctx = c.getContext("2d");
    ctx.clearRect(0, 0, w, H);
    drawBackground(ctx, w);
    if (S.grid) {
      ctx.strokeStyle = "rgba(0,0,0,.12)"; ctx.lineWidth = 1; ctx.beginPath();
      for (let x = 0; x <= w; x += 40) { ctx.moveTo(x + 0.5, 0); ctx.lineTo(x + 0.5, H); }
      for (let y = 0; y <= H; y += 40) { ctx.moveTo(0, y + 0.5); ctx.lineTo(w, y + 0.5); }
      ctx.stroke();
    }
    S.boxes = [];
    S.layout.elementos.forEach((el, i) => {
      const b = elBox(el, i);
      S.boxes[i] = b;
      if (!b || el.visivel === false) return;
      const op = num(el.opacidade, 100) / 100;
      if (el.tipo === "retangulo") {
        const fill = parseCol(el.cor), bord = parseCol(el.cor_borda, [1, 1, 1, 0]);
        const r = num(el.raio, 0), bw = num(el.borda, 0);
        ctx.beginPath(); rrect(0, ctx, b.x, b.y, b.w, b.h, r);
        if (bw > 0) {
          ctx.save(); rrect(0, ctx, b.x + bw, b.y + bw, b.w - 2 * bw, b.h - 2 * bw, Math.max(0, r - bw));
          ctx.fillStyle = css(bord, op); ctx.fill("evenodd"); ctx.restore();
          ctx.beginPath(); rrect(0, ctx, b.x + bw, b.y + bw, b.w - 2 * bw, b.h - 2 * bw, Math.max(0, r - bw));
        }
        ctx.fillStyle = css(fill, op); ctx.fill();
      } else if (el.tipo === "imagem") {
        const rel = expand(el.src);
        if (!(rel in S.imgs)) loadImg(rel);
        const im = S.imgs[rel];
        ctx.globalAlpha = op;
        if (im) ctx.drawImage(im, b.x, b.y, b.w, b.h);
        else { ctx.fillStyle = "rgba(0,0,0,.35)"; ctx.fillRect(b.x, b.y, b.w, b.h); ctx.fillStyle = "#fff"; ctx.font = "13px system-ui"; ctx.fillText("sem " + rel, b.x + 4, b.y + 16); }
        ctx.globalAlpha = 1;
      } else {
        const { id, f, txt, sc, sp } = b;
        if (!S.masks[id]) loadFontMasks(id);
        const fill = parseCol(el.cor), out = parseCol(el.contorno, [0, 0, 0, 1]), sh = parseCol(el.sombra, [0, 0, 0, 0]);
        const passes = [];
        if (sh[3] > 0) passes.push([out[3] > 0 ? "shape" : "fill", css(sh, op), num(el.sombra_x, 2), num(el.sombra_y, 2)]);
        if (out[3] > 0) passes.push(["outline", css(out, op), 0, 0]);
        passes.push(["fill", css(fill, op), 0, 0]);
        for (const [kind, col, dx, dy] of passes) {
          const t = tinted(id, kind, col);
          if (!t) continue;
          let pen = b.x;
          for (const ch of txt) {
            const g = f.glifos[ch.codePointAt(0)] || f.glifos[63];
            if (!g) continue;
            if (g[2] > 0 && g[3] > 0)
              ctx.drawImage(t, g[0], g[1], g[2], g[3], pen + g[4] * sc + dx, b.y + g[5] * sc + dy, g[2] * sc, g[3] * sc);
            pen += g[6] * sc + sp;
          }
        }
      }
    });
    const b = S.boxes[S.sel];
    if (b) {
      ctx.save(); ctx.strokeStyle = "#00e5ff"; ctx.lineWidth = 2; ctx.setLineDash([6, 4]);
      ctx.strokeRect(b.x - 2, b.y - 2, b.w + 4, b.h + 4); ctx.setLineDash([]);
      if (S.layout.elementos[S.sel].tipo !== "texto") { ctx.fillStyle = "#00e5ff"; ctx.fillRect(b.x + b.w - 6, b.y + b.h - 6, 12, 12); }
      const el = S.layout.elementos[S.sel], A = area(), [axi, ayi] = anc(el.ancora);
      ctx.fillStyle = "#ff3d8b"; ctx.beginPath(); ctx.arc(A.x + A.w * 0.5 * axi, H * 0.5 * ayi, 7, 0, Math.PI * 2); ctx.fill();
      ctx.restore();
    }
    $("#hud-info").textContent = S.dirty ? "• alterações não salvas" : "";
  }

  // ---------------------------------------------------------------- edição
  function changed(rebuildList) {
    S.dirty = true;
    if (rebuildList) renderList();
    render();
  }
  // Muda âncora/alinhamento sem o elemento sair do lugar.
  function keepPlace(el, mutate) {
    const before = elBox(el);
    mutate();
    const after = elBox(el);
    if (before && after) { el.x = Math.round(num(el.x, 0) + before.x - after.x); el.y = Math.round(num(el.y, 0) + before.y - after.y); }
  }
  function addEl(tipo) {
    const base = { nome: TYPE_NAME[tipo], tipo, ancora: "tl", x: 60, y: 60, opacidade: 100 };
    const el = tipo === "texto" ? { ...base, texto: "{time1} {gols1}-{gols2} {time2}", fonte: "padrao_negrito", tamanho: 24, alinhar: "esquerda", cor: "#FFFFFF", contorno: "#000000FF" }
      : tipo === "retangulo" ? { ...base, w: 200, h: 48, cor: "#0B1220D0", raio: 8, borda: 0, cor_borda: "#FFFFFF40" }
      : { ...base, w: 48, h: 32, src: S.st.images[0] || "bandeiras/{time1}.png" };
    S.layout.elementos.push(el);
    S.sel = S.layout.elementos.length - 1;
    changed(true); renderProps();
  }
  function renderList() {
    const els = S.layout.elementos;
    $("#hud-list").innerHTML = els.length ? els.map((el, i) => `
      <div class="hud-item${i === S.sel ? " on" : ""}" data-i="${i}">
        <span class="hud-ty">${esc(TYPE_NAME[el.tipo] || el.tipo)}</span>
        <span class="hud-nm">${esc(el.nome || (el.tipo === "texto" ? el.texto : "") || "(sem nome)")}</span>
        <span class="hud-acts">
          <button data-a="vis" title="Mostrar/esconder">${el.visivel === false ? "◌" : "●"}</button>
          <button data-a="up" title="Para frente">▲</button><button data-a="down" title="Para trás">▼</button>
          <button data-a="dup" title="Duplicar">⧉</button><button data-a="del" title="Apagar">✕</button>
        </span>
      </div>`).reverse().join("") : `<p class="muted small">Nenhum elemento. Use os botões + acima.</p>`;
  }
  $("#hud-list").onclick = (e) => {
    const row = e.target.closest(".hud-item"); if (!row) return;
    const i = +row.dataset.i, els = S.layout.elementos, a = e.target.dataset?.a;
    if (a === "vis") els[i].visivel = els[i].visivel === false;
    else if (a === "up" && i < els.length - 1) { [els[i], els[i + 1]] = [els[i + 1], els[i]]; S.sel = i + 1; }
    else if (a === "down" && i > 0) { [els[i], els[i - 1]] = [els[i - 1], els[i]]; S.sel = i - 1; }
    else if (a === "dup") { const c = clone(els[i]); c.x = num(c.x, 0) + 10; c.y = num(c.y, 0) + 10; els.splice(i + 1, 0, c); S.sel = i + 1; }
    else if (a === "del") { els.splice(i, 1); S.sel = Math.min(S.sel, els.length - 1); }
    else S.sel = i;
    changed(true); renderProps();
  };

  function field(label, k, v, attrs = "") { return `<label>${label}<input data-k="${k}" value="${esc(v ?? "")}" ${attrs}></label>`; }
  function colorField(label, k, v) {
    return `<label>${label}<span class="hud-col"><input type="color" data-ck="${k}" value="${hex6(v)}">
      <input type="range" min="0" max="100" data-ak="${k}" value="${alphaPct(v)}" title="Opacidade da cor">
      <span class="small mono" data-av="${k}">${alphaPct(v)}%</span></span></label>`;
  }
  function select(label, k, v, opts) {
    return `<label>${label}<select data-k="${k}">${opts.map(([val, txt]) => `<option value="${esc(val)}"${val === v ? " selected" : ""}>${esc(txt)}</option>`).join("")}</select></label>`;
  }
  function renderProps() {
    const el = S.layout.elementos[S.sel];
    const box = $("#hud-props");
    if (!el) { box.innerHTML = `<p class="muted small">Clique num elemento na prévia ou na lista.</p>`; return; }
    let h = `<div class="hud-grid">${field("Nome", "nome", el.nome)}
      ${select("Âncora", "ancora", el.ancora || "tl", ANCHORS)}
      ${field("X", "x", el.x, 'type="number" step="1"')}${field("Y", "y", el.y, 'type="number" step="1"')}`;
    if (el.tipo !== "texto") h += field("Largura", "w", el.w, 'type="number" min="1"') + field("Altura", "h", el.h, 'type="number" min="1"');
    h += field("Opacidade (%)", "opacidade", num(el.opacidade, 100), 'type="number" min="0" max="100"') + `</div>`;
    if (el.tipo === "retangulo") {
      h += `<div class="hud-grid">${colorField("Cor", "cor", el.cor)}${colorField("Cor da borda", "cor_borda", el.cor_borda || "#FFFFFF00")}
        ${field("Raio dos cantos", "raio", num(el.raio, 0), 'type="number" min="0"')}${field("Borda", "borda", num(el.borda, 0), 'type="number" min="0"')}</div>`;
    } else if (el.tipo === "texto") {
      h += `<label>Texto<input data-k="texto" value="${esc(el.texto)}"></label>
        <div class="hud-tokens">${TOKENS.map(([t, d]) => `<button data-tok="${t}" title="${esc(d)}">${t}</button>`).join("")}</div>
        <div class="hud-grid">${select("Fonte", "fonte", el.fonte || "padrao", Object.keys(S.fonts).map((f) => [f, f]))}
        ${field("Tamanho (altura das maiúsculas)", "tamanho", num(el.tamanho, 24), 'type="number" min="4"')}
        ${select("Alinhar", "alinhar", el.alinhar || "esquerda", [["esquerda", "À esquerda"], ["centro", "Ao centro"], ["direita", "À direita"]])}
        ${field("Espaço entre letras", "espacamento", num(el.espacamento, 0), 'type="number" step="0.5"')}
        ${colorField("Cor", "cor", el.cor)}${colorField("Contorno", "contorno", el.contorno ?? "#000000FF")}
        ${colorField("Sombra", "sombra", el.sombra || "#00000000")}
        ${field("Sombra X", "sombra_x", num(el.sombra_x, 2), 'type="number"')}${field("Sombra Y", "sombra_y", num(el.sombra_y, 2), 'type="number"')}</div>
        <p class="muted small">A espessura do contorno vem da fonte (gere outra fonte para mudar).</p>`;
    } else {
      h += `<label>Arquivo (dentro de hud\\)<input data-k="src" value="${esc(el.src)}" list="hud-imglist"></label>
        <datalist id="hud-imglist">${S.st.images.map((p) => `<option value="${esc(p)}">`).join("")}</datalist>
        <p class="muted small">Use <code>{time1}</code> ou <code>{time2}</code> no nome para uma imagem por seleção,
          por exemplo <code>bandeiras/{time1}.png</code> com arquivos <code>bandeiras/ALE.png</code>, <code>bandeiras/BRA.png</code>…
          (as siglas da seção Seleções).</p>
        <button data-fit>Tamanho original da imagem</button>`;
    }
    box.innerHTML = h;
  }
  $("#hud-props").addEventListener("input", (e) => {
    const el = S.layout.elementos[S.sel]; if (!el) return;
    const t = e.target;
    if (t.dataset.k) {
      const k = t.dataset.k, v = t.type === "number" ? num(t.value, 0) : t.value;
      if (k === "ancora" || k === "alinhar") keepPlace(el, () => { el[k] = v; });
      else el[k] = v;
      changed(k === "nome" || k === "texto");
      if (k === "ancora") renderProps();
    } else if (t.dataset.ck || t.dataset.ak) {
      const k = t.dataset.ck || t.dataset.ak;
      const c = $(`[data-ck="${k}"]`, $("#hud-props")).value, a = +$(`[data-ak="${k}"]`, $("#hud-props")).value;
      el[k] = withAlpha(c.toUpperCase(), a);
      $(`[data-av="${k}"]`, $("#hud-props")).textContent = a + "%";
      changed(false);
    }
  });
  $("#hud-props").addEventListener("change", (e) => { if (e.target.tagName === "SELECT") e.target.dispatchEvent(new Event("input", { bubbles: true })); });
  $("#hud-props").addEventListener("click", (e) => {
    const el = S.layout.elementos[S.sel]; if (!el) return;
    if (e.target.dataset.tok) {
      const inp = $('[data-k="texto"]', $("#hud-props"));
      const p = inp.selectionStart ?? inp.value.length;
      inp.value = inp.value.slice(0, p) + e.target.dataset.tok + inp.value.slice(inp.selectionEnd ?? p);
      inp.dispatchEvent(new Event("input", { bubbles: true }));
    } else if (e.target.hasAttribute("data-fit")) {
      const im = S.imgs[expand(el.src)];
      if (im) { keepPlace(el, () => { el.w = im.width; el.h = im.height; }); changed(false); renderProps(); }
    }
  });

  // arrastar / redimensionar na prévia
  function canvasPt(e) {
    const r = cv().getBoundingClientRect();
    return [(e.clientX - r.left) * W() / r.width, (e.clientY - r.top) * H / r.height];
  }
  $("#hud-canvas").addEventListener("pointerdown", (e) => {
    const [mx, my] = canvasPt(e), els = S.layout.elementos;
    const sb = S.boxes[S.sel], sel = els[S.sel];
    let mode = "move";
    if (sb && sel && sel.tipo !== "texto" && Math.abs(mx - (sb.x + sb.w)) < 10 && Math.abs(my - (sb.y + sb.h)) < 10) mode = "size";
    else {
      S.sel = -1;
      for (let i = els.length - 1; i >= 0; i--) {
        const b = S.boxes[i];
        if (b && els[i].visivel !== false && mx >= b.x && mx <= b.x + b.w && my >= b.y && my <= b.y + b.h) { S.sel = i; break; }
      }
    }
    const el = els[S.sel];
    if (el) {
      S.drag = { mode, mx, my, x: num(el.x, 0), y: num(el.y, 0), w: num(el.w, 100), h: num(el.h, 40) };
      cv().setPointerCapture(e.pointerId);
    }
    renderList(); renderProps(); render();
    cv().focus();
  });
  $("#hud-canvas").addEventListener("pointermove", (e) => {
    const d = S.drag, el = S.layout.elementos[S.sel];
    if (!d || !el) return;
    const [mx, my] = canvasPt(e);
    const snap = (v) => (S.grid && !e.altKey ? Math.round(v / 2) * 2 : Math.round(v));
    if (d.mode === "move") { el.x = snap(d.x + mx - d.mx); el.y = snap(d.y + my - d.my); }
    else {
      const [axi, ayi] = anc(el.ancora);
      el.w = Math.max(2, snap(d.w + mx - d.mx)); el.h = Math.max(2, snap(d.h + my - d.my));
      el.x = Math.round(d.x + (el.w - d.w) * 0.5 * axi); el.y = Math.round(d.y + (el.h - d.h) * 0.5 * ayi);
    }
    S.dirty = true; render();
  });
  const endDrag = () => { if (S.drag) { S.drag = null; renderProps(); } };
  $("#hud-canvas").addEventListener("pointerup", endDrag);
  $("#hud-canvas").addEventListener("pointercancel", endDrag);
  $("#hud-canvas").addEventListener("keydown", (e) => {
    const els = S.layout.elementos, el = els[S.sel]; if (!el) return;
    const st = e.shiftKey ? 10 : 1;
    const mv = { ArrowLeft: [-st, 0], ArrowRight: [st, 0], ArrowUp: [0, -st], ArrowDown: [0, st] }[e.key];
    if (mv) { el.x = num(el.x, 0) + mv[0]; el.y = num(el.y, 0) + mv[1]; e.preventDefault(); changed(false); renderProps(); }
    else if (e.key === "Delete") { els.splice(S.sel, 1); S.sel = -1; changed(true); renderProps(); }
    else if (e.key === "d" && e.ctrlKey) { e.preventDefault(); const c = clone(el); c.x = num(c.x, 0) + 10; c.y = num(c.y, 0) + 10; els.splice(S.sel + 1, 0, c); S.sel++; changed(true); renderProps(); }
  });

  // ---------------------------------------------------------------- dados de exemplo e seleções
  function renderSample() {
    const opts = teams().map(([c, n], i) => `<option value="${i}">${esc(c)} · ${esc(n)}</option>`).join("");
    $("#hud-t1").innerHTML = opts; $("#hud-t2").innerHTML = opts;
    $("#hud-t1").value = S.sample.t1; $("#hud-t2").value = S.sample.t2;
    $("#hud-g1").value = S.sample.g1; $("#hud-g2").value = S.sample.g2; $("#hud-clock").value = S.sample.clock;
  }
  ["#hud-t1", "#hud-t2", "#hud-g1", "#hud-g2", "#hud-clock"].forEach((s) => $(s).addEventListener("input", () => {
    S.sample = { t1: +$("#hud-t1").value, t2: +$("#hud-t2").value, g1: num($("#hud-g1").value, 0), g2: num($("#hud-g2").value, 0), clock: Math.max(0, num($("#hud-clock").value, 0)) };
    render();
  }));
  function renderTeams() {
    const def = S.st.teams, cur = S.layout.times || [];
    $("#hud-teams").innerHTML = `<div class="tbl"><table class="list" id="hud-teams-table"><thead><tr><th>Seleção</th>`
      + `<th>Sigla ({time1})</th><th>Nome ({time1_nome})</th></tr></thead><tbody>` +
      def.map(([c, n], i) => `<tr><td class="muted small">${esc(n)}</td>
        <td><input data-t="${i}" data-f="0" value="${esc(cur[i]?.[0] || c)}" maxlength="15"></td>
        <td><input data-t="${i}" data-f="1" value="${esc(cur[i]?.[1] || n)}" maxlength="47"></td></tr>`).join("") + `</tbody></table></div>`;
    sortable($("#hud-teams-table"));
  }
  $("#hud-teams").addEventListener("input", (e) => {
    const i = +e.target.dataset.t, f = +e.target.dataset.f;
    if (!Number.isInteger(i)) return;
    const def = S.st.teams;
    const t = (S.layout.times || def.map(() => ["", ""])).map((p) => [p?.[0] || "", p?.[1] || ""]);
    t[i][f] = e.target.value.trim() === def[i][f] ? "" : e.target.value.trim();
    S.layout.times = t.some((p) => p[0] || p[1]) ? t : undefined;
    if (!S.layout.times) delete S.layout.times;
    changed(false); renderSample();
  });

  // ---------------------------------------------------------------- fontes do sistema
  function renderFonts() {
    $("#hud-fonts").innerHTML = Object.entries(S.fonts).map(([id, f]) =>
      `<div class="modrow"><span class="name mono">${esc(id)}</span><span class="muted small">${
        S.st.builtin_fonts.includes(id) ? "embutida no jogo" : esc(`${f.familia || ""} ${f.peso || ""}`)} · contorno ${f.contorno ?? 0}px</span></div>`).join("");
  }
  async function bakeFont(o) {
    const SIZE = 64;
    const font = `${o.italico ? "italic " : ""}${o.peso} ${SIZE}px "${o.familia}"`;
    try { await document.fonts.load(font); } catch {}
    const m = document.createElement("canvas").getContext("2d"); m.font = font;
    const fm = m.measureText("Hg");
    const cap = Math.round(m.measureText("H").actualBoundingBoxAscent);
    const pad = o.contorno + 2, AW = 1024;
    const gl = FONT_CHARS.map((ch) => {
      const t = m.measureText(ch);
      const L = Math.ceil(t.actualBoundingBoxLeft), R = Math.ceil(t.actualBoundingBoxRight);
      const A = Math.ceil(t.actualBoundingBoxAscent), D = Math.ceil(t.actualBoundingBoxDescent);
      const blank = ch === " " || L + R <= 0 || A + D <= 0;
      return { ch, adv: t.width, L, A, w: blank ? 0 : L + R + 2 * pad, h: blank ? 0 : A + D + 2 * pad };
    });
    let x = 0, y = 0, rh = 0;
    for (const g of gl) { if (!g.w) continue; if (x + g.w > AW) { x = 0; y += rh; rh = 0; } g.x = x; g.y = y; x += g.w; rh = Math.max(rh, g.h); }
    const AH = Math.max(1, y + rh);
    const mk = () => { const c = document.createElement("canvas"); c.width = AW; c.height = AH; const x2 = c.getContext("2d", { willReadFrequently: true }); x2.font = font; x2.fillStyle = "#fff"; x2.strokeStyle = "#fff"; x2.lineJoin = "round"; x2.lineWidth = o.contorno * 2; return x2; };
    const F = mk(), Sx = mk();
    for (const g of gl) {
      if (!g.w) continue;
      const ox = g.x + pad + g.L, by = g.y + pad + g.A;
      F.fillText(g.ch, ox, by);
      if (o.contorno > 0) Sx.strokeText(g.ch, ox, by);
      Sx.fillText(g.ch, ox, by);
    }
    const fd = F.getImageData(0, 0, AW, AH).data, sd = Sx.getImageData(0, 0, AW, AH).data;
    const outC = document.createElement("canvas"); outC.width = AW; outC.height = AH;
    const ox2 = outC.getContext("2d"), od = ox2.createImageData(AW, AH);
    for (let i = 0; i < AW * AH; i++) { od.data[i * 4] = fd[i * 4 + 3]; od.data[i * 4 + 1] = Math.max(fd[i * 4 + 3], sd[i * 4 + 3]); od.data[i * 4 + 3] = 255; }
    ox2.putImageData(od, 0, 0);
    const glifos = {};
    for (const g of gl) glifos[g.ch.codePointAt(0)] = g.w ? [g.x, g.y, g.w, g.h, -(g.L + pad), cap - g.A - pad, Math.round(g.adv)] : [0, 0, 0, 0, 0, 0, Math.round(g.adv)];
    const meta = {
      nome: o.id, familia: o.familia, peso: o.peso, italico: o.italico, tamanho: cap,
      linha: Math.ceil((fm.fontBoundingBoxAscent || SIZE) + (fm.fontBoundingBoxDescent || SIZE / 4)),
      atlas: o.id + ".png", filtro: "linear", contorno: o.contorno, glifos,
    };
    const png = await new Promise((res) => outC.toBlob(res, "image/png"));
    return { meta, png };
  }
  $("#hud-font-make").onclick = () => guard(async () => {
    const familia = $("#hud-font-family").value.trim();
    if (!familia) return toast("Escolha a família da fonte.");
    const id = ($("#hud-font-id").value.trim() || familia).normalize("NFD").replace(/[̀-ͯ]/g, "")
      .toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "") || "fonte";
    if (S.st.builtin_fonts.includes(id)) return toast("Esse nome é de uma fonte embutida; escolha outro.");
    const o = { id, familia, peso: $("#hud-font-weight").value, italico: $("#hud-font-italic").checked, contorno: Math.max(0, Math.min(16, num($("#hud-font-outline").value, 3))) };
    if (!document.fonts.check(`${o.peso} 20px "${familia}"`)) toast(`Atenção: o navegador pode não ter a fonte "${familia}".`);
    const { meta, png } = await bakeFont(o);
    await api("PUT", "/api/hud/file?" + qs({ path: `fontes/${id}.png` }), undefined, png);
    await api("PUT", "/api/hud/file?" + qs({ path: `fontes/${id}.json` }), undefined, new Blob([JSON.stringify(meta)]));
    S.fonts[id] = meta; delete S.masks[id]; S.st.stamp = Date.now(); S.tints.clear();
    renderFonts(); renderProps(); render();
    toast(`Fonte "${id}" gerada e enviada para hud\\fontes. Escolha-a em um texto e salve o layout.`);
  });

  // ---------------------------------------------------------------- imagens
  $("#hud-img-up").onclick = () => guard(async () => {
    const files = await new Promise((res) => {
      const p = document.createElement("input"); p.type = "file"; p.accept = "image/png"; p.multiple = true;
      p.onchange = () => res([...p.files]); p.click();
    });
    if (!files.length) return;
    const folder = $("#hud-img-folder").value.trim().replace(/[\\/]+$/, "");
    for (const f of files) {
      const rel = (folder ? folder + "/" : "") + f.name;
      await api("PUT", "/api/hud/file?" + qs({ path: rel }), undefined, f);
      delete S.imgs[rel];
    }
    S.st.stamp = Date.now();
    const st = await api("GET", "/api/hud");
    S.st.images = st.images; renderImages(); renderProps(); render();
    toast(`${files.length} imagem(ns) enviada(s).`);
  });
  function renderImages() {
    $("#hud-imgs").innerHTML = S.st.images.length
      ? `<div class="mono small">${S.st.images.map(esc).join("<br>")}</div>` : `<p class="muted small">Nenhuma imagem em hud\\ ainda.</p>`;
  }

  // ---------------------------------------------------------------- barra
  $("#hud-add-text").onclick = () => addEl("texto");
  $("#hud-add-rect").onclick = () => addEl("retangulo");
  $("#hud-add-img").onclick = () => addEl("imagem");
  $("#hud-aspect").onchange = () => { S.aspect = $("#hud-aspect").value; render(); };
  $("#hud-area").onchange = () => { S.layout.area = $("#hud-area").value; changed(false); };
  $("#hud-grid").onchange = () => { S.grid = $("#hud-grid").checked; render(); };
  $("#hud-bg").onclick = () => guard(async () => {
    const f = await pickFile("image/*"); if (!f) return;
    S.bg = await loadImage(URL.createObjectURL(f)); render();
  });
  $("#hud-example").onclick = () => {
    if (S.dirty && !confirm("Trocar o layout atual pelo exemplo? As alterações não salvas se perdem.")) return;
    S.layout = clone(S.st.default); S.sel = -1; $("#hud-area").value = S.layout.area || "janela";
    changed(true); renderProps(); renderTeams(); renderSample();
  };
  $("#hud-save").onclick = () => guard(async () => {
    const r = await api("POST", "/api/hud", { layout: S.layout });
    S.dirty = false; render();
    toast(`Salvo em ${r.path}.\nCom o jogo aberto e o mod ligado, o HUD muda em menos de 1 segundo.`);
  });
  $("#hud-remove").onclick = () => guard(async () => {
    if (!confirm("Apagar hud\\layout.json do jogo? O mod volta a usar o exemplo embutido.")) return;
    await api("POST", "/api/hud/delete", {});
    toast("Layout removido do jogo.");
  });
  $("#hud-json").onclick = () => {
    const blob = new Blob([JSON.stringify(S.layout, null, 1)], { type: "application/json" });
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "layout.json"; a.click();
  };
  $("#hud-import").onclick = () => guard(async () => {
    const f = await pickFile(".json,application/json"); if (!f) return;
    const L = JSON.parse(await f.text());
    if (!Array.isArray(L.elementos)) throw new Error("o arquivo não tem a lista de elementos");
    S.layout = L; S.sel = -1; $("#hud-area").value = L.area || "janela";
    changed(true); renderProps(); renderTeams(); renderSample();
  });

  loaders.hud = () => guard(async () => {
    const st = await api("GET", "/api/hud");
    st.stamp = Date.now();
    const keep = S.layout && S.dirty;
    S.st = st;
    S.fonts = st.fonts; S.masks = {}; S.tints.clear(); S.imgs = {};
    if (!keep) { S.layout = clone(st.layout || st.default); S.sel = -1; S.dirty = false; }
    $("#hud-dir").textContent = st.hud_dir || "(configure a pasta do port na aba Início)";
    $("#hud-src").textContent = st.layout ? "layout salvo no jogo" : "exemplo (ainda não há layout salvo no jogo)";
    if (st.error) toast(st.error, 6000);
    $("#hud-area").value = S.layout.area || "janela";
    renderList(); renderProps(); renderSample(); renderTeams(); renderFonts(); renderImages(); render();
  });
})();
