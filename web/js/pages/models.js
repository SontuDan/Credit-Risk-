// Laboratorul de modele si analiza reject inference.
import { api, axis, C, chart, esc, fmt, gradeChip, h, loading, table } from "../core.js";

const NAMES = { scorecard: "Scorecard (WoE + LR)", lightgbm: "LightGBM", xgboost: "XGBoost", catboost: "CatBoost", mlp: "Retea neuronala",
  ensemble: "Ansamblu (stacking)", incumbent: "Scorul actual al institutiei", oracle_true_pd: "Plafon teoretic (PD real)" };

// AUC pe testul platformei (v2, cereri acordate 2025): crs-v3 pe setul propriu, crs-v2 masurat separat (auc_test_v2)
const platAuc = (r) => r.auc_test_v2 ?? ((r.test_set || "").startsWith("v2") ? r.auc_test : null);

function md(text) { // conversie minimala Markdown -> HTML pentru fisa modelului
  const lines = esc(text).split("\n"); let out = "", inTable = false;
  for (const l of lines) {
    if (l.startsWith("|")) {
      if (/^\|[-| ]+\|$/.test(l)) continue;
      if (!inTable) { out += '<div class="table-wrap"><table>'; inTable = true; }   // tabelele late deruleaza in card
      out += "<tr>" + l.split("|").slice(1, -1).map((c) => `<td>${c.trim()}</td>`).join("") + "</tr>"; continue;
    }
    if (inTable) { out += "</table></div>"; inTable = false; }
    if (l.startsWith("# ")) out += `<h1>${l.slice(2)}</h1>`;
    else if (l.startsWith("## ")) out += `<h2>${l.slice(3)}</h2>`;
    else if (l.startsWith("- ")) out += `<div>• ${l.slice(2)}</div>`;
    else if (l.trim()) out += `<p style="margin:4px 0">${l.replace(/`([^`]+)`/g, "<code>$1</code>")}</p>`;
  }
  return out + (inTable ? "</table></div>" : "");
}

export async function render(main) {
  main.append(h(`<div class="stack"><div class="pagehead"><div><h1>Laborator modele</h1><p id="sub">Se incarca...</p></div></div><div id="body">${loading()}</div></div>`));
  const m = await api("/models");
  const met = m.metrics, curves = await api(`/models/${m.active}/curves`);
  const res = met.results_test;
  main.querySelector("#sub").textContent = `Versiunea activa ${m.active} · antrenat ${met.trained_at.replace("T", " ")} · test out-of-time pe cererile acordate in 2025 (${fmt.int(res.ensemble.n)} credite)`;
  const rows = Object.entries(res).map(([k, v]) => ({ model: k, ...v, w: met.ensemble.weights[k] }));
  const best = Math.max(...rows.filter((r) => !["oracle_true_pd"].includes(r.model)).map((r) => r.auc));
  rows.forEach((r) => { r.is_best = r.auc === best; });
  const b = met.business_test;
  const body = main.querySelector("#body");
  body.innerHTML = `<div class="stack">
    <div class="ledger"><div class="lead"><div class="k">AUC ansamblu</div><div class="v">${fmt.num(res.ensemble.auc, 4)}</div><div class="s">Gini ${fmt.num(res.ensemble.gini, 3)} · KS ${fmt.num(res.ensemble.ks, 3)}</div></div>
      <div><div class="k">Castig fata de scorul actual</div><div class="v" style="color:var(--approve)">+${fmt.num(res.ensemble.auc - res.incumbent.auc, 3)}</div><div class="s">AUC ${fmt.num(res.incumbent.auc, 4)} → ${fmt.num(res.ensemble.auc, 4)}</div></div>
      <div><div class="k">Distanta fata de plafon</div><div class="v">${fmt.num(res.oracle_true_pd.auc - res.ensemble.auc, 4)}</div><div class="s">AUC maxim posibil ${fmt.num(res.oracle_true_pd.auc, 4)}</div></div>
      <div><div class="k">Aprobare la prag</div><div class="v">${fmt.pct(b.approval_rate_test)}</div><div class="s">PD ≤ ${fmt.pct(met.cutoff.approve_below, 2)}</div></div>
      <div><div class="k">Neplata la aprobati</div><div class="v">${fmt.pct(b.bad_rate_approved_test, 2)}</div><div class="s">vs ${fmt.pct(b.bad_rate_all_test, 2)} fara model</div></div></div>
    <div class="sheet"><div class="sheet-head"><h2>Comparatia modelelor (test 2025)</h2><span class="hint">w = ponderea in ansamblu (stacking cu ponderi nenegative)</span></div>
      ${table(rows, [{ k: "model", t: "Model", f: (v) => esc(NAMES[v] || v) }, { k: "auc", t: "AUC", r: 1, f: (v) => fmt.num(v, 4) }, { k: "gini", t: "Gini", r: 1, f: (v) => fmt.num(v, 4) },
        { k: "ks", t: "KS", r: 1, f: (v) => fmt.num(v, 4) }, { k: "pr_auc", t: "PR-AUC", r: 1, f: (v) => fmt.num(v, 4) }, { k: "brier", t: "Brier", r: 1, f: (v) => fmt.num(v, 5) },
        { k: "mean_pd", t: "PD mediu", r: 1, f: (v) => fmt.pct(v, 2) }, { k: "w", t: "w", r: 1, f: (v) => v == null ? "" : fmt.num(v, 3) },
        { k: "train_seconds", t: "Antrenare (s)", r: 1, f: (v) => v == null ? "" : fmt.num(v, 0) }], { bestKey: "is_best" })}</div>
    <div class="sheet"><div class="sheet-head"><h2>Versiunile modelului</h2><span class="hint">champion = versiunea care decide; challenger = candidat evaluat pe acelasi test, fara efect asupra deciziilor</span></div>
      ${table([...m.registry.versions].reverse(), [{ k: "version", t: "Versiune", f: (v) => `<b class="mono">${esc(v)}</b>${v === m.active ? ' <span class="pill ok">activa</span>' : ""}` },
        { k: "role", t: "Rol", f: (v, r) => `<span class="pill ${v === "champion" ? "ok" : v === "challenger" ? "rev" : "mute"}">${esc(v)}</span>` +
          (r.artifacts_removed ? ` <span class="hint" title="${esc(r.note || "")}">artefacte sterse</span>` : "") },
        { k: "test_set", t: "Setul de test propriu", f: (v) => esc(v || "v1, cereri acordate 2025") },
        { k: "auc_test", t: "AUC pe setul propriu", r: 1, f: (v) => fmt.num(v, 4) },
        // comparatia se face doar pe acelasi set: testul platformei (v2, 2025)
        { k: "auc_test", t: "AUC pe testul platformei", r: 1, f: (v, r) => { const x = platAuc(r); return x == null ? "–" : fmt.num(x, 4); } },
        { k: "auc_test", t: "Fata de activa", r: 1, f: (v, r) => { const a = platAuc(m.registry.versions.find((x) => x.version === m.active) || {}); const x = platAuc(r); const d = x - a;
          return a == null || x == null || Math.abs(d) < 1e-9 ? "–" : `<span style="color:${d > 0 ? "var(--approve)" : "var(--decline)"}">${d > 0 ? "+" : ""}${fmt.num(d, 4)}</span>`; } },
        { k: "trained_at", t: "Antrenat", f: (v) => esc(String(v || "").replace("T", " ")) }])}</div>
    <div class="grid g2"><div class="sheet"><div class="sheet-head"><h2>Curbele ROC</h2></div><div class="chart tall" id="roc"></div></div>
      <div class="sheet"><div class="sheet-head"><h2>Calibrare</h2><span class="hint">PD prezis vs neplata observata, pe decile</span></div><div class="chart tall" id="cal"></div></div></div>
    <div class="grid g2"><div class="sheet"><div class="sheet-head"><h2>Curba de profit</h2><span class="hint">alegerea pragului (validare 2024 S2)</span></div><div class="chart tall" id="prof"></div></div>
      <div class="sheet"><div class="sheet-head"><h2>Importanta variabilelor</h2><span class="hint">media |SHAP| in log-sansa ansamblului</span></div><div class="chart tall" id="imp"></div></div></div>
    <div class="grid g3"><div class="sheet"><div class="sheet-head"><h2>Clase de risc (test)</h2></div>${table(met.grades_test, [{ k: "grade", t: "Clasa", f: gradeChip },
        { k: "n", t: "Credite", r: 1, f: fmt.int }, { k: "mean_pd", t: "PD mediu", r: 1, f: (v) => fmt.pct(v, 2) }, { k: "default_rate", t: "Neplata reala", r: 1, f: (v) => fmt.pct(v, 2) }])}</div>
      ${Object.entries(met.fairness_test).map(([k, v]) => `<div class="sheet"><div class="sheet-head"><h2>Echitate: ${k === "gender" ? "gen" : "varsta"}</h2>
        <span class="hint">disparate impact ${fmt.num(v.disparate_impact, 3)} ${v.disparate_impact >= 0.8 ? "(≥ 0,8 regula 4/5)" : "(sub 0,8)"}</span></div>
        ${table(v.groups, [{ k: "group", t: "Grup" }, { k: "n", t: "N", r: 1, f: fmt.int }, { k: "default_rate", t: "Neplata", r: 1, f: (x) => fmt.pct(x, 2) },
          { k: "approval_rate", t: "Aprobare", r: 1, f: (x) => fmt.pct(x) }, { k: "auc", t: "AUC", r: 1, f: (x) => fmt.num(x, 3) }])}</div>`).join("")}</div>
    <div class="sheet"><div class="sheet-head"><h2>Fisa modelului (model card)</h2><span class="hint">documentatie pentru EU AI Act / GDPR art. 22</span></div><div class="sheet-pad prose" id="card">${loading()}</div></div>
  </div>`;
  const pctAxis = (n) => axis("value", { min: 0, max: 1, name: n, nameLocation: "middle", nameGap: 26, axisLabel: { formatter: (v) => `${Math.round(v * 100)}%`, color: C.ink3, fontSize: 11 } });
  chart(body.querySelector("#roc"), { tooltip: { show: false }, xAxis: pctAxis("Rata fals pozitivi"), yAxis: pctAxis("Rata adevarat pozitivi"),
    series: [...Object.entries(curves.roc).map(([k, v]) => ({ name: NAMES[k] || k, type: "line", showSymbol: false, data: v.fpr.map((x, i) => [x, v.tpr[i]]),
      lineStyle: { width: k === "ensemble" ? 2.6 : 1.2, type: k === "incumbent" ? "dashed" : "solid" } })),
      { type: "line", data: [[0, 0], [1, 1]], showSymbol: false, lineStyle: { color: C.rule, type: "dotted" }, silent: true }] });
  const calMax = Math.max(...Object.values(curves.calibration).flatMap((c) => [...c.predicted, ...c.observed]));
  const cAx = (n) => axis("value", { min: 0, max: calMax, name: n, nameLocation: "middle", nameGap: 26, axisLabel: { formatter: (v) => `${(v * 100).toFixed(0)}%`, color: C.ink3, fontSize: 11 } });
  chart(body.querySelector("#cal"), { tooltip: { trigger: "item" }, xAxis: cAx("PD prezis"), yAxis: cAx("Neplata observata"),
    series: [...Object.entries(curves.calibration).map(([k, v]) => ({ name: NAMES[k] || k, type: "line", data: v.predicted.map((x, i) => [x, v.observed[i]]),
      symbolSize: k === "ensemble" ? 7 : 4, lineStyle: { width: k === "ensemble" ? 2.4 : 1 } })),
      { type: "line", data: [[0, 0], [calMax, calMax]], showSymbol: false, lineStyle: { color: C.rule, type: "dotted" }, silent: true }] });
  chart(body.querySelector("#prof"), { tooltip: { trigger: "axis" }, xAxis: axis("value", { name: "Rata de aprobare", nameLocation: "middle", nameGap: 26, min: 0.3, max: 1,
      axisLabel: { formatter: (v) => `${Math.round(v * 100)}%`, color: C.ink3, fontSize: 11 } }),
    yAxis: [axis("value", { axisLabel: { formatter: fmt.compact, color: C.ink3, fontSize: 11 } }), axis("value", { axisLabel: { formatter: (v) => `${(v * 100).toFixed(1)}%`, color: C.ink3, fontSize: 11 }, splitLine: { show: false } })],
    series: [{ name: "Profit", type: "line", showSymbol: false, data: curves.profit.map((p) => [p.approval, p.profit]), lineStyle: { width: 2.4, color: C.approve }, itemStyle: { color: C.approve },
      markLine: { symbol: "none", label: { formatter: "prag ales", fontSize: 11, position: "insideEndBottom" }, lineStyle: { color: C.ink, type: "dashed" }, data: [{ xAxis: met.cutoff.approval_at_cutoff }] } },
      { name: "Neplata la aprobati", type: "line", yAxisIndex: 1, showSymbol: false, data: curves.profit.map((p) => [p.approval, p.bad_rate]), lineStyle: { color: C.decline }, itemStyle: { color: C.decline } }] });
  const imp = met.importance.slice(0, 15);
  chart(body.querySelector("#imp"), { grid: { left: 230, right: 40, top: 10, bottom: 20 }, legend: { show: false }, xAxis: axis("value"),
    yAxis: axis("category", { data: imp.map((i) => i.label), inverse: true }),
    series: [{ type: "bar", data: imp.map((i) => i.mean_abs_logodds), barWidth: 10, itemStyle: { color: C.ink, borderRadius: 2 } }] });
  const card = await api(`/models/${m.active}/card`);
  body.querySelector("#card").innerHTML = md(card.markdown);
}

export async function rejectInference(main) {
  main.append(h(`<div class="stack"><div class="pagehead"><div><h1>Reject inference</h1>
    <p>Modelul invata doar din creditele acordate. Setul sintetic contine si neplata reala a celor refuzati, deci putem masura cat de bine estimeaza modelul riscul populatiei nevazute.</p></div></div>
    <div id="body">${loading()}</div></div>`));
  const r = await api("/reject-inference");
  main.querySelector("#body").innerHTML = `<div class="stack">
    <div class="sheet"><div class="sheet-head"><h2>Pe decizia istorica</h2><span class="hint">PD estimat vs neplata reala (adevar de baza)</span></div>
    ${table(r.by_decision, [{ k: "decision", t: "Decizie" }, { k: "n", t: "Cereri", r: 1, f: fmt.int }, { k: "model_pd", t: "PD ansamblu", r: 1, f: (v) => fmt.pct(v, 2) },
      { k: "incumbent_pd", t: "PD scor actual", r: 1, f: (v) => fmt.pct(v, 2) }, { k: "true_pd", t: "PD real", r: 1, f: (v) => fmt.pct(v, 2) },
      { k: "true_default", t: "Neplata reala", r: 1, f: (v) => fmt.pct(v, 2) }])}</div>
    <div class="grid g2"><div class="sheet"><div class="sheet-head"><h2>Refuzati, pe motiv</h2></div>${table(r.refused_by_reason, [{ k: "reason", t: "Motiv" },
      { k: "n", t: "Cereri", r: 1, f: fmt.int }, { k: "model_pd", t: "PD ansamblu", r: 1, f: (v) => fmt.pct(v, 2) }, { k: "true_default", t: "Neplata reala", r: 1, f: (v) => fmt.pct(v, 2) }])}</div>
      <div class="sheet"><div class="sheet-head"><h2>Subestimarea riscului la refuzati</h2></div><div class="chart tall" id="ri"></div></div></div>
    <div class="note">Interpretare: daca PD-ul ansamblului la cererile refuzate este mult sub neplata reala, modelul antrenat doar pe acordati subestimeaza riscul populatiei respinse (bias de selectie). Diferenta motiveaza tehnicile de reject inference (augmentare, parcelare) discutate in teza.</div></div>`;
  const rows = r.refused_by_reason;
  chart(main.querySelector("#ri"), { grid: { left: 200, right: 20, top: 30, bottom: 20 }, xAxis: axis("value", { axisLabel: { formatter: (v) => `${Math.round(v * 100)}%`, color: C.ink3, fontSize: 11 } }),
    yAxis: axis("category", { data: rows.map((x) => x.reason), inverse: true }),
    series: [{ name: "PD ansamblu", type: "bar", data: rows.map((x) => x.model_pd), itemStyle: { color: C.ink } },
      { name: "Neplata reala", type: "bar", data: rows.map((x) => x.true_default), itemStyle: { color: C.decline } }] });
}
