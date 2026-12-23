# Raport QA - controalele interfetei Credit Risk Studio

Data rularii: 2026-12-22. Testele au fost executate automat in Chromium (Playwright 1.66) de scriptul `C:\Users\sontu\AppData\Local\Temp\claude\s\575431628970\scratchpad\qa_buttons\run_qa.py`, pe un server propriu pornit pe 127.0.0.1:8011 cu baza de date de lucru `qa_buttons.db` (fisierul real `artifacts/app.db` nu a fost atins). Au fost folositi utilizatorii demo admin, analist si ofiter, plus doi utilizatori de test creati doar in baza de lucru (qa_lock pentru blocarea la parola gresita si qa_pw pentru schimbarea reusita a parolei). Modelul local Ollama a raspuns, deci asistentul si explicatiile au fost testate in modul LLM.

Pentru fiecare control s-a verificat efectul vizibil, absenta erorilor JS si a mesajelor de eroare din consola, raspunsurile HTTP (niciun 5xx; 4xx doar unde este asteptat, cu mesaj in romana), starile dezactivate, tastele Enter si Escape si pozitia controalelor la 1440x900 si 390x844 (caseta in latimea ecranului si `elementFromPoint` la centru = controlul).

## Rezumat

- Total teste: **284**; PASS: **274**; FAIL: **10**.
- FAIL pe severitate: critic 0, major 2, minor 7, cosmetic 1.
- Nicio eroare JavaScript necapturata, nicio eroare in consola si niciun raspuns 5xx in toata rularea.
- Server: PID 199988 oprit; port 8011 asculta: False.

Concluzie: functiile critice trec (autentificare si blocare dupa 5 incercari, sectiunea Clientul, evaluarea, lotul, principiul celor patru ochi, revocarea cheilor, schimbarea parolei, sertarul client 360, rutele interzise, iesirea cu invalidarea sesiunii pe server). Defectele gasite sunt de logica secundara a interfetei (simulatorul de termen, starea butonului „Istoria clientului”, cereri duplicate), de claritate a mesajelor si de asezare pe telefon.

## Defecte (FAIL) - reproducere si cauza

### T054 - evaluare / #cl-check cereri duplicate (minor)

- Rol: ofiter. Pas: Tastare cod C0000002 si click direct pe 'Verifica clientul'
- Asteptat: O singura cerere de profil
- Obtinut: 2 cereri /profile pentru un singur click (tastare + click)
- Reproducere: 1. Evaluare cerere. 2. Tastati C0000002 in „Cod fiscal”. 3. Click direct pe „Verifica clientul”.
- Cauza probabila: Clicul pe buton scoate focusul din camp, deci se declanseaza intai evenimentul `change` (checkClient, fara fortare) si apoi clicul (lookupClient fortat): doua cereri GET /clients/{id}/profile si doua completari ale formularului.
- Sursa: `web/js/pages/evaluate.js:122-123`
- Eroare in consola: niciuna (fara raspunsuri 4xx/5xx).
- Captura: `C:\Users\sontu\AppData\Local\Temp\claude\s\575431628970\scratchpad\qa_buttons\shots\T054_evaluare__cl-check_cereri_duplicate.png`

### T058 - evaluare / revenire la acelasi cod + Enter (minor)

- Rol: ofiter. Pas: Se sterge caracterul adaugat (codul redevine cel verificat) si se apasa Enter
- Asteptat: Istoria se reactiveaza (clientul este tot cel verificat)
- Obtinut: cod revenit la C0000001, Enter apasat -> istoria disabled=True
- Reproducere: 1. Verificati C0000001 (Client activ, istoria activa). 2. Adaugati un caracter (istoria se dezactiveaza). 3. Stergeti caracterul si apasati Enter.
- Cauza probabila: Handlerul `input` doar dezactiveaza butonul; la Enter, `checkClient` iese imediat pentru ca `cid === lastChecked` si nu fortare, deci butonul ramane dezactivat desi clientul afisat este cel verificat. In plus, statutul vechi „Client activ” ramane afisat cat timp codul este editat.
- Sursa: `web/js/pages/evaluate.js:104 si :125`
- Eroare in consola: niciuna (fara raspunsuri 4xx/5xx).
- Captura: `C:\Users\sontu\AppData\Local\Temp\claude\s\575431628970\scratchpad\qa_buttons\shots\T058_evaluare_revenire_la_acelasi_cod_Enter.png`

### T070 - evaluare / simulator glisor term_months (major)

- Rol: ofiter. Pas: Glisorul term_months mutat la minim
- Asteptat: Rezultatul what-if se recalculeaza fara erori
- Obtinut: 'PD 9,36% · E · Refuzat' -> 'Termen: 3 luni nu este oferit pentru produsul Consum; termene permise: 12, 18, 24, 36, 48' | HTTP 422 POST /api/v1/whatif
- Reproducere: 1. Evaluati o cerere de Consum. 2. In „Simulator ce-ar fi daca” mutati glisorul Termen la 3 luni.
- Cauza probabila: Glisorul are min=3, max=84, pas 3 pentru orice produs, nu termenele produsului (meta.product_terms). Serverul raspunde 422 si simulatorul afiseaza „Termen: 3 luni nu este oferit...” in loc de PD; orice mutare ulterioara a altor glisoare ramane blocata pe aceeasi eroare pana se revine la un termen valid.
- Sursa: `web/js/pages/evaluate.js:225`
- Eroare in consola: niciuna (raspunsuri HTTP: 422 POST /api/v1/whatif).
- Captura: `C:\Users\sontu\AppData\Local\Temp\claude\s\575431628970\scratchpad\qa_buttons\shots\T070_evaluare_simulator_glisor_term_months.png`

### T071 - evaluare / simulator glisor termen: valori (major)

- Rol: ofiter. Pas: Compararea pasilor glisorului Termen cu termenele produsului
- Asteptat: Glisorul ofera doar termenele valabile pentru produs
- Obtinut: produs Consum: glisorul permite 28 valori (3..84 pas 3), dintre care 23 nu sunt termene oferite (permise: [12, 18, 24, 36, 48])
- Reproducere: Ca mai sus: comparati pasii glisorului Termen cu termenele produsului.
- Cauza probabila: Pentru Consum doar 5 din 28 de pozitii ale glisorului sunt termene valide.
- Sursa: `web/js/pages/evaluate.js:225`
- Eroare in consola: niciuna (fara raspunsuri 4xx/5xx).
- Captura: `C:\Users\sontu\AppData\Local\Temp\claude\s\575431628970\scratchpad\qa_buttons\shots\T071_evaluare_simulator_glisor_termen_valori.png`

### T079 - lot / indiciu fisier lipsa (cosmetic)

- Rol: analist. Pas: Dupa click fara fisier: exista un mesaj vizibil?
- Asteptat: Utilizatorul vede clar ca trebuie ales un fisier
- Obtinut: input fisier 1x1 opacitate 0 (bula de validare nativa ancorata pe un element invizibil)
- Reproducere: 1. Evaluare in lot. 2. Click „Scoreaza lotul” fara fisier.
- Cauza probabila: Input-ul de fisier este redus la 1x1 px cu opacitate 0; bula nativa de validare („Selectati un fisier”) se ancoreaza pe un punct invizibil sau nu apare deloc. Utilizatorul nu primeste un mesaj clar in zona de incarcare.
- Sursa: `web/css/app.css:276; web/js/pages/ops.js:12-14`
- Eroare in consola: niciuna (fara raspunsuri 4xx/5xx).
- Captura: `C:\Users\sontu\AppData\Local\Temp\claude\s\575431628970\scratchpad\qa_buttons\shots\T079_lot_indiciu_fisier_lipsa.png`

### T107 - audit / link client (minor)

- Rol: admin. Pas: Cauta legatura spre clientul deciziei (referinta = cod fiscal)
- Asteptat: Referinta/cod client vizibil si clicabil spre client 360
- Obtinut: tabelul jurnalului nu are coloana de referinta/cod client si niciun link spre client 360
- Reproducere: 1. Evaluati o cerere cu cod fiscal. 2. Jurnal de audit.
- Cauza probabila: Tabelul jurnalului nu afiseaza `application_ref` (codul fiscal salvat ca referinta) si nu ofera legatura spre client 360; ofiterul trebuie sa deschida JSON-ul deciziei pentru a afla clientul.
- Sursa: `web/js/pages/ops.js:155-157`
- Eroare in consola: niciuna (fara raspunsuri 4xx/5xx).
- Captura: `C:\Users\sontu\AppData\Local\Temp\claude\s\575431628970\scratchpad\qa_buttons\shots\T107_audit_link_client.png`

### T122 - cautare / camp ID (cu data implicita) (minor)

- Rol: analist. Pas: ID C0000001 (client cu cereri inainte de 2025), tasta Enter, fara a schimba data
- Asteptat: Clientul este gasit sau un mesaj explica faptul ca filtrul de data exclude rezultatele
- Obtinut: 0 randuri; mesaj afisat: 'maxim 200) · clic pentru dosarul clientului
Niciun rezultat.' (filtrul implicit 'De la 2025-01-01' ramane activ)
- Reproducere: 1. Cautare si client 360. 2. Tastati C0000001 in ID si apasati Enter, fara a modifica „De la”.
- Cauza probabila: Filtrul implicit „De la 2025-01-01” ramane aplicat si la cautarea dupa ID; clientul are cereri doar inainte de 2025, deci rezultatul este „Niciun rezultat.” fara nicio explicatie.
- Sursa: `web/js/pages/explore.js:15 (valoarea implicita) si :22`
- Eroare in consola: niciuna (fara raspunsuri 4xx/5xx).
- Captura: `C:\Users\sontu\AppData\Local\Temp\claude\s\575431628970\scratchpad\qa_buttons\shots\T122_cautare_camp_ID_cu_data_implicita_.png`

### T129 - cautare / PD min > PD max (minor)

- Rol: analist. Pas: PD min 0.5 > PD max 0.1, Cauta
- Asteptat: Mesaj ca intervalul este inversat (nu doar 'Niciun rezultat')
- Obtinut: afisat: 'ezultate
0 randuri (maxim 200) · clic pentru dosarul clientului
Niciun rezultat.'
- Reproducere: 1. Cautare. 2. PD minim 0.5, PD maxim 0.1. 3. Cauta.
- Cauza probabila: Nu exista validare a intervalului nici in interfata, nici in API; se afiseaza doar „Niciun rezultat.”.
- Sursa: `web/js/pages/explore.js:19-22; src/crs/api.py:339-342`
- Eroare in consola: niciuna (fara raspunsuri 4xx/5xx).
- Captura: `C:\Users\sontu\AppData\Local\Temp\claude\s\575431628970\scratchpad\qa_buttons\shots\T129_cautare_PD_min_PD_max.png`

### T244 - lot / layout pagina fara scroll orizontal (minor)

- Rol: admin@390x844. Pas: Viewport 390x844
- Asteptat: Pagina nu depaseste latimea ecranului
- Obtinut: latime document 514 px vs viewport 390 px
- Reproducere: 1. Viewport 390x844. 2. Pagina indicata, dupa incarcarea datelor (la lot: dupa scorarea unui fisier).
- Cauza probabila: Lot: randul cu butoanele de filtru (`.seg` inline-flex, nu se infasoara) si linkul „Descarca CSV complet” din antetul tabelului ajunge la ~500 px. Laborator modele: tabelele din fisa modelului (md()) nu sunt intr-un `.table-wrap`.
- Sursa: `web/js/pages/ops.js:54-55; web/js/pages/models.js:12-13`
- Eroare in consola: niciuna (fara raspunsuri 4xx/5xx).
- Captura: `C:\Users\sontu\AppData\Local\Temp\claude\s\575431628970\scratchpad\qa_buttons\shots\T244_lot_layout_pagina_fara_scroll_orizontal.png`

### T268 - modele / layout pagina fara scroll orizontal (minor)

- Rol: admin@390x844. Pas: Viewport 390x844
- Asteptat: Pagina nu depaseste latimea ecranului
- Obtinut: latime document 419 px vs viewport 390 px
- Reproducere: 1. Viewport 390x844. 2. Pagina indicata, dupa incarcarea datelor (la lot: dupa scorarea unui fisier).
- Cauza probabila: Lot: randul cu butoanele de filtru (`.seg` inline-flex, nu se infasoara) si linkul „Descarca CSV complet” din antetul tabelului ajunge la ~500 px. Laborator modele: tabelele din fisa modelului (md()) nu sunt intr-un `.table-wrap`.
- Sursa: `web/js/pages/ops.js:54-55; web/js/pages/models.js:12-13`
- Eroare in consola: niciuna (fara raspunsuri 4xx/5xx).
- Captura: `C:\Users\sontu\AppData\Local\Temp\claude\s\575431628970\scratchpad\qa_buttons\shots\T268_modele_layout_pagina_fara_scroll_orizontal.png`

## Observatii de design si UX (nu sunt contorizate ca teste)

Capturile sunt in `C:\Users\sontu\AppData\Local\Temp\claude\s\575431628970\scratchpad\qa_buttons\design\`.

| # | Observatie | Sursa probabila | Captura |
|---|---|---|---|
| D01 | Antetul tabelului din lot foloseste numele tehnice ale coloanelor (REFERENCE, PRODUCT, LOAN_AMNT, TERM_MONTHS, PERSON_INCOME) in engleza, in timp ce restul interfetei este in romana. | `web/js/pages/ops.js:72` | design/lot_1440.png, design/lot_390.png |
| D02 | In tabelul lotului, coloana „Eroare” are `white-space: normal` intr-o coloana ingusta: pe telefon randurile cu eroare devin foarte inalte (zeci de linii), tabelul este greu de citit. | `web/js/pages/ops.js:75` | design/lot_390.png |
| D03 | Butonul-link „Descarca CSV complet” (a.btn.primary) are textul subliniat, spre deosebire de toate celelalte butoane; regula globala `a { text-underline-offset }` nu este anulata pentru `.btn`. | `web/css/app.css:43` | design/lot_390.png |
| D04 | Pe 390 px, butoanele de filtru ale lotului ies din card si etichetele se rup pe doua-trei randuri („Examinare / manuala / (1)”). | `web/js/pages/ops.js:54` | design/lot_390.png, shots (layout lot 390) |
| D05 | Zona de incarcare a lotului pe telefon este o caseta mica centrata, nu ocupa latimea cardului; tinta de atingere este mica fata de importanta actiunii. | `web/css/app.css:275-282` | design/lot_390.png |
| D06 | In randul „Clientul”, „Verifica clientul” este buton cu contur, iar „Istoria clientului” este `ghost` fara contur: activ arata ca un simplu text, dezactivat abia se distinge. Doua actiuni pereche cu stiluri diferite. | `web/js/pages/evaluate.js:82-83` | design/evaluare_1440.png |
| D07 | Interfata este scrisa fara diacritice („Evalueaza”, „Goleste”, „Iesire”), dar explicatia generata de model foloseste diacritice („dumneavoastră”, „întreținere”): textul aceleiasi pagini arata inconsecvent. | `web/js/pages/*.js; src/crs/assistant.py` | design/evaluare_1440.png |
| D08 | Campurile numerice afiseaza valori brute (96000, 255.73), iar rezultatele folosesc separatorul romanesc (96.000, 6,6%): acelasi venit apare in doua formate pe aceeasi pagina. | `web/js/pages/evaluate.js:40` | design/evaluare_1440.png |
| D09 | Antetul cardului „Explicatia pentru client” se rupe pe doua randuri, iar indicatiile lungi („redactata local ... de verificat inainte de trimitere”) imping titlul; titlul si indicatia nu sunt aliniate pe aceeasi linie de baza. | `web/js/pages/evaluate.js:196-197` | design/evaluare_1440.png |
| D10 | In simulator, valoarea curenta (6.000, 24, 95.800) este aliniata cu eticheta de deasupra glisorului, nu cu glisorul; pare decalata vertical. | `web/css/app.css:216-218; web/js/pages/evaluate.js:224-226` | design/evaluare_1440.png |
| D11 | Contrast: textul secundar `--ink-3` (#7a867f) pe fundal #f6f6f2/#fff are raport ~3,5-3,8:1, sub 4,5:1 cerut de WCAG AA, si este folosit la 10,5-12 px (etichete de indicatori, antete de tabel, indicatii). Pilula chihlimbar (#b26b00 pe #fbf1df) are ~3,8:1 la 11,5 px. | `web/css/app.css:18, 94, 187, 196` | design/portofoliu_1440.png, design/evaluare_1440.png |
| D12 | Linkul „Iesire” este un text subliniat de 12 px (32x15 px); pe telefon tinta de atingere este mult sub 44x44 px. | `web/js/app.js:60` | design/evaluare_390.png |
| D13 | In Administrare butoanele primare ocupa toata latimea cardului, in restul aplicatiei au latime dupa continut: stil inconsecvent pentru aceeasi actiune primara. | `web/js/pages/ops.js:180, 186` | design/admin_1440.png |
| D14 | Randurile tabelului „Loturi scorate” din audit au acelasi hover ca randurile clicabile, dar nu fac nimic la clic. | `web/js/pages/ops.js:159-162` | design/audit_1440.png |
| D15 | Banda de indicatori cu 5 valori pe telefon (grila pe 2 coloane) lasa ultimul indicator singur pe rand, cu o celula goala alaturi. | `web/css/app.css:265` | design/lot_390.png |

## Tabelul complet al testelor

| ID | Pagina | Rol | Control | Pas | Rezultat asteptat | Rezultat obtinut | Stare | Severitate |
|---|---|---|---|---|---|---|---|---|
| T001 | login | anonim | buton Intra (campuri goale) | Click pe 'Intra in platforma' fara utilizator/parola | Formularul nu se trimite; validarea HTML marcheaza campul obligatoriu | valueMissing=True, nicio autentificare | PASS | - |
| T002 | login | anonim | parola gresita | Utilizator qa_lock + parola gresita, click Intra | Mesaj in romana 'Utilizator sau parola incorecta' | Utilizator sau parola incorecta | PASS | - |
| T003 | login | anonim | blocare dupa 5 incercari | Inca 4 parole gresite (total 5), apoi a 6-a incercare | Mesaj de blocare 'Prea multe incercari gresite... peste N minute' | Prea multe incercari gresite. Incercati din nou peste 5 minute. | PASS | - |
| T004 | login | anonim | blocare cu parola corecta | A 7-a incercare cu parola corecta in perioada de blocare | Contul ramane blocat (mesaj de blocare, fara acces) | parola corecta in perioada de blocare -> 'Prea multe incercari gresite. Incercati din nou peste 5 minute.' | PASS | - |
| T005 | login | anonim | tasta Enter | Completare admin + Enter in campul Parola | Autentificare reusita | Enter in campul parola -> carcasa aplicatiei afisata | PASS | - |
| T006 | navigare | admin | meniu lateral | Lista linkurilor din meniu pentru rol | 13 linkuri | 13 linkuri: evaluare, lot, examinare, portofoliu, cautare, asistent, modele, monitorizare, antifrauda, reject, analisti, audit, admin | PASS | - |
| T007 | navigare | admin | link evaluare | Click pe 'evaluare' in meniul lateral | Pagina 'Evaluare cerere' se incarca, linkul devine activ, fara erori | titlu 'Evaluare cerere', link activ=True | PASS | - |
| T008 | navigare | admin | link lot | Click pe 'lot' in meniul lateral | Pagina 'Evaluare in lot' se incarca, linkul devine activ, fara erori | titlu 'Evaluare in lot', link activ=True | PASS | - |
| T009 | navigare | admin | link examinare | Click pe 'examinare' in meniul lateral | Pagina 'Coada de examinare manuala' se incarca, linkul devine activ, fara erori | titlu 'Coada de examinare manuala', link activ=True | PASS | - |
| T010 | navigare | admin | link portofoliu | Click pe 'portofoliu' in meniul lateral | Pagina 'Dashboard portofoliu' se incarca, linkul devine activ, fara erori | titlu 'Dashboard portofoliu', link activ=True | PASS | - |
| T011 | navigare | admin | link cautare | Click pe 'cautare' in meniul lateral | Pagina 'Cautare si client 360' se incarca, linkul devine activ, fara erori | titlu 'Cautare si client 360', link activ=True | PASS | - |
| T012 | navigare | admin | link asistent | Click pe 'asistent' in meniul lateral | Pagina 'Asistent AI' se incarca, linkul devine activ, fara erori | titlu 'Asistent AI', link activ=True | PASS | - |
| T013 | navigare | admin | link modele | Click pe 'modele' in meniul lateral | Pagina 'Laborator modele' se incarca, linkul devine activ, fara erori | titlu 'Laborator modele', link activ=True | PASS | - |
| T014 | navigare | admin | link monitorizare | Click pe 'monitorizare' in meniul lateral | Pagina 'Monitorizare si test de stres' se incarca, linkul devine activ, fara erori | titlu 'Monitorizare si test de stres', link activ=True | PASS | - |
| T015 | navigare | admin | link antifrauda | Click pe 'antifrauda' in meniul lateral | Pagina 'Antifrauda' se incarca, linkul devine activ, fara erori | titlu 'Antifrauda', link activ=True | PASS | - |
| T016 | navigare | admin | link reject | Click pe 'reject' in meniul lateral | Pagina 'Reject inference' se incarca, linkul devine activ, fara erori | titlu 'Reject inference', link activ=True | PASS | - |
| T017 | navigare | admin | link analisti | Click pe 'analisti' in meniul lateral | Pagina 'Performanta analistilor' se incarca, linkul devine activ, fara erori | titlu 'Performanta analistilor', link activ=True | PASS | - |
| T018 | navigare | admin | link audit | Click pe 'audit' in meniul lateral | Pagina 'Jurnal de audit' se incarca, linkul devine activ, fara erori | titlu 'Jurnal de audit', link activ=True | PASS | - |
| T019 | navigare | admin | link admin | Click pe 'admin' in meniul lateral | Pagina 'Administrare' se incarca, linkul devine activ, fara erori | titlu 'Administrare', link activ=True | PASS | - |
| T020 | navigare | analist | meniu lateral | Lista linkurilor din meniu pentru rol | 13 linkuri | 13 linkuri: evaluare, lot, examinare, portofoliu, cautare, asistent, modele, monitorizare, antifrauda, reject, analisti, audit, admin | PASS | - |
| T021 | navigare | analist | link evaluare | Click pe 'evaluare' in meniul lateral | Pagina 'Evaluare cerere' se incarca, linkul devine activ, fara erori | titlu 'Evaluare cerere', link activ=True | PASS | - |
| T022 | navigare | analist | link lot | Click pe 'lot' in meniul lateral | Pagina 'Evaluare in lot' se incarca, linkul devine activ, fara erori | titlu 'Evaluare in lot', link activ=True | PASS | - |
| T023 | navigare | analist | link examinare | Click pe 'examinare' in meniul lateral | Pagina 'Coada de examinare manuala' se incarca, linkul devine activ, fara erori | titlu 'Coada de examinare manuala', link activ=True | PASS | - |
| T024 | navigare | analist | link portofoliu | Click pe 'portofoliu' in meniul lateral | Pagina 'Dashboard portofoliu' se incarca, linkul devine activ, fara erori | titlu 'Dashboard portofoliu', link activ=True | PASS | - |
| T025 | navigare | analist | link cautare | Click pe 'cautare' in meniul lateral | Pagina 'Cautare si client 360' se incarca, linkul devine activ, fara erori | titlu 'Cautare si client 360', link activ=True | PASS | - |
| T026 | navigare | analist | link asistent | Click pe 'asistent' in meniul lateral | Pagina 'Asistent AI' se incarca, linkul devine activ, fara erori | titlu 'Asistent AI', link activ=True | PASS | - |
| T027 | navigare | analist | link modele | Click pe 'modele' in meniul lateral | Pagina 'Laborator modele' se incarca, linkul devine activ, fara erori | titlu 'Laborator modele', link activ=True | PASS | - |
| T028 | navigare | analist | link monitorizare | Click pe 'monitorizare' in meniul lateral | Pagina 'Monitorizare si test de stres' se incarca, linkul devine activ, fara erori | titlu 'Monitorizare si test de stres', link activ=True | PASS | - |
| T029 | navigare | analist | link antifrauda | Click pe 'antifrauda' in meniul lateral | Pagina 'Antifrauda' se incarca, linkul devine activ, fara erori | titlu 'Antifrauda', link activ=True | PASS | - |
| T030 | navigare | analist | link reject | Click pe 'reject' in meniul lateral | Pagina 'Reject inference' se incarca, linkul devine activ, fara erori | titlu 'Reject inference', link activ=True | PASS | - |
| T031 | navigare | analist | link analisti | Click pe 'analisti' in meniul lateral | Pagina 'Performanta analistilor' se incarca, linkul devine activ, fara erori | titlu 'Performanta analistilor', link activ=True | PASS | - |
| T032 | navigare | analist | link audit | Click pe 'audit' in meniul lateral | Pagina 'Jurnal de audit' se incarca, linkul devine activ, fara erori | titlu 'Jurnal de audit', link activ=True | PASS | - |
| T033 | navigare | analist | link admin | Click pe 'admin' in meniul lateral | Pagina 'Administrare' se incarca, linkul devine activ, fara erori | titlu 'Administrare', link activ=True | PASS | - |
| T034 | navigare | ofiter | meniu lateral | Lista linkurilor din meniu pentru rol | 12 linkuri (fara 'Performanta analistilor') | 12 linkuri: evaluare, lot, examinare, portofoliu, cautare, asistent, modele, monitorizare, antifrauda, reject, audit, admin | PASS | - |
| T035 | navigare | ofiter | link evaluare | Click pe 'evaluare' in meniul lateral | Pagina 'Evaluare cerere' se incarca, linkul devine activ, fara erori | titlu 'Evaluare cerere', link activ=True | PASS | - |
| T036 | navigare | ofiter | link lot | Click pe 'lot' in meniul lateral | Pagina 'Evaluare in lot' se incarca, linkul devine activ, fara erori | titlu 'Evaluare in lot', link activ=True | PASS | - |
| T037 | navigare | ofiter | link examinare | Click pe 'examinare' in meniul lateral | Pagina 'Coada de examinare manuala' se incarca, linkul devine activ, fara erori | titlu 'Coada de examinare manuala', link activ=True | PASS | - |
| T038 | navigare | ofiter | link portofoliu | Click pe 'portofoliu' in meniul lateral | Pagina 'Dashboard portofoliu' se incarca, linkul devine activ, fara erori | titlu 'Dashboard portofoliu', link activ=True | PASS | - |
| T039 | navigare | ofiter | link cautare | Click pe 'cautare' in meniul lateral | Pagina 'Cautare si client 360' se incarca, linkul devine activ, fara erori | titlu 'Cautare si client 360', link activ=True | PASS | - |
| T040 | navigare | ofiter | link asistent | Click pe 'asistent' in meniul lateral | Pagina 'Asistent AI' se incarca, linkul devine activ, fara erori | titlu 'Asistent AI', link activ=True | PASS | - |
| T041 | navigare | ofiter | link modele | Click pe 'modele' in meniul lateral | Pagina 'Laborator modele' se incarca, linkul devine activ, fara erori | titlu 'Laborator modele', link activ=True | PASS | - |
| T042 | navigare | ofiter | link monitorizare | Click pe 'monitorizare' in meniul lateral | Pagina 'Monitorizare si test de stres' se incarca, linkul devine activ, fara erori | titlu 'Monitorizare si test de stres', link activ=True | PASS | - |
| T043 | navigare | ofiter | link antifrauda | Click pe 'antifrauda' in meniul lateral | Pagina 'Antifrauda' se incarca, linkul devine activ, fara erori | titlu 'Antifrauda', link activ=True | PASS | - |
| T044 | navigare | ofiter | link reject | Click pe 'reject' in meniul lateral | Pagina 'Reject inference' se incarca, linkul devine activ, fara erori | titlu 'Reject inference', link activ=True | PASS | - |
| T045 | navigare | ofiter | link audit | Click pe 'audit' in meniul lateral | Pagina 'Jurnal de audit' se incarca, linkul devine activ, fara erori | titlu 'Jurnal de audit', link activ=True | PASS | - |
| T046 | navigare | ofiter | link admin | Click pe 'admin' in meniul lateral | Pagina 'Administrare' se incarca, linkul devine activ, fara erori | titlu 'Administrare', link activ=True | PASS | - |
| T047 | navigare | ofiter | ruta interzisa #/analisti | Ca ofiter, navigare directa la #/analisti | Toast 'Pagina ... nu este disponibila pentru rolul ofiter' si pagina Evaluare, fara erori | toast 'Pagina „Performanta analistilor” nu este disponibila pentru rolul ofiter', pagina afisata 'Evaluare cerere' | PASS | - |
| T048 | navigare | ofiter | ruta inexistenta | Navigare la #/nu-exista | Revine la Evaluare cerere fara erori | pagina afisata 'Evaluare cerere' | PASS | - |
| T049 | navigare | ofiter | API interzis | GET /analysts/summary cu token de ofiter | HTTP 403 cu mesaj in romana | HTTP 403: Rolul dumneavoastra nu are acces la aceasta functie | PASS | - |
| T050 | evaluare | ofiter | #cl-hist initial | Pagina incarcata, niciun client verificat | 'Istoria clientului' dezactivat | disabled=True | PASS | - |
| T051 | evaluare | ofiter | #cl-check cod gol | Cod fiscal gol, click 'Verifica clientul' | Mesaj 'Lipseste codul fiscal', istoria ramane dezactivata | Lipseste codul fiscal Introduceti codul fiscal al clientului. | PASS | - |
| T052 | evaluare | ofiter | #cl-check cod necunoscut | Cod ZZ999999, click 'Verifica clientul' | 'Client nou', istoria dezactivata, istoricul intern = Client nou | Client nou Client nou: nu are cereri sau credite la noi \| istorie disabled=True \| intarziere interna='nou' | PASS | - |
| T053 | evaluare | ofiter | #cl-check client activ | Cod C0000001 (client activ), click 'Verifica clientul' | 'Client activ', campurile completate din profil, istoria activata | Client activ Client activ: 1 credit(e) in curs la noi 1 cereri (0 refuzate) · 1 credite, 1 active · rate activ \| istorie activa=True \| campuri completate corect | PASS | - |
| T054 | evaluare | ofiter | #cl-check cereri duplicate | Tastare cod C0000002 si click direct pe 'Verifica clientul' | O singura cerere de profil | 2 cereri /profile pentru un singur click (tastare + click) | FAIL | minor |
| T055 | evaluare | ofiter | #cl-hist deschide sertarul | Dupa 'Client activ', click 'Istoria clientului' | Sertarul client 360 se deschide pentru C0000001 | sertar deschis=True, titlu 'C0000001' | PASS | - |
| T056 | evaluare | ofiter | sertar buton Inchide | Click 'Inchide' in sertar | Sertarul se inchide | sertar deschis=False | PASS | - |
| T057 | evaluare | ofiter | editare cod -> istorie | Dupa client activ, se adauga un caracter la cod | 'Istoria clientului' devine dezactivat | dupa editarea codului istoria disabled=True; statut afisat: 'Client activ Client activ: 1 credit(e) i' | PASS | - |
| T058 | evaluare | ofiter | revenire la acelasi cod + Enter | Se sterge caracterul adaugat (codul redevine cel verificat) si se apasa Enter | Istoria se reactiveaza (clientul este tot cel verificat) | cod revenit la C0000001, Enter apasat -> istoria disabled=True | FAIL | minor |
| T059 | evaluare | ofiter | Enter in Cod fiscal | Cod C0000002 (doar cereri) + tasta Enter | Verificarea porneste la Enter; 'Client cunoscut' | Client cunoscut Client cunoscut: 1 cerere(i) anterioare, niciun credit acordat 1 cereri (1 refuzate) · 0 credi | PASS | - |
| T060 | evaluare | ofiter | #cl-check caractere invalide | Cod C1'-- , click 'Verifica clientul' | Mesaj lizibil 'Codul fiscal contine caractere nepermise', istoria dezactivata | 'Codul fiscal contine caractere nepermise', istorie disabled=True | PASS | - |
| T061 | evaluare | ofiter | #cl-check litere mici | Cod c0000001 (litere mici) | Codul se normalizeaza la majuscule si clientul este gasit | cod normalizat la 'C0000001' | PASS | - |
| T062 | evaluare | ofiter | buton Goleste | Dupa client activ, click 'Goleste' | Codul gol, statutul revine la textul initial, istoria dezactivata | cod='', istorie disabled=True, statut='Introduceti codul fiscal: platforma arata daca est' | PASS | - |
| T063 | evaluare | ofiter | select Scenariu | Dupa client activ, se alege alt scenariu | Sectiunea client se reseteaza, nota scenariului apare, panoul de rezultat cere reevaluarea | statut 'Introduceti codul fiscal: platforma arat', istorie disabled=True, nota vizibila=True, rezultat 'Scenariu incarcat. Apasati „Evalueaza ce' | PASS | - |
| T064 | evaluare | ofiter | buton Cerere reala aleatoare | Click 'Cerere reala aleatoare' | Formular completat cu o cerere reala, cod fiscal completat si statutul clientului afisat | cod completat 'C0033600', nota 'Cerere reala din setul de date: A0999298. Decizia istorica: ', statut 'Client activ Client activ: 1 credit(e) in curs la ' | PASS | - |
| T065 | evaluare | ofiter | select Produs -> termene | Schimbarea produsului | Lista de termene se actualizeaza dupa produs | produs Business -> Consum: termene [12,24,36,48,60] -> [12,18,24,36,48], asteptat [12,18,24,36,48] | PASS | - |
| T066 | evaluare | ofiter | buton Evalueaza cererea | Client C0000001 verificat, click 'Evalueaza cererea' | Verdict cu stampila, PD, clasa, sectiunile rezultat si graficul modelelor; latenta + #decizie | stampila 'APROBAT Scor 579', '2594.5 ms · decizia #1', sectiuni: 6, lipsa: [], grafic=True | PASS | - |
| T067 | evaluare | ofiter | referinta in audit | Verificare in API: decizia salvata are codul fiscal ca referinta | application_ref = C0000001 | decizia #1: referinta in jurnal 'C0000001' | PASS | - |
| T068 | evaluare | ofiter | Factorii exacti (details) | Click pe 'Factorii exacti calculati de model' | Sectiunea se extinde | detalii 'Factorii exacti' deschise | PASS | - |
| T069 | evaluare | ofiter | simulator glisor Suma | Glisorul Suma mutat la maxim | Rezultatul what-if (PD, clasa, decizie) se actualizeaza | 'miscati glisoarele' -> 'PD 9,36% · E · Refuzat', eticheta suma '16.000' | PASS | - |
| T070 | evaluare | ofiter | simulator glisor term_months | Glisorul term_months mutat la minim | Rezultatul what-if se recalculeaza fara erori | 'PD 9,36% · E · Refuzat' -> 'Termen: 3 luni nu este oferit pentru produsul Consum; termene permise: 12, 18, 24, 36, 48' \| HTTP 422 POST /api/v1/whatif | FAIL | major |
| T071 | evaluare | ofiter | simulator glisor termen: valori | Compararea pasilor glisorului Termen cu termenele produsului | Glisorul ofera doar termenele valabile pentru produs | produs Consum: glisorul permite 28 valori (3..84 pas 3), dintre care 23 nu sunt termene oferite (permise: [12, 18, 24, 36, 48]) | FAIL | major |
| T072 | evaluare | ofiter | simulator glisor income_confirmed | Glisorul income_confirmed mutat la minim | Rezultatul what-if se recalculeaza fara erori | 'PD 9,36% · E · Refuzat' -> 'PD 26,23% · G · Refuzat' | PASS | - |
| T073 | evaluare | ofiter | simulator bifa Garant | Bifa 'Garant' in simulator | Rezultatul what-if se recalculeaza | PD 24,41% · G · Refuzat | PASS | - |
| T074 | evaluare | ofiter | Enter in camp Suma | Tasta Enter in campul 'Suma' | Formularul se trimite (evaluare noua) | '2594.5 ms · decizia #1' -> '2559.8 ms · decizia #2' | PASS | - |
| T075 | evaluare | ofiter | bifa Lista neagra | Bifa 'Lista neagra' + Evalueaza | Decizie Refuzat, regula de eliminare marcata | stampila clasa 'stamp no enter', regula incalcata 'Lista neagra' | PASS | - |
| T076 | evaluare | ofiter | validare Suma negativa | Suma = -5000, click 'Evalueaza cererea' | Mesaj de validare lizibil (suma trebuie pozitiva), fara decizie | eroare: 'Suma solicitata: -5000 este in afara intervalului permis [100; 1e+07]' | PASS | - |
| T077 | lot | analist | Descarca sablonul CSV | Click 'Descarca sablonul CSV' | Se descarca sablon_cereri.csv cu antetul coloanelor | fisier 'sablon_cereri.csv', 40 coloane | PASS | - |
| T078 | lot | analist | Scoreaza fara fisier | Click 'Scoreaza lotul' fara fisier ales | Nu se trimite; campul fisier marcat obligatoriu | valueMissing=true, nicio cerere | PASS | - |
| T079 | lot | analist | indiciu fisier lipsa | Dupa click fara fisier: exista un mesaj vizibil? | Utilizatorul vede clar ca trebuie ales un fisier | input fisier 1x1 opacitate 0 (bula de validare nativa ancorata pe un element invizibil) | FAIL | cosmetic |
| T080 | lot | analist | incarcare 01_scenarii_demonstrative.csv | Alegere 01_scenarii_demonstrative.csv + 'Scoreaza lotul' | Tablou lot (indicatori, 3 grafice, tabel) | nume afisat '01_scenarii_demonstrative.csv', 12 randuri in tabel, coloana Eroare=False; APROBATE 42% 5 din 12 cereri EXAMINARE MANUALA 2 17% REFUZATE 5 4 reguli de eliminare incalcate PD MEDIU 23,30% cererile valide EROR | PASS | - |
| T081 | lot | analist | incarcare 02_cereri_reale_2025.csv | Alegere 02_cereri_reale_2025.csv + 'Scoreaza lotul' | Tablou lot (indicatori, 3 grafice, tabel) | nume afisat '02_cereri_reale_2025.csv', 300 randuri in tabel, coloana Eroare=False; APROBATE 55% 166 din 300 cereri EXAMINARE MANUALA 22 7% REFUZATE 112 58 reguli de eliminare incalcate PD MEDIU 17,23% cererile valide ER | PASS | - |
| T082 | lot | analist | incarcare 03_portofoliu_mixt_150.csv | Alegere 03_portofoliu_mixt_150.csv + 'Scoreaza lotul' | Tablou lot (indicatori, 3 grafice, tabel) | nume afisat '03_portofoliu_mixt_150.csv', 150 randuri in tabel, coloana Eroare=False; APROBATE 52% 78 din 150 cereri EXAMINARE MANUALA 3 2% REFUZATE 69 48 reguli de eliminare incalcate PD MEDIU 23,81% cererile valide ERO | PASS | - |
| T083 | lot | analist | filtre decizie (seg) | Click pe fiecare buton de filtru din tabelul rezultat | Tabelul arata exact numarul din eticheta; butonul devine activ | Toate: 150; Aprobat (78): 78; Examinare manuala (3): 3; Refuzat (69): 69 | PASS | - |
| T084 | lot | analist | Descarca CSV complet | Click 'Descarca CSV complet' | Se descarca CSV-ul cu toate randurile | fisier 'rezultat_03_portofoliu_mixt_150.csv', 150 randuri | PASS | - |
| T085 | lot | analist | incarcare 04_stres_venit_minus_30.csv | Alegere 04_stres_venit_minus_30.csv + 'Scoreaza lotul' | Tablou lot (indicatori, 3 grafice, tabel) | nume afisat '04_stres_venit_minus_30.csv', 300 randuri in tabel, coloana Eroare=False; APROBATE 42% 127 din 300 cereri EXAMINARE MANUALA 36 12% REFUZATE 137 86 reguli de eliminare incalcate PD MEDIU 19,06% cererile valid | PASS | - |
| T086 | lot | analist | incarcare 05_lot_cu_erori.csv | Alegere 05_lot_cu_erori.csv + 'Scoreaza lotul' | Tablou lot (indicatori, 3 grafice, tabel); randurile gresite marcate 'Eroare date' cu motiv | nume afisat '05_lot_cu_erori.csv', 10 randuri in tabel, coloana Eroare=True; APROBATE 40% 4 din 10 cereri EXAMINARE MANUALA 1 10% REFUZATE 2 1 reguli de eliminare incalcate PD MEDIU 27,05% cererile valide ERORI DE DATE 3 | PASS | - |
| T087 | lot | analist | fisier invalid binar.csv | Incarcare fisier invalid binar.csv | Mesaj lizibil in romana (contine 'nu este') | 'Fisierul nu este un CSV (pare fisier binar, de ex. Excel .xlsx: salvati-l ca CSV)' | PASS | - |
| T088 | lot | analist | fisier invalid doar_antet.csv | Incarcare fisier invalid doar_antet.csv | Mesaj lizibil in romana (contine 'doar antetul') | 'Fisierul contine doar antetul, fara randuri de cereri' | PASS | - |
| T089 | lot | analist | fisier invalid fara_coloane.csv | Incarcare fisier invalid fara_coloane.csv | Mesaj lizibil in romana (contine 'Lipsesc coloanele') | 'Lipsesc coloanele obligatorii: term_months, person_age, person_income. Descarcati sablonul CSV pentru structura corecta.' | PASS | - |
| T090 | lot | analist | fisier invalid gol.csv | Incarcare fisier invalid gol.csv | Mesaj lizibil in romana (contine 'gol') | 'Fisierul este gol' | PASS | - |
| T091 | examinare | ofiter | trimitere zona gri | Ca ofiter, scenariu din zona gri + Evalueaza | Decizie 'Examinare manuala' (stampila rev) | decizia #4, stampila 'stamp rev enter' | PASS | - |
| T092 | examinare | admin | intrare in coada | API: cererea apare in coada in_asteptare | Exista dosar pentru decizie | dosar #1 | PASS | - |
| T093 | examinare | ofiter | rand coada (propria cerere) | Ca ofiterul care a trimis, click pe dosar | Nota 'principiul celor patru ochi', fara butoane Aproba/Refuza | nota patru ochi afisata, fara formular de decizie | PASS | - |
| T094 | examinare | ofiter | patru ochi (server) | Ca ofiter, POST direct /review/{id} pe propria cerere | HTTP 403 cu mesaj 'Principiul celor patru ochi' | HTTP 403: Principiul celor patru ochi: nu puteti decide o cerere trimisa de dumneavoastra | PASS | - |
| T095 | examinare | analist | rand coada (analist) | Ca analist, click pe dosar | Dosar vizibil doar pentru consultare, fara formular |  Cash • Rata dobanzii: 11,50 Decizia in coada o iau ofiterii de credit; rolul dumneavoastra poate doar consulta dosarul. | PASS | - |
| T096 | examinare | admin | comentariu scurt (client) | Ca admin, comentariu 'scurt' (5 caractere), click Aproba | Validarea blocheaza trimiterea (minim 10 caractere) | tooShort=True, formularul ramane, nicio decizie | PASS | - |
| T097 | examinare | admin | comentariu doar spatii (server) | Comentariu de 12 caractere din spatii si 2 litere, click Refuza | Serverul respinge, mesaj lizibil 'Motivarea deciziei este obligatorie...' | 'Motivarea deciziei este obligatorie: cel putin 10 caractere cu continut' | PASS | - |
| T098 | examinare | admin | buton Aproba | Comentariu valid, click Aproba | Toast 'Decizie inregistrata', insigna coada scade cu 1, dosarul dispare din lista | toast 'Decizie inregistrata', insigna 1 -> 0, detaliu 'Decizie inregistrata.' | PASS | - |
| T099 | examinare | admin | tab Rezolvate | Click 'Rezolvate' | Dosarul apare cu decizia Aprobat si ofiterul admin | tab activ=True; rand gasit=True | PASS | - |
| T100 | examinare | admin | rand rezolvat | Click pe dosarul rezolvat | Nota 'Rezolvat de admin: Aprobat — motivare' | Rezolvat de admin: Aprobat — venit confirmat cu adeverinta, istoric bun la noi | PASS | - |
| T101 | examinare | admin | tab In asteptare | Click 'In asteptare' | Lista dosarelor in asteptare | In asteptare | PASS | - |
| T102 | examinare | analist | decizie analist (server) | Ca analist, POST /review/{id} | HTTP 403 (doar ofiter/admin decid) | analist -> HTTP 403: Rolul dumneavoastra nu are acces la aceasta functie | PASS | - |
| T103 | audit | admin | rand decizie | Click pe primul rand din jurnal | Panoul din dreapta arata intrarea si rezultatul deciziei | detaliu: Decizia #4, 8873 caractere JSON | PASS | - |
| T104 | audit | admin | select filtru decizie | Filtru 'Refuzat' | Doar decizii refuzate (de sistem sau de ofiter) | 6 randuri, fara 'Refuzat': 0 | PASS | - |
| T105 | audit | admin | tabel loturi | Dupa scorarea loturilor, sectiunea loturi | Loturile apar in jurnal | sectiunea 'Loturi scorate' prezenta | PASS | - |
| T106 | audit | admin | rand lot | Click pe un rand din 'Loturi scorate' | Nicio eroare (randul nu este interactiv) | click pe un lot nu schimba detaliul ('Decizia #4 2026-12-22T22:04:59'); randul nu este interactiv (cursor implicit) | PASS | - |
| T107 | audit | admin | link client | Cauta legatura spre clientul deciziei (referinta = cod fiscal) | Referinta/cod client vizibil si clicabil spre client 360 | tabelul jurnalului nu are coloana de referinta/cod client si niciun link spre client 360 | FAIL | minor |
| T108 | admin | admin | tabel utilizatori | Pagina Administrare ca admin | Utilizatorii admin, analist, ofiter listati | UTILIZATOR	ROL	CREAT admin	admin	2026-12-22 analist	analist	2026-12-22 ofiter	ofiter	2026-12-22 qa_lock	ofiter	2026-12-2 | PASS | - |
| T109 | admin | admin | Genereaza cheie API | Nume 'qa-integrare', click Genereaza | Cheia apare o singura data, randul apare in tabelul cheilor | cheie afisata 'crs_EzQI...', tabel actualizat | PASS | - |
| T110 | admin | admin | cheie duplicat | Acelasi nume din nou | Mesaj 'Exista deja o cheie activa...' | Exista deja o cheie activa cu numele 'qa-integrare' | PASS | - |
| T111 | admin | admin | nume cheie 1 caracter | Nume 'x', click Genereaza | Validarea blocheaza trimiterea | validare minlength=2 blocheaza | PASS | - |
| T112 | admin | admin | nume cheie spatii | Nume '  a  ' (spatii), click Genereaza | Mesaj lizibil 'Numele cheii trebuie sa aiba cel putin 2 caractere' | Numele cheii trebuie sa aiba cel putin 2 caractere | PASS | - |
| T113 | admin | admin | Revoca -> Anuleaza | Click Revoca, apoi Anuleaza in dialogul de confirmare | Cheia ramane activa | dupa Anuleaza cheia ramane activa | PASS | - |
| T114 | admin | admin | Revoca -> OK | Click Revoca, apoi OK | Toast 'Cheie revocata', stare 'revocata <data>' | dialog 'Revocati cheia? Integrarea care o foloseste nu va ', toast 'Cheie revocata' | PASS | - |
| T115 | admin | admin | parola: nu coincid | Parole noi diferite, Salveaza | Mesaj 'Parolele noi nu coincid' | Parolele noi nu coincid | PASS | - |
| T116 | admin | admin | parola: curenta gresita | Parola curenta gresita, Salveaza | Mesaj 'Parola curenta este incorecta' | Parola curenta este incorecta | PASS | - |
| T117 | admin | admin | parola: slaba | Parola noua 'aaaaaaaa', Salveaza | Mesaj despre litere si cifre | Parola noua trebuie sa aiba cel putin 8 caractere, litere si cifre, fara spatii la capete | PASS | - |
| T118 | admin | admin | parola: prea scurta | Parola noua 'Ab1', Salveaza | Validarea blocheaza trimiterea | minlength=8 blocheaza | PASS | - |
| T119 | admin | ofiter | vizibilitate non-admin | Pagina Administrare ca ofiter | Utilizatori ascunsi, generarea cheii dezactivata, schimbarea parolei disponibila | 'Doar administratorul vede utilizatorii.', generare dezactivata=True, tabel chei ascuns=True | PASS | - |
| T120 | admin | qa_pw | parola: schimbare reusita | Utilizator qa_pw: parola curenta corecta + parola noua valida | Mesaj de confirmare, formular golit, noua parola functioneaza | 'Parola a fost schimbata. Celelalte sesiuni deschise cu vechea parola au fost inchise.'; login cu parola noua -> HTTP 200; formular golit=True | PASS | - |
| T121 | cautare | analist | rezultate initiale | Deschiderea paginii | Tabel cu rezultate de la 2025-01-01 | 200 randuri (maxim 200) · clic pentru dosarul clientului | PASS | - |
| T122 | cautare | analist | camp ID (cu data implicita) | ID C0000001 (client cu cereri inainte de 2025), tasta Enter, fara a schimba data | Clientul este gasit sau un mesaj explica faptul ca filtrul de data exclude rezultatele | 0 randuri; mesaj afisat: 'maxim 200) · clic pentru dosarul clientului Niciun rezultat.' (filtrul implicit 'De la 2025-01-01' ramane activ) | FAIL | minor |
| T123 | cautare | analist | camp ID + Enter | Data 'De la' golita, ID C0000001, tasta Enter | Doar cererile clientului | 1 randuri, toate pentru C0000001=True | PASS | - |
| T124 | cautare | analist | select Produs + Cauta | Filtru produs + click Cauta | Doar cereri cu produsul ales | produs Consum: 200 randuri, nepotrivite 0 | PASS | - |
| T125 | cautare | analist | select decision | Filtru decision=Refuzat + Cauta | Doar randuri cu Refuzat | 200 randuri, nepotrivite 0 | PASS | - |
| T126 | cautare | analist | select grade | Filtru grade=G + Cauta | Doar randuri cu G | 200 randuri, nepotrivite 0 | PASS | - |
| T127 | cautare | analist | PD minim/maxim | PD min 0.3, max 0.4 + Cauta | PD-urile in intervalul 30-40% | 200 randuri, in afara intervalului: 0 | PASS | - |
| T128 | cautare | analist | PD minim invalid | PD min = 5, Cauta | Validarea blocheaza (max 1) | rangeOverflow=True | PASS | - |
| T129 | cautare | analist | PD min > PD max | PD min 0.5 > PD max 0.1, Cauta | Mesaj ca intervalul este inversat (nu doar 'Niciun rezultat') | afisat: 'ezultate 0 randuri (maxim 200) · clic pentru dosarul clientului Niciun rezultat.' | FAIL | minor |
| T130 | cautare | analist | camp De la gol | Data 'De la' stearsa, Cauta | Cautare fara filtru de data | data goala -> 200 randuri | PASS | - |
| T131 | cautare | analist | rand -> sertar client | Click pe un rand | Sertarul client 360 cu clientul randului | sertar deschis pentru C0000787 (rand C0000787) | PASS | - |
| T132 | cautare | analist | sertar Escape | Tasta Escape | Sertarul se inchide | deschis=False | PASS | - |
| T133 | cautare | analist | sertar clic pe fundal | Redeschidere, apoi clic in afara sertarului (fundal) | Sertarul se inchide | deschis=False | PASS | - |
| T134 | cautare | analist | sertar Inchide | Redeschidere, click 'Inchide' | Sertarul se inchide | deschis=False | PASS | - |
| T135 | cautare | analist | sertar clic interior | Clic in continutul sertarului | Sertarul ramane deschis | clic in interiorul sertarului -> deschis=True | PASS | - |
| T136 | portofoliu | analist | seg evolutie approval_rate | Click pe metrica approval_rate | Graficul lunar se redeseneaza, butonul devine activ | buton activ=True, grafic=True | PASS | - |
| T137 | portofoliu | analist | seg evolutie default_rate | Click pe metrica default_rate | Graficul lunar se redeseneaza, butonul devine activ | buton activ=True, grafic=True | PASS | - |
| T138 | portofoliu | analist | seg evolutie volume | Click pe metrica volume | Graficul lunar se redeseneaza, butonul devine activ | buton activ=True, grafic=True | PASS | - |
| T139 | portofoliu | analist | seg evolutie applications | Click pe metrica applications | Graficul lunar se redeseneaza, butonul devine activ | buton activ=True, grafic=True | PASS | - |
| T140 | portofoliu | analist | select Defalcare product | Defalcare dupa Produs | Tabelul defalcarii se actualizeaza | 6 randuri pe 'Produs' | PASS | - |
| T141 | portofoliu | analist | select Defalcare region | Defalcare dupa Regiune | Tabelul defalcarii se actualizeaza | 5 randuri pe 'Regiune' | PASS | - |
| T142 | portofoliu | analist | select Defalcare channel | Defalcare dupa Canal | Tabelul defalcarii se actualizeaza | 3 randuri pe 'Canal' | PASS | - |
| T143 | portofoliu | analist | select Defalcare grade | Defalcare dupa Clasa model | Tabelul defalcarii se actualizeaza | 7 randuri pe 'Clasa model' | PASS | - |
| T144 | portofoliu | analist | select Defalcare loan_grade | Defalcare dupa Clasa interna | Tabelul defalcarii se actualizeaza | 7 randuri pe 'Clasa interna' | PASS | - |
| T145 | portofoliu | analist | select Defalcare employment_type | Defalcare dupa Ocupare | Tabelul defalcarii se actualizeaza | 4 randuri pe 'Ocupare' | PASS | - |
| T146 | portofoliu | analist | select Defalcare locality_type | Defalcare dupa Mediu | Tabelul defalcarii se actualizeaza | 2 randuri pe 'Mediu' | PASS | - |
| T147 | portofoliu | analist | select Defalcare year | Defalcare dupa An | Tabelul defalcarii se actualizeaza | 5 randuri pe 'An' | PASS | - |
| T148 | portofoliu | analist | filtru product | Alegere product in filtre | Indicatorii si graficele se reincarca | product=Consum: indicatorii s-au schimbat | PASS | - |
| T149 | portofoliu | analist | filtru region | Alegere region in filtre | Indicatorii si graficele se reincarca | region=Chisinau: indicatorii s-au schimbat | PASS | - |
| T150 | portofoliu | analist | filtru channel | Alegere channel in filtre | Indicatorii si graficele se reincarca | channel=filiala: indicatorii s-au schimbat | PASS | - |
| T151 | portofoliu | analist | date inversate | De la 2025-06-01, Pana la 2024-01-01 | Mesaj lizibil 'Data de inceput este dupa data de sfarsit' | 'Data de inceput este dupa data de sfarsit' | PASS | - |
| T152 | portofoliu | analist | perioada fara date | Perioada 2019 | Mesaj 'Nicio cerere in perioada...' si grafice golite | mesaj 'Nicio cerere...' afisat; defalcare='Nu exista date.' | PASS | - |
| T153 | portofoliu | analist | Data portofoliului | Data portofoliului 2025-06-30 | Soldul si etapele IFRS 9 la data aleasa | eticheta 'sold pe etape IFRS 9 la 2025-06-30' | PASS | - |
| T154 | monitorizare | analist | Ruleaza scenariul | Soc 1.5, click 'Ruleaza scenariul' | Pierderea in stres se recalculeaza | EL in stres 7,5 mil. -> 11,1 mil. | PASS | - |
| T155 | monitorizare | analist | Enter in formular stres | Multiplicator LGD 1.5 + Enter | Scenariul ruleaza la Enter | 11,1 mil. -> 13,9 mil. | PASS | - |
| T156 | monitorizare | analist | soc invalid | Soc 9 (max 3), Ruleaza | Validarea blocheaza trimiterea | rangeOverflow=True | PASS | - |
| T157 | monitorizare | analist | Data portofoliului stres | Data 2024-12-31 + Ruleaza | Rezultat valid | rezultat la 2024-12-31 | PASS | - |
| T158 | antifrauda | analist | seg mod 1 | Click 'Doar anomalii' | Coada se reincarca | buton activ=True, 200 randuri | PASS | - |
| T159 | antifrauda | analist | seg mod 0 | Click 'Reguli + anomalii' | Coada se reincarca | buton activ=True, 200 randuri | PASS | - |
| T160 | antifrauda | analist | rand -> sertar client | Click pe un rand din coada, apoi Escape | Sertarul client se deschide si se inchide | sertar deschis=True, inchis la Escape=True | PASS | - |
| T161 | modele | analist | pagina laborator | Deschidere Laborator modele | Grafice ROC/calibrare/profit/importanta, tabel cu cel mai bun model, fisa modelului | 4 grafice=True, rand cel mai bun evidentiat=True, fisa model=True | PASS | - |
| T162 | reject | analist | pagina reject inference | Deschidere Reject inference | Tabele si grafic | grafic + tabele prezente | PASS | - |
| T163 | analisti | analist | seg perioada y2025 | Click perioada y2025 | Indicatori, grafice si clasament reincarcate | perioada y2025: indicatori reincarcati, buton activ=True | PASS | - |
| T164 | analisti | analist | seg perioada y2024 | Click perioada y2024 | Indicatori, grafice si clasament reincarcate | perioada y2024: indicatori reincarcati, buton activ=True | PASS | - |
| T165 | analisti | analist | seg perioada h2 | Click perioada h2 | Indicatori, grafice si clasament reincarcate | perioada h2: indicatori reincarcati, buton activ=True | PASS | - |
| T166 | analisti | analist | seg perioada all | Click perioada all | Indicatori, grafice si clasament reincarcate | perioada all: indicatori reincarcati, buton activ=True | PASS | - |
| T167 | analisti | analist | select regiune | Regiunea Nord | Doar analistii din Nord | 3 analisti, din alta regiune: 0 | PASS | - |
| T168 | analisti | analist | rand -> sertar analist | Click pe un analist, apoi Inchide | Sertarul cu dosarele analistului se deschide si se inchide | sertar analist 'Ion Moraru', inchis cu butonul=True | PASS | - |
| T169 | analisti | analist | tabel activitate | Sectiunea 'Activitatea in platforma' | Tabel cu utilizatorii care au evaluat in aceasta sesiune de test | UTILIZATOR	ROL	EVALUARI	APROBATE	SPRE EXAMINARE	REFUZATE	PD MEDIU	DOSARE REZOLVATE	MIN. PANA LA DECIZIE	ULTIMA ACTIVITAT | PASS | - |
| T170 | asistent | analist | Intreaba gol | Click 'Intreaba' fara text | Validarea blocheaza trimiterea | valueMissing=true | PASS | - |
| T171 | asistent | analist | mesaj stare model | Textul de sub titlu | Spune clar daca modelul local ruleaza | llm_available=True: 'Model local activ (Ollama): intrebarile se traduc in SQL doar de citire peste datele platf' | PASS | - |
| T172 | asistent | analist | Intreaba + Enter | Intrebare 'Care este rata de neplata pe produs?' + Enter | Raspuns cu tabel (si SQL in detalii) sau mesaj clar | raspuns (tabel): '6 randuri. Cea mai mare valoare pentru default_rate: Online Cash (8,00%); cea mai mica: Business (2,71%). Valorile compl' | PASS | - |
| T173 | asistent | analist | detalii SQL | Click pe 'SQL (...)' | Interogarea se afiseaza | detalii SQL deschise | PASS | - |
| T174 | evaluare | admin@1440x900 | layout #scen | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 950..1250 (latime viewport 1440), 300x30, la centru: select#scen.input | PASS | - |
| T175 | evaluare | admin@1440x900 | layout #rnd | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 1258..1412 (latime viewport 1440), 154x28, la centru: button#rnd.btn.small | PASS | - |
| T176 | evaluare | admin@1440x900 | layout #f-client_id | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 276..538 (latime viewport 1440), 262x32, la centru: input#f-client_id | PASS | - |
| T177 | evaluare | admin@1440x900 | layout #cl-check | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 546..680 (latime viewport 1440), 134x32, la centru: button#cl-check.btn | PASS | - |
| T178 | evaluare | admin@1440x900 | layout #cl-hist | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 688..827 (latime viewport 1440), 139x32, la centru: button#cl-hist.btn.ghost | PASS | - |
| T179 | evaluare | admin@1440x900 | layout #dossier button[type=submit] | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 276..427 (latime viewport 1440), 151x34, la centru: button.btn.primary | PASS | - |
| T180 | evaluare | admin@1440x900 | layout #dossier button[type=reset] | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 435..516 (latime viewport 1440), 80x34, la centru: button.btn.ghost | PASS | - |
| T181 | evaluare | admin@1440x900 | layout .nav a[data-path=evaluare] | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 12..219 (latime viewport 1440), 207x34, la centru: a.on | PASS | - |
| T182 | evaluare | admin@1440x900 | layout #logout | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 22..54 (latime viewport 1440), 32x15, la centru: a#logout | PASS | - |
| T183 | evaluare | admin@1440x900 | layout .sim input[name=loan_amnt] | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 875..1312 (latime viewport 1440), 437x16, la centru: input | PASS | - |
| T184 | evaluare | admin@1440x900 | layout .sim input[name=has_guarantor] | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 877..893 (latime viewport 1440), 16x16, la centru: input | PASS | - |
| T185 | evaluare | admin@1440x900 | layout pagina fara scroll orizontal | Viewport 1440x900 | Pagina nu depaseste latimea ecranului | latime document 1440 px vs viewport 1440 px | PASS | - |
| T186 | lot | admin@1440x900 | layout #tpl | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 1227..1412 (latime viewport 1440), 185x34, la centru: button#tpl.btn | PASS | - |
| T187 | lot | admin@1440x900 | layout #bf .drop-zone | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 276..1257 (latime viewport 1440), 981x89, la centru: label.drop-zone | PASS | - |
| T188 | lot | admin@1440x900 | layout #bf button.primary | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 1271..1396 (latime viewport 1440), 125x34, la centru: button.btn.primary | PASS | - |
| T189 | lot | admin@1440x900 | layout #b-f button:last-child | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 1143..1229 (latime viewport 1440), 86x26, la centru: button | PASS | - |
| T190 | lot | admin@1440x900 | layout #out a[download] | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 1239..1396 (latime viewport 1440), 157x28, la centru: a.btn.primary.small | PASS | - |
| T191 | lot | admin@1440x900 | layout pagina fara scroll orizontal | Viewport 1440x900 | Pagina nu depaseste latimea ecranului | latime document 1440 px vs viewport 1440 px | PASS | - |
| T192 | examinare | admin@1440x900 | layout #st button[data-s=in_asteptare] | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 1238..1331 (latime viewport 1440), 93x26, la centru: button.on | PASS | - |
| T193 | examinare | admin@1440x900 | layout #st button[data-s=rezolvat] | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 1331..1410 (latime viewport 1440), 79x26, la centru: button | PASS | - |
| T194 | examinare | admin@1440x900 | layout pagina fara scroll orizontal | Viewport 1440x900 | Pagina nu depaseste latimea ecranului | latime document 1440 px vs viewport 1440 px | PASS | - |
| T195 | portofoliu | admin@1440x900 | layout #flt input[name=date_from] | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 276..454 (latime viewport 1440), 178x32, la centru: input | PASS | - |
| T196 | portofoliu | admin@1440x900 | layout #flt input[name=snapshot] | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 1218..1396 (latime viewport 1440), 178x32, la centru: input | PASS | - |
| T197 | portofoliu | admin@1440x900 | layout #flt select[name=channel] | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 1029..1208 (latime viewport 1440), 178x32, la centru: select | PASS | - |
| T198 | portofoliu | admin@1440x900 | layout #ts-metric button[data-m=volume] | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 943..1001 (latime viewport 1440), 58x26, la centru: button | PASS | - |
| T199 | portofoliu | admin@1440x900 | layout #dim | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 682..813 (latime viewport 1440), 131x28, la centru: select#dim.input | PASS | - |
| T200 | portofoliu | admin@1440x900 | layout pagina fara scroll orizontal | Viewport 1440x900 | Pagina nu depaseste latimea ecranului | latime document 1440 px vs viewport 1440 px | PASS | - |
| T201 | cautare | admin@1440x900 | layout #sf input[name=q] | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 276..522 (latime viewport 1440), 246x32, la centru: input | PASS | - |
| T202 | cautare | admin@1440x900 | layout #sf select[name=grade] | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 797..920 (latime viewport 1440), 123x32, la centru: select | PASS | - |
| T203 | cautare | admin@1440x900 | layout #sf input[name=date_from] | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 1195..1318 (latime viewport 1440), 123x32, la centru: input | PASS | - |
| T204 | cautare | admin@1440x900 | layout #sf button[type=submit] | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 1328..1396 (latime viewport 1440), 68x34, la centru: button.btn.primary | PASS | - |
| T205 | cautare | admin@1440x900 | layout pagina fara scroll orizontal | Viewport 1440x900 | Pagina nu depaseste latimea ecranului | latime document 1440 px vs viewport 1440 px | PASS | - |
| T206 | asistent | admin@1440x900 | layout #af input | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 260..1319 (latime viewport 1440), 1059x38, la centru: input.input | PASS | - |
| T207 | asistent | admin@1440x900 | layout #af button | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 1327..1412 (latime viewport 1440), 85x38, la centru: button.btn.primary | PASS | - |
| T208 | asistent | admin@1440x900 | layout pagina fara scroll orizontal | Viewport 1440x900 | Pagina nu depaseste latimea ecranului | latime document 1440 px vs viewport 1440 px | PASS | - |
| T209 | monitorizare | admin@1440x900 | layout #st input[name=snapshot] | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 276..507 (latime viewport 1440), 231x32, la centru: input | PASS | - |
| T210 | monitorizare | admin@1440x900 | layout #st input[name=lgd_mult] | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 1005..1236 (latime viewport 1440), 231x32, la centru: input | PASS | - |
| T211 | monitorizare | admin@1440x900 | layout #st button | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 1248..1396 (latime viewport 1440), 148x34, la centru: button.btn.primary | PASS | - |
| T212 | monitorizare | admin@1440x900 | layout pagina fara scroll orizontal | Viewport 1440x900 | Pagina nu depaseste latimea ecranului | latime document 1440 px vs viewport 1440 px | PASS | - |
| T213 | antifrauda | admin@1440x900 | layout #mode button[data-a='1'] | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 1308..1410 (latime viewport 1440), 103x26, la centru: button | PASS | - |
| T214 | antifrauda | admin@1440x900 | layout pagina fara scroll orizontal | Viewport 1440x900 | Pagina nu depaseste latimea ecranului | latime document 1440 px vs viewport 1440 px | PASS | - |
| T215 | modele | admin@1440x900 | layout pagina fara scroll orizontal | Viewport 1440x900 | Pagina nu depaseste latimea ecranului | latime document 1440 px vs viewport 1440 px | PASS | - |
| T216 | reject | admin@1440x900 | layout pagina fara scroll orizontal | Viewport 1440x900 | Pagina nu depaseste latimea ecranului | latime document 1440 px vs viewport 1440 px | PASS | - |
| T217 | analisti | admin@1440x900 | layout #per button[data-p=h2] | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 1155..1260 (latime viewport 1440), 105x26, la centru: button | PASS | - |
| T218 | analisti | admin@1440x900 | layout #reg | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 1270..1412 (latime viewport 1440), 142x30, la centru: select#reg.input | PASS | - |
| T219 | analisti | admin@1440x900 | layout pagina fara scroll orizontal | Viewport 1440x900 | Pagina nu depaseste latimea ecranului | latime document 1440 px vs viewport 1440 px | PASS | - |
| T220 | audit | admin@1440x900 | layout #fd | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 1238..1412 (latime viewport 1440), 174x32, la centru: select#fd.input | PASS | - |
| T221 | audit | admin@1440x900 | layout pagina fara scroll orizontal | Viewport 1440x900 | Pagina nu depaseste latimea ecranului | latime document 1440 px vs viewport 1440 px | PASS | - |
| T222 | admin | admin@1440x900 | layout #kf input[name=name] | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 665..1007 (latime viewport 1440), 343x32, la centru: input | PASS | - |
| T223 | admin | admin@1440x900 | layout #kf button | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 665..1007 (latime viewport 1440), 343x34, la centru: button.btn.primary | PASS | - |
| T224 | admin | admin@1440x900 | layout #pf button | Viewport 1440x900: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 1053..1396 (latime viewport 1440), 343x34, la centru: button.btn.primary | PASS | - |
| T225 | admin | admin@1440x900 | layout pagina fara scroll orizontal | Viewport 1440x900 | Pagina nu depaseste latimea ecranului | latime document 1440 px vs viewport 1440 px | PASS | - |
| T226 | evaluare | admin@390x844 | layout #scen | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 73..373 (latime viewport 390), 300x30, la centru: select#scen.input | PASS | - |
| T227 | evaluare | admin@390x844 | layout #rnd | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 14..168 (latime viewport 390), 154x28, la centru: button#rnd.btn.small | PASS | - |
| T228 | evaluare | admin@390x844 | layout #f-client_id | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 30..360 (latime viewport 390), 330x32, la centru: input#f-client_id | PASS | - |
| T229 | evaluare | admin@390x844 | layout #cl-check | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 30..191 (latime viewport 390), 161x32, la centru: button#cl-check.btn | PASS | - |
| T230 | evaluare | admin@390x844 | layout #cl-hist | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 199..360 (latime viewport 390), 161x32, la centru: button#cl-hist.btn.ghost | PASS | - |
| T231 | evaluare | admin@390x844 | layout #dossier button[type=submit] | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 30..181 (latime viewport 390), 151x34, la centru: button.btn.primary | PASS | - |
| T232 | evaluare | admin@390x844 | layout #dossier button[type=reset] | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 189..270 (latime viewport 390), 80x34, la centru: button.btn.ghost | PASS | - |
| T233 | evaluare | admin@390x844 | layout .nav a[data-path=evaluare] | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 12..137 (latime viewport 390), 125x36, la centru: a.on | PASS | - |
| T234 | evaluare | admin@390x844 | layout #logout | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 346..378 (latime viewport 390), 32x15, la centru: a#logout | PASS | - |
| T235 | evaluare | admin@390x844 | layout .sim input[name=loan_amnt] | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 32..276 (latime viewport 390), 244x16, la centru: input | PASS | - |
| T236 | evaluare | admin@390x844 | layout .sim input[name=has_guarantor] | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 34..50 (latime viewport 390), 16x16, la centru: input | PASS | - |
| T237 | evaluare | admin@390x844 | layout pagina fara scroll orizontal | Viewport 390x844 | Pagina nu depaseste latimea ecranului | latime document 390 px vs viewport 390 px | PASS | - |
| T238 | evaluare | admin@390x844 | layout sertar Inchide | Viewport 390x844: buton Inchide din sertar | Vizibil si neacoperit | x 58..366 (latime viewport 390), 308x34, la centru: button#close.btn | PASS | - |
| T239 | lot | admin@390x844 | layout #tpl | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 14..376 (latime viewport 390), 362x34, la centru: button#tpl.btn | PASS | - |
| T240 | lot | admin@390x844 | layout #bf .drop-zone | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 90..300 (latime viewport 390), 211x89, la centru: label.drop-zone | PASS | - |
| T241 | lot | admin@390x844 | layout #bf button.primary | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 132..258 (latime viewport 390), 125x34, la centru: button.btn.primary | PASS | - |
| T242 | lot | admin@390x844 | layout #b-f button:last-child | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 324..390 (latime viewport 390), 66x26, la centru: button | PASS | - |
| T243 | lot | admin@390x844 | layout #out a[download] | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 117..275 (latime viewport 390), 157x28, la centru: a.btn.primary.small | PASS | - |
| T244 | lot | admin@390x844 | layout pagina fara scroll orizontal | Viewport 390x844 | Pagina nu depaseste latimea ecranului | latime document 514 px vs viewport 390 px | FAIL | minor |
| T245 | examinare | admin@390x844 | layout #st button[data-s=in_asteptare] | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 16..109 (latime viewport 390), 93x26, la centru: button.on | PASS | - |
| T246 | examinare | admin@390x844 | layout #st button[data-s=rezolvat] | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 117..196 (latime viewport 390), 79x26, la centru: button | PASS | - |
| T247 | examinare | admin@390x844 | layout pagina fara scroll orizontal | Viewport 390x844 | Pagina nu depaseste latimea ecranului | latime document 390 px vs viewport 390 px | PASS | - |
| T248 | portofoliu | admin@390x844 | layout #flt input[name=date_from] | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 30..360 (latime viewport 390), 330x32, la centru: input | PASS | - |
| T249 | portofoliu | admin@390x844 | layout #flt input[name=snapshot] | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 30..190 (latime viewport 390), 160x32, la centru: input | PASS | - |
| T250 | portofoliu | admin@390x844 | layout #flt select[name=channel] | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 200..360 (latime viewport 390), 160x32, la centru: select | PASS | - |
| T251 | portofoliu | admin@390x844 | layout #ts-metric button[data-m=volume] | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 300..358 (latime viewport 390), 58x26, la centru: button | PASS | - |
| T252 | portofoliu | admin@390x844 | layout #dim | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 229..360 (latime viewport 390), 131x28, la centru: select#dim.input | PASS | - |
| T253 | portofoliu | admin@390x844 | layout pagina fara scroll orizontal | Viewport 390x844 | Pagina nu depaseste latimea ecranului | latime document 390 px vs viewport 390 px | PASS | - |
| T254 | cautare | admin@390x844 | layout #sf input[name=q] | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 30..360 (latime viewport 390), 330x32, la centru: input | PASS | - |
| T255 | cautare | admin@390x844 | layout #sf select[name=grade] | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 30..190 (latime viewport 390), 160x32, la centru: select | PASS | - |
| T256 | cautare | admin@390x844 | layout #sf input[name=date_from] | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 200..360 (latime viewport 390), 160x32, la centru: input | PASS | - |
| T257 | cautare | admin@390x844 | layout #sf button[type=submit] | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 30..360 (latime viewport 390), 330x34, la centru: button.btn.primary | PASS | - |
| T258 | cautare | admin@390x844 | layout pagina fara scroll orizontal | Viewport 390x844 | Pagina nu depaseste latimea ecranului | latime document 390 px vs viewport 390 px | PASS | - |
| T259 | asistent | admin@390x844 | layout #af input | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 14..283 (latime viewport 390), 269x38, la centru: input.input | PASS | - |
| T260 | asistent | admin@390x844 | layout #af button | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 291..376 (latime viewport 390), 85x38, la centru: button.btn.primary | PASS | - |
| T261 | asistent | admin@390x844 | layout pagina fara scroll orizontal | Viewport 390x844 | Pagina nu depaseste latimea ecranului | latime document 390 px vs viewport 390 px | PASS | - |
| T262 | monitorizare | admin@390x844 | layout #st input[name=snapshot] | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 30..360 (latime viewport 390), 330x32, la centru: input | PASS | - |
| T263 | monitorizare | admin@390x844 | layout #st input[name=lgd_mult] | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 30..189 (latime viewport 390), 159x32, la centru: input | PASS | - |
| T264 | monitorizare | admin@390x844 | layout #st button | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 30..360 (latime viewport 390), 330x34, la centru: button.btn.primary | PASS | - |
| T265 | monitorizare | admin@390x844 | layout pagina fara scroll orizontal | Viewport 390x844 | Pagina nu depaseste latimea ecranului | latime document 390 px vs viewport 390 px | PASS | - |
| T266 | antifrauda | admin@390x844 | layout #mode button[data-a='1'] | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 147..249 (latime viewport 390), 103x26, la centru: button | PASS | - |
| T267 | antifrauda | admin@390x844 | layout pagina fara scroll orizontal | Viewport 390x844 | Pagina nu depaseste latimea ecranului | latime document 390 px vs viewport 390 px | PASS | - |
| T268 | modele | admin@390x844 | layout pagina fara scroll orizontal | Viewport 390x844 | Pagina nu depaseste latimea ecranului | latime document 419 px vs viewport 390 px | FAIL | minor |
| T269 | reject | admin@390x844 | layout pagina fara scroll orizontal | Viewport 390x844 | Pagina nu depaseste latimea ecranului | latime document 390 px vs viewport 390 px | PASS | - |
| T270 | analisti | admin@390x844 | layout #per button[data-p=h2] | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 201..307 (latime viewport 390), 105x26, la centru: button | PASS | - |
| T271 | analisti | admin@390x844 | layout #reg | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 14..376 (latime viewport 390), 362x30, la centru: select#reg.input | PASS | - |
| T272 | analisti | admin@390x844 | layout pagina fara scroll orizontal | Viewport 390x844 | Pagina nu depaseste latimea ecranului | latime document 390 px vs viewport 390 px | PASS | - |
| T273 | audit | admin@390x844 | layout #fd | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 14..376 (latime viewport 390), 362x200, la centru: select#fd.input | PASS | - |
| T274 | audit | admin@390x844 | layout pagina fara scroll orizontal | Viewport 390x844 | Pagina nu depaseste latimea ecranului | latime document 390 px vs viewport 390 px | PASS | - |
| T275 | admin | admin@390x844 | layout #kf input[name=name] | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 30..360 (latime viewport 390), 330x32, la centru: input | PASS | - |
| T276 | admin | admin@390x844 | layout #kf button | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 30..360 (latime viewport 390), 330x34, la centru: button.btn.primary | PASS | - |
| T277 | admin | admin@390x844 | layout #pf button | Viewport 390x844: control vizibil, in latimea ecranului, neacoperit | Caseta in viewport, elementFromPoint la centru = controlul | x 30..360 (latime viewport 390), 330x34, la centru: button.btn.primary | PASS | - |
| T278 | admin | admin@390x844 | layout pagina fara scroll orizontal | Viewport 390x844 | Pagina nu depaseste latimea ecranului | latime document 390 px vs viewport 390 px | PASS | - |
| T279 | navigare | analist | Iesire | Click pe 'Iesire' in subsolul meniului | Revine la login, tokenul local sters si sesiunea invalidata pe server (vechiul token -> 401) | formular de login afisat, token local=None, /auth/me cu vechiul token -> HTTP 401 | PASS | - |
| T280 | navigare | analist | ruta dupa iesire | Dupa iesire, navigare directa la #/audit | Se cere autentificarea | login afisat la accesarea #/audit dupa iesire | PASS | - |
| T281 | navigare | ofiter | Iesire | Click pe 'Iesire' in subsolul meniului | Revine la login, tokenul local sters si sesiunea invalidata pe server (vechiul token -> 401) | formular de login afisat, token local=None, /auth/me cu vechiul token -> HTTP 401 | PASS | - |
| T282 | navigare | ofiter | ruta dupa iesire | Dupa iesire, navigare directa la #/audit | Se cere autentificarea | login afisat la accesarea #/audit dupa iesire | PASS | - |
| T283 | navigare | admin | Iesire | Click pe 'Iesire' in subsolul meniului | Revine la login, tokenul local sters si sesiunea invalidata pe server (vechiul token -> 401) | formular de login afisat, token local=None, /auth/me cu vechiul token -> HTTP 401 | PASS | - |
| T284 | navigare | admin | ruta dupa iesire | Dupa iesire, navigare directa la #/audit | Se cere autentificarea | login afisat la accesarea #/audit dupa iesire | PASS | - |

## Rulare

```powershell
.\.venv\Scripts\python.exe C:\Users\sontu\AppData\Local\Temp\claude\s\575431628970\scratchpad\qa_buttons\run_qa.py
```

Scriptul porneste si opreste singur serverul (port 8011), recreeaza baza de lucru la fiecare rulare si iese cu cod 0 doar daca toate testele trec. Rezultatele brute sunt in `results.json`, capturile FAIL in `shots\`.
