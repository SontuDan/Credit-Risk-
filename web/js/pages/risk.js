// Monitorizare (PSI, performanta in timp), test de stres si antifrauda.
import { api, axis, bindRows, C, chart, esc, fmt, h, loading, state, table } from "../core.js";
import { openClient } from "./explore.js";

const FLAG_RO = { flag_shared_phone: "telefon comun", flag_shared_guarantor: "garant comun", flag_multi_approvals_3d: "aprobari multiple in 3 zile",
  flag_partner_complaints: "partener cu reclamatii", flag_holiday_application: "depusa duminica", flag_recent_refusal: "refuz recent",
  flag_online_application: "cerere online" };
const signedPct = (x) => (x > 0 ? "+" : x < 0 ? "−" : "") + fmt.pct(Math.abs(x), 0);

export async function monitoring(main) {
  main.append(h(`<div class="stack"><div class="pagehead"><div><h1>Monitorizare si test de stres</h1>
    <p>Stabilitatea populatiei (PSI) fata de referinta 2024 S2, performanta lunara si scenarii macroeconomice.</p></div></div><div id="body">${loading()}</div></div>`));
  const [d, perf] = await Promise.all([api("/monitoring/drift"), api("/monitoring/performance")]);
  const feats = ["score_psi", ...d.features];
  const status = (v) => v < d.thresholds.stabil ? "ok" : v < d.thresholds.atentie ? "rev" : "no";
  const body = main.querySelector("#body");
  body.innerHTML = `<div class="stack">
    <div class="grid g2"><div class="sheet"><div class="sheet-head"><h2>Performanta lunara (2025)</h2><span class="hint">AUC si neplata pe luna cererii</span></div><div class="chart" id="perf"></div></div>
      <div class="sheet"><div class="sheet-head"><h2>PSI al scorului</h2><span class="hint">sub 0,10 stabil · 0,10–0,25 atentie · peste 0,25 instabil</span></div><div class="chart" id="psi"></div></div></div>
    <div class="sheet"><div class="sheet-head"><h2>Stabilitatea variabilelor (PSI pe luni)</h2><span class="hint">${esc(d.reference)}</span></div>
      <div class="table-wrap"><table class="t"><thead><tr><th>Variabila</th>${d.months.map((m) => `<th class="r">${m.month.slice(2)}</th>`).join("")}</tr></thead><tbody>
      ${feats.map((f) => `<tr><td>${f === "score_psi" ? "<b>Scorul modelului</b>" : `${esc(state.meta?.labels?.[f] ?? f)}<div class="muted mono" style="font-size:11px">${esc(f)}</div>`}</td>${d.months.map((m) => `<td class="r"><span class="pill ${status(m[f])}">${fmt.num(m[f], 3)}</span></td>`).join("")}</tr>`).join("")}
      </tbody></table></div></div>
    <div class="sheet"><div class="sheet-head"><h2>Test de stres</h2><span class="hint">soc aplicat log-sansei de neplata a portofoliului activ</span></div>
      <form class="sheet-pad" id="st" style="display:grid;grid-template-columns:repeat(4,minmax(0,1fr)) auto;gap:12px;align-items:end">
        <div class="field"><label>Data portofoliului</label><input type="date" name="snapshot" value="2026-12-31" max="2026-12-31" min="2021-01-31"></div>
        <div class="field"><label>Soc log-sansa (0,5 ≈ PD x1,6)</label><input type="number" name="shock_logodds" value="0.5" step="0.1" min="-2" max="3"></div>
        <div class="field"><label>LGD de baza</label><input type="number" name="lgd" value="0.65" step="0.05" min="0.05" max="1"></div>
        <div class="field"><label>Multiplicator LGD</label><input type="number" name="lgd_mult" value="1.2" step="0.05" min="0.5" max="2"></div>
        <button class="btn primary">Ruleaza scenariul</button></form><div id="stres"></div></div></div>`;
  chart(body.querySelector("#perf"), { xAxis: axis("category", { data: perf.map((p) => p.month) }),
    yAxis: [axis("value", { min: 0.7, max: 0.9, name: "AUC" }), axis("value", { axisLabel: { formatter: (v) => `${(v * 100).toFixed(1)}%`, color: C.ink3, fontSize: 11 }, splitLine: { show: false } })],
    series: [{ name: "AUC", type: "line", data: perf.map((p) => p.auc), itemStyle: { color: C.approve } },
      { name: "Neplata", type: "bar", yAxisIndex: 1, data: perf.map((p) => p.default_rate), itemStyle: { color: "rgba(180,35,24,.35)" }, barWidth: "50%" }] });
  chart(body.querySelector("#psi"), { legend: { show: false }, xAxis: axis("category", { data: d.months.map((m) => m.month) }), yAxis: axis("value", { min: 0 }),
    series: [{ type: "bar", data: d.months.map((m) => ({ value: m.score_psi, itemStyle: { color: m.score_psi < 0.1 ? C.approve : m.score_psi < 0.25 ? C.review : C.decline } })), barWidth: "50%",
      markLine: { symbol: "none", label: { fontSize: 10 }, data: [{ yAxis: 0.1, lineStyle: { color: C.review, type: "dashed" } }] } }] });
  const form = body.querySelector("#st");
  const run = async () => {
    const o = Object.fromEntries(new FormData(form)); ["shock_logodds", "lgd", "lgd_mult"].forEach((k) => { o[k] = Number(o[k]); });
    const box = body.querySelector("#stres"); box.innerHTML = loading("Se calculeaza scenariul...");
    try {
      const s = await api("/stress", { method: "POST", body: o });
      box.innerHTML = `<div class="ledger" style="margin:0 16px 12px"><div><div class="k">Sold</div><div class="v">${fmt.compact(s.balance)}</div><div class="s">${fmt.int(s.rows)} credite</div></div>
        <div><div class="k">PD mediu</div><div class="v">${fmt.pct(s.mean_pd_stress, 2)}</div><div class="s">de la ${fmt.pct(s.mean_pd_base, 2)}</div></div>
        <div class="lead"><div class="k">Pierdere asteptata in stres</div><div class="v" style="color:var(--decline)">${fmt.compact(s.el_stress)}</div><div class="s">de la ${fmt.compact(s.el_base)} (${s.el_base ? signedPct(s.el_stress / s.el_base - 1) : "–"})</div></div>
        <div><div class="k">EL / sold</div><div class="v">${fmt.pct(s.el_ratio_stress, 2)}</div><div class="s">de la ${fmt.pct(s.el_ratio_base, 2)}</div></div></div>
        ${table(s.by_product, [{ k: "product", t: "Produs" }, { k: "balance", t: "Sold", r: 1, f: fmt.money }, { k: "el_base", t: "EL de baza", r: 1, f: fmt.money },
          { k: "el_stress", t: "EL in stres", r: 1, f: fmt.money }, { k: "el_stress", t: "Crestere", r: 1, f: (v, r) => r.el_base ? signedPct(v / r.el_base - 1) : "–" }])}`;
    } catch (e) { box.innerHTML = `<div class="error">${esc(e.message)}</div>`; }
  };
  form.addEventListener("submit", (e) => { e.preventDefault(); run(); });
  run();
}

export async function fraud(main) {
  main.append(h(`<div class="stack"><div class="pagehead"><div><h1>Antifrauda</h1>
    <p>Reguli (7 indicatori) combinate cu un detector de anomalii (Isolation Forest, primele 1% cele mai neobisnuite cereri).</p></div>
    <div class="seg" id="mode"><button class="on" data-a="0">Reguli + anomalii</button><button data-a="1">Doar anomalii</button></div></div><div id="body">${loading()}</div></div>`));
  const load = async (only) => {
    const body = main.querySelector("#body"); body.innerHTML = loading();
    const f = await api(`/fraud?min_score=3&only_anomaly=${only}&limit=200`);
    const det = f.detection;
    body.innerHTML = `<div class="stack"><div class="ledger">
      <div><div class="k">Precizie reguli (scor ≥ 4)</div><div class="v">${fmt.pct(det.precision_rules, 1)}</div><div class="s">recall ${fmt.pct(det.recall_rules, 1)}</div></div>
      <div><div class="k">Precizie anomalii</div><div class="v">${fmt.pct(det.precision_anomaly, 1)}</div><div class="s">recall ${fmt.pct(det.recall_anomaly, 1)}</div></div>
      <div><div class="k">In coada</div><div class="v">${fmt.int(f.queue.length)}</div><div class="s">cele mai neobisnuite primele</div></div></div>
      <div class="grid g-wide"><div class="sheet"><div class="sheet-head"><h2>Coada de verificare</h2><span class="hint">clic pentru dosarul clientului</span></div><div id="q"></div></div>
      <div class="sheet"><div class="sheet-head"><h2>Rata reala de frauda pe scor</h2></div><div class="chart tall" id="fs"></div></div></div></div>`;
    const flags = (r) => ["flag_shared_phone", "flag_shared_guarantor", "flag_multi_approvals_3d", "flag_partner_complaints", "flag_holiday_application", "flag_recent_refusal", "flag_online_application"]
      .filter((k) => r[k]).map((k) => FLAG_RO[k]).join(", ");
    body.querySelector("#q").innerHTML = table(f.queue, [{ k: "application_id", t: "Cerere", f: (v) => `<span class="mono">${esc(v)}</span>` },
      { k: "application_date", t: "Data", f: fmt.date }, { k: "channel", t: "Canal" }, { k: "loan_amnt", t: "Suma", r: 1, f: fmt.money },
      { k: "fraud_score", t: "Reguli", r: 1 }, { k: "anomaly_score", t: "Anomalie", r: 1, f: (v) => fmt.num(v, 3) },
      { k: "flag_online_application", t: "Indicatori activi", f: (_v, r) => `<span style="color:var(--ink-3);font-size:12px">${esc(flags(r))}</span>` }], { onRow: true });
    bindRows(body.querySelector("#q"), f.queue, (r) => openClient(r.client_id));
    chart(body.querySelector("#fs"), { legend: { show: false }, xAxis: axis("category", { data: f.by_fraud_score.map((r) => r.fraud_score), name: "scor reguli", nameLocation: "middle", nameGap: 26 }),
      yAxis: axis("value", { axisLabel: { formatter: (v) => `${(v * 100).toFixed(0)}%`, color: C.ink3, fontSize: 11 } }),
      tooltip: { trigger: "axis", valueFormatter: (v) => fmt.pct(v, 2) },
      series: [{ type: "bar", data: f.by_fraud_score.map((r) => r.fraud_rate), itemStyle: { color: C.decline, borderRadius: 2 }, barWidth: "55%" }] });
  };
  main.querySelectorAll("#mode button").forEach((b) => b.addEventListener("click", () => {
    main.querySelectorAll("#mode button").forEach((x) => x.classList.toggle("on", x === b)); load(b.dataset.a === "1"); }));
  await load(false);
}
