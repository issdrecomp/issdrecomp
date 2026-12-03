"use strict";
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const qs = (o) => new URLSearchParams(Object.fromEntries(Object.entries(o).filter(([, v]) => v !== undefined && v !== null && v !== ""))).toString();

let state = null;
const mod = () => $("#mod").value || "";

async function api(method, path, body, raw) {
  const opt = { method };
  if (raw !== undefined) opt.body = raw;
  else if (body !== undefined) { opt.body = JSON.stringify(body); opt.headers = { "Content-Type": "application/json" }; }
  const r = await fetch(path, opt);
  const j = await r.json();
  if (!r.ok || (j && j.error)) throw new Error(j.error || r.statusText);
  return j;
}
function toast(msg, ms = 3500) {
  const t = $("#toast"); t.textContent = msg; t.classList.add("show");
  clearTimeout(toast.h); toast.h = setTimeout(() => t.classList.remove("show"), ms);
}
async function guard(fn) { try { return await fn(); } catch (e) { toast("Erro: " + e.message, 6000); } }
function needMod() { if (!mod()) { toast("Crie ou escolha um mod primeiro (aba Disco e mods)."); return false; } return true; }
function pickFile(accept) {
  return new Promise((res) => {
    const p = $("#picker"); p.value = ""; p.accept = accept || "";
    p.onchange = () => res(p.files[0] || null); p.click();
  });
}
function download(url) { const a = document.createElement("a"); a.href = url; a.download = ""; document.body.append(a); a.click(); a.remove(); }
function dialog(html) { $("#dlg-body").innerHTML = html; $("#dlg").showModal(); }

// Altura do cabeçalho fixo: os títulos das tabelas grudam logo abaixo dele.
{
  const top = $(".top");
  const setTop = () => document.documentElement.style.setProperty("--top-h",
    getComputedStyle(top).position === "sticky" ? top.offsetHeight + "px" : "0px");
  new ResizeObserver(setTop).observe(top); addEventListener("resize", setTop); setTop();
}

// Tema: escuro por padrão; o botão alterna e lembra a escolha.
$("#theme").onclick = () => {
  const cur = document.documentElement.dataset.theme || "dark";
  const next = cur === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = next;
  try { localStorage.setItem("issmod.theme", next); } catch {}
};

// ---------------------------------------------------------------- tabelas ordenáveis
// Clicar num título ordena pela coluna; clicar de novo inverte. Vazios ficam sempre no fim.
// Com `keys` (uma função por coluna, null = não ordena) a ordenação é feita nos dados antes de
// desenhar: use a função retornada para ordenar e passe `onChange` para redesenhar. Sem `keys`,
// as linhas do <tbody> são reordenadas no DOM pelo valor da célula.
const sortStates = {};
const collator = new Intl.Collator("pt-BR", { numeric: true, sensitivity: "base" });
function compareVals(a, b, dir) {
  if (typeof a === "string") a = a.trim();
  if (typeof b === "string") b = b.trim();
  const ea = a === "" || a == null, eb = b === "" || b == null;
  if (ea || eb) return ea - eb;
  const r = typeof a === "number" && typeof b === "number" ? a - b : collator.compare(a, b);
  return r * dir;
}
function cellValue(td) {
  if (!td) return "";
  const ds = td.dataset.sort;
  if (ds !== undefined) return ds !== "" && Number.isFinite(+ds) ? +ds : ds;
  const f = td.querySelector("input, select, textarea");
  return (f ? f.value : td.textContent).trim();
}
function sortable(table, opt = {}) {
  const id = opt.id || table.id;
  const st = (sortStates[id] ||= { col: -1, dir: 1 });
  const ths = $$("thead th", table);
  const can = (i) => (opt.keys ? !!opt.keys[i] : ths[i].textContent.trim() !== "" && !("nosort" in ths[i].dataset));
  const mark = () => ths.forEach((th, i) => {
    if (!can(i)) return;
    const on = i === st.col;
    th.classList.toggle("asc", on && st.dir > 0);
    th.classList.toggle("desc", on && st.dir < 0);
    th.setAttribute("aria-sort", on ? (st.dir > 0 ? "ascending" : "descending") : "none");
  });
  const sortDom = () => {
    if (st.col < 0) return;
    for (const tb of table.tBodies) {
      const rows = [...tb.rows].map((r, i) => [r, cellValue(r.cells[st.col]), i]);
      rows.sort((a, b) => compareVals(a[1], b[1], st.dir) || a[2] - b[2]);
      tb.append(...rows.map((x) => x[0]));
    }
  };
  ths.forEach((th, i) => {
    if (!can(i)) return;
    th.classList.add("sortable"); th.tabIndex = 0; th.title = "Ordenar por esta coluna";
    const go = () => {
      st.dir = st.col === i ? -st.dir : 1; st.col = i; mark();
      if (opt.keys) opt.onChange?.(); else sortDom();
    };
    th.onclick = go;
    th.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); go(); } };
  });
  mark();
  if (!opt.keys) sortDom();
  return (rows) => {
    const key = opt.keys?.[st.col];
    if (!key) return rows;
    return rows.map((r, i) => [r, key(r), i])
      .sort((a, b) => compareVals(a[1], b[1], st.dir) || a[2] - b[2]).map((x) => x[0]);
  };
}

// ---------------------------------------------------------------- abas e rotas
// #<aba> ou #times/sel/<n> e #times/id/<id> (editor de um time).
const loaders = {};
const routes = {};          // aba -> função(resto da rota)
let curTab = null;
$$("#tabs button").forEach((b) => b.onclick = () => go(b.dataset.tab));
function go(hash) { if (location.hash.slice(1) === hash) route(); else location.hash = hash; }
function route() {
  const [name, ...rest] = (location.hash.slice(1) || "").split("/");
  const tab = $(`#tabs button[data-tab="${CSS.escape(name)}"]`) ? name : (state?.extracted ? "times" : "config");
  if (tab !== "config" && tab !== "hud" && !state?.extracted) {
    if (curTab !== "config") { toast("Primeiro aponte o ModKit para o disco e extraia os arquivos."); }
    return showTab("config");
  }
  showTab(tab, rest);
}
function showTab(name, rest = []) {
  if (routes.leave && routes.leave(name) === false) {           // editor com mudanças não salvas
    history.replaceState(null, "", "#" + routes.leaveHash()); return;
  }
  $$("#tabs button").forEach((b) => b.classList.toggle("on", b.dataset.tab === name));
  $$(".tab").forEach((t) => t.classList.toggle("on", t.id === "tab-" + name));
  if (name !== "imagens" && name !== "estadios") closeInspector();
  const first = curTab !== name;
  curTab = name;
  if (routes[name]) routes[name](rest, first);
  else if (first) loaders[name]?.();
}
addEventListener("hashchange", route);

// ---------------------------------------------------------------- disco e mods
async function refresh() {
  state = await api("GET", "/api/state");
  $("#cfg-cue").value = state.config.cue || "";
  $("#cfg-game").value = state.config.game_dir || "";
  $("#data-dir").textContent = state.data_dir;
  $("#disc-status").innerHTML = state.extracted
    ? (state.known_disc ? `<span class="badge ok">✔ ${state.file_count} arquivos · SLES-00511 verificado</span>`
                        : `<span class="warn">Extraído, mas o disco não é o PAL SLES-00511 conhecido</span>`)
    : "Disco ainda não extraído";
  const cur = mod();
  $("#mod").innerHTML = `<option value="">(nenhum)</option>` +
    state.mods.map((m) => `<option value="${esc(m.folder)}">${esc(m.name || m.folder)}</option>`).join("");
  if (state.mods.some((m) => m.folder === cur)) $("#mod").value = cur;
  else {
    let saved = null; try { saved = localStorage.getItem("issmod.mod"); } catch {}
    $("#mod").value = state.mods.some((m) => m.folder === saved) ? saved : (state.mods[0]?.folder || "");
  }
  $("#mods-list").innerHTML = state.mods.length ? state.mods.map((m) => `
    <div class="modrow">
      <span class="name">${esc(m.name || m.folder)}</span>
      <span class="muted small">v${esc(m.version)} · ${esc(m.author || "sem autor")} · ${m.files.length} arquivo(s) substituído(s)</span>
      <span class="muted small mono">${esc(m.files.length > 8 ? m.files.slice(0, 8).join(", ") + ` … (+${m.files.length - 8})` : m.files.join(", "))}</span>
    </div>`).join("") : `<p class="muted">Nenhum mod ainda.</p>`;
}
$("#mod").onchange = () => {
  try { localStorage.setItem("issmod.mod", mod()); } catch {}
  if (curTab && curTab !== "times") loaders[curTab]?.();
};
$("#cfg-save").onclick = () => guard(async () => {
  await api("POST", "/api/config", { cue: $("#cfg-cue").value, game_dir: $("#cfg-game").value });
  await refresh(); toast("Configuração salva.");
});
$("#extract").onclick = () => guard(async () => {
  await api("POST", "/api/config", { cue: $("#cfg-cue").value, game_dir: $("#cfg-game").value });
  $("#disc-status").textContent = "Extraindo…";
  const r = await api("POST", "/api/extract", {});
  await refresh(); toast(`${r.files} arquivos no disco.`);
});
$("#new-mod").onclick = () => guard(async () => {
  const name = $("#new-name").value.trim(); if (!name) return toast("Dê um nome ao mod.");
  const r = await api("POST", "/api/mods", { name, author: $("#new-author").value, description: $("#new-desc").value });
  await refresh(); $("#mod").value = r.folder; try { localStorage.setItem("issmod.mod", r.folder); } catch {}
  toast("Mod criado.");
});
loaders.config = () => guard(async () => { await refresh(); if (state.extracted) loadFiles(); });

// "Aplicar no jogo": envia os times (mod Times novos) e constrói o mod atual.
$("#apply").onclick = () => guard(async () => {
  if (routes.beforeApply) await routes.beforeApply();
  $("#apply").disabled = true;
  try {
    const r = await api("POST", "/api/aplicar?" + qs({ mod: mod() }), {});
    const parts = [];
    if (r.times) parts.push(`<p class="ok">✔ Times enviados: ${r.times.editadas} seleção(ões) editada(s) e ${r.times.novos} time(s) criado(s).
      O mod <b>Times novos</b> foi ligado.</p><p class="muted small mono">${esc(r.times.path)}</p>`);
    if (r.mod) {
      const m = r.mod;
      parts.push(m.errors.length
        ? `<p class="bad">Não foi possível construir o mod:</p><ul>${m.errors.map((e) => `<li class="bad">${esc(e)}</li>`).join("")}</ul>`
        : `<p class="ok">✔ Mod <code>${esc(m.package_id)}</code> v${esc(m.version)} construído e ligado.</p>`);
      parts.push(m.warnings.map((w) => `<p class="warn">${esc(w)}</p>`).join(""));
      parts.push(`<details><summary class="small">${m.entries.length} arquivo(s) no pacote</summary><div class="tbl"><table class="list"><thead><tr><th>Arquivo</th><th>Ação</th><th>Detalhe</th></tr></thead>
        <tbody>${m.entries.map((e) => `<tr><td class="mono">${esc(e.path)}</td><td>${esc(e.action)}</td><td class="muted small">${esc(e.detail)}</td></tr>`).join("")}</tbody></table></div></details>`);
    }
    if (!parts.length) parts.push(`<p class="muted">Nada para aplicar: nenhum time editado ou criado, e o mod atual está vazio.</p>`);
    dialog(`<h2>Aplicar no jogo</h2>${parts.join("")}<p class="small">Feche e abra o jogo de novo para ver as mudanças.</p>`);
    await refresh();
  } finally { $("#apply").disabled = false; }
});

// ---------------------------------------------------------------- textos
let texts = [];
const txEdits = {};
loaders.textos = () => guard(async () => {
  texts = await api("GET", "/api/texts?" + qs({ mod: mod() }));
  for (const k in txEdits) delete txEdits[k];
  renderTexts();
});
const txValue = (t) => txEdits[t.offset] ?? t.new ?? "";
const txSort = sortable($("#tx-table"), { keys: [(t) => t.offset, (t) => t.text, txValue, (t) => t.max], onChange: () => renderTexts() });
function renderTexts() {
  const f = $("#tx-filter").value.toLowerCase(), kind = $("#tx-kind").value;
  const rows = txSort(texts.filter((t) => !t.kind.startsWith("jogador"))
    .filter((t) => !f || t.text.toLowerCase().includes(f) || (t.new || "").toLowerCase().includes(f))
    .filter((t) => !kind || (kind === "edited" ? (t.new || txEdits[t.offset] !== undefined) : t.kind === kind)));
  $("#tx-info").textContent = `${rows.length} textos`;
  $("#tx-table tbody").innerHTML = rows.slice(0, 1500).map((t) => {
    const v = txValue(t);
    return `<tr class="${v ? "edited" : ""}"><td class="mono num">${t.offset.toString(16).toUpperCase()}</td>
      <td class="mono">${esc(t.text)}</td>
      <td><input data-off="${t.offset}" maxlength="${t.max}" value="${esc(v)}" placeholder="(igual ao original)"></td>
      <td class="muted small num">${t.max}</td></tr>`;
  }).join("") + (rows.length > 1500 ? `<tr><td colspan="4" class="muted">Mostrando 1500 de ${rows.length}. Use o filtro.</td></tr>` : "");
  $$("#tx-table input").forEach((i) => i.oninput = () => { txEdits[i.dataset.off] = i.value; i.closest("tr").classList.toggle("edited", !!i.value); });
}
$("#tx-filter").oninput = renderTexts;
$("#tx-kind").onchange = renderTexts;
$("#tx-save").onclick = () => guard(async () => {
  if (!needMod()) return;
  const r = await api("POST", "/api/texts?" + qs({ mod: mod() }), { edits: txEdits });
  toast(`${r.edited} texto(s) alterado(s).` + (r.problems.length ? "\n" + r.problems.map((p) => `${p.offset.toString(16)}: ${p.msg}`).join("\n") : ""), 6000);
  loaders.textos();
});

// ---------------------------------------------------------------- áudio
let banks = [], clips = [];
loaders.audio = () => guard(async () => {
  if (!banks.length) {
    banks = await api("GET", "/api/audio/banks");
    $("#au-bank").innerHTML = banks.map((b) => `<option value="${esc(b.path)}">${esc(b.group)} — ${esc(b.path)}</option>`).join("");
    $("#au-bank").onchange = loadClips;
  }
  loadClips();
});
async function loadClips() {
  const path = $("#au-bank").value;
  const b = banks.find((x) => x.path === path);
  $("#au-rate").value = b.rate;
  clips = await api("GET", "/api/audio/clips?" + qs({ path, mod: mod() }));
  renderClips();
}
const fmt = (s) => s.toFixed(2) + " s";
const auSort = sortable($("#au-table"), {
  keys: [(c) => c.index, (c) => c.duration, null, (c) => c.text, (c) => (c.replaced ? "substituído" : "")],
  onChange: () => renderClips(),
});
function renderClips() {
  const path = $("#au-bank").value, f = $("#au-filter").value.toLowerCase();
  const rows = auSort(clips.filter((c) => !f || c.text.toLowerCase().includes(f)));
  const total = clips.reduce((a, c) => a + c.duration, 0);
  const done = clips.filter((c) => c.text).length;
  $("#au-info").textContent = `${clips.length} clipes · ${(total / 60).toFixed(1)} min · ${done} transcritos`;
  const auto = state.whisper;
  $("#au-table tbody").innerHTML = rows.slice(0, 400).map((c) => `
    <tr class="${c.replaced ? "edited" : ""}" data-i="${c.index}">
      <td class="mono num">${c.index}</td>
      <td class="small num"><b>${fmt(c.duration)}</b><br><span class="muted mono">@${c.offset}</span></td>
      <td class="acts"><button data-act="play">▶ original</button>${c.replaced ? ` <button data-act="playmod">▶ novo</button>` : ""}</td>
      <td><input data-act="text" value="${esc(c.text)}" placeholder="o que o narrador diz">
        ${c.segments.length ? `<div class="muted small">${c.segments.map((s) => `[${s.start.toFixed(1)}–${s.end.toFixed(1)}] ${esc(s.text)}`).join(" ")}</div>` : ""}
        ${auto ? `<button data-act="auto" class="small">transcrever automático</button>` : ""}</td>
      <td class="acts"><button data-act="upload">Enviar WAV</button>${c.replaced ? ` <button data-act="restore">Restaurar</button>` : ""}</td>
    </tr>`).join("") + (rows.length > 400 ? `<tr><td colspan="5" class="muted">Mostrando 400 de ${rows.length}. Use o filtro.</td></tr>` : "");
  const player = new Audio();
  $$("#au-table tr[data-i]").forEach((tr) => {
    const i = +tr.dataset.i, c = clips.find((x) => x.index === i);
    tr.onclick = (ev) => guard(async () => {
      const act = ev.target.dataset.act; if (!act) return;
      if (act === "play" || act === "playmod") {
        player.src = "/api/audio/wav?" + qs({ path, index: i, mod: mod(), orig: act === "play" ? "1" : "", t: Date.now() });
        player.play();
      } else if (act === "auto") {
        ev.target.disabled = true; ev.target.textContent = "transcrevendo…";
        const r = await api("POST", "/api/audio/auto?" + qs({ path, index: i }), {});
        c.text = r.text; c.segments = r.segments; renderClips();
      } else if (act === "upload") {
        if (!needMod()) return;
        const f = await pickFile(".wav,audio/wav"); if (!f) return;
        const r = await api("PUT", "/api/audio/replace?" + qs({ path, index: i, mod: mod() }), undefined, f);
        toast(`Clipe ${i} substituído (${fmt(r.seconds)} de no máximo ${fmt(r.max_seconds)}).` + (r.cut_seconds > 0 ? `\nAtenção: ${fmt(r.cut_seconds)} cortados no final.` : ""), 6000);
        loadClips();
      } else if (act === "restore") {
        await api("POST", "/api/audio/restore?" + qs({ path, index: i, mod: mod() }), {});
        loadClips();
      }
    });
    const inp = $("input[data-act=text]", tr);
    inp.onchange = () => guard(async () => {
      c.text = inp.value;
      await api("POST", "/api/audio/transcript", { key: `${path}#${i}`, text: inp.value, segments: [] });
      toast("Transcrição salva.", 1500);
    });
  });
}
$("#au-filter").oninput = renderClips;
$("#au-rate-save").onclick = () => guard(async () => {
  const path = $("#au-bank").value;
  await api("POST", "/api/audio/rate", { path, rate: +$("#au-rate").value });
  banks = []; loaders.audio(); toast("Taxa aplicada a este banco.");
});

// ---------------------------------------------------------------- imagens: miniatura e painel
const imgVer = {};                                  // "path#entry" -> versão (força recarregar)
const imgKey = (path, entry) => path + "#" + entry;
const imgUrl = (path, entry, opt = {}) => "/api/image.png?" + qs({ path, entry, mod: mod(), orig: opt.orig ? "1" : "", v: imgVer[imgKey(path, entry)] });
function thumbHTML(path, im, edited, label) {
  return `<button class="thumb${edited ? " edited" : ""}" data-path="${esc(path)}" data-entry="${esc(im.entry)}"
      data-w="${im.width}" data-h="${im.height}" data-d="${im.depth}" title="${esc(path)} · ${esc(im.entry)}">
    <div class="pic"><img loading="lazy" src="${imgUrl(path, im.entry)}" alt=""></div>
    <div class="cap">${esc(label || im.entry)} · ${im.width}×${im.height} · ${im.depth}b</div></button>`;
}
let insp = null;                                    // { el, path, entry, after }
function openInspector(el, after) {
  $$(".thumb.sel").forEach((t) => t.classList.remove("sel"));
  el.classList.add("sel");
  const { path, entry, w, h, d } = el.dataset;
  insp = { el, path, entry, after };
  $("#insp-title").textContent = path.split("/").pop() + " · " + entry;
  $("#insp-img").src = imgUrl(path, entry);
  const zoom = Math.max(1, Math.min(4, Math.floor(360 / Math.max(+w, +h))));
  $("#insp-img").style.width = (+w * zoom) + "px";
  $("#insp-info").innerHTML = `<span class="mono">${esc(path)}</span><br>${w}×${h} px · ${d} bits por pixel` +
    (el.classList.contains("edited") ? ` · <span class="ok">trocada no mod atual</span>` : "");
  $("[data-act=impnew]", $("#insp")).hidden = +d > 8;
  $("#insp").hidden = false;
}
function closeInspector() { $("#insp").hidden = true; $$(".thumb.sel").forEach((t) => t.classList.remove("sel")); insp = null; }
$("#insp-close").onclick = closeInspector;
addEventListener("keydown", (e) => { if (e.key === "Escape" && !$("#insp").hidden) closeInspector(); });
$(".insp-acts").onclick = (ev) => guard(async () => {
  const act = ev.target.dataset.act; if (!act || !insp) return;
  const { path, entry, el } = insp;
  if (act === "png") return download("/api/image.png?" + qs({ path, entry, mod: mod() }));
  if (!needMod()) return;
  if (act === "rev") { await api("POST", "/api/image/revert?" + qs({ path, entry, mod: mod() }), {}); el.classList.remove("edited"); toast("Imagem voltou ao original."); }
  else {
    const f = await pickFile(".png,image/png"); if (!f) return;
    const r = await api("PUT", "/api/image?" + qs({ path, entry, mod: mod(), newpal: act === "impnew" ? "1" : "" }), undefined, f);
    toast(r.changed ? `Imagem importada. ${path}: ${r.size} bytes (original ${r.original_size}).` : "Igual ao original.");
    el.classList.toggle("edited", !!r.changed);
  }
  imgVer[imgKey(path, entry)] = Date.now();
  $("img", el).src = imgUrl(path, entry); $("#insp-img").src = imgUrl(path, entry);
  insp.after?.();
});
function wireThumbs(root, after) {
  root.onclick = (ev) => { const t = ev.target.closest(".thumb"); if (t) openInspector(t, after); };
}

// ---------------------------------------------------------------- imagens (todas, por arquivo)
let imGroups = null;
loaders.imagens = () => guard(async () => {
  $("#im-info").textContent = "Carregando a lista de imagens…";
  imGroups = await api("GET", "/api/image/all?" + qs({ mod: mod() }));
  renderImages();
});
let imObserver = null;
function renderImages() {
  const f = $("#im-filter").value.trim().toUpperCase().replace("×", "X");
  const onlyEd = $("#im-edited").checked;
  const size = f.match(/^(\d+)\s*X\s*(\d+)$/);
  const groups = imGroups.map((g) => {
    let ims = g.images;
    const ed = new Set(g.edited);
    if (size) ims = ims.filter((i) => i.width === +size[1] && i.height === +size[2]);
    else if (f && !g.path.includes(f)) ims = [];
    if (onlyEd) ims = ims.filter((i) => ed.has(i.entry));
    return { ...g, ims, ed };
  }).filter((g) => g.ims.length);
  const total = groups.reduce((a, g) => a + g.ims.length, 0);
  const edited = imGroups.reduce((a, g) => a + g.edited.length, 0);
  $("#im-info").textContent = `${total.toLocaleString("pt-BR")} imagens em ${groups.length} arquivos` +
    (edited ? ` · ${edited} trocada(s) no mod atual` : "");
  // índice lateral agrupado por pasta
  let lastDir = "";
  $("#im-index").innerHTML = groups.map((g, i) => {
    const [dir, file] = g.path.includes("/") ? g.path.split("/") : ["", g.path];
    const head = dir !== lastDir ? `<div class="dir">${esc(dir || "raiz")}</div>` : "";
    lastDir = dir;
    return head + `<a href="#imagens" data-g="${i}" class="${g.ed.size ? "ed" : ""}"><span>${esc(file)}</span><span class="n">${g.ims.length}</span></a>`;
  }).join("");
  $$("#im-index a").forEach((a) => a.onclick = (e) => { e.preventDefault(); $(`#im-g-${a.dataset.g}`).scrollIntoView({ behavior: "smooth" }); });
  // as miniaturas de cada arquivo só são criadas quando o grupo chega perto da tela
  $("#im-groups").innerHTML = groups.map((g, i) => `<section class="im-group" id="im-g-${i}">
      <h3><code>${esc(g.path)}</code><span class="muted small">${g.ims.length} imagem(ns)${g.ed.size ? ` · <span class="ok">${g.ed.size} trocada(s)</span>` : ""}</span></h3>
      <div class="thumbs placeholder" style="height:${Math.ceil(g.ims.length / 6) * 150}px"></div></section>`).join("");
  imObserver?.disconnect();
  imObserver = new IntersectionObserver((ents) => ents.forEach((en) => {
    if (!en.isIntersecting) return;
    const i = +en.target.id.slice(5), g = groups[i], box = $(".thumbs", en.target);
    box.classList.remove("placeholder"); box.style.height = "";
    box.innerHTML = g.ims.map((im) => thumbHTML(g.path, im, g.ed.has(im.entry))).join("");
    imObserver.unobserve(en.target);
  }), { rootMargin: "800px 0px" });
  $$(".im-group").forEach((s) => imObserver.observe(s));
  wireThumbs($("#im-groups"), () => {
    const g = imGroups.find((x) => x.path === insp.path);
    const on = insp.el.classList.contains("edited");
    g.edited = on ? [...new Set([...g.edited, insp.entry])] : g.edited.filter((e) => e !== insp.entry);
  });
}
{ let h; $("#im-filter").oninput = () => { clearTimeout(h); h = setTimeout(() => imGroups && renderImages(), 250); }; }
$("#im-edited").onchange = () => imGroups && renderImages();

// ---------------------------------------------------------------- estádios
loaders.estadios = () => guard(async () => {
  const [st, extras] = await Promise.all([api("GET", "/api/stadiums?" + qs({ mod: mod() })),
                                          api("GET", "/api/stadiums/extras?" + qs({ mod: mod() }))]);
  $("#st-list").innerHTML = extras.map((x) => `
    <div class="card stadium">
      <div>
        <h2>${esc(x.name)}</h2>
        <p class="muted small">Comum a todos os estádios. É uma página de textura de 256×256 com 16 cores, com a trave e a
          rede já desenhadas em várias perspectivas (o jogo escolhe conforme a câmera) e outras figuras. Edite mantendo o
          tamanho. “Importar PNG” usa as 16 cores originais (tons de cinza/bege e um azul; cada pixel vai para a mais
          próxima). “Importar com paleta nova” calcula 16 cores novas a partir da imagem (para uma rede colorida, por exemplo)
          e grava essas cores no executável do mod.
          O ModKit grava em ${x.copies.map((c) => `<code>${esc(c)}</code>`).join(" e ")}.</p>
      </div>
      <div class="st-imgs">${x.entries.map((im) => thumbHTML(x.path, im, x.edited.includes(im.entry), im.label)).join("")}</div>
    </div>`).join("") + st.map((s) => `
    <div class="card stadium">
      <div>
        <label class="st-name">Nome do estádio<input data-code="${esc(s.code)}" value="${esc(s.name)}" maxlength="40" placeholder="${esc(s.default_name)}"></label>
        <div class="st-meta muted small">Código <code>${esc(s.code)}</code> · padrão: ${esc(s.default_name)}</div>
      </div>
      <div class="st-imgs">${s.variants.map((v) => v.entries.map((im) =>
        thumbHTML(v.path, im, v.edited.includes(im.entry), `${v.label} · ${v.path.split("/").pop()}`)).join("")).join("")}</div>
    </div>`).join("");
  $$("#st-list input[data-code]").forEach((i) => i.onchange = () => guard(async () => {
    const r = await api("POST", "/api/stadiums/nome", { code: i.dataset.code, name: i.value });
    i.value = r.name; toast("Nome do estádio salvo.", 1500);
  }));
  wireThumbs($("#st-list"));
  await loadRedes();
});

async function loadRedes() {
  const r = await api("GET", "/api/redes?" + qs({ mod: mod() }));
  $("#rd-list").innerHTML = r.tipos.map((t) => `
    <button class="rd-item${t.id === r.atual ? " sel" : ""}" data-tipo="${esc(t.id)}" title="${esc(t.nome)}">
      <img loading="lazy" alt="" src="/api/redes/previa.png?${qs({ tipo: t.id, mod: mod(), v: Date.now() })}">
      <span>${esc(t.nome)}</span>
    </button>`).join("");
  $$("#rd-list .rd-item").forEach((b) => b.onclick = () => guard(async () => {
    if (!mod()) throw new Error("escolha ou crie um mod antes de trocar a rede");
    $$("#rd-list .rd-item").forEach((x) => x.disabled = true);
    toast("Desenhando o gol…", 20000);
    try {
      const res = await api("POST", "/api/redes?" + qs({ mod: mod() }), { tipo: b.dataset.tipo });
      const st = res.stats || {};
      toast(b.dataset.tipo === "original" ? "Gol original de volta." :
        `Rede gravada no mod (${st.ondulacoes_proprias} de ${st.ondulacoes} ondulações com desenho próprio).`, 4000);
    } finally {
      await loadRedes();
    }
  }));
}

// ---------------------------------------------------------------- arquivos (avançado)
let files = [];
async function loadFiles() { files = await api("GET", "/api/files?" + qs({ mod: mod() })); renderFiles(); }
const flSort = sortable($("#fl-table"), {
  keys: [(x) => x.path, (x) => x.lba, (x) => x.size, (x) => (x.modded ? "substituído" : ""), null],
  onChange: () => renderFiles(),
});
function renderFiles() {
  const f = $("#fl-filter").value.toUpperCase();
  $("#fl-table tbody").innerHTML = flSort(files.filter((x) => !f || x.path.includes(f))).map((x) => `
    <tr class="${x.modded ? "edited" : ""}" data-p="${esc(x.path)}"><td class="mono">${esc(x.path)}</td><td class="mono num">${x.lba}</td>
    <td class="mono num">${x.size.toLocaleString("pt-BR")}</td><td class="num">${x.modded ? "✔ substituído" : ""}</td>
    <td class="acts">${x.form2 ? `<span class="muted small">vídeo/XA: ainda não suportado</span>` : `<button data-act="get">Baixar</button> <button data-act="put">Enviar</button>${x.modded ? ` <button data-act="rev">Original</button>` : ""}`}</td></tr>`).join("");
  $$("#fl-table tr[data-p]").forEach((tr) => tr.onclick = (ev) => guard(async () => {
    const act = ev.target.dataset.act, path = tr.dataset.p; if (!act) return;
    if (act === "get") return download("/api/file?" + qs({ path, mod: mod() }));
    if (!needMod()) return;
    if (act === "put") { const fl = await pickFile(); if (!fl) return; await api("PUT", "/api/file?" + qs({ path, mod: mod() }), undefined, fl); toast(`${path} adicionado ao mod.`); }
    if (act === "rev") await api("POST", "/api/file/revert?" + qs({ path, mod: mod() }), {});
    loadFiles();
  }));
}
$("#fl-filter").oninput = renderFiles;

// início: depois que todos os scripts registraram as abas
addEventListener("load", () => guard(async () => { await refresh(); route(); }));
