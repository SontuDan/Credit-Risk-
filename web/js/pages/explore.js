// Cautare in cereri si dosarul clientului (client 360).
import { api, axis, bindRows, C, chart, decisionPill, esc, errorBox, fmt, gradeChip, h, loading, qs, state, table } from "../core.js";

export async function render(main) {
  const cat = state.meta.categories;
  main.append(h(`<div class="stack"><div class="pagehead"><div><h1>Cautare si client 360</h1>
      <p>Cautati dupa ID-ul cererii, clientului sau creditului ori filtrati dupa decizie, clasa si PD.</p></div></div>
    <form class="sheet sheet-pad" id="sf" style="display:grid;grid-template-columns:2fr repeat(6,minmax(0,1fr)) auto;gap:10px;align-items:end">
      <div class="field"><label>ID (A..., C..., L...)</label><input name="q" placeholder="ex. C0000123"></div>
      <div class="field"><label>Produs</label><select name="product"><option value="">Toate</option>${cat.product.map((v) => `<option>${v}</option>`).join("")}</select></div>
      <div class="field"><label>Decizie</label><select name="decision"><option value="">Toate</option><option>Aprobat si acordat</option><option>Aprobat neacordat</option><option>Refuzat</option></select></div>
      <div class="field"><label>Clasa model</label><select name="grade"><option value="">Toate</option>${"ABCDEFG".split("").map((g) => `<option>${g}</option>`).join("")}</select></div>
      <div class="field"><label>PD minim</label><input name="pd_min" type="number" step="0.01" min="0" max="1"></div>
      <div class="field"><label>PD maxim</label><input name="pd_max" type="number" step="0.01" min="0" max="1"></div>
      <div class="field"><label>De la</label><input name="date_from" type="date" value="2025-01-01"></div>
      <button class="btn primary" type="submit">Cauta</button></form>
    <div class="sheet" id="res">${loading()}</div></div>`));
  const form = main.querySelector("#sf");
  const run = async () => {
    const res = main.querySelector("#res");
    const p = Object.fromEntries(new FormData(form));
    if (p.pd_min !== "" && p.pd_max !== "" && Number(p.pd_min) > Number(p.pd_max)) {
      res.innerHTML = errorBox(new Error("PD minim nu poate fi mai mare decat PD maxim.")); return;
    }
    // un ID cautat precis nu trebuie ascuns de filtrul de data implicit
    const byId = Boolean(p.q?.trim());
    if (byId) delete p.date_from;
    res.innerHTML = loading();
    try {
      const rows = await api(`/search${qs({ ...p, limit: 200 })}`);
      const empty = byId ? "Niciun rezultat pentru acest ID. Verificati prefixul (A = cerere, C = client, L = credit) si celelalte filtre."
        : "Niciun rezultat. Filtrul „De la” limiteaza cautarea la cererile de dupa data aleasa; stergeti data sau largiti filtrele.";
      res.innerHTML = `<div class="sheet-head"><h2>Rezultate</h2><span class="hint">${rows.length} randuri (maxim 200)${byId ? " · cautarea dupa ID ignora data" : ""} · clic pentru dosarul clientului</span></div>` +
        table(rows, [{ k: "application_id", t: "Cerere", f: (v) => `<span class="mono">${esc(v)}</span>` }, { k: "client_id", t: "Client", f: (v) => `<span class="mono">${esc(v)}</span>` },
          { k: "application_date", t: "Data", f: fmt.date }, { k: "product", t: "Produs" }, { k: "loan_amnt", t: "Suma", r: 1, f: fmt.money },
          { k: "decision", t: "Decizie", f: decisionPill }, { k: "grade", t: "Clasa", f: gradeChip }, { k: "pd_ensemble", t: "PD", r: 1, f: (v) => fmt.pct(v, 2) },
          { k: "target_default_12m", t: "Neplata reala", f: (v) => v == null ? "–" : v ? '<span class="pill no">Da</span>' : '<span class="pill ok">Nu</span>' }],
          { onRow: true, empty });
      bindRows(res, rows, (r) => openClient(r.client_id));
    } catch (e) { res.innerHTML = errorBox(e); }
  };
  form.addEventListener("submit", (e) => { e.preventDefault(); run(); });
  run();
}

export async function openClient(cid) {
  const dlg = document.getElementById("drawer"), body = document.getElementById("drawer-body");
  body.innerHTML = loading("Se incarca dosarul clientului...");
  if (!dlg.open) dlg.showModal();
  dlg.onclick = (e) => { if (e.target === dlg) dlg.close(); };
  try {
    const d = await api(`/clients/${encodeURIComponent(cid)}`);
    const c = d.client;
    body.innerHTML = `<div class="pagehead"><div><h1 class="mono" style="font-size:18px">${esc(c.client_id)}</h1>
        <p>${esc(c.gender === "M" ? "Barbat" : "Femeie")} · nascut ${fmt.date(c.birth_date)} · ${esc(c.marital_status)} · ${esc(c.region)}, ${esc(c.locality_type)} · ${esc(c.employment_type)}</p></div>
        <button class="btn" id="close">Inchide</button></div>
      <div class="stack">
      <div class="ledger"><div><div class="k">Cereri</div><div class="v">${d.applications.length}</div></div><div><div class="k">Credite</div><div class="v">${d.loans.length}</div></div>
        <div><div class="k">Neplati</div><div class="v">${d.loans.filter((l) => l.default_12m).length}</div></div>
        <div><div class="k">Lista neagra</div><div class="v">${c.is_blacklisted ? "Da" : "Nu"}</div></div></div>
      <div class="sheet"><div class="sheet-head"><h2>Cereri</h2></div>${table(d.applications, [
        { k: "application_id", t: "Cerere", f: (v) => `<span class="mono">${esc(v)}</span>` }, { k: "application_date", t: "Data", f: fmt.date },
        { k: "product", t: "Produs" }, { k: "loan_amnt", t: "Suma", r: 1, f: fmt.money }, { k: "dsti", t: "DSTI", r: 1, f: (v) => fmt.pct(v) },
        { k: "decision", t: "Decizie", f: decisionPill }, { k: "refusal_reason", t: "Motiv", f: (v) => esc(v || "") },
        { k: "grade", t: "Clasa", f: gradeChip }, { k: "pd_ensemble", t: "PD", r: 1, f: (v) => fmt.pct(v, 2) }])}</div>
      <div class="sheet"><div class="sheet-head"><h2>Credite</h2></div>${table(d.loans, [
        { k: "loan_id", t: "Credit", f: (v) => `<span class="mono">${esc(v)}</span>` }, { k: "disbursement_date", t: "Acordat", f: fmt.date },
        { k: "product", t: "Produs" }, { k: "loan_amnt", t: "Suma", r: 1, f: fmt.money }, { k: "interest_rate", t: "Dobanda", r: 1, f: (v) => `${fmt.num(v)}%` },
        { k: "main_collateral_type", t: "Gaj", f: (v) => esc(v || "–") }, { k: "status_end_window", t: "Stare 12 luni" },
        { k: "default_12m", t: "Neplata", f: (v) => v ? '<span class="pill no">Da</span>' : '<span class="pill ok">Nu</span>' }], { empty: "Clientul nu are credite acordate." })}</div>
      ${d.performance.length ? `<div class="sheet"><div class="sheet-head"><h2>Zile de intarziere pe luni</h2></div><div class="chart short" id="dpd"></div></div>` : ""}
      ${d.events.length ? `<div class="sheet"><div class="sheet-head"><h2>Evenimente</h2></div>${table(d.events, [{ k: "event_date", t: "Data", f: fmt.date }, { k: "loan_id", t: "Credit" }, { k: "event_type", t: "Tip" }])}</div>` : ""}
      </div>`;
    body.querySelector("#close").onclick = () => dlg.close();
    if (d.performance.length) {
      const by = {}; d.performance.forEach((p) => (by[p.loan_id] ||= []).push([p.mob, p.dpd]));
      chart(body.querySelector("#dpd"), { xAxis: axis("value", { min: 1, max: 12, name: "MOB" }), yAxis: axis("value", { name: "zile" }),
        series: Object.entries(by).map(([k, v]) => ({ name: k, type: "line", data: v, showSymbol: true, symbolSize: 4 })),
        visualMap: { show: false, pieces: [{ lte: 30, color: C.approve }, { gt: 30, lte: 90, color: C.review }, { gt: 90, color: C.decline }], dimension: 1, seriesIndex: 0 } });
    }
  } catch (e) { body.innerHTML = errorBox(e); }
}
