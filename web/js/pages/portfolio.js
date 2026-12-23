// Dashboard de portofoliu: filtre, banda de indicatori, evolutie, defalcari, cohorte, tranzitii.
import { api, axis, C, chart, errorBox, esc, fmt, h, loading, qs, state, table } from "../core.js";

const DIMS = { product: "Produs", region: "Regiune", channel: "Canal", grade: "Clasa model", loan_grade: "Clasa interna",
  employment_type: "Ocupare", locality_type: "Mediu", year: "An" };

export async function render(main) {
  const cat = state.meta.categories;
  const sel = (k, label) => `<div class="field"><label>${label}</label><select name="${k}"><option value="">Toate</option>${cat[k].map((v) => `<option>${esc(v)}</option>`).join("")}</select></div>`;
  main.append(h(`<div class="stack"><div class="pagehead"><div><h1>Dashboard portofoliu</h1>
      <p>1 milion de cereri 2021–2025; portofoliul observat in primele 12 luni de la acordare.</p></div></div>
    <form class="sheet sheet-pad" id="flt" style="display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:10px;align-items:end">
      <div class="field"><label>De la</label><input type="date" name="date_from" value="2021-01-01"></div>
      <div class="field"><label>Pana la</label><input type="date" name="date_to" value="2025-12-31"></div>
      ${sel("product", "Produs")}${sel("region", "Regiune")}${sel("channel", "Canal")}
      <div class="field"><label>Data portofoliului</label><input type="date" name="snapshot" value="2026-12-31" max="2026-12-31" min="2021-01-31"></div>
    </form>
    <div id="kpi">${loading()}</div>
    <div class="grid g-wide"><div class="sheet"><div class="sheet-head"><h2>Evolutie lunara</h2><div class="seg" id="ts-metric">
        <button data-m="applications" class="on">Cereri</button><button data-m="approval_rate">Aprobare</button><button data-m="default_rate">Neplata</button><button data-m="volume">Volum</button></div></div>
        <div class="chart" id="ts"></div></div>
      <div class="sheet"><div class="sheet-head"><h2>Calitatea portofoliului</h2><span class="hint" id="snap"></span></div><div class="chart" id="stage"></div></div></div>
    <div class="grid g2"><div class="sheet"><div class="sheet-head"><h2>Defalcare</h2><select class="input" id="dim" style="height:28px">${Object.entries(DIMS).map(([k, v]) => `<option value="${k}">${v}</option>`).join("")}</select></div><div id="bd"></div></div>
      <div class="sheet"><div class="sheet-head"><h2>Motivele refuzului</h2></div><div class="chart" id="reasons"></div></div></div>
    <div class="grid g2"><div class="sheet"><div class="sheet-head"><h2>Cohorte (vintage)</h2><span class="hint">neplata cumulata pe luni de la acordare</span></div><div class="chart tall" id="vin"></div></div>
      <div class="sheet"><div class="sheet-head"><h2>Matricea de tranzitie (roll-rate)</h2><span class="hint">luna k → k+1, pe grupe de intarziere</span></div><div class="chart tall" id="roll"></div></div></div>
  </div>`));
  const form = main.querySelector("#flt");
  let metric = "applications", tsData = [];
  const params = () => Object.fromEntries(new FormData(form));
  const drawTs = () => {
    const el = main.querySelector("#ts"); echarts.getInstanceByDom(el)?.dispose();
    const isPct = metric.includes("rate");
    chart(el, { legend: { show: false }, xAxis: axis("category", { data: tsData.map((r) => r.month) }),
      yAxis: axis("value", { axisLabel: { color: C.ink3, fontSize: 11, formatter: (v) => isPct ? `${(v * 100).toFixed(0)}%` : fmt.compact(v) } }),
      tooltip: { trigger: "axis", valueFormatter: (v) => isPct ? fmt.pct(v, 2) : fmt.int(v) },
      series: [{ type: metric === "applications" || metric === "volume" ? "bar" : "line", data: tsData.map((r) => r[metric]), showSymbol: false,
        itemStyle: { color: metric === "default_rate" ? C.decline : C.approve }, lineStyle: { width: 2 }, barWidth: "60%" }] });
  };
  main.querySelectorAll("#ts-metric button").forEach((b) => b.addEventListener("click", () => {
    main.querySelectorAll("#ts-metric button").forEach((x) => x.classList.toggle("on", x === b)); metric = b.dataset.m; drawTs(); }));

  async function load() {
    const p = params();
    const f = { date_from: p.date_from, date_to: p.date_to, product: p.product, region: p.region, channel: p.channel };
    main.querySelector("#kpi").innerHTML = loading();
    const clearCharts = () => ["#ts", "#stage", "#reasons", "#vin", "#roll"].forEach((id) => {
      const el = main.querySelector(id); echarts.getInstanceByDom(el)?.dispose(); el.innerHTML = '<div class="empty">Nu exista date pentru filtrele alese.</div>'; });
    let k, ts, vin, roll;
    try {
      [k, ts, vin, roll] = await Promise.all([api(`/portfolio/kpis${qs({ ...f, snapshot: p.snapshot })}`),
        api(`/portfolio/timeseries${qs(f)}`), api(`/portfolio/vintage${qs(f)}`), api(`/portfolio/rollrate${qs(f)}`)]);
    } catch (err) {
      main.querySelector("#kpi").innerHTML = errorBox(err); clearCharts(); main.querySelector("#bd").innerHTML = ""; return;
    }
    const s = k.summary, pf = k.portfolio;
    if (!s.n_applications) {
      main.querySelector("#kpi").innerHTML = '<div class="sheet"><div class="empty">Nicio cerere in perioada si filtrele alese. Datele acopera cererile din 2021-01-01 pana la 2025-12-31.</div></div>';
      clearCharts(); main.querySelector("#bd").innerHTML = ""; return;
    }
    main.querySelector("#kpi").innerHTML = `<div class="ledger">
      <div class="lead"><div class="k">Neplata 12 luni</div><div class="v" style="color:var(--decline)">${fmt.pct(s.default_rate_12m, 2)}</div><div class="s">acordate · PD mediu cereri ${fmt.pct(s.mean_pd_model, 1)}</div></div>
      <div><div class="k">Cereri</div><div class="v">${fmt.compact(s.n_applications)}</div><div class="s">aprobare ${fmt.pct(s.approval_rate)}</div></div>
      <div><div class="k">Credite acordate</div><div class="v">${fmt.compact(s.n_loans)}</div><div class="s">volum ${fmt.compact(s.volume)}</div></div>
      <div><div class="k">Sold la ${fmt.date(k.snapshot)}</div><div class="v">${fmt.compact(pf.balance)}</div><div class="s">${fmt.int(pf.n_active)} credite active</div></div>
      <div><div class="k">PAR30 / PAR90</div><div class="v">${fmt.pct(pf.par30, 2)}</div><div class="s">PAR90 ${fmt.pct(pf.par90, 2)}</div></div>
      <div><div class="k">Pierdere asteptata</div><div class="v">${fmt.compact(pf.expected_loss)}</div><div class="s">${pf.balance ? fmt.pct(pf.expected_loss / pf.balance, 2) + " din sold" : "fara sold activ la aceasta data"}</div></div></div>`;
    tsData = ts; drawTs();
    main.querySelector("#snap").textContent = `sold pe etape IFRS 9 la ${fmt.date(k.snapshot)}`;
    const st = main.querySelector("#stage"); echarts.getInstanceByDom(st)?.dispose();
    chart(st, { tooltip: { trigger: "item", valueFormatter: (v) => fmt.pct(v, 2) }, legend: { bottom: 0, top: "auto" },
      series: [{ type: "pie", radius: ["52%", "74%"], center: ["50%", "45%"], label: { formatter: (p) => `${p.name}\n${fmt.pct(p.value, 1)}`, fontSize: 11 },
        data: [{ name: "Stage 1", value: pf.stage1, itemStyle: { color: C.approve } }, { name: "Stage 2", value: pf.stage2, itemStyle: { color: C.review } },
          { name: "Stage 3", value: pf.stage3, itemStyle: { color: C.decline } }] }] });
    const rs = main.querySelector("#reasons"); echarts.getInstanceByDom(rs)?.dispose();
    // fiecare bara are valoarea scrisa la capat, deci axa numerica ar dubla informatia si se suprapune pe ecrane inguste
    const narrow = rs.clientWidth < 520;
    chart(rs, { grid: { left: narrow ? 140 : 200, right: 50, top: 10, bottom: 10 }, legend: { show: false },
      xAxis: { ...axis("value"), axisLabel: { show: false } },
      yAxis: axis("category", { data: k.refusal_reasons.map((r) => r.reason), inverse: true,
        axisLabel: { color: C.ink3, fontSize: 11, width: narrow ? 130 : 190, overflow: narrow ? "break" : "truncate", lineHeight: 13 } }),
      series: [{ type: "bar", data: k.refusal_reasons.map((r) => r.n), barWidth: 12, itemStyle: { color: C.decline, borderRadius: 2 },
        label: { show: true, position: "right", formatter: (p) => fmt.compact(p.value), fontSize: 11, color: C.ink3 } }] });
    const vi = main.querySelector("#vin"); echarts.getInstanceByDom(vi)?.dispose();
    const cohorts = Object.entries(vin.cohorts).filter((_, i, a) => i % Math.ceil(a.length / 10) === 0 || i === a.length - 1);
    chart(vi, { tooltip: { trigger: "axis", valueFormatter: (v) => fmt.pct(v, 2) }, legend: { type: "scroll" },
      xAxis: axis("category", { data: vin.mob, name: "MOB", nameLocation: "middle", nameGap: 26 }),
      yAxis: axis("value", { axisLabel: { formatter: (v) => `${(v * 100).toFixed(0)}%`, color: C.ink3, fontSize: 11 } }),
      series: cohorts.map(([n, d]) => ({ name: n, type: "line", data: d, showSymbol: false, lineStyle: { width: 1.6 } })) });
    const ro = main.querySelector("#roll"); echarts.getInstanceByDom(ro)?.dispose();
    const cells = []; roll.matrix.forEach((r, i) => r.forEach((v, j) => cells.push([j, i, v])));
    chart(ro, { tooltip: { trigger: "item", formatter: (p) => `${roll.buckets[p.value[1]]} → ${roll.buckets[p.value[0]]}: ${fmt.pct(p.value[2], 2)}` },
      grid: { left: 60, right: 20, top: 10, bottom: 50 }, legend: { show: false },
      xAxis: axis("category", { data: roll.buckets, name: "luna urmatoare", nameLocation: "middle", nameGap: 30 }),
      yAxis: axis("category", { data: roll.buckets, inverse: true }),
      visualMap: { show: false, min: 0, max: 1, inRange: { color: ["#f6f6f2", "#9fc9ad", "#008137"] } },
      series: [{ type: "heatmap", data: cells, label: { show: true, formatter: (p) => fmt.pct(p.value[2], 1), fontSize: 11 } }] });
    await breakdown();
  }
  async function breakdown() {
    const p = params();
    const f = { date_from: p.date_from, date_to: p.date_to, product: p.product, region: p.region, channel: p.channel };
    const rows = await api(`/portfolio/breakdown${qs({ ...f, dim: main.querySelector("#dim").value })}`);
    main.querySelector("#bd").innerHTML = table(rows, [
      { k: "key", t: DIMS[main.querySelector("#dim").value] }, { k: "applications", t: "Cereri", r: 1, f: fmt.int },
      { k: "approval_rate", t: "Aprobare", r: 1, f: (v) => fmt.pct(v) }, { k: "volume", t: "Volum", r: 1, f: fmt.compact },
      { k: "default_rate", t: "Neplata", r: 1, f: (v) => fmt.pct(v, 2) }, { k: "mean_pd", t: "PD model", r: 1, f: (v) => fmt.pct(v, 2) }]);
  }
  main.querySelector("#dim").addEventListener("change", breakdown);
  form.addEventListener("change", load);
  await load();
}
