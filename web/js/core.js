// Nucleul interfetei: apeluri API, formatare, componente comune si grafice.
export const state = { token: localStorage.getItem("crs_token"), user: null, meta: null };

export async function api(path, { method = "GET", body, raw = false, form } = {}) {
  const headers = {};
  if (state.token) headers.Authorization = `Bearer ${state.token}`;
  let payload;
  if (form) payload = form;
  else if (body !== undefined) { headers["Content-Type"] = "application/json"; payload = JSON.stringify(body); }
  const r = await fetch(`/api/v1${path}`, { method, headers, body: payload });
  if (r.status === 401 && !path.startsWith("/auth/login")) { logout(); throw new Error("Sesiunea a expirat"); }
  if (!r.ok) {
    let msg = `${r.status}`;
    try { const j = await r.json(); msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail); } catch {}
    throw new Error(msg);
  }
  return raw ? r : r.json();
}

export function logout() {
  if (state.token) fetch("/api/v1/auth/logout", { method: "POST", headers: { Authorization: `Bearer ${state.token}` } });
  localStorage.removeItem("crs_token"); state.token = null; state.user = null; location.hash = "#/login"; location.reload();
}

// ---------- formatare
const nf = (d) => new Intl.NumberFormat("ro-RO", { minimumFractionDigits: d, maximumFractionDigits: d });
export const fmt = {
  int: (v) => v == null ? "–" : nf(0).format(v),
  num: (v, d = 2) => v == null ? "–" : nf(d).format(v),
  pct: (v, d = 1) => v == null ? "–" : `${nf(d).format(v * 100)}%`,
  money: (v) => v == null ? "–" : nf(0).format(v),
  compact: (v) => v == null ? "–" : new Intl.NumberFormat("ro-RO", { notation: "compact", maximumFractionDigits: 1 }).format(v),
  date: (v) => v ? String(v).slice(0, 10) : "–",
};
export const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

export function h(html) { const t = document.createElement("template"); t.innerHTML = html.trim(); return t.content.firstElementChild; }
export function toast(msg) { const el = h(`<div class="toast">${esc(msg)}</div>`); document.body.append(el); setTimeout(() => el.remove(), 2600); }
export const loading = (msg = "Se incarca...") => `<div class="loading">${esc(msg)}</div>`;
export const errorBox = (e) => `<div class="error">${esc(e.message || e)}</div>`;

export function decisionPill(d) {
  if (!d) return "";
  const cls = d.startsWith("Aprobat") ? "ok" : d.startsWith("Examinare") ? "rev" : d === "Refuzat" ? "no" : "mute";
  return `<span class="pill ${cls}">${esc(d)}</span>`;
}
export const gradeChip = (g) => g ? `<span class="grade-chip g${esc(g)}">${esc(g)}</span>` : "–";

// rigla de risc A-G cu marcaj la PD dat (semnatura vizuala a platformei)
const BANDS = [0.01, 0.02, 0.04, 0.07, 0.12, 0.20, 1.0];
export function ruler(pd, grade) {
  let i = BANDS.findIndex((u) => pd <= u); if (i < 0) i = 6;
  const lo = i === 0 ? 0 : BANDS[i - 1], hi = BANDS[i] === 1 ? Math.max(0.4, pd) : BANDS[i];
  const pos = ((i + Math.min(1, (pd - lo) / (hi - lo))) / 7) * 100;
  const labels = "ABCDEFG".split("").map((g) => `<span class="${g === grade ? "on" : ""}">${g}</span>`).join("");
  return `<div class="ruler"><div class="ruler-bar">${"<span></span>".repeat(7)}</div>
    <div class="ruler-mark" style="left:calc(${pos.toFixed(2)}% - 1px)"></div><div class="ruler-labels">${labels}</div></div>`;
}

// tabel generic: cols = [{k, t, f?, r?}]
export function table(rows, cols, { onRow, empty = "Nu exista date.", bestKey } = {}) {
  if (!rows || !rows.length) return `<div class="empty">${esc(empty)}</div>`;
  const head = cols.map((c) => `<th class="${c.r ? "r" : ""}">${esc(c.t)}</th>`).join("");
  const body = rows.map((r, i) => `<tr data-i="${i}" class="${onRow ? "click" : ""} ${bestKey && r[bestKey] ? "best" : ""}">` +
    cols.map((c) => `<td class="${c.r ? "r" : ""}">${c.f ? c.f(r[c.k], r) : esc(r[c.k])}</td>`).join("") + "</tr>").join("");
  return `<div class="table-wrap"><table class="t"><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table></div>`;
}
export function bindRows(container, rows, onRow) {
  container.querySelectorAll("tr[data-i]").forEach((tr) => tr.addEventListener("click", () => onRow(rows[+tr.dataset.i])));
}

// ---------- grafice (ECharts), paleta din tokenii CSS
export const C = { ink: "#1c2622", ink3: "#5f6b64", rule: "rgba(28,38,34,0.10)", approve: "#008137", review: "#b26b00",
  decline: "#b42318", series: ["#008137", "#1c2622", "#b26b00", "#3d6fb6", "#8a5cb8", "#b42318", "#5e8f7a", "#c48b9f"] };
const charts = new Set();
export function chart(el, option) {
  if (!echarts.getInstanceByDom(el)) el.querySelectorAll(".empty").forEach((n) => n.remove());  // mesajul "fara date" anterior
  const c = echarts.init(el, null, { renderer: "canvas" });
  const nSeries = Array.isArray(option.series) ? option.series.length : 1;
  const legendOn = option.legend?.show !== false;
  if (!option.grid && legendOn && nSeries > 4) option = { ...option, grid: { left: 48, right: 16, top: 56, bottom: 32, containLabel: true } };
  c.setOption({
    textStyle: { fontFamily: "Golos, system-ui", color: C.ink }, color: C.series, animationDuration: 300,
    grid: { left: 48, right: 16, top: 28, bottom: 32, containLabel: true },
    tooltip: { trigger: "axis", backgroundColor: "#fff", borderColor: C.rule, textStyle: { color: C.ink, fontSize: 12 } },
    legend: { top: 0, icon: "roundRect", itemWidth: 10, itemHeight: 4, textStyle: { color: C.ink3, fontSize: 11 } },
    ...option,
  });
  charts.add(c);
  return c;
}
export function axis(type = "value", extra = {}) {
  return { type, axisLine: { lineStyle: { color: C.rule } }, axisTick: { show: false },
    splitLine: { lineStyle: { color: "rgba(28,38,34,0.06)" } }, axisLabel: { color: C.ink3, fontSize: 11 }, ...extra };
}
export function disposeCharts() { charts.forEach((c) => c.dispose()); charts.clear(); }
window.addEventListener("resize", () => charts.forEach((c) => c.resize()));

// Etichete pentru valorile categoriale si formatarea valorii unui factor din explicatia modelului.
export const VALUE_LABELS = {
  employment_type: { salariat: "Salariat", independent: "Independent", pensionar: "Pensionar", fara_loc_de_munca: "Fara loc de munca" },
  person_home_ownership: { RENT: "Chirie", OWN: "Proprietate", MORTGAGE: "Ipoteca", OTHER: "Alta" },
  loan_intent: { EDUCATION: "Studii", MEDICAL: "Medical", VENTURE: "Afacere", PERSONAL: "Personal", HOMEIMPROVEMENT: "Renovare", DEBTCONSOLIDATION: "Consolidare datorii" },
  cb_person_default_on_file: { N: "Nu", Y: "Da" },
  marital_status: { necasatorit: "Necasatorit(a)", casatorit: "Casatorit(a)", divortat: "Divortat(a)", vaduv: "Vaduv(a)" },
  locality_type: { urban: "Urban", rural: "Rural" }, channel: { filiala: "Filiala", online: "Online", partener: "Partener" },
  interest_type: { fix: "Fixa", flotant: "Flotanta" },
  prev_max_dpd_internal: { nou: "Client nou", 0: "0 zile", "1-30": "1-30 zile", "31-60": "31-60 zile", "60+": "peste 60 zile" },
  ext_max_dpd_12m: { 0: "0 zile", "1-30": "1-30 zile", "31-60": "31-60 zile", "60+": "peste 60 zile" },
};
export function factValue(i) {
  const v = i.value;
  if (v == null || (typeof v === "number" && Number.isNaN(v))) return "necunoscut";
  if (typeof v === "boolean") return v ? "Da" : "Nu";
  if (typeof v === "number") return i.feature === "dsti" ? fmt.pct(v, 1) : fmt.num(v, v % 1 ? 2 : 0);
  return VALUE_LABELS[i.feature]?.[v] ?? v;
}

export function qs(obj) {
  const p = new URLSearchParams();
  Object.entries(obj).forEach(([k, v]) => { if (v !== "" && v != null) p.set(k, v); });
  const s = p.toString(); return s ? `?${s}` : "";
}
