// Carcasa aplicatiei: autentificare, navigare, rutare pe hash.
import { api, disposeCharts, esc, h, logout, state, errorBox, toast } from "./core.js";
import * as evaluate from "./pages/evaluate.js";
import * as portfolio from "./pages/portfolio.js";
import * as explore from "./pages/explore.js";
import * as models from "./pages/models.js";
import * as risk from "./pages/risk.js";
import * as ops from "./pages/ops.js";
import * as team from "./pages/team.js";
import * as forecast from "./pages/forecast.js";

const allowed = (r) => !r.roles || r.roles.includes(state.user?.role);

const ROUTES = [
  { group: "Decizie" },
  { path: "evaluare", label: "Evaluare cerere", page: evaluate.render },
  { path: "lot", label: "Evaluare in lot", page: ops.batch },
  { path: "examinare", label: "Coada manuala", page: ops.review, badge: "pending" },
  { group: "Portofoliu" },
  { path: "portofoliu", label: "Dashboard", page: portfolio.render },
  { path: "prognoza", label: "Prognoza portofoliu", page: forecast.render },
  { path: "cautare", label: "Cautare si client 360", page: explore.render },
  { path: "asistent", label: "Asistent AI", page: ops.assistant },
  { group: "Risc si modele" },
  { path: "modele", label: "Laborator modele", page: models.render },
  { path: "monitorizare", label: "Monitorizare si stres", page: risk.monitoring },
  { path: "antifrauda", label: "Antifrauda", page: risk.fraud },
  { path: "reject", label: "Reject inference", page: models.rejectInference },
  { group: "Control" },
  { path: "analisti", label: "Performanta analistilor", page: team.render, roles: ["admin", "analist"] },
  { path: "audit", label: "Jurnal de audit", page: ops.audit },
  { path: "admin", label: "Administrare", page: ops.admin },
];

function loginView() {
  const el = h(`<div class="login"><form class="sheet" autocomplete="on">
    <div class="brand" style="padding:0"><div class="brand-mark"><i></i></div><div><b>Credit Risk Studio</b><small>evaluarea riscului de credit</small></div></div>
    <h1>Autentificare</h1><p>Platforma pentru ofiteri de credit si analisti de risc.</p>
    <div class="stack">
      <div class="field"><label for="u">Utilizator</label><input id="u" name="username" autocomplete="username" required></div>
      <div class="field"><label for="p">Parola</label><input id="p" name="password" type="password" autocomplete="current-password" required></div>
      <div id="err"></div>
      <button class="btn primary" type="submit">Intra in platforma</button>
    </div></form></div>`);
  el.querySelector("form").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const f = new FormData(ev.target);
    try {
      const s = await api("/auth/login", { method: "POST", body: { username: f.get("username"), password: f.get("password") } });
      localStorage.setItem("crs_token", s.token); state.token = s.token; location.hash = "#/evaluare"; boot();
    } catch (e) { el.querySelector("#err").innerHTML = errorBox(e); }
  });
  return el;
}

function shell() {
  const nav = ROUTES.filter(allowed).map((r) => r.group ? `<div class="nav-group">${r.group}</div>` :
    `<a href="#/${r.path}" data-path="${r.path}">${r.label}${r.badge ? `<span class="badge" id="badge-${r.badge}" hidden></span>` : ""}</a>`).join("");
  return h(`<div class="shell">
    <aside class="side"><div class="brand"><div class="brand-mark"><i></i></div><div><b>Credit Risk Studio</b><small>model ${esc(state.meta.model_version)}</small></div></div>
      <nav class="nav">${nav}</nav>
      <div class="side-foot"><b>${esc(state.user.username)}</b> · ${esc(state.user.role)}<br><a href="#" id="logout">Iesire</a></div></aside>
    <main class="main" id="main"></main></div>`);
}

async function route() {
  const path = (location.hash.replace("#/", "") || "evaluare").split("?")[0];
  const exists = ROUTES.find((x) => x.path === path);
  const r = ROUTES.find((x) => x.path === path && allowed(x)) || ROUTES[1];
  if (exists && !allowed(exists)) toast(`Pagina „${exists.label}” nu este disponibila pentru rolul ${state.user.role}`);
  document.querySelectorAll(".nav a").forEach((a) => a.classList.toggle("on", a.dataset.path === r.path));
  // pe telefon meniul e un sir orizontal: pagina activa ramane vizibila
  if (matchMedia("(max-width: 760px)").matches) document.querySelector(".nav a.on")?.scrollIntoView({ block: "nearest", inline: "center" });
  disposeCharts();
  // Fiecare navigare primeste un container nou: o randare asincrona intarziata a paginii
  // anterioare scrie intr-un nod detasat si nu mai poate aparea pe pagina curenta.
  const view = document.createElement("div");
  view.className = "view";
  document.getElementById("main").replaceChildren(view);
  try { await r.page(view); } catch (e) { if (view.isConnected) view.innerHTML = errorBox(e); }
  refreshBadge();
}

window.addEventListener("crs:queue", () => refreshBadge());   // emis dupa o decizie in coada manuala
async function refreshBadge() {
  try {
    const a = await api("/audit?limit=1");
    const b = document.getElementById("badge-pending");
    if (b) { b.textContent = a.stats.pending_reviews; b.hidden = !a.stats.pending_reviews; }
  } catch {}
}

async function boot() {
  const app = document.getElementById("app");
  if (!state.token) { app.replaceChildren(loginView()); return; }
  try { state.meta = await api("/meta"); state.user = state.meta.user; }
  catch { app.replaceChildren(loginView()); return; }
  app.replaceChildren(shell());
  document.getElementById("logout").addEventListener("click", (e) => { e.preventDefault(); logout(); });
  window.onhashchange = route;
  if (!location.hash || location.hash === "#/login") location.hash = "#/evaluare"; else route();
}
boot();
