// Evaluarea unei cereri: formular (dosar) -> verdict, motive, modele, alternative, simulator.
import { api, axis, C, chart, decisionPill, esc, errorBox, fmt, gradeChip, h, loading, ruler, state, toast, factValue, VALUE_LABELS as L } from "../core.js";
import { openClient } from "./explore.js";
const SECTIONS = [
  ["Solicitantul", [
    ["person_age", "Varsta", "number"], ["person_income", "Venit anual declarat", "number"], ["income_confirmed", "Venit anual confirmat", "number"],
    ["employment_type", "Ocupare", "select"], ["person_emp_length", "Vechime in munca (ani)", "number"], ["marital_status", "Stare civila", "select"],
    ["dependents_under18", "Intretinuti sub 18 ani", "number"], ["dependents_over18", "Intretinuti peste 18 ani", "number"],
    ["person_home_ownership", "Locuinta", "select"], ["region", "Regiunea", "select"], ["locality_type", "Mediul", "select"],
  ]],
  ["Creditul solicitat", [
    ["product", "Produs", "select"], ["loan_intent", "Scopul", "select"], ["loan_amnt", "Suma", "number"],
    ["term_months", "Termen (luni)", "select"], ["currency", "Valuta", "select"], ["interest_type", "Tip dobanda", "select"],
    ["loan_int_rate", "Dobanda anuala %", "number"], ["loan_grade", "Clasa interna A-G", "select"], ["channel", "Canal", "select"],
    ["own_contribution_pct", "Aport propriu (0-1)", "number"],
  ]],
  ["Istoric si birou de credit", [
    ["cb_person_default_on_file", "Neplata istorica la birou", "select"], ["cb_person_cred_hist_length", "Istoric de credit (ani)", "number"],
    ["bureau_inquiries_6m", "Interogari birou 6 luni", "number"], ["bureau_active_loans", "Credite active externe", "number"],
    ["existing_debt_payment", "Plati lunare existente", "number"], ["ext_max_dpd_12m", "Intarziere maxima externa 12 luni", "select"],
    ["prev_max_dpd_internal", "Intarziere maxima la noi", "select"], ["prev_applications_internal", "Cereri anterioare la noi", "number"],
    ["refusals_12m", "Refuzuri 12 luni", "number"],
  ]],
];
// Model pe setul v2 (crs-v3) sau v3 (crs-v4): dosar partial. Campurile neobligatorii pot ramane „necunoscut”; datoriile externe sunt
// separate de ratele interne; gajul se descrie prin tip si valori, iar istoricul intern vine din codul fiscal.
const V2_SECTIONS = [
  ["Venitul si fidejusorul", [
    ["income_confirmation_method", "Metoda de confirmare a venitului", "select"], ["income_source_main", "Sursa principala de venit", "select"],
    ["income_sources_count", "Numarul surselor de venit", "number"], ["guarantor_income", "Venitul anual al fidejusorului", "number"],
  ]],
  ["Gajul propus", [
    ["collateral_type", "Tipul gajului", "select"], ["collateral_value_declared", "Valoarea declarata de client", "number"],
    ["collateral_value_appraised", "Valoarea din raportul de evaluare", "number"],
  ]],
  ["Istoricul intern la noi", [
    ["client_relationship", "Relatia cu institutia", "select"], ["internal_loans_count", "Credite anterioare la noi", "number"],
    ["internal_active_loans", "Credite active la noi", "number"], ["internal_balance", "Soldul curent la noi", "number"],
    ["internal_monthly_payment", "Rate lunare la noi", "number"], ["internal_ontime_share", "Luni platite la timp (0-1)", "number"],
    ["months_since_last_loan", "Luni de la ultimul credit", "number"],
  ]],
];
// listele care pastreaza valoarea institutiei (nu au optiunea „necunoscut”)
const NO_BLANK = new Set(["product", "term_months", "currency", "interest_type", "channel"]);
// dosar partial: seturile v2 (crs-v3) si v3 (crs-v4); "partial" vine de la API, feature_set ramane pentru compatibilitate
const isV2 = () => state.meta.partial ?? state.meta.feature_set === "v2";
function sections() {
  if (!isV2()) return SECTIONS;
  const base = SECTIONS.map(([t, fs]) => [t, fs.map((f) => f[0] === "existing_debt_payment" ? ["external_debt_payment", "Plati lunare la alti creditori", "number"] : f)]);
  return [...base, ...V2_SECTIONS];
}
const checks = () => isV2() ? [...CHECKS.filter(([k]) => k !== "has_collateral"), ["internal_ever_default", "Neplata anterioara la noi"]] : CHECKS;
const CHECKS = [
  ["has_collateral", "Gaj real"], ["has_guarantor", "Garant (fidejusiune)"], ["is_resident", "Rezident RM"],
  ["restructured_24m", "Restructurare in 24 luni"], ["ever_stage23", "Istoric Stage 2/3"], ["is_blacklisted", "Lista neagra"],
  ["flag_shared_phone", "Telefon comun cu alti clienti"], ["flag_shared_guarantor", "Garant comun"], ["flag_multi_approvals_3d", "Aprobari multiple in 3 zile"],
  ["flag_partner_complaints", "Partener cu reclamatii"], ["flag_holiday_application", "Depusa duminica"],
];
const EXPECT_CLS = { "Aprobat": "ok", "Aprobat conditionat": "rev", "Examinare manuala": "rev", "Refuzat": "no" };

function control([k, label, type], val) {
  const m = state.meta;
  const req = (m.required || []).includes(k);
  const lab = `<label for="f-${k}">${label}${req ? ' <span class="req" title="camp obligatoriu">*</span>' : ""}</label>`;
  if (type === "select") {
    const opts = (k === "term_months" ? m.product_terms[val.product || "Consum"] : m.categories[k]) || [];
    const blank = isV2() && !req && !NO_BLANK.has(k) ? '<option value="">— necunoscut —</option>' : "";
    return `<div class="field">${lab}<select id="f-${k}" name="${k}">${blank}${opts.map((o) =>
      `<option value="${esc(o)}">${esc((L[k] && L[k][o]) || o)}</option>`).join("")}</select></div>`;
  }
  return `<div class="field">${lab}<input id="f-${k}" name="${k}" type="number" step="any"${isV2() && !req ? ' placeholder="necunoscut"' : ""}></div>`;
}

function readForm(form) {
  const o = {};
  form.querySelectorAll("input[name], select[name]").forEach((el) => {
    // v2: o casuta nebifata inseamna „nesemnalat”; motorul o considera falsa, fara sa o trateze ca informatie data
    // rezidenta este o stare, nu un semnal: se trimite si nebifata (nerezident)
    if (el.type === "checkbox") { if (el.checked || !isV2() || el.name === "is_resident") o[el.name] = el.checked; }
    else if (el.value === "") o[el.name] = null;
    else o[el.name] = el.type === "number" || el.name === "term_months" ? Number(el.value) : el.value;
  });
  if (isV2() && o.guarantor_income != null) o.has_guarantor = true;
  return o;
}

function fillForm(form, values) {
  const v = { ...state.meta.defaults, ...values };
  // v2: datoriile la alti creditori = datoriile totale minus ratele interne (cererile istorice au doar totalul)
  if (isV2() && v.external_debt_payment == null && v.existing_debt_payment != null)
    v.external_debt_payment = Math.max(0, Number(v.existing_debt_payment) - Number(v.internal_monthly_payment || 0));
  const termSel = form.querySelector("[name=term_months]");
  termSel.innerHTML = state.meta.product_terms[v.product].map((t) => `<option value="${t}">${t}</option>`).join("");
  if (!state.meta.product_terms[v.product].includes(Number(v.term_months))) v.term_months = state.meta.product_terms[v.product][0];
  form.querySelectorAll("input[name], select[name]").forEach((el) => {
    const x = v[el.name];
    if (el.type === "checkbox") { el.checked = !!x; return; }
    el.value = x == null ? "" : x;
    // o lista nu ramane goala: lipsa istoricului intern inseamna client nou, altfel prima optiune valida
    if (el.tagName === "SELECT" && el.selectedIndex < 0 && !(isV2() && el.querySelector('option[value=""]'))) {
      el.value = el.name === "prev_max_dpd_internal" && [...el.options].some((o) => o.value === "nou") ? "nou" : el.options[0]?.value ?? "";
    }
  });
}

export async function render(main) {
  const scen = await api("/scenarios");
  const groups = Object.entries(EXPECT_CLS).map(([d]) => `<optgroup label="Decizie asteptata: ${d}">${scen.filter((s) => s.expected === d)
    .map((s) => `<option value="${esc(s.id)}">${esc(s.name)}</option>`).join("")}</optgroup>`).join("");
  main.append(h(`<div><div class="pagehead"><div><h1>Evaluare cerere</h1>
      <p>Reguli de eliminare, ansamblu de 5 modele, explicatia deciziei si alternative.</p></div>
      <div class="row"><label for="scen" class="muted" style="font-size:12px">Scenariu</label>
      <select class="input" id="scen" style="height:30px;max-width:300px">${groups}</select>
      <button class="btn small" id="rnd">Cerere reala aleatoare</button></div></div>
    <div class="scen-note" id="scen-note" hidden></div>
    <div class="grid g-dossier"><form class="sheet" id="dossier">
      <fieldset><legend>Clientul</legend><div class="client-row">
        <div class="field"><label for="f-client_id">Cod fiscal</label><input id="f-client_id" name="client_id" placeholder="ex.: C0001960" autocomplete="off" maxlength="20"></div>
        <button class="btn" type="button" id="cl-check">Verifica clientul</button>
        <button class="btn ghost" type="button" id="cl-hist" disabled>Istoria clientului</button></div>
        <div class="client-status" id="cl-status">Introduceti codul fiscal: platforma arata daca este client nou, fost client sau client activ si completeaza istoricul intern.</div></fieldset>
      ${isV2() ? '<p class="muted form-note">Campurile marcate cu * sunt obligatorii. Restul pot ramane „necunoscut”: decizia este atunci preliminara, iar platforma arata documentele care lipsesc.</p>' : ""}
      ${sections().map(([t, fs]) => `<fieldset><legend>${t}</legend><div class="fields">${fs.map((f) => control(f, state.meta.defaults)).join("")}</div></fieldset>`).join("")}
      <fieldset><legend>Garantii, istoric intern si verificari antifrauda</legend><div class="fields">
        ${checks().map(([k, l]) => `<label class="check"><input type="checkbox" name="${k}">${l}</label>`).join("")}</div></fieldset>
      <fieldset class="row"><button class="btn primary" type="submit">Evalueaza cererea</button>
        <button class="btn ghost" type="reset">Goleste</button><span class="spacer"></span>
        <span class="mono" style="color:var(--ink-3)" id="latency"></span></fieldset>
    </form><div class="stack" id="result"><div class="sheet"><div class="empty">Completati dosarul si apasati „Evalueaza cererea”.<br>
      Rezultatul apare aici: decizia, probabilitatea de neplata, clasa de risc si motivele.</div></div></div></div></div>`));
  const form = main.querySelector("#dossier");
  const note = main.querySelector("#scen-note");
  // --- clientul: statut dupa codul fiscal si completarea automata a istoricului intern
  const cidIn = form.querySelector("#f-client_id"), clStatus = main.querySelector("#cl-status"), clHist = main.querySelector("#cl-hist");
  const STATUS_CLS = { nou: "ok", cunoscut: "rev", fost: "ok", activ: "ok" };
  const STATUS_TXT = { nou: "Client nou", cunoscut: "Client cunoscut", fost: "Fost client", activ: "Client activ" };
  let lastChecked = "";
  // prefill=true: completeaza formularul din istoric; false: doar arata statutul (cerere istorica deja incarcata)
  const lookupClient = async (prefill, force) => {
    const cid = cidIn.value.trim().toUpperCase();
    if (!cid) { clStatus.innerHTML = '<span class="pill rev">Lipseste codul fiscal</span> Introduceti codul fiscal al clientului.'; return; }
    if (cid === lastChecked && !force) return;
    lastChecked = cid; cidIn.value = cid;
    clStatus.innerHTML = loading("Se verifica clientul...");
    try {
      const p = await api(`/clients/${encodeURIComponent(cid)}/profile`);
      if (cidIn.value.trim().toUpperCase() !== cid) return; // codul s-a schimbat intre timp
      if (prefill) fillForm(form, { ...readForm(form), ...p.prefill, client_id: cid });
      const s = p.summary;
      const risk = s && (s.credite_cu_neplata || s.intarziere_maxima_zile > 30);
      clStatus.innerHTML = `<span class="pill ${risk ? "no" : STATUS_CLS[p.status]}">${STATUS_TXT[p.status]}</span> ${esc(p.status_label)}` +
        (p.found ? `<div class="muted" style="margin-top:4px">${s.cereri} cereri (${s.refuzate} refuzate) · ${s.credite} credite, ${s.credite_active} active` +
          `${s.rate_lunare_active ? ` · rate active ${fmt.money(s.rate_lunare_active)}/luna` : ""} · intarziere maxima ${fmt.int(s.intarziere_maxima_zile)} zile` +
          `${s.ultima_cerere ? ` · ultima cerere ${esc(s.ultima_cerere)}` : ""}.${prefill ? " Varsta, situatia familiala, regiunea si istoricul intern au fost completate automat; verificati-le." : ""}</div>` : "");
      lastFound = p.found; clHist.disabled = !p.found; clStatus.classList.remove("stale");
    } catch (err) { clStatus.innerHTML = errorBox(err); clHist.disabled = true; lastChecked = ""; lastFound = false; }
  };
  let lastFound = false;
  // un singur apel pe cod: clic, Enter sau iesirea din camp nu repeta verificarea aceluiasi cod
  const checkClient = () => lookupClient(true, false);
  const showClientStatus = () => lookupClient(false, true);
  main.querySelector("#cl-check").addEventListener("click", checkClient);
  cidIn.addEventListener("change", checkClient);
  cidIn.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); checkClient(); } });
  // codul editat: statutul vechi se estompeaza si istoricul se dezactiveaza; revenirea la codul verificat le reactiveaza
  cidIn.addEventListener("input", () => {
    const same = cidIn.value.trim().toUpperCase() === lastChecked;
    clHist.disabled = !(same && lastFound);
    clStatus.classList.toggle("stale", !same && !!lastChecked);
  });
  clHist.addEventListener("click", () => openClient(cidIn.value.trim().toUpperCase()));
  const resetClient = () => { lastChecked = ""; lastFound = false; clHist.disabled = true; clStatus.classList.remove("stale");
    clStatus.textContent = "Introduceti codul fiscal: platforma arata daca este client nou, fost client sau client activ si completeaza istoricul intern."; };
  const loadScenario = (id) => {
    const s = scen.find((x) => x.id === id); if (!s) return;
    fillForm(form, s.application); resetClient();
    note.hidden = false;
    note.innerHTML = `<b>${esc(s.name)}.</b> ${esc(s.story)} <span class="pill ${EXPECT_CLS[s.expected]}">asteptat: ${esc(s.expected)}${s.knockout ? ` · ${esc(s.knockout)}` : ""}</span>`;
  };
  loadScenario(scen[0]?.id);
  main.querySelector("#scen").addEventListener("change", (e) => { loadScenario(e.target.value); main.querySelector("#result").innerHTML =
    '<div class="sheet"><div class="empty">Scenariu incarcat. Apasati „Evalueaza cererea”.</div></div>'; });
  form.querySelector("[name=product]").addEventListener("change", (e) => fillForm(form, { ...readForm(form), product: e.target.value }));
  form.addEventListener("reset", (e) => { e.preventDefault(); fillForm(form, {}); resetClient(); note.hidden = true; });
  main.querySelector("#rnd").addEventListener("click", async () => {
    const y = 2021 + Math.floor(Math.random() * 5), m = 1 + Math.floor(Math.random() * 12);
    const d = `${y}-${String(m).padStart(2, "0")}-01`;
    const rows = await api(`/search?date_from=${d}&limit=50`);
    const pick = rows[Math.floor(Math.random() * rows.length)];
    const full = await api(`/applications/${pick.application_id}`);
    fillForm(form, { ...full.application, client_id: full.application.client_id || pick.client_id || "" }); resetClient();
    note.hidden = false;
    note.innerHTML = `<b>Cerere reala din setul de date: <span class="mono">${esc(pick.application_id)}</span>.</b> Decizia istorica: ${decisionPill(pick.decision)}`;
    // statutul clientului se arata fara a rescrie campurile cererii istorice
    if (cidIn.value) showClientStatus(cidIn.value.trim().toUpperCase());
  });
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const res = main.querySelector("#result");
    const appIn = readForm(form);
    // v2: campurile obligatorii se verifica inainte de trimitere; cele lipsa se marcheaza in formular
    form.querySelectorAll(".field.missing").forEach((f) => f.classList.remove("missing"));
    const lipsa = isV2() ? (state.meta.required || []).filter((k) => appIn[k] == null || Number.isNaN(appIn[k])) : [];
    if (lipsa.length) {
      const labels = lipsa.map((k) => {
        form.querySelector(`[name=${k}]`)?.closest(".field")?.classList.add("missing");
        return form.querySelector(`label[for=f-${k}]`)?.childNodes[0]?.textContent.trim() || k;
      });
      form.querySelector(`[name=${lipsa[0]}]`)?.focus();
      res.innerHTML = `<div class="sheet"><div class="error">Completati campurile obligatorii: ${esc(labels.join(", "))}.</div></div>`;
      return;
    }
    res.innerHTML = `<div class="sheet">${loading("Se evalueaza cererea...")}</div>`;
    try {
      // codul fiscal devine referinta deciziei in jurnalul de audit
      const r = await api("/score", { method: "POST", body: { application: appIn, reference: appIn.client_id || null, explain_text: true } });
      main.querySelector("#latency").textContent = `${r.latency_ms} ms · decizia #${r.decision_id}`;
      showResult(res, r, form);
    } catch (err) { res.innerHTML = errorBox(err); }
  });
}

function stampClass(d) { return d === "Aprobat" ? "ok" : d === "Refuzat" ? "no" : "rev"; }

function verdictHtml(r) {
  const stampText = r.decision === "Examinare manuala" ? "Examinare<br>manuala" : r.decision === "Aprobat conditionat" ? "Aprobat<br>conditionat" : r.decision;
  const d = r.derived;
  return `<div class="verdict"><div class="stamp ${stampClass(r.decision)} enter"><div><b>${stampText}</b><small>Scor ${r.score}</small></div></div>
    <div><div class="pd-hero">${fmt.num(r.pd * 100, 2)}<small>% probabilitate de neplata</small></div>
    <div class="meta-line">Clasa ${gradeChip(r.grade)} · prag aprobare <b>${fmt.pct(r.thresholds.approve_below, 2)}</b> · examinare pana la <b>${fmt.pct(r.thresholds.refer_below, 2)}</b></div>
    ${ruler(r.pd, r.grade)}</div></div>
    <dl class="kv" style="padding:0 18px 16px">
      <dt>Dobanda recomandata (risc)</dt><dd>${fmt.num(r.pricing.recommended_rate)}%</dd>
      <dt>Pierdere asteptata</dt><dd>${fmt.money(r.pricing.expected_loss)}</dd>
      <dt>Profit asteptat 12 luni</dt><dd>${fmt.money(r.pricing.expected_profit_12m)}</dd>
      <dt>Rata lunara / DSTI${d.dsti_basis === "declarat" ? " (pe venitul declarat)" : ""}</dt><dd>${fmt.money(d.monthly_payment)} / ${fmt.pct(d.dsti)}</dd>
      ${d.ltv_appraised != null ? `<dt>LTV evaluat / acoperire cu gaj</dt><dd>${fmt.pct(d.ltv_appraised)} / ${fmt.pct(d.collateral_coverage)}</dd>` : ""}
      ${d.dossier_completeness != null ? `<dt>Completitudinea dosarului</dt><dd>${fmt.pct(d.dossier_completeness, 0)}</dd>` : ""}
      <dt>Suma maxima aprobabila</dt><dd>${r.alternatives?.max_approvable_amount ? fmt.money(r.alternatives.max_approvable_amount) : "–"}</dd>
    </dl>`;
}

function reasonsHtml(r) {
  const max = Math.max(0.01, ...r.reasons.all.map((i) => Math.abs(i.impact)));
  const li = (i, dir) => `<li><div>${esc(i.label)} <div class="val">${esc(factValue(i))}</div></div>
    <div class="bar ${dir}"><i style="width:${(Math.abs(i.impact) / max * 100).toFixed(1)}%"></i></div><div class="imp ${dir}">${i.impact > 0 ? "+" : ""}${fmt.num(i.impact, 2)}</div></li>`;
  return `<div class="sheet"><div class="sheet-head"><h2>Motivele deciziei</h2><span class="hint">contributii SHAP la log-sansa ansamblului</span></div>
    <ul class="reasons">${r.reasons.increase.map((i) => li(i, "up")).join("")}${r.reasons.decrease.map((i) => li(i, "down")).join("")}</ul></div>`;
}

function showResult(box, r, form) {
  const kos = r.knockouts.map((k) => `<div class="${k.failed ? "fail" : ""}"><i></i>${esc(k.rule)}</div>`).join("");
  const alts = r.alternatives.counterfactuals;
  box.innerHTML = "";
  box.append(h(`<div class="sheet">${verdictHtml(r)}</div>`));
  if (r.missing_documents?.length) box.append(h(`<div class="sheet docs-needed"><div class="sheet-head"><h2>${r.decision === "Aprobat conditionat" ? "Aprobat conditionat: necesita documente" : "Documente de cerut"}</h2>
    <span class="hint">${r.decision === "Aprobat conditionat" ? "creditul se acorda dupa primirea lor" : "pentru examinarea manuala"}</span></div>
    <table class="t"><thead><tr><th>Document</th><th>Conditia de acordare</th></tr></thead><tbody>${r.missing_documents.map((x) =>
      `<tr><td>${esc(x.document)}</td><td>${esc(x.condition)}</td></tr>`).join("")}</tbody></table>
    ${r.conditions?.note ? `<div class="sheet-pad muted">${esc(r.conditions.note)}</div>` : ""}</div>`));
  if (r.assumptions?.length || r.preliminary) box.append(h(`<div class="sheet"><div class="sheet-head"><h2>Presupunerile evaluarii</h2>
    <span class="hint">${r.preliminary ? "evaluare preliminara: dosar incomplet" : "dosar complet"}</span></div>
    <ul class="sheet-pad plain">${(r.assumptions || []).map((x) => `<li>${esc(x)}</li>`).join("")}
    ${r.input && r.input.bureau_report_available === false ? "<li>Raportul de la biroul de credit lipseste: istoricul extern este necunoscut.</li>" : ""}</ul></div>`));
  if (r.explanation) box.append(h(`<div class="sheet"><div class="sheet-head"><h2>Explicatia pentru client</h2>
    <span class="hint">${r.explanation.mode === "llm" ? `redactata local (${esc(r.explanation.model)}) · de verificat inainte de trimitere` : "sablon (modelul AI local nu ruleaza)"}</span></div>
    <div class="sheet-pad prose">${esc(r.explanation.text)}
    ${r.explanation.facts_template ? `<details style="margin-top:8px"><summary style="font-size:12px;color:var(--ink-3);cursor:pointer">Factorii exacti calculati de model</summary><div style="margin-top:6px">${esc(r.explanation.facts_template)}</div></details>` : ""}</div></div>`));
  box.append(h(`<div class="sheet"><div class="sheet-head"><h2>Reguli de eliminare</h2><span class="hint">${r.knockout_failed ? "cel putin o regula incalcata" : "toate respectate"}</span></div><div class="ko">${kos}</div></div>`));
  box.append(h(reasonsHtml(r)));
  box.append(h(`<div class="sheet"><div class="sheet-head"><h2>Opinia fiecarui model</h2><span class="hint">ansamblul combina modelele prin stacking</span></div><div class="chart short" id="comp"></div></div>`));
  box.append(h(`<div class="sheet"><div class="sheet-head"><h2>Ce ar schimba decizia</h2><span class="hint">alternative calculate cu acelasi ansamblu</span></div>
    ${alts.length ? `<table class="t"><thead><tr><th>Modificare</th><th class="r">PD</th><th>Decizie</th></tr></thead><tbody>${alts.map((a) =>
      `<tr><td class="wrap">${esc(a.change)}</td><td class="r">${fmt.pct(a.pd, 2)}</td><td>${decisionPill(a.decision)}</td></tr>`).join("")}</tbody></table>` : '<div class="empty">Nicio alternativa relevanta.</div>'}</div>`));
  box.append(simulator(r, form));
  const names = { scorecard: "Scorecard", lightgbm: "LightGBM", xgboost: "XGBoost", catboost: "CatBoost", mlp: "Retea neuronala" };
  const keys = Object.keys(r.components);
  chart(box.querySelector("#comp"), {
    grid: { left: 150, right: 56, top: 10, bottom: 24 }, legend: { show: false },
    xAxis: axis("value", { axisLabel: { formatter: (v) => `${(v * 100).toFixed(v < 0.05 ? 1 : 0)}%`, color: C.ink3, fontSize: 11 } }),
    yAxis: axis("category", { data: [...keys.map((k) => `${names[k]} (w=${fmt.num(r.weights[k], 2)})`), "Ansamblu"], inverse: true }),
    series: [{ type: "bar", barWidth: 12, data: [...keys.map((k) => r.components[k]), r.pd].map((v, i) =>
      ({ value: v, itemStyle: { color: i === keys.length ? C.ink : "#9fb3a8", borderRadius: 2 } })),
      label: { show: true, position: "right", formatter: (p) => `${(p.value * 100).toFixed(2)}%`, fontSize: 11, color: C.ink3 },
      markLine: { symbol: "none", lineStyle: { color: C.approve, type: "dashed" }, label: { show: false }, data: [{ xAxis: r.thresholds.approve_below }] } }],
  });
}

function simulator(r, form) {
  const a = r.input;
  // glisorul de termen merge doar prin termenele oferite pentru produs (pozitia = indicele termenului)
  const terms = state.meta.product_terms[a.product] || [a.term_months];
  const tIdx = Math.max(0, terms.indexOf(Number(a.term_months)));
  const el = h(`<div class="sheet"><div class="sheet-head"><h2>Simulator „ce-ar fi daca”</h2><span class="hint" id="sim-out">miscati glisoarele</span></div>
    <div class="sheet-pad sim">
      <label>Suma <input type="range" name="loan_amnt" min="${Math.round(a.loan_amnt * 0.2)}" max="${Math.round(a.loan_amnt * 2)}" step="50" value="${a.loan_amnt}"></label><output></output>
      <label>Termen (luni) <input type="range" name="term_months" data-terms="${terms.join(",")}" min="0" max="${terms.length - 1}" step="1" value="${tIdx}"></label><output></output>
      <label>Venit confirmat <input type="range" name="income_confirmed" min="${Math.round(a.person_income * 0.3)}" max="${Math.round(a.person_income)}" step="500" value="${a.income_confirmed ?? a.person_income}"></label><output></output>
      <label class="check"><input type="checkbox" name="has_collateral" ${a.has_collateral ? "checked" : ""}>Gaj real</label><span></span>
      <label class="check"><input type="checkbox" name="has_guarantor" ${a.has_guarantor ? "checked" : ""}>Garant</label><span></span>
    </div></div>`);
  let timer;
  const out = el.querySelector("#sim-out");
  const val = (i) => i.dataset.terms ? Number(i.dataset.terms.split(",")[+i.value]) : Number(i.value);
  const sync = () => el.querySelectorAll("input[type=range]").forEach((i) => { i.closest("label").nextElementSibling.textContent = fmt.int(val(i)); });
  sync();
  const touched = new Set();
  el.addEventListener("input", (e) => {
    touched.add(e.target.name);
    sync(); clearTimeout(timer);
    timer = setTimeout(async () => {
      const ch = {};
      el.querySelectorAll("input").forEach((i) => { if (touched.has(i.name)) ch[i.name] = i.type === "checkbox" ? i.checked : val(i); });
      if (ch.income_confirmed != null && a.income_verified === false) { ch.income_verified = true; ch.income_confirmation_method = "adeverinta"; }
      if (ch.has_collateral === false) Object.assign(ch, { collateral_type: "fara", collateral_value_declared: null, collateral_value_appraised: null, collateral_appraised: null });
      if (ch.has_guarantor === false) ch.guarantor_income = null;
      try {
        const s = await api("/whatif", { method: "POST", body: { application: { ...a, ...ch } } });
        out.innerHTML = `PD <b class="num">${fmt.pct(s.pd, 2)}</b> · ${gradeChip(s.grade)} · ${decisionPill(s.decision)}`;
      } catch (e) { out.textContent = e.message; }
    }, 180);
  });
  return el;
}
