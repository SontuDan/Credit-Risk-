// Performanta analistilor: jurnalul istoric al examinarii manuale si activitatea reala din platforma.
import { api, axis, bindRows, C, chart, decisionPill, esc, errorBox, fmt, h, loading, qs, table } from "../core.js";

const PERIODS = { all: ["2021-01-01", "2025-12-31", "2021–2025"], y2025: ["2025-01-01", "2025-12-31", "2025"],
  y2024: ["2024-01-01", "2024-12-31", "2024"], h2: ["2025-07-01", "2025-12-31", "ultimele 6 luni"] };

// culoarea puterii de separare: rosu sub 1 (refuza clienti buni), chihlimbar 1-1,3, verde peste
const sepColor = (v) => v == null ? C.ink3 : v < 1 ? C.decline : v < 1.3 ? C.review : C.approve;
const sepCell = (v) => `<span class="sep" style="--c:${sepColor(v)}"><i></i>${fmt.num(v, 2)}</span>`;
const short = (n) => { const [f, l] = n.split(" "); return `${f[0]}. ${l}`; };

export async function render(main) {
  main.append(h(`<div class="stack"><div class="pagehead"><div><h1>Performanta analistilor</h1>
      <p>Examinarea manuala a cererilor din zona gri: volum, severitate, calitatea deciziilor si viteza, pe fiecare analist.</p></div>
      <div class="row"><div class="seg" id="per">${Object.entries(PERIODS).map(([k, v], i) => `<button data-p="${k}" class="${i ? "" : "on"}">${v[2]}</button>`).join("")}</div>
        <select class="input" id="reg" style="height:30px"><option value="">Toate regiunile</option>
        ${["Chisinau", "Nord", "Centru", "Sud", "UTA Gagauzia"].map((r) => `<option>${r}</option>`).join("")}</select></div></div>
    <div id="kpi">${loading()}</div>
    <div class="grid g-wide">
      <div class="sheet"><div class="sheet-head"><h2>Severitate si calitate</h2><span class="hint">fiecare bula = un analist · marimea = numarul de dosare</span></div>
        <div class="chart tall" id="scatter"></div></div>
      <div class="sheet"><div class="sheet-head"><h2>Puterea de separare</h2><span class="hint">refuzati ÷ aprobati</span></div>
        <div class="chart tall" id="sep"></div></div></div>
    <div class="sheet"><div class="sheet-head"><h2>Clasamentul analistilor</h2><span class="hint">click pe un rand pentru dosarele analistului</span></div><div id="tbl"></div></div>
    <div class="grid g2">
      <div class="sheet"><div class="sheet-head"><h2>Incarcarea pe luni</h2><span class="hint">dosare examinate de fiecare analist</span></div><div class="chart tall" id="heat"></div></div>
      <div class="sheet"><div class="sheet-head"><h2>Viteza si termenul de raspuns</h2><span class="hint">minute mediane pe dosar · cota raspunsurilor in 24 h</span></div><div class="chart tall" id="speed"></div></div></div>
    <div class="sheet"><div class="sheet-head"><h2>Activitatea in platforma</h2><span class="hint">date reale din aceasta instalare: evaluari trimise si dosare rezolvate in coada manuala</span></div><div id="live">${loading()}</div></div>
    <div class="note">Jurnalul istoric este sintetic (72.920 de examinari manuale din setul v1, 12 analisti cu nume fictive). Neplata la aprobati se masoara
      pe creditele acordate. Neplata reala la refuzati exista doar pentru ca datele sunt generate; intr-o banca ea nu se poate observa.</div>
  </div>`));

  let period = "all";
  const params = () => { const [f, t] = PERIODS[period]; return { date_from: f, date_to: t, region: main.querySelector("#reg").value }; };
  const redo = (id) => { const el = main.querySelector(id); echarts.getInstanceByDom(el)?.dispose(); return el; };

  async function load() {
    const p = params();
    main.querySelector("#kpi").innerHTML = loading();
    let s, m;
    try { [s, m] = await Promise.all([api(`/analysts/summary${qs(p)}`), api(`/analysts/monthly${qs(p)}`)]); }
    catch (e) { main.querySelector("#kpi").innerHTML = errorBox(e); return; }
    const t = s.team, A = s.analysts;
    main.querySelector("#kpi").innerHTML = `<div class="ledger">
      <div class="lead"><div class="k">Neplata la aprobati</div><div class="v" style="color:var(--decline)">${fmt.pct(t.neplata_aprobati, 1)}</div><div class="s">${fmt.pct(t.neplata_reala_refuzati, 1)} la refuzati (real)</div></div>
      <div><div class="k">Dosare</div><div class="v">${fmt.int(t.dosare)}</div><div class="s">${A.length} analisti activi</div></div>
      <div><div class="k">Aprobare</div><div class="v">${fmt.pct(t.rata_aprobare, 1)}</div><div class="s">in zona manuala</div></div>
      <div><div class="k">Separare echipa</div><div class="v" style="color:${sepColor(t.putere_separare)}">${fmt.num(t.putere_separare, 2)}</div><div class="s">sub 1 = refuza clienti buni</div></div>
      <div><div class="k">Timp pe dosar</div><div class="v">${fmt.num(t.minute_mediane, 0)} min</div><div class="s">mediana</div></div>
      <div><div class="k">Raspuns in 24 h</div><div class="v">${fmt.pct(t.sla_24h, 0)}</div><div class="s">${fmt.num(t.ore_medii_raspuns, 1)} h in medie</div></div>
      <div><div class="k">Abatere de la model</div><div class="v">${fmt.pct(t.rata_abatere_model, 0)}</div><div class="s">decizie opusa recomandarii</div></div></div>`;

    // grafic central: rata de aprobare vs neplata la aprobati
    const maxN = Math.max(...A.map((a) => a.dosare));
    chart(redo("#scatter"), { legend: { show: false },
      grid: { left: 56, right: 88, top: 24, bottom: 44 },
      tooltip: { trigger: "item", formatter: (q) => { const a = q.data.a; return `<b>${esc(a.analyst_name)}</b> · ${esc(a.region)}<br>${fmt.int(a.dosare)} dosare<br>aprobare ${fmt.pct(a.rata_aprobare, 1)}<br>neplata la aprobati ${fmt.pct(a.neplata_aprobati, 1)}<br>separare ${fmt.num(a.putere_separare, 2)}`; } },
      xAxis: axis("value", { name: "rata de aprobare", nameLocation: "middle", nameGap: 28, scale: true, axisLabel: { color: C.ink3, fontSize: 11, formatter: (v) => `${(v * 100).toFixed(0)}%` } }),
      yAxis: axis("value", { name: "neplata la aprobati", nameLocation: "middle", nameGap: 40, scale: true, axisLabel: { color: C.ink3, fontSize: 11, formatter: (v) => `${(v * 100).toFixed(0)}%` } }),
      series: [{ type: "scatter", data: A.map((a) => ({ value: [a.rata_aprobare, a.neplata_aprobati], a,
          symbolSize: 10 + 26 * Math.sqrt(a.dosare / maxN), itemStyle: { color: sepColor(a.putere_separare), opacity: 0.85, borderColor: "#fff", borderWidth: 1 } })),
        label: { show: true, position: "right", formatter: (q) => short(q.data.a.analyst_name), fontSize: 11, color: C.ink3 },
        labelLayout: { hideOverlap: true, moveOverlap: "shiftY" },
        markLine: { symbol: "none", silent: true, lineStyle: { color: C.ink3, type: "dashed" },
          label: { formatter: (q) => q.name, position: "insideEndTop", fontSize: 10, color: C.ink3 },
          data: [{ name: "media echipei", yAxis: t.neplata_aprobati }, { name: "", xAxis: t.rata_aprobare }] } }] });

    const bySep = [...A].sort((a, b) => b.putere_separare - a.putere_separare);
    chart(redo("#sep"), { legend: { show: false }, grid: { left: 96, right: 44, top: 8, bottom: 24 },
      tooltip: { trigger: "item", valueFormatter: (v) => fmt.num(v, 2) },
      xAxis: axis("value", { min: 0, axisLabel: { color: C.ink3, fontSize: 11, formatter: (v) => fmt.num(v, 1) } }), yAxis: axis("category", { data: bySep.map((a) => short(a.analyst_name)), inverse: true }),
      series: [{ type: "bar", barWidth: 12, data: bySep.map((a) => ({ value: a.putere_separare, itemStyle: { color: sepColor(a.putere_separare), borderRadius: 2 } })),
        label: { show: true, position: "right", formatter: (q) => fmt.num(q.value, 2), fontSize: 11, color: C.ink3 },
        markLine: { symbol: "none", silent: true, lineStyle: { color: C.ink }, label: { show: false }, data: [{ xAxis: 1 }] } }] });

    const tbl = main.querySelector("#tbl");
    tbl.innerHTML = table(A, [
      { k: "analyst_name", t: "Analist", f: (v, r) => `<b>${esc(v)}</b> <span class="muted mono">${esc(r.analyst_id)}</span>` },
      { k: "region", t: "Regiune" },
      { k: "dosare", t: "Dosare", r: 1, f: fmt.int }, { k: "dosare_pe_luna", t: "Pe luna", r: 1, f: (v) => fmt.num(v, 0) },
      { k: "rata_aprobare", t: "Aprobare", r: 1, f: (v) => fmt.pct(v, 1) },
      { k: "neplata_aprobati", t: "Neplata aprobati", r: 1, f: (v) => fmt.pct(v, 1) },
      { k: "neplata_reala_refuzati", t: "Neplata refuzati", r: 1, f: (v) => fmt.pct(v, 1) },
      { k: "putere_separare", t: "Separare", r: 1, f: sepCell },
      { k: "minute_mediane", t: "Min/dosar", r: 1, f: (v) => fmt.num(v, 0) },
      { k: "sla_24h", t: "In 24 h", r: 1, f: (v) => fmt.pct(v, 0) },
      { k: "rata_documente", t: "Cer documente", r: 1, f: (v) => fmt.pct(v, 0) },
      { k: "rata_abatere_model", t: "Abatere model", r: 1, f: (v) => fmt.pct(v, 0) },
      { k: "left_date", t: "Stare", f: (v) => v ? `<span class="pill mute">plecat ${fmt.date(v)}</span>` : `<span class="pill ok">activ</span>` },
    ], { onRow: true });
    bindRows(tbl, A, (a) => openAnalyst(a));

    // harta incarcarii: analist x luna
    const months = [...new Set(m.map((r) => r.luna))].sort();
    const ids = A.map((a) => a.analyst_id), names = Object.fromEntries(A.map((a) => [a.analyst_id, short(a.analyst_name)]));
    const cells = m.filter((r) => ids.includes(r.analyst_id)).map((r) => [months.indexOf(r.luna), ids.indexOf(r.analyst_id), r.dosare]);
    chart(redo("#heat"), { legend: { show: false }, grid: { left: 96, right: 16, top: 8, bottom: 40 },
      tooltip: { trigger: "item", formatter: (q) => `${names[ids[q.value[1]]]} · ${months[q.value[0]]}: ${fmt.int(q.value[2])} dosare` },
      xAxis: axis("category", { data: months, axisLabel: { color: C.ink3, fontSize: 10, interval: Math.max(0, Math.ceil(months.length / 10) - 1) }, splitLine: { show: false } }),
      yAxis: axis("category", { data: ids.map((i) => names[i]), inverse: true, splitLine: { show: false } }),
      visualMap: { show: false, min: 0, max: Math.max(1, ...cells.map((c) => c[2])), inRange: { color: ["#eef3ee", "#9fc9ad", "#006d2f"] } },
      series: [{ type: "heatmap", data: cells, itemStyle: { borderColor: "#fff", borderWidth: 1 } }] });

    const bySpeed = [...A].sort((a, b) => a.minute_mediane - b.minute_mediane);
    chart(redo("#speed"), { grid: { left: 96, right: 48, top: 64, bottom: 24 }, legend: { top: 0 },
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
      yAxis: axis("category", { data: bySpeed.map((a) => short(a.analyst_name)), inverse: true }),
      xAxis: [axis("value", { name: "min", position: "bottom" }), axis("value", { max: 1, position: "top", splitLine: { show: false }, axisLabel: { color: C.ink3, fontSize: 10, formatter: (v) => `${v * 100}%` } })],
      series: [
        { name: "Minute mediane pe dosar", type: "bar", barWidth: 10, data: bySpeed.map((a) => a.minute_mediane), itemStyle: { color: C.ink, borderRadius: 2 } },
        { name: "Raspuns in 24 h", type: "scatter", xAxisIndex: 1, symbolSize: 10, data: bySpeed.map((a) => a.sla_24h),
          itemStyle: { color: C.approve }, tooltip: { valueFormatter: (v) => fmt.pct(v, 0) } }] });
  }

  async function loadLive() {
    const box = main.querySelector("#live");
    try {
      const rows = await api("/analysts/live");
      box.innerHTML = table(rows, [
        { k: "username", t: "Utilizator", f: (v) => `<b>${esc(v)}</b>` }, { k: "role", t: "Rol", f: (v) => esc(v || "–") },
        { k: "evaluari", t: "Evaluari", r: 1, f: fmt.int }, { k: "aprobate", t: "Aprobate", r: 1, f: fmt.int },
        { k: "trimise_examinare", t: "Spre examinare", r: 1, f: fmt.int }, { k: "refuzate", t: "Refuzate", r: 1, f: fmt.int },
        { k: "pd_mediu", t: "PD mediu", r: 1, f: (v) => fmt.pct(v, 2) },
        { k: "dosare_rezolvate", t: "Dosare rezolvate", r: 1, f: fmt.int },
        { k: "minute_medii_rezolvare", t: "Min. pana la decizie", r: 1, f: (v) => fmt.num(v, 1) },
        { k: "ultima_evaluare", t: "Ultima activitate", f: (v, r) => esc(String(r.ultima_rezolvare && r.ultima_rezolvare > (v || "") ? r.ultima_rezolvare : v || "–").replace("T", " ")) },
      ], { empty: "Nicio activitate inca. Evaluati o cerere sau rezolvati un dosar din coada manuala si reveniti aici." });
    } catch (e) { box.innerHTML = errorBox(e); }
  }

  main.querySelectorAll("#per button").forEach((b) => b.addEventListener("click", () => {
    main.querySelectorAll("#per button").forEach((x) => x.classList.toggle("on", x === b)); period = b.dataset.p; load(); }));
  main.querySelector("#reg").addEventListener("change", load);
  await Promise.all([load(), loadLive()]);
}

async function openAnalyst(a) {
  const dlg = document.getElementById("drawer"), body = document.getElementById("drawer-body");
  body.innerHTML = loading("Se incarca dosarele analistului...");
  if (!dlg.open) dlg.showModal();
  dlg.onclick = (e) => { if (e.target === dlg) dlg.close(); };
  try {
    const rows = await api(`/analysts/${encodeURIComponent(a.analyst_id)}/cases?limit=200`);
    body.innerHTML = `<div class="pagehead"><div><h1>${esc(a.analyst_name)}</h1>
        <p>${esc(a.analyst_id)} · ${esc(a.region)} · angajat ${fmt.date(a.hired_date)}${a.left_date ? ` · plecat ${fmt.date(a.left_date)}` : ""}</p></div>
        <button class="btn" id="close">Inchide</button></div>
      <div class="stack"><div class="ledger">
        <div><div class="k">Dosare</div><div class="v">${fmt.int(a.dosare)}</div></div>
        <div><div class="k">Aprobare</div><div class="v">${fmt.pct(a.rata_aprobare, 1)}</div></div>
        <div><div class="k">Neplata aprobati</div><div class="v">${fmt.pct(a.neplata_aprobati, 1)}</div></div>
        <div><div class="k">Separare</div><div class="v" style="color:${sepColor(a.putere_separare)}">${fmt.num(a.putere_separare, 2)}</div></div>
        <div><div class="k">Min/dosar</div><div class="v">${fmt.num(a.minute_mediane, 0)}</div></div></div>
      <div class="sheet"><div class="sheet-head"><h2>Ultimele 200 de dosare</h2><span class="hint">decizia analistului fata de recomandarea modelului</span></div>
      ${table(rows, [
        { k: "received_ts", t: "Primit", f: (v) => esc(String(v).slice(0, 16).replace("T", " ")) },
        { k: "application_id", t: "Cerere", f: (v) => `<span class="mono">${esc(v)}</span>` }, { k: "product", t: "Produs" },
        { k: "loan_amnt", t: "Suma", r: 1, f: fmt.money }, { k: "model_pd", t: "PD model", r: 1, f: (v) => fmt.pct(v, 2) },
        { k: "model_recommendation", t: "Model", f: decisionPill }, { k: "analyst_decision", t: "Analist", f: decisionPill },
        { k: "handling_minutes", t: "Min", r: 1, f: (v) => fmt.num(v, 0) }, { k: "turnaround_hours", t: "Ore", r: 1, f: (v) => fmt.num(v, 1) },
        { k: "observed_default_12m", t: "Rezultat", f: (v, r) => r.is_disbursed ? (v ? '<span class="pill no">neplata</span>' : '<span class="pill ok">platit</span>') : '<span class="muted">neacordat</span>' },
      ])}</div></div>`;
    body.querySelector("#close").onclick = () => dlg.close();
  } catch (e) { body.innerHTML = errorBox(e); }
}
