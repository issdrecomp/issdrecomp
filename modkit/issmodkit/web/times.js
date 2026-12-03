"use strict";
// Aba Times: lista de todas as equipes e editor (elenco, bandeira, foto, uniformes e aparências).
// Seleções editadas e times criados vão para o jogo pelo mod iss.times-novos (novos_times.py).
(() => {
  let TS = null;              // /api/times
  let cur = null;             // registro em edição (cópia)
  let key = null;             // { sel } ou { id }
  let dirty = false;
  let ver = Date.now();       // força recarregar as prévias depois de salvar
  let show = "todas";

  const POS = [[1, "Goleiro"], [2, "Defesa"], [3, "Defesa/meio"], [4, "Meio-campo"], [5, "Meio/ataque"], [6, "Ataque"], [7, "Ataque (7)"]];
  const POS_SHORT = { 1: "GOL", 2: "DEF", 3: "DEF", 4: "MEI", 5: "MEI", 6: "ATA", 7: "ATA" };
  const PARTS = [["Camisa", [0, 1, 2], [0.65, 0.86, 1]], ["Calção", [3, 4, 5], [0.65, 0.86, 1]], ["Meião", [6, 7], [0.67, 1]]];
  const ICON_STAR = `<svg viewBox="0 0 8 8" aria-hidden="true"><path fill="currentColor" d="M3 0h2v2h3v2H6v1h1v3H5V7H3v1H1V5h1V4H0V2h3z"/></svg>`;
  const ICON_PEN = `<svg viewBox="0 0 8 8" aria-hidden="true"><path fill="currentColor" d="M6 0h1v1h1v1H7v1H6v1H5v1H4v1H3v1H2v1H0V6h1V5h1V4h1V3h1V2h1V1h1z"/></svg>`;

  const hex2 = (v) => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, "0");
  const shade = (hex, k) => "#" + [1, 3, 5].map((i) => hex2(parseInt(hex.slice(i, i + 2), 16) * k)).join("");
  const imgSrc = (k, tipo, escala) => "/api/times/img.png?" + qs({ ...(k.id ? { id: k.id } : { sel: k.sel }), tipo, escala, v: ver });
  const flagCss = (k, escala) => `background-image:url('${imgSrc(k, "bandeira", escala)}')`;
  const keyHash = (k) => k.id ? `times/id/${encodeURIComponent(k.id)}` : `times/sel/${k.sel}`;

  // 7 bytes por jogador: 8 habilidades em nibbles, posição|habilidade 9, camisa-1, aparência
  const parseStats = (h) => {
    const b = h.match(/../g).map((x) => parseInt(x, 16));
    return { a: [b[0] >> 4, b[0] & 15, b[1] >> 4, b[1] & 15, b[2] >> 4, b[2] & 15, b[3] >> 4, b[3] & 15, b[4] & 15],
             pos: b[4] >> 4, num: b[5] + 1, look: b[6] };
  };
  const packStats = (s) => {
    const a = s.a.map((v) => Math.max(1, Math.min(9, v | 0)));
    const b = [a[0] << 4 | a[1], a[2] << 4 | a[3], a[4] << 4 | a[5], a[6] << 4 | a[7],
               (Math.max(1, Math.min(7, s.pos | 0)) << 4) | a[8], Math.max(0, Math.min(98, (s.num | 0) - 1)), s.look & 255];
    return b.map((v) => v.toString(16).padStart(2, "0")).join("");
  };

  // ------------------------------------------------------------ rota
  routes.times = (rest, first) => guard(async () => {
    const want = rest[0] === "sel" ? { sel: +rest[1] } : rest[0] === "id" ? { id: decodeURIComponent(rest[1] || "") } : null;
    const same = want && key && (want.sel === key.sel && want.id === key.id);
    if (!same && cur && dirty && !confirm("Descartar as mudanças não salvas deste time?")) {
      history.replaceState(null, "", "#" + keyHash(key)); return;
    }
    if (!TS || first) await loadList();
    if (want) { if (!same) await openTeam(want); }
    else { cur = null; key = null; dirty = false; showList(); }
  });
  routes.leave = (next) => next === "times" || !cur || !dirty || confirm("Descartar as mudanças não salvas deste time?");
  routes.leaveHash = () => keyHash(key);
  routes.beforeApply = async () => { if (cur && dirty) await save(true); };
  addEventListener("beforeunload", (e) => { if (cur && dirty) { e.preventDefault(); e.returnValue = ""; } });

  // ------------------------------------------------------------ lista
  async function loadList() {
    TS = await api("GET", "/api/times");
  }
  function showList() {
    $("#tm-edit-view").hidden = true; $("#tm-list-view").hidden = false;
    renderList();
  }
  function renderList() {
    const f = $("#tm-filter").value.trim().toLowerCase();
    const match = (...s) => !f || s.some((x) => String(x || "").toLowerCase().includes(f));
    const ed = TS.selecoes.filter((s) => s.editada).length;
    const novos = TS.novos.filter((t) => match(t.nome, t.rotulo));
    const sels = TS.selecoes.filter((s) => match(s.name, s.code) && (show !== "editadas" || s.editada) && show !== "criados");
    $("#tm-status").innerHTML = (TS.error ? `<span class="warn">${esc(TS.error)}</span> · ` : "") +
      `${ed} seleção(ões) editada(s) · ${TS.novos.length} time(s) criado(s) · ` +
      (TS.pack?.exists ? `último envio ao jogo: ${new Date(TS.pack.mtime * 1000).toLocaleString("pt-BR")}` : "ainda não enviado ao jogo") +
      ` · mod Times novos <b class="${TS.plugin_ligado ? "ok" : "warn"}">${TS.plugin_ligado ? "ligado" : "desligado"}</b>`;
    $("#tm-n-novos").textContent = TS.novos.length;
    const showNovos = show !== "editadas";
    $("#tm-novos").previousElementSibling.hidden = !showNovos;
    $("#tm-novos").hidden = !showNovos;
    $("#tm-novos").innerHTML = (showNovos ? novos.map((t) => {
      return `<button class="team novo" data-id="${esc(t.id)}">
        <div class="badges"><span class="badge novo" title="Time criado">${ICON_STAR} criado</span></div>
        <div class="flag" style="${flagCss({ id: t.id }, 3)}"></div>
        <div class="t-top"><span class="code">${esc(t.rotulo.slice(0, 3))}</span></div>
        <div class="nm">${esc(t.nome)}</div>
        <div class="sub">página CRIADOS no jogo</div></button>`;
    }).join("") : "") + (showNovos && !f ? `<button class="team add" id="tm-add"><span class="plus">+</span><span class="nm">Criar time</span>
        <span class="sub">a partir de uma seleção-modelo</span></button>` : "");
    $("#tm-selecoes").innerHTML = sels.map((s) => `
      <button class="team" data-sel="${s.index}">
        ${s.editada ? `<div class="badges"><span class="badge ed" title="Seleção editada">${ICON_PEN} editada</span></div>` : ""}
        <div class="flag" style="${flagCss(s.editada ? { id: s.id } : { sel: s.index }, 3)}"></div>
        <div class="t-top"><span class="code">${esc(s.code)}</span><span class="pos">#${String(s.pos + 1).padStart(2, "0")}</span></div>
        <div class="nm">${esc(s.name)}</div>
        </button>`).join("")
      || `<p class="muted">Nenhuma seleção com esse filtro.</p>`;
    $("#tm-selecoes").previousElementSibling.hidden = show === "criados";
    $("#tm-selecoes").hidden = show === "criados";
    $("#tm-combinados").innerHTML = TS.combinados.map((c) => `
      <div class="team disabled" title="Os combinados ainda não podem ser editados">
        <div class="flag none">${esc(c.code)}</div><div class="nm">${esc(c.name)}</div></div>`).join("");
    $$("#tm-novos .team[data-id]").forEach((b) => b.onclick = () => go(keyHash({ id: b.dataset.id })));
    $$("#tm-selecoes .team").forEach((b) => b.onclick = () => go(keyHash({ sel: +b.dataset.sel })));
    $("#tm-add")?.addEventListener("click", createDialog);
  }
  $("#tm-filter").oninput = () => TS && renderList();
  $$("#tm-show button").forEach((b) => b.onclick = () => {
    show = b.dataset.show; $$("#tm-show button").forEach((x) => x.classList.toggle("on", x === b)); renderList();
  });

  function createDialog() {
    const opts = TS.selecoes.slice().sort((a, b) => collator.compare(a.name, b.name))
      .map((s) => `<option value="${s.index}">${esc(s.name)}</option>`).join("");
    dialog(`<h2>Criar time</h2>
      <p class="muted small">O time começa com o elenco, as habilidades, as aparências e os uniformes da seleção-modelo.
        Depois é só trocar o que quiser.</p>
      <label>Nome do time <input id="nt-name" maxlength="31" placeholder="Ex.: Fénix FC" autofocus></label>
      <label>Seleção-modelo <select id="nt-base">${opts}</select></label>
      <div class="row end"><button type="button" id="nt-go" class="primary">Criar e editar</button></div>`);
    $("#nt-go").onclick = () => guard(async () => {
      const nome = $("#nt-name").value.trim(); if (!nome) return toast("Digite o nome do time.");
      const t = await api("POST", "/api/novos/criar", { nome, base: +$("#nt-base").value });
      $("#dlg").close(); await loadList(); go(keyHash({ id: t.id }));
      toast(`“${t.nome}” criado. Ajuste e salve.`);
    });
  }

  // ------------------------------------------------------------ editor
  async function openTeam(k) {
    cur = await api("GET", "/api/times/time?" + qs(k.id ? { id: k.id } : { sel: k.sel }));
    key = k;
    dirty = false; ver = Date.now();
    $("#tm-list-view").hidden = true; $("#tm-edit-view").hidden = false;
    scrollTo(0, 0);
    renderEditor();
  }
  const prevKey = () => (cur.salvo ? { id: cur.id } : { sel: cur.base });
  function setDirty(v = true) { dirty = v; $("#ed-dirty").hidden = !v; }

  function renderEditor() {
    const sel = cur.fixo;
    $("#ed-title").textContent = cur.nome;
    $("#ed-badges").innerHTML = sel
      ? (cur.salvo ? `<span class="badge ed">${ICON_PEN} seleção editada</span>` : `<span class="badge">seleção original</span>`) +
        `<span class="badge">${esc(TS.selecoes.find((s) => s.index === cur.base)?.code || "")}</span>`
      : `<span class="badge novo">${ICON_STAR} time criado</span>` +
        `<span class="badge">modelo: ${esc(TS.selecoes.find((s) => s.index === cur.base)?.name || "")}</span>`;
    const r = $("#ed-reset");
    r.textContent = sel ? "Voltar ao original" : "Apagar time";
    r.hidden = sel && !cur.salvo;
    setDirty(false);
    // identidade
    $("#ed-nome-row").hidden = sel;
    $("#ed-novo-only").hidden = sel;
    $("#ed-sel-note").hidden = !sel;
    $("#ed-nome").value = cur.nome;
    $("#ed-letreiro").value = cur.letreiro; $("#ed-rotulo").value = cur.rotulo;
    $("#ed-letreiro").placeholder = sel ? "(original)" : ""; $("#ed-rotulo").placeholder = sel ? "(original)" : "";
    const opts = TS.selecoes.slice().sort((a, b) => collator.compare(a.name, b.name));
    $("#ed-base").innerHTML = opts.map((s) => `<option value="${s.index}">${esc(s.name)}</option>`).join("");
    $("#ed-base").value = cur.base;
    previews();
    renderSquad();
    renderKits();
    renderLooks();
  }

  function previews() {
    const k = prevKey();
    $("#ed-flag").setAttribute("style", flagCss(k, 5));
    $("#ed-flag-strip").setAttribute("style", flagCss(k, 4));
    $("#ed-flag-strip").classList.add("wave");
    $("#ed-rotulo-img").src = imgSrc(k, "rotulo", 5);
    $("#ed-foto-img").src = imgSrc(k, "foto", 3);
    const sel = cur.fixo;
    $("#ed-flag-del").hidden = !cur.tem_bandeira;
    $("#ed-photo-del").hidden = !cur.tem_foto;
    $("#ed-flag-note").textContent = cur.tem_bandeira ? "Bandeira enviada por você (vira 24×16 com 15 cores; o tremular é gerado)."
      : sel ? "Bandeira original. Envie um PNG de qualquer tamanho para trocar (vira 24×16 com 15 cores)."
      : "Sem imagem: faixas com as cores do uniforme 1. Envie um PNG de qualquer tamanho (vira 24×16 com 15 cores).";
    $("#ed-photo-note").textContent = cur.tem_foto ? "Foto enviada por você (96×72; outros tamanhos são reduzidos)."
      : sel ? "Foto original. Envie um PNG para trocar (96×72; outros tamanhos são reduzidos)."
      : "Sem imagem: painel com a bandeira e as cores. Envie um PNG (96×72; outros tamanhos são reduzidos).";
  }

  // ---- elenco
  function lookSwatch(k) {
    const l = cur.aparencias[k];
    return `<i style="background:${l[4]}"></i><i style="background:${l[0]}"></i>`;
  }
  function renderSquad() {
    $("#ed-squad tbody").innerHTML = cur.jogadores.map((p, i) => {
      const s = parseStats(p.stats);
      const lk = s.look & 16 ? "2" : "1";
      const avg = s.a.reduce((x, y) => x + y, 0) / 9;
      return `<tr data-i="${i}" class="${i < 11 ? "starter" : ""}">
        <td class="ord" title="${i < 11 ? "Titular" : "Reserva"}">${String(i + 1).padStart(2, "0")}</td>
        <td class="shirt"><input data-f="num" type="number" min="1" max="99" value="${s.num}" aria-label="Número da camisa"></td>
        <td class="nm"><input data-f="nome" maxlength="8" value="${esc(p.nome.trim())}" aria-label="Nome"></td>
        <td><select data-f="pos" aria-label="Posição">${POS.map(([v, n]) => `<option value="${v}"${v === s.pos ? " selected" : ""}>${POS_SHORT[v]} · ${n}</option>`).join("")}</select></td>
        <td><span class="look-pick">${["1", "2"].map((k) => `<button type="button" data-look="${k}" class="${k === lk ? "on" : ""}" title="Aparência ${k}">${lookSwatch(k)}</button>`).join("")}</span></td>
        <td><select data-f="hair" aria-label="Penteado"><option value="0">Padrão</option>${Array.from({ length: 15 }, (_, n) =>
          `<option value="${n + 1}"${(s.look & 15) === n + 1 ? " selected" : ""}>Especial ${n + 1}</option>`).join("")}</select></td>
        ${s.a.map((v, k) => `<td class="abil"><input class="ab" data-f="a${k}" type="number" min="1" max="9" value="${v}" style="--v:${v}" title="Habilidade ${k + 1}" aria-label="Habilidade ${k + 1}"></td>`).join("")}
        <td class="avg">${avg.toFixed(1)}</td>
      </tr>`;
    }).join("");
    const head = $("#ed-squad thead th.abil-h");
    head.innerHTML = `Habilidades <span class="muted small">H1 a H9, de 1 a 9</span>`;
    $$("#ed-squad tbody tr").forEach((tr) => {
      const upd = () => {
        const p = cur.jogadores[+tr.dataset.i];
        const get = (f) => tr.querySelector(`[data-f="${f}"]`);
        const old = parseStats(p.stats);
        const lk = tr.querySelector(".look-pick .on").dataset.look;
        p.nome = get("nome").value;
        const a = old.a.map((_, k) => Math.max(1, Math.min(9, +get("a" + k).value || 1)));
        p.stats = packStats({ a, pos: +get("pos").value, num: +get("num").value || 1,
          look: (old.look & 0xE0) | (lk === "2" ? 16 : 0) | (+get("hair").value & 15) });
        a.forEach((v, k) => get("a" + k).style.setProperty("--v", v));
        tr.querySelector(".avg").textContent = (a.reduce((x, y) => x + y, 0) / 9).toFixed(1);
        setDirty();
      };
      tr.oninput = upd;
      tr.querySelectorAll(".look-pick button").forEach((b) => b.onclick = () => {
        tr.querySelectorAll(".look-pick button").forEach((x) => x.classList.toggle("on", x === b)); upd(); renderLooksCount();
      });
    });
  }

  // ---- uniformes (8 cores: camisa x3, calção x3, meião x2)
  // Boneco de pré-visualização (desenho próprio do ModKit, 12x18):
  // H cabelo, E/F/f pele clara/média/escura, T/M/D camisa, L/P/p calção, K/k meião, B chuteira.
  const FIG = [
    "....HHHH....", "...HHHHHH...", "...HEEEEH...", "...EfEEfE...", "...EEEEEE...", "....FEEF....",
    "..MTTTTTTM..", ".MTTTTTTTTM.", ".MTTDTTDTTM.", ".EMTTTTTTME.", ".FMTTTTTTMF.",
    "..fLPPPPLf..", "...PPPPPP...", "...PPppPP...", "...KK..KK...", "...Kk..kK...", "...KK..KK...", "..BBB..BBB..",
  ];
  function drawFig(cv, kit, look, z) {
    cv.width = 12 * z; cv.height = 18 * z;
    const c = cv.getContext("2d");
    const col = { H: look[0], f: look[2], F: look[3], E: look[4], D: kit[0], M: kit[1], T: kit[2], p: kit[3], P: kit[4], L: kit[5],
                  k: kit[6], K: kit[7], B: "#16161c" };
    FIG.forEach((row, y) => [...row].forEach((ch, x) => { if (col[ch]) { c.fillStyle = col[ch]; c.fillRect(x * z, y * z, z, z); } }));
  }
  function renderKits() {
    $("#ed-kits").innerHTML = ["1", "2"].map((k) => `
      <div class="card"><h2>Uniforme ${k}</h2>
        <div class="kit-card">
          <canvas data-fig="${k}" width="96" height="144"></canvas>
          <div>
            <div class="kit-parts">${PARTS.map(([name, idx], p) => `<span>${name}</span>
              <span class="row"><input type="color" data-kit="${k}" data-part="${p}" value="${cur.uniformes[k][idx[idx.length - 1]]}" aria-label="${name}">
              <span class="sw">${idx.map((i) => `<i data-sw="${k}:${i}" style="background:${cur.uniformes[k][i]}"></i>`).join("")}</span></span>`).join("")}</div>
            <div class="row mt"><button type="button" data-kitbase="${k}" class="ghost">Cores ${cur.fixo ? "originais" : "da seleção-modelo"}</button></div>
          </div>
        </div></div>`).join("");
    drawKits();
    $$("#ed-kits input[type=color]").forEach((i) => i.oninput = () => {
      const [, idx, f] = PARTS[+i.dataset.part];
      idx.forEach((slot, n) => { cur.uniformes[i.dataset.kit][slot] = shade(i.value, f[n]); });
      setDirty(); drawKits();
    });
    $$("#ed-kits [data-kitbase]").forEach((b) => b.onclick = () => {
      const k = b.dataset.kitbase, base = TS.base_kits[cur.base];
      cur.uniformes[k] = [...base[k]]; setDirty(); renderKits(); renderLooks();
    });
  }
  function drawKits() {
    $$("#ed-kits canvas[data-fig]").forEach((cv) => drawFig(cv, cur.uniformes[cv.dataset.fig], cur.aparencias["1"], 8));
    $$("#ed-kits [data-sw]").forEach((s) => { const [k, i] = s.dataset.sw.split(":"); s.style.background = cur.uniformes[k][+i]; });
  }

  // ---- aparências (cabelo + 5 tons de pele)
  function lookUsers(k) {
    return cur.jogadores.filter((p) => ((parseStats(p.stats).look & 16) ? "2" : "1") === k).length;
  }
  function renderLooksCount() { $$("#ed-looks [data-users]").forEach((s) => { s.textContent = lookUsers(s.dataset.users); }); }
  function renderLooks() {
    const P = TS.presets;
    $("#ed-looks").innerHTML = ["1", "2"].map((k) => {
      const l = cur.aparencias[k];
      return `<div class="look"><canvas data-lookfig="${k}"></canvas><div>
        <h3>Aparência ${k} <span class="muted small"><span data-users="${k}">${lookUsers(k)}</span> jogador(es)</span></h3>
        <label class="inline">Cor do cabelo <input type="color" data-hair="${k}" value="${l[0]}"></label>
        <div class="chips">${P.cabelo.map((h) => `<button type="button" class="dot${h === l[0] ? " on" : ""}" data-hairp="${k}" data-c="${h}" style="background:${h}" title="${h}"></button>`).join("")}</div>
        <span class="muted small">Pele</span>
        <div class="chips">${P.pele.map((r, n) => `<button type="button" data-skin="${k}" data-n="${n}" class="${r.join() === l.slice(1).join() ? "on" : ""}" title="Tom de pele ${n + 1}">
          <span class="sw">${r.map((c) => `<i style="background:${c};width:7px;height:16px"></i>`).join("")}</span></button>`).join("")}</div>
        <button type="button" class="ghost" data-lookbase="${k}">Voltar ao ${cur.fixo ? "original" : "da seleção-modelo"}</button>
      </div></div>`;
    }).join("");
    $$("#ed-looks canvas[data-lookfig]").forEach((cv) => drawFig(cv, cur.uniformes["1"], cur.aparencias[cv.dataset.lookfig], 7));
    const changed = () => { setDirty(); renderLooks(); drawKits(); $$("#ed-squad .look-pick button").forEach((b) => { b.innerHTML = lookSwatch(b.dataset.look); }); };
    $$("#ed-looks [data-hair]").forEach((i) => i.oninput = () => {
      cur.aparencias[i.dataset.hair][0] = i.value; setDirty();
      $$("#ed-looks canvas[data-lookfig]").forEach((cv) => drawFig(cv, cur.uniformes["1"], cur.aparencias[cv.dataset.lookfig], 7));
    });
    $$("#ed-looks [data-hair]").forEach((i) => i.onchange = changed);
    $$("#ed-looks [data-hairp]").forEach((b) => b.onclick = () => { cur.aparencias[b.dataset.hairp][0] = b.dataset.c; changed(); });
    $$("#ed-looks [data-skin]").forEach((b) => b.onclick = () => {
      const l = cur.aparencias[b.dataset.skin]; cur.aparencias[b.dataset.skin] = [l[0], ...P.pele[+b.dataset.n]]; changed();
    });
    $$("#ed-looks [data-lookbase]").forEach((b) => b.onclick = () => {
      cur.aparencias[b.dataset.lookbase] = [...TS.aparencias_base[cur.base][b.dataset.lookbase]]; changed();
    });
  }

  // ---- campos de identidade
  for (const id of ["ed-nome", "ed-letreiro", "ed-rotulo"]) $("#" + id).addEventListener("input", () => setDirty());
  $("#ed-base").onchange = () => setDirty();
  function collect() {
    if (!cur.fixo) {
      cur.nome = $("#ed-nome").value;
      cur.base = +$("#ed-base").value;
    }
    cur.letreiro = $("#ed-letreiro").value;
    cur.rotulo = $("#ed-rotulo").value;
    return cur;
  }

  // ---- ações
  async function save(quiet) {
    const t = await api("POST", "/api/times/salvar", { team: collect() });
    cur = t; ver = Date.now();
    await loadList();
    renderEditor();
    if (!quiet) toast("Time salvo. Clique em “Aplicar no jogo” para levar as mudanças ao port.");
  }
  $("#ed-save").onclick = () => guard(() => save(false));
  $("#ed-back").onclick = () => go("times");
  $("#ed-reset").onclick = () => guard(async () => {
    if (cur.fixo) {
      if (!confirm(`Voltar ${cur.nome} ao original? As edições desta seleção (elenco, imagens, uniformes) serão apagadas.`)) return;
      cur = await api("POST", "/api/times/restaurar", { sel: cur.base });
      ver = Date.now(); await loadList(); renderEditor();
      toast("Seleção de volta ao original. Clique em “Aplicar no jogo” para levar ao port.");
    } else {
      if (!confirm(`Apagar o time “${cur.nome}”? Não dá para desfazer.`)) return;
      await api("POST", "/api/novos/apagar", { id: cur.id });
      dirty = false; cur = null; await loadList(); go("times");
    }
  });
  const upload = (tipo) => guard(async () => {
    const f = await pickFile("image/png"); if (!f) return;
    if (dirty || !cur.salvo) await save(true);
    await api("PUT", "/api/novos/imagem?" + qs({ id: cur.id, tipo }), undefined, f);
    cur[tipo === "bandeira" ? "tem_bandeira" : "tem_foto"] = true; ver = Date.now();
    previews(); await loadList();
    toast(tipo === "bandeira" ? "Bandeira trocada." : "Foto trocada.");
  });
  const remove = (tipo) => guard(async () => {
    await api("POST", "/api/novos/imagem/apagar", { id: cur.id, tipo });
    cur[tipo === "bandeira" ? "tem_bandeira" : "tem_foto"] = false; ver = Date.now();
    previews(); await loadList();
  });
  $("#ed-flag-put").onclick = () => upload("bandeira");
  $("#ed-photo-put").onclick = () => upload("foto");
  $("#ed-flag-del").onclick = () => remove("bandeira");
  $("#ed-photo-del").onclick = () => remove("foto");
  $$("#ed-tabs button").forEach((b) => b.onclick = () => {
    $$("#ed-tabs button").forEach((x) => x.classList.toggle("on", x === b));
    $$("#tm-edit-view .sub").forEach((s) => s.classList.toggle("on", s.id === "sub-" + b.dataset.sub));
  });
})();
