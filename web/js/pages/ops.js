// Operatiuni: evaluare in lot, coada manuala, asistent AI, audit, administrare.
import { api, axis, bindRows, C, chart, decisionPill, esc, errorBox, factValue, fmt, gradeChip, h, loading, state, table, toast } from "../core.js";
import { openClient } from "./explore.js";

const DEC_ORDER = ["Aprobat", "Examinare manuala", "Refuzat", "Eroare date"];
const DEC_COLOR = { "Aprobat": C.approve, "Examinare manuala": C.review, "Refuzat": C.decline, "Eroare date": C.ink3 };
const GRADE_COLOR = { A: "#0b7a3b", B: "#3f9a3a", C: "#93b437", D: "#d8b234", E: "#e08a2c", F: "#d35a24", G: "#a8221a" };

export async function batch(main) {
  main.append(h(`<div class="stack"><div class="pagehead"><div><h1>Evaluare in lot</h1>
      <p>Incarcati un CSV cu cereri (maximum 50.000 de randuri); primiti PD, scor, clasa si decizie pentru fiecare, plus tabloul lotului.</p></div>
      <button class="btn" id="tpl">Descarca sablonul CSV</button></div>
    <form class="sheet drop" id="bf" novalidate><input type="file" name="file" id="file" accept=".csv,text/csv" required>
      <label for="file" class="drop-zone"><b>Alegeti fisierul CSV</b> sau trageti-l aici<small id="fname">exemple gata facute: folderul exemple\\loturi din proiect</small></label>
      <button class="btn primary">Scoreaza lotul</button></form>
    <div id="out"></div></div>`));
  const dl = async (path, name) => {
    const r = await api(path, { raw: true }); const blob = await r.blob();
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = name; a.click(); return r;
  };
  main.querySelector("#tpl").onclick = () => dl("/batch/template", "sablon_cereri.csv");
  const form = main.querySelector("#bf"), file = main.querySelector("#file");
  file.addEventListener("change", () => { main.querySelector("#fname").textContent = file.files[0]?.name || ""; });
  ["dragenter", "dragover"].forEach((t) => form.addEventListener(t, (e) => { e.preventDefault(); form.classList.add("over"); }));
  ["dragleave", "drop"].forEach((t) => form.addEventListener(t, () => form.classList.remove("over")));
  form.addEventListener("drop", (e) => { e.preventDefault(); if (e.dataTransfer.files.length) { file.files = e.dataTransfer.files; file.dispatchEvent(new Event("change")); } });
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const out = main.querySelector("#out");
    // campul de fisier este ascuns vizual, deci mesajul standard al browserului nu se vede: afisam unul propriu
    if (!file.files.length) { out.innerHTML = errorBox(new Error("Alegeti intai un fisier CSV (butonul „Alegeti fisierul CSV” sau trageti fisierul in zona punctata).")); form.querySelector(".drop-zone").focus?.(); return; }
    out.innerHTML = loading("Se scoreaza lotul...");
    try {
      const r = await api("/batch?fmt=json", { method: "POST", form: new FormData(form) });
      showBatch(out, r, file.files[0]?.name || "lot.csv");
    } catch (err) { out.innerHTML = errorBox(err); }
  });
}

function showBatch(out, r, name) {
  const n = r.rows_total, s = r.summary, cnt = (d) => s[d] || 0;
  const csvUrl = URL.createObjectURL(new Blob(["\ufeff" + r.csv], { type: "text/csv" }));
  const notes = [];
  if (r.ignored_columns?.length) notes.push(`Coloane necunoscute, ignorate la scorare: <span class="mono">${esc(r.ignored_columns.join(", "))}</span>.`);
  if (cnt("Examinare manuala")) notes.push("Cererile din zona gri ale unui lot nu intra automat in coada manuala: lotul este o evaluare de portofoliu. Pentru decizia unui ofiter, introduceti cererea in pagina „Evaluare cerere”.");
  out.innerHTML = `<div class="stack">${notes.length ? `<div class="note">${notes.join("<br>")}</div>` : ""}
    <div class="ledger">
      <div class="lead"><div class="k">Aprobate</div><div class="v" style="color:var(--approve)">${fmt.pct(cnt("Aprobat") / n, 0)}</div><div class="s">${fmt.int(cnt("Aprobat"))} din ${fmt.int(n)} cereri</div></div>
      <div><div class="k">Examinare manuala</div><div class="v" style="color:var(--review)">${fmt.int(cnt("Examinare manuala"))}</div><div class="s">${fmt.pct(cnt("Examinare manuala") / n, 0)}</div></div>
      <div><div class="k">Refuzate</div><div class="v" style="color:var(--decline)">${fmt.int(cnt("Refuzat"))}</div><div class="s">${fmt.int(Object.values(r.knockouts).reduce((a, b) => a + b, 0))} reguli de eliminare incalcate</div></div>
      <div><div class="k">PD mediu</div><div class="v">${fmt.pct(r.mean_pd, 2)}</div><div class="s">cererile valide</div></div>
      <div><div class="k">Erori de date</div><div class="v" style="color:${cnt("Eroare date") ? "var(--decline)" : "inherit"}">${fmt.int(cnt("Eroare date"))}</div><div class="s">scorat in ${fmt.num(r.seconds, 2)} s</div></div></div>
    <div class="grid g3">
      <div class="sheet"><div class="sheet-head"><h2>Decizii</h2></div><div class="chart short" id="b-dec"></div></div>
      <div class="sheet"><div class="sheet-head"><h2>Clase de risc</h2></div><div class="chart short" id="b-grade"></div></div>
      <div class="sheet"><div class="sheet-head"><h2>Distributia PD</h2><span class="hint">intervale ale riglei de risc</span></div><div class="chart short" id="b-hist"></div></div></div>
    <div class="sheet"><div class="sheet-head"><h2>Rezultat · ${esc(name)}</h2>
      <div class="row wrap"><div class="seg" id="b-f"><button class="on" data-f="">Toate</button>${DEC_ORDER.filter((d) => cnt(d)).map((d) => `<button data-f="${d}">${d} (${cnt(d)})</button>`).join("")}</div>
      <a class="btn primary small" href="${csvUrl}" download="rezultat_${esc(name.replace(/\.csv$/i, ""))}.csv">Descarca CSV complet</a></div></div>
      <div id="b-tbl"></div>${n > r.rows.length ? `<div class="empty">Se afiseaza primele ${r.rows.length} randuri din ${fmt.int(n)}; fisierul descarcat le contine pe toate.</div>` : ""}</div></div>`;
  const decs = DEC_ORDER.filter((d) => cnt(d));
  chart(out.querySelector("#b-dec"), { tooltip: { trigger: "item" }, legend: { show: false },
    series: [{ type: "pie", radius: ["55%", "78%"], center: ["50%", "50%"], label: { formatter: (p) => `${p.name}\n${p.value}`, fontSize: 11 },
      data: decs.map((d) => ({ name: d, value: cnt(d), itemStyle: { color: DEC_COLOR[d] } })) }] });
  const G = Object.keys(r.by_grade);
  chart(out.querySelector("#b-grade"), { legend: { show: false }, grid: { left: 32, right: 12, top: 16, bottom: 24 },
    xAxis: axis("category", { data: G }), yAxis: axis("value", { minInterval: 1 }),
    series: [{ type: "bar", barWidth: "60%", data: G.map((g) => ({ value: r.by_grade[g], itemStyle: { color: GRADE_COLOR[g], borderRadius: [3, 3, 0, 0] } })),
      label: { show: true, position: "top", fontSize: 11, color: C.ink3, formatter: (p) => p.value || "" } }] });
  chart(out.querySelector("#b-hist"), { legend: { show: false }, grid: { left: 32, right: 12, top: 16, bottom: 40 },
    xAxis: axis("category", { data: r.pd_hist.map((b) => `${(b.from * 100).toFixed(0)}–${(b.to * 100).toFixed(0)}%`), axisLabel: { color: C.ink3, fontSize: 10, rotate: 35 } }),
    yAxis: axis("value", { minInterval: 1 }),
    series: [{ type: "bar", barWidth: "70%", data: r.pd_hist.map((b) => b.n), itemStyle: { color: C.ink, borderRadius: [3, 3, 0, 0] } }] });
  const base = ["decision", "pd", "score", "grade", "knockout", "error"];
  const lead = ["scenariu", "application_id", "reference", "product", "loan_amnt", "term_months", "person_income"].filter((k) => r.columns.includes(k));
  const TITLES = { scenariu: "Scenariu", application_id: "Cerere", reference: "Referinta", product: "Produs",
    loan_amnt: "Suma", term_months: "Termen", person_income: "Venit declarat" };
  const cols = [...lead.map((k) => ({ k, t: TITLES[k] || k, r: typeof r.rows[0]?.[k] === "number", f: (v) => typeof v === "number" ? fmt.num(v, v % 1 ? 2 : 0) : esc(v ?? "–") })),
    { k: "decision", t: "Decizie", f: decisionPill }, { k: "pd", t: "PD", r: 1, f: (v) => fmt.pct(v, 2) }, { k: "score", t: "Scor", r: 1, f: (v) => v ?? "–" },
    { k: "grade", t: "Clasa", f: gradeChip }, { k: "knockout", t: "Reguli incalcate", f: (v) => v ? `<span class="pill no">${esc(v)}</span>` : "" },
    { k: "error", t: "Eroare", f: (v) => v ? `<span style="color:var(--decline);white-space:normal">${esc(v)}</span>` : "" }]
    .filter((c) => !base.includes(c.k) || r.columns.includes(c.k))
    .filter((c) => c.k !== "error" || r.rows.some((x) => x.error));
  const draw = (f) => { out.querySelector("#b-tbl").innerHTML = table(f ? r.rows.filter((x) => x.decision === f) : r.rows, cols); };
  out.querySelectorAll("#b-f button").forEach((b) => b.addEventListener("click", () => {
    out.querySelectorAll("#b-f button").forEach((x) => x.classList.toggle("on", x === b)); draw(b.dataset.f); }));
  draw("");
}

export async function review(main) {
  main.append(h(`<div class="stack"><div class="pagehead"><div><h1>Coada de examinare manuala</h1>
      <p>Cererile din zona gri (intre pragul de aprobare si cel de refuz) asteapta decizia unui ofiter — supravegherea umana ceruta de EU AI Act.</p></div>
      <div class="seg" id="st"><button class="on" data-s="in_asteptare">In asteptare</button><button data-s="rezolvat">Rezolvate</button></div></div>
    <div class="grid g-wide"><div class="sheet" id="list">${loading()}</div><div class="sheet" id="detail"><div class="empty">Selectati o cerere din coada.</div></div></div></div>`));
  let status = "in_asteptare";
  const load = async () => {
    const rows = await api(`/review?status=${status}`);
    const list = main.querySelector("#list");
    list.innerHTML = `<div class="sheet-head"><h2>${status === "in_asteptare" ? "In asteptare" : "Rezolvate"}</h2><span class="hint">${rows.length}</span></div>` +
      table(rows, [{ k: "id", t: "#" }, { k: "submitted_ts", t: "Primita", f: (v) => esc(String(v).replace("T", " ")) }, { k: "submitted_by", t: "De la" },
        { k: "grade", t: "Clasa", f: gradeChip }, { k: "pd", t: "PD", r: 1, f: (v) => fmt.pct(v, 2) },
        { k: "final_decision", t: "Decizie finala", f: (v) => v ? decisionPill(v) : "–" }, { k: "reviewer", t: "Ofiter", f: (v) => esc(v || "–") }],
        { onRow: true, empty: "Coada este goala. Cererile cu decizia „Examinare manuala” din pagina de evaluare apar aici." });
    bindRows(list, rows, show);
  };
  const show = async (row) => {
    const d = await api(`/audit/${row.decision_id}`);
    const r = d.result, det = main.querySelector("#detail");
    det.innerHTML = `<div class="sheet-head"><h2>Cererea #${row.id}</h2><span class="hint">decizia sistemului #${d.id}</span></div><div class="sheet-pad stack">
      <dl class="kv"><dt>PD / scor / clasa</dt><dd>${fmt.pct(r.pd, 2)} · ${r.score} · ${gradeChip(r.grade)}</dd><dt>Produs / suma / termen</dt><dd>${esc(d.input.product)} · ${fmt.money(d.input.loan_amnt)} · ${d.input.term_months} luni</dd>
        <dt>Venit confirmat / DSTI</dt><dd>${fmt.money(d.input.income_confirmed)} · ${fmt.pct(d.input.dsti)}</dd></dl>
      <div><b style="font-size:12px;color:var(--ink-3)">FACTORI DE RISC</b>${(r.reasons?.increase || []).map((i) => `<div style="font-size:13px">• ${esc(i.label)}: ${esc(factValue(i))}</div>`).join("")}</div>
      ${row.status === "in_asteptare" && row.submitted_by === state.user.username ? `<div class="note">Ati trimis dumneavoastra aceasta cerere. Conform principiului celor patru ochi, decizia o ia alt ofiter.</div>` : ""}
      ${row.status === "in_asteptare" && row.submitted_by !== state.user.username && ["admin", "ofiter"].includes(state.user.role) ? `<form class="stack" id="rf"><div class="field"><label>Motivarea deciziei (obligatorie, minim 10 caractere)</label><textarea class="input" name="comment" rows="3" required minlength="10" placeholder="ex.: venit confirmat cu adeverinta de salariu, istoric bun la noi"></textarea></div>
        <div class="row"><button class="btn primary" name="d" value="Aprobat">Aproba</button><button class="btn" name="d" value="Refuzat" style="color:var(--decline)">Refuza</button></div></form>`
        : row.status !== "in_asteptare" ? `<div class="note">Rezolvat de ${esc(row.reviewer)}: ${esc(row.final_decision)} — ${esc(row.comment)}</div>`
        : row.submitted_by === state.user.username ? "" : `<div class="note">Decizia in coada o iau ofiterii de credit; rolul dumneavoastra poate doar consulta dosarul.</div>`}</div>`;
    const f = det.querySelector("#rf");
    if (f) f.addEventListener("submit", async (e) => {
      e.preventDefault();
      try { await api(`/review/${row.id}`, { method: "POST", body: { final_decision: e.submitter.value, comment: f.comment.value } }); toast("Decizie inregistrata"); window.dispatchEvent(new Event("crs:queue")); load(); det.innerHTML = '<div class="empty">Decizie inregistrata.</div>'; }
      catch (err) { det.insertAdjacentHTML("beforeend", errorBox(err)); }
    });
  };
  main.querySelectorAll("#st button").forEach((b) => b.addEventListener("click", () => {
    main.querySelectorAll("#st button").forEach((x) => x.classList.toggle("on", x === b)); status = b.dataset.s; load(); }));
  await load();
}

export async function assistant(main) {
  const hl = await api("/health");
  main.append(h(`<div class="stack"><div class="pagehead"><div><h1>Asistent AI</h1>
      <p>${hl.llm_available ? "Model local activ (Ollama): intrebarile se traduc in SQL doar de citire peste datele platformei." :
        "Modelul local (Ollama) nu ruleaza: asistentul raspunde la intrebarile predefinite. Vezi docs/INSTALARE.md pentru activare."}</p></div></div>
    <div class="sheet sheet-pad chat" id="chat"><div class="bubble a">Intrebati, de exemplu: „Care este rata de neplata pe produs?”, „Motivele refuzului”, „Volumul creditelor pe an”, „Distributia pe clase de risc”.</div></div>
    <form class="row" id="af"><input class="input" name="q" style="flex:1;height:38px" placeholder="Intrebarea dumneavoastra..." required minlength="3"><button class="btn primary" style="height:38px">Intreaba</button></form></div>`));
  const chat = main.querySelector("#chat");
  main.querySelector("#af").addEventListener("submit", async (e) => {
    e.preventDefault();
    const q = e.target.q.value; e.target.q.value = "";
    chat.append(h(`<div class="bubble q">${esc(q)}</div>`));
    const wait = h(`<div class="bubble a">${loading("Se analizeaza...")}</div>`); chat.append(wait);
    try {
      const r = await api("/assistant", { method: "POST", body: { question: q } });
      const cols = r.rows?.length ? Object.keys(r.rows[0]).map((k) => ({ k, t: k, f: (v) => typeof v === "number" ? fmt.num(v, v % 1 ? 4 : 0) : esc(v) })) : [];
      wait.innerHTML = `<div>${esc(r.answer || r.error || "")}</div>${r.rows?.length ? `<div style="margin-top:8px">${table(r.rows.slice(0, 50), cols)}</div>` : ""}
        ${r.sql ? `<details style="margin-top:6px"><summary style="font-size:12px;color:var(--ink-3);cursor:pointer">SQL (${esc(r.mode)})</summary><pre class="mono" style="white-space:pre-wrap">${esc(r.sql)}</pre></details>` : ""}`;
    } catch (err) { wait.innerHTML = errorBox(err); }
  });
}

export async function audit(main) {
  main.append(h(`<div class="stack"><div class="pagehead"><div><h1>Jurnal de audit</h1>
      <p>Fiecare decizie: datele de intrare, versiunea modelului, rezultatul, utilizatorul si ora (trasabilitate ceruta de EU AI Act).</p></div>
      <select class="input" id="fd" style="height:32px"><option value="">Toate deciziile</option><option>Aprobat</option><option>Examinare manuala</option><option>Refuzat</option></select></div>
    <div class="grid g-wide"><div class="sheet" id="list">${loading()}</div><div class="sheet" id="detail"><div class="empty">Selectati o decizie.</div></div></div></div>`));
  const load = async () => {
    const d = await api(`/audit?limit=300${main.querySelector("#fd").value ? `&decision=${encodeURIComponent(main.querySelector("#fd").value)}` : ""}`);
    const list = main.querySelector("#list");
    list.innerHTML = `<div class="sheet-head"><h2>Decizii</h2><span class="hint">${Object.entries(d.stats.by_decision).map(([k, v]) => `${esc(k)}: ${v}`).join(" · ") || "nicio decizie inca"}</span></div>` +
      table(d.rows, [{ k: "id", t: "#" }, { k: "ts", t: "Ora", f: (v) => esc(String(v).replace("T", " ")) }, { k: "username", t: "Utilizator" }, { k: "source", t: "Sursa" },
        { k: "application_ref", t: "Client", f: (v) => v ? `<a href="#" class="mono" data-client="${esc(v)}" title="Deschide dosarul clientului">${esc(v)}</a>` : '<span class="muted">–</span>' },
        { k: "model_version", t: "Model" }, { k: "grade", t: "Clasa", f: gradeChip }, { k: "pd", t: "PD", r: 1, f: (v) => fmt.pct(v, 2) }, { k: "decision", t: "Decizia sistemului", f: decisionPill },
        { k: "final_decision", t: "Decizia ofiterului", f: (v, x) => v ? `${decisionPill(v)} <span class="muted">${esc(x.reviewer)}</span>` : (x.review_status === "in_asteptare" ? '<span class="muted">in asteptare</span>' : "") }],
        { onRow: true, empty: "Nicio decizie inregistrata inca." }) +
      (d.batches?.length ? `<div class="sheet-head"><h2>Loturi scorate</h2><span class="hint">${d.batches.length}</span></div>` +
        table(d.batches, [{ k: "ts", t: "Ora", f: (v) => esc(String(v).replace("T", " ")) }, { k: "username", t: "Utilizator" }, { k: "file_name", t: "Fisier" },
          { k: "rows", t: "Randuri", r: 1, f: fmt.int }, { k: "model_version", t: "Model" },
          { k: "summary", t: "Decizii", f: (v) => esc(Object.entries(v).map(([a, b]) => `${a}: ${b}`).join(" · ")) }]) : "");
    list.querySelectorAll("[data-client]").forEach((a) => a.addEventListener("click", (e) => {
      e.preventDefault(); e.stopPropagation(); openClient(a.dataset.client); }));   // legatura deschide dosarul, nu detaliul deciziei
    bindRows(list.querySelector(".table-wrap") || list, d.rows, async (row) => {   // doar tabelul deciziilor
      const x = await api(`/audit/${row.id}`);
      main.querySelector("#detail").innerHTML = `<div class="sheet-head"><h2>Decizia #${x.id}</h2><span class="hint">${esc(x.ts)}</span></div>
        <div class="sheet-pad"><pre class="mono" style="white-space:pre-wrap;max-height:70vh;overflow:auto;margin:0">${esc(JSON.stringify({ intrare: x.input, rezultat: x.result }, null, 2))}</pre></div>`;
    });
  };
  main.querySelector("#fd").addEventListener("change", load);
  await load();
}

export async function admin(main) {
  const isAdmin = state.user.role === "admin";
  main.append(h(`<div class="stack"><div class="pagehead"><div><h1>Administrare</h1><p>Utilizatori, chei API pentru integrari si parola proprie.</p></div></div>
    <div class="grid g3">
      <div class="sheet"><div class="sheet-head"><h2>Utilizatori</h2></div><div id="users">${isAdmin ? loading() : '<div class="empty">Doar administratorul vede utilizatorii.</div>'}</div></div>
      <div class="sheet"><div class="sheet-head"><h2>Cheie API noua</h2></div><form class="sheet-pad stack" id="kf">
        <div class="field"><label>Numele integrarii</label><input name="name" required minlength="2" ${isAdmin ? "" : "disabled"}></div>
        <button class="btn primary" ${isAdmin ? "" : "disabled"}>Genereaza</button><div id="key"></div>
        <div class="note">Cheia permite doar scorarea: antetul <span class="mono">X-API-Key</span> la <span class="mono">POST /api/v1/score</span> sau <span class="mono">/batch</span>. Documentatia: <a href="/docs" target="_blank">/docs</a>.</div></form></div>
      <div class="sheet"><div class="sheet-head"><h2>Schimbare parola</h2></div><form class="sheet-pad stack" id="pf">
        <div class="field"><label>Parola curenta</label><input type="password" name="c" required autocomplete="current-password"></div>
        <div class="field"><label>Parola noua (minim 8 caractere, litere si cifre)</label><input type="password" name="p" minlength="8" required autocomplete="new-password"></div>
        <div class="field"><label>Repetati parola noua</label><input type="password" name="p2" minlength="8" required autocomplete="new-password"></div>
        <button class="btn primary">Salveaza</button><div id="pmsg"></div></form></div></div>
    ${isAdmin ? `<div class="sheet"><div class="sheet-head"><h2>Chei API</h2><span class="hint">cheile revocate nu mai functioneaza</span></div><div id="keys">${loading()}</div></div>` : ""}</div>`));
  const loadKeys = async () => {
    const keys = await api("/admin/api-keys"), box = main.querySelector("#keys");
    box.innerHTML = table(keys, [{ k: "name", t: "Integrare" }, { k: "prefix", t: "Inceputul cheii", f: (v) => v ? `<span class="mono">${esc(v)}…</span>` : "–" },
      { k: "created", t: "Creata", f: (v) => esc(String(v).replace("T", " ")) },
      { k: "revoked", t: "Stare", f: (v, x) => v ? `<span class="pill no">revocata ${esc(String(v).slice(0, 10))}</span>` : `<button class="btn small" data-revoke="${x.id}">Revoca</button>` }],
      { empty: "Nu exista chei API." });
    box.querySelectorAll("[data-revoke]").forEach((b) => b.addEventListener("click", async () => {
      if (!confirm("Revocati cheia? Integrarea care o foloseste nu va mai putea scora cereri.")) return;
      try { await api(`/admin/api-keys/${b.dataset.revoke}`, { method: "DELETE" }); toast("Cheie revocata"); loadKeys(); } catch (err) { toast(err.message); }
    }));
  };
  if (isAdmin) {
    main.querySelector("#users").innerHTML = table(await api("/admin/users"), [{ k: "username", t: "Utilizator" }, { k: "role", t: "Rol" }, { k: "created", t: "Creat", f: fmt.date }]);
    await loadKeys();
  }
  main.querySelector("#kf").addEventListener("submit", async (e) => {
    e.preventDefault();
    try { const r = await api("/admin/api-keys", { method: "POST", body: { name: e.target.name.value } });
      main.querySelector("#key").innerHTML = `<div class="note"><b>Copiati acum (nu se mai afiseaza):</b><br><span class="mono">${esc(r.api_key)}</span></div>`; e.target.reset(); loadKeys(); }
    catch (err) { main.querySelector("#key").innerHTML = errorBox(err); }
  });
  main.querySelector("#pf").addEventListener("submit", async (e) => {
    e.preventDefault();
    const f = e.target, msg = main.querySelector("#pmsg");
    if (f.p.value !== f.p2.value) { msg.innerHTML = errorBox(new Error("Parolele noi nu coincid")); return; }
    try { const r = await api("/auth/password", { method: "POST", body: { current_password: f.c.value, new_password: f.p.value } });
      msg.innerHTML = `<div class="note">Parola a fost schimbata. ${esc(r.note || "")}</div>`; f.reset(); }
    catch (err) { msg.innerHTML = errorBox(err); }
  });
}
