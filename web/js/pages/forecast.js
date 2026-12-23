// Prognoza portofoliului: serii lunare, test retrospectiv 2025 si prognoza pe 12 luni (naiv sezonier, ETS, SARIMA, Prophet).
import { api, axis, C, chart, esc, fmt, h, loading, table } from "../core.js";

const MODEL_COLOR = { naiv_sezonier: "#8a948e", ets: "#3d6fb6", sarima: "#b26b00", prophet: "#008137" };

// formatarea dupa natura seriei: rate in procente, numaratori intregi, sume compacte
function fmtFor(kind) {
  if (kind === "rate") return { v: (x) => fmt.pct(x, 2), axis: (x) => `${(x * 100).toFixed(1).replace(".", ",")}%`, err: (x) => `${fmt.num(x * 100, 3)} pp` };
  if (kind === "amount") return { v: (x) => `${fmt.compact(x)} MDL`, axis: (x) => fmt.compact(x), err: (x) => `${fmt.compact(x)} MDL` };
  return { v: (x) => fmt.int(x), axis: (x) => fmt.compact(x), err: (x) => fmt.int(x) };
}
const mean = (a) => a.reduce((s, x) => s + x, 0) / a.length;

export async function render(main) {
  main.append(h(`<div class="stack"><div class="pagehead"><div><h1>Prognoza portofoliului</h1>
      <p>Serii lunare ale portofoliului, patru modele de serii de timp testate pe 2025 si prognoza pentru urmatoarele 12 luni (interval de incredere 80%).</p></div>
      <div class="seg" id="ser"></div></div>
    <div id="body">${loading()}</div></div>`));
  const d = await api("/portfolio/forecast");
  const keys = Object.keys(d.series);
  const seg = main.querySelector("#ser");
  seg.innerHTML = keys.map((k, i) => `<button data-k="${k}" class="${i ? "" : "on"}">${esc({ applications: "Cereri", volume: "Suma debursata",
    default_rate: "Rata de neplata", par30: "PAR30" }[k] || k)}</button>`).join("");
  let cur = keys[0], shown = null;

  const draw = () => {
    const s = d.series[cur], F = fmtFor(s.kind), best = s.best;
    shown = shown && s.forecast[shown] ? shown : best;
    const last12 = s.values.slice(-12), fc = s.forecast[shown];
    const change = mean(fc.mean) / mean(last12) - 1;
    const b = s.backtest[best];
    const body = main.querySelector("#body");
    body.innerHTML = `<div class="stack">
      <div class="ledger">
        <div class="lead"><div class="k">Prognoza medie lunara, urmatoarele 12 luni</div><div class="v">${F.v(mean(fc.mean))}</div>
          <div class="s">${esc(d.models[shown])} · fata de ultimele 12 luni: <b style="color:${change > 0 === (s.kind === "rate") ? "var(--decline)" : "var(--approve)"}">${change > 0 ? "+" : ""}${fmt.pct(change, 1)}</b></div></div>
        <div><div class="k">Model recomandat</div><div class="v" style="font-size:20px">${esc(d.models[best])}</div><div class="s">eroarea minima in testul pe ${d.test_year}</div></div>
        <div><div class="k">Eroare in test (MAPE)</div><div class="v">${fmt.num(b.mape, 2)}%</div><div class="s">MAE ${F.err(b.mae)}</div></div>
        <div><div class="k">Istoric</div><div class="v">${s.values.length} luni</div><div class="s">${esc(s.months[0])} – ${esc(s.months.at(-1))}</div></div></div>
      <div class="sheet"><div class="sheet-head"><h2>${esc(s.label)}</h2>
        <div class="row"><span class="hint">modelul afisat</span><div class="seg" id="mdl">${Object.entries(d.models).map(([k, v]) =>
          `<button data-m="${k}" class="${k === shown ? "on" : ""}">${esc(v)}${k === best ? " ★" : ""}</button>`).join("")}</div></div></div>
        <div class="chart tall" id="fc"></div></div>
      <div class="grid g-wide">
        <div class="sheet"><div class="sheet-head"><h2>Testul retrospectiv pe ${d.test_year}</h2><span class="hint">antrenare pana in ${d.test_year - 1}, prognoza 12 luni, comparata cu realitatea</span></div>
          ${table(Object.keys(d.models).map((k) => ({ model: d.models[k], ...s.backtest[k], is_best: k === best, fmean: mean(s.forecast[k].mean) })), [
            { k: "model", t: "Model", f: (v, r) => esc(v) + (r.is_best ? ' <span class="pill ok">recomandat</span>' : "") },
            { k: "mae", t: "MAE", r: 1, f: F.err }, { k: "rmse", t: "RMSE", r: 1, f: F.err }, { k: "mape", t: "MAPE", r: 1, f: (v) => `${fmt.num(v, 2)}%` },
            { k: "fmean", t: "Prognoza medie 12 luni", r: 1, f: F.v }], { bestKey: "is_best" })}</div>
        <div class="sheet sheet-pad prose"><h2 style="margin-top:0">Cum se citeste</h2>
          <p>Linia neagra este istoria reala. Linia punctata arata cum ar fi prognozat modelul anul ${d.test_year} fara sa-l vada; distanta fata de linia neagra este eroarea din tabel.</p>
          <p>Dupa ${esc(s.months.at(-1))} urmeaza prognoza, cu banda de incredere de 80%: in 8 cazuri din 10 valoarea reala ar trebui sa cada in banda.</p>
          <p>SARIMA foloseste ordinele ${esc(s.sarima_order_full)}, alese dupa criteriul AIC. Datele sunt sintetice, deci prognoza valideaza metoda, nu anticipeaza o economie reala.</p></div></div></div>`;

    const months = [...s.months, ...s.forecast_months];
    const pad = (arr, start) => months.map((m, i) => (i >= start && i < start + arr.length ? arr[i - start] : null));
    const tStart = s.months.indexOf(s.test_months[0]), fStart = s.months.length;
    const bt = s.backtest[shown], col = MODEL_COLOR[shown] || C.approve;
    const lo = pad(fc.lo, fStart), band = pad(fc.hi.map((x, i) => x - fc.lo[i]), fStart);
    chart(body.querySelector("#fc"), {
      // tooltip-ul arata valorile reale, testul si prognoza cu intervalul ei; seriile ajutatoare ale benzii nu apar
      tooltip: { trigger: "axis", backgroundColor: "#fff", borderColor: C.rule, textStyle: { color: C.ink, fontSize: 12 },
        formatter: (ps) => {
          const i = ps[0].dataIndex, rows = [`<b>${esc(months[i])}</b>`];
          ps.filter((p) => ["Real", `Test ${d.test_year}`, "Prognoza"].includes(p.seriesName) && p.value != null)
            .forEach((p) => rows.push(`${p.marker}${esc(p.seriesName)}: <b>${F.v(p.value)}</b>`));
          if (i >= fStart) rows.push(`<span style="color:${C.ink3}">interval 80%: ${F.v(fc.lo[i - fStart])} – ${F.v(fc.hi[i - fStart])}</span>`);
          return rows.join("<br>");
        } },
      legend: { top: 0, icon: "roundRect", itemWidth: 10, itemHeight: 4, textStyle: { color: C.ink3, fontSize: 11 },
        data: ["Real", `Test ${d.test_year}`, "Prognoza"] },
      grid: { left: 56, right: 16, top: 34, bottom: 28, containLabel: true },
      xAxis: axis("category", { data: months, boundaryGap: false }),
      yAxis: axis("value", { scale: true, axisLabel: { color: C.ink3, fontSize: 11, formatter: F.axis } }),
      series: [
        { name: "banda_jos", type: "line", data: lo, stack: "band", lineStyle: { opacity: 0 }, symbol: "none", tooltip: { show: false }, silent: true },
        { name: "Interval 80%", type: "line", data: band, stack: "band", lineStyle: { opacity: 0 }, symbol: "none", areaStyle: { color: col, opacity: 0.14 }, tooltip: { show: false }, silent: true },
        { name: "Real", type: "line", data: pad(s.values, 0), showSymbol: false, lineStyle: { width: 2, color: C.ink }, itemStyle: { color: C.ink } },
        { name: `Test ${d.test_year}`, type: "line", data: pad(bt.mean, tStart), showSymbol: false, lineStyle: { width: 2, type: "dashed", color: col }, itemStyle: { color: col } },
        { name: "Prognoza", type: "line", data: pad(fc.mean, fStart), showSymbol: false, lineStyle: { width: 2.4, color: col }, itemStyle: { color: col },
          markLine: { symbol: "none", silent: true, label: { formatter: "prognoza", fontSize: 11, color: C.ink3 }, lineStyle: { color: C.rule, type: "dashed" },
            data: [{ xAxis: s.forecast_months[0] }] } },
      ] });
    body.querySelectorAll("#mdl button").forEach((x) => x.addEventListener("click", () => { shown = x.dataset.m; draw(); }));
  };
  seg.querySelectorAll("button").forEach((x) => x.addEventListener("click", () => {
    seg.querySelectorAll("button").forEach((y) => y.classList.toggle("on", y === x)); cur = x.dataset.k; shown = null; draw(); }));
  draw();
}
