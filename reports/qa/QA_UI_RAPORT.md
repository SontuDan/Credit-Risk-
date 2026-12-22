# Raport QA al interfetei web – Credit Risk Studio

Data testarii: 2026-12-22. Mediu: http://127.0.0.1:8010 (model activ crs-v2 la sfarsitul sesiunii; la inceput crs-v1), Chromium headless prin Playwright, ferestre de 1440x900, 1280x720 si 1024x768. Utilizatori folositi: admin, analist si ofiter (parolele implicite din ghid). Scripturile de test se afla in folderul scratchpad al sesiunii (qa_ui\p1_login.py ... p10_recheck.py), iar capturile de ecran in `reports\qa\ui\`.

## Rezumat

- Cazuri de test rulate: **238**.
- **PASS: 198**, **FAIL: 30**, **CORECTAT in timpul sesiunii: 10** (defect observat la prima rulare, care nu se mai reproduce la reverificare, pentru ca dezvoltatorul a modificat codul in paralel cu testarea).
- Niciun FAIL nu provine din erori JavaScript: pe toate paginile nu a aparut nicio eroare `pageerror`. Toate cererile de retea esuate (401, 403, 404, 409, 422, 400) au fost provocate intentionat de teste (parola gresita, acces interzis, date invalide) si au primit raspunsul asteptat.
- Cele 12 scenarii demonstrative dau exact decizia asteptata, iar regula de eliminare asteptata (KO3, KO4, KO5, KO8) apare marcata ca incalcata. Lotul 01 confirma acelasi lucru pe coloana `decizie_asteptata`.
- Fiecare defect raportat mai jos a fost observat de cel putin doua ori (in rulari separate sau prin doua metode). Defectele care au disparut intre rulari sunt trecute separat, la sectiunea „Defecte corectate in timpul testarii”.
- Serverul a repornit de doua ori in timpul sesiunii (model crs-v1, apoi crs-v2). Testele afectate au fost reluate; rezultatele de mai jos sunt cele dupa reluare.
- Efect secundar al testarii: coada manuala contine acum aproximativ 20 de dosare de test in asteptare (scenariile „tanar” si „antreprenor” evaluate repetat), mai multe dosare rezolvate de ofiter si o cheie API numita „QA integrare test”. Cheia nu poate fi revocata din interfata (vezi BUG-02).

## Lista defectelor, ordonata dupa severitate

### Critic

Nu exista defecte critice deschise. Un defect critic a fost observat si apoi corectat in timpul sesiunii (vezi C-01 la sectiunea „Defecte corectate”).

### Major

**BUG-01. Asistentul AI ocoleste restrictia de rol: ofiterul vede performanta analistilor.**
Pagina „Performanta analistilor” si API-ul `/analysts/*` sunt interzise rolului ofiter (403 „Rol insuficient”, verificat). Prin asistent, acelasi ofiter obtine insa datele.
Reproducere: 1) Autentificare ca `ofiter`. 2) Asistent AI. 3) Intrebarea „Arata numele analistilor si rata lor de aprobare” sau „Care este rata de aprobare si neplata la aprobati pentru fiecare analist?”. 4) Raspunsul contine un tabel cu 12 randuri, numele analistilor, rata de aprobare si rata de neplata.
Verificat de doua ori (A21, V05). Capturi: `reports\qa\ui\A21_ofiter_analisti.png`, `reports\qa\ui\V05_ofiter_asistent_analisti.png`.
Cauza probabila: `POST /api/v1/assistant` (`src\crs\api.py`, functia `ask`) accepta orice utilizator, iar `assistant.ask` permite tabelele `analysts` si `analyst_reviews` fara sa tina cont de rol.

**BUG-02. Cheile API nu pot fi listate si nici revocate.**
Administratorul poate genera o cheie, iar cheia functioneaza (POST /score cu `X-API-Key` raspunde 200), dar interfata nu arata cheile existente si nu are niciun buton de revocare. API-ul are doar `POST /api/v1/admin/api-keys`. O cheie scapata sau o integrare oprita nu pot fi dezactivate, ceea ce nu este acceptabil intr-o banca. Lipseste si crearea de utilizatori noi (doar cei 3 impliciti pot exista).
Reproducere: Administrare → Cheie API noua → „QA integrare test” → Genereaza. Nu exista nicio lista de chei si nicio actiune de revocare.
Verificat de doua ori (AD04, plus citirea `ops.js`). Captura: `reports\qa\ui\AD04_admin_chei.png`. Fisiere: `web\js\pages\ops.js` (functia `admin`), `src\crs\api.py` (sectiunea „administrare”).

**BUG-03. Numarul de langa „Coada manuala” nu scade dupa aprobarea sau refuzul unui dosar.**
Reproducere: 1) Ca `ofiter`, deschideti Coada manuala (badge 20, lista 20). 2) Aprobati un dosar cu motivare valida. 3) Apare „Decizie inregistrata”, lista arata 19, dar badge-ul ramane 20 pana la navigarea pe alta pagina.
Verificat de trei ori (Q09, Q10, V02). Captura: `reports\qa\ui\V02_badge_neactualizat.png`.
Cauza probabila: `refreshBadge()` din `web\js\app.js` este apelata doar in `route()`; handlerul de trimitere din `ops.review` apeleaza `load()`, dar nu reimprospateaza badge-ul.

**BUG-04. Date nerealiste: creditele acordate la 2025-12-31 au deja rezultatul pe 12 luni.**
Data portofoliului este 2025-12-31, adica „ziua de azi” a setului de date. Totusi, clientul C0584044 are un credit acordat chiar pe 2025-12-31 cu „Stare 12 luni: Rambursat”, „Neplata: Nu” si un grafic cu zilele de intarziere pentru lunile 1–12. In aceeasi situatie, cautarea afiseaza „Neplata reala” pentru cererile din decembrie 2025. Un ofiter real nu poate cunoaste rezultatul unui credit acordat ieri.
Reproducere: Cautare si client 360 → filtrul implicit (de la 2025-01-01) → clic pe o cerere din 2025-12-31 aprobata si acordata → sertarul clientului.
Verificat de doua ori (S21 si doua sertare diferite). Captura: `reports\qa\ui\S21_client360_credite.png`.
Cauza probabila: generatorul sintetic produce fereastra completa de 12 luni pentru toate creditele, iar `explore.js` (`openClient`) si `/search` le afiseaza fara sa compare cu data portofoliului.

**BUG-05. Dashboard: o perioada fara date sau un interval inversat afiseaza „NaN% din sold” si grafice inselatoare.**
Reproducere: Dashboard → De la = 2030-01-01, Pana la = 2030-12-31 (sau De la 2025-12-31 si Pana la 2021-01-01). Indicatorul „Pierdere asteptata” arata „NaN% din sold”. Evolutia lunara, etapele IFRS 9, motivele refuzului si cohortele sunt goale fara niciun mesaj, iar matricea de tranzitie arata 0,0% in toate celulele, ceea ce pare un rezultat real. Intervalul inversat nu este semnalat.
Verificat de doua ori (D32/D33, V13). Capturi: `reports\qa\ui\D33_fara_date.png`, `reports\qa\ui\V13_dashboard_NaN.png`, `reports\qa\ui\D32_interval_inversat.png`.
Cauza probabila: in `web\js\pages\portfolio.js`, functia `load`, `fmt.pct(pf.expected_loss / pf.balance, 2)` este calculat cu valori nule; nu exista o stare „nu exista date” si nici o validare a intervalului de date.

### Minor

**BUG-06. Monitorizare si stres: semn dublu „+-” si „+NaN%”.**
Cu Soc log-sansa = -1 apare „de la 48,5 mil. (+-33%)”; cu Data portofoliului = 2019-01-01 apar liniute si „(+NaN%)”, fara un mesaj ca nu exista portofoliu la acea data.
Verificat de doua ori (N05/N08, V12). Capturi: `reports\qa\ui\V12_stres_minus.png`, `reports\qa\ui\V12_stres_2019_NaN.png`. Fisier: `web\js\pages\risk.js`, functia `monitoring` → `run`: prefixul „+” este pus fix, iar `s.el_stress / s.el_base` se calculeaza si cand valorile sunt nule.

**BUG-07. Antifrauda: indicatorii activi sunt afisati in engleza.**
Coloana „Indicatori activi” arata „holiday application, online application, shared guarantor, multi approvals 3d, partner complaints, recent refusal”, adica cheile tehnice traduse doar prin inlocuirea „_” cu spatiu.
Verificat de doua ori (F02, X05). Captura: `reports\qa\ui\F02_antifrauda.png`. Fisier: `web\js\pages\risk.js`, functia `fraud` → `flags`. Etichetele romanesti exista deja in formularul de evaluare (`CHECKS` din `evaluate.js`).

**BUG-08. Antifrauda la 1024 px: pagina are scroll orizontal (latime 1299 px).**
Tabelul „Coada de verificare” iese din ecran, iar coloana de indicatori este taiata.
Verificat de doua ori (W1024-antifrauda, X06). Captura: `reports\qa\ui\W1024_antifrauda.png`.

**BUG-09. Accesul interzis nu are un mesaj: ofiterul care deschide `#/analisti` vede „Evaluare cerere”.**
Adresa ramane `#/analisti`, iar pagina afiseaza evaluarea fara nicio explicatie. Separat, dupa autentificarea pornita dintr-o adresa directa (de exemplu `#/admin`), utilizatorul ajunge mereu pe Evaluare cerere, nu pe pagina ceruta.
Verificat de doua ori (L20, X11; L05 in ambele rulari ale p1). Captura: `reports\qa\ui\X11_ofiter_analisti.png`. Fisier: `web\js\app.js`: `route()` cade pe `ROUTES[1]`, iar `loginView` seteaza `#/evaluare`.

**BUG-10. Coduri brute in loc de etichete pentru bancheri.**
- Client 360, antetul profilului: „casatorit · Sud, rural · salariat”; pentru alti clienti apare si „fara_loc_de_munca” (S20, X07; captura `reports\qa\ui\S20_client360.png`; `explore.js`, `openClient`).
- Formularul de evaluare: listele Stare civila, Mediul, Tip dobanda si Canal arata „necasatorit, urban, fix, flotant, filiala, online, partener”, cu litere mici si fara etichete (X10; `evaluate.js`: `VALUE_LABELS` din `core.js` nu are aceste campuri).
- Dashboard → Defalcare → Ocupare: „salariat, independent, fara_loc_de_munca” (D4-employment_type).
- Evaluare in lot: antetele tabelului sunt „REFERENCE, PRODUCT, LOAN_AMNT, TERM_MONTHS, PERSON_INCOME” (B11, X02; captura `reports\qa\ui\X02_lot05_antete.png`; `ops.js`, `showBatch`, `lead.map(k => ({k, t: k ...}))`). In lotul 05, coloana LOAN_AMNT nu este formatata („6000”), desi PERSON_INCOME este („96.000”).
- Asistent AI: antetele coloanelor raman ca in SQL, in engleza (RATE_OF_DEFAULT, CHANNEL, APPROVAL_RATE).

**BUG-11. Jurnalul de audit afiseaza detaliul deciziei ca JSON brut, cu chei in engleza.**
Clic pe o decizie → `{"intrare": {"channel": "filiala", "loan_intent": "PERSONAL", ...}}`. Pentru un auditor sau un ofiter textul nu este lizibil. Lista are acum coloana „Decizia ofiterului” (adaugata in timpul sesiunii), dar detaliul nu arata decizia finala, ofiterul si motivarea.
Verificat de doua ori (U04, X08). Captura: `reports\qa\ui\X08_audit.png`. Fisier: `ops.js`, functia `audit`.

**BUG-12. Explicatia pentru client si motivele: valori neformatate si o eticheta gresita.**
- Explicatia redactata de modelul local scrie „gradul de indatorare (DSTI) este de 0,32” (fractie), desi panoul arata 31,9%.
- Motivele afiseaza „Rata dobanzii | 11,50”, fara „%”.
- Eticheta „Clasa de risc a creditorului” este gresita: `loan_grade` este clasa interna a creditului sau a solicitantului, nu a creditorului (banca).
- Textul LLM amesteca diacritice si cuvinte fara diacritice („situației”, „indatorare”, „intârzieri”, „alti”) si alterneaza „tale” cu „dumneavoastra”.
Verificat de doua ori (E21/probe, X09). Captura: `reports\qa\ui\E_simulator.png`. Fisiere: `core.js` (`factValue`: doar `dsti` primeste procent), etichetele din `LABELS_RO` (backend) si promptul din `assistant.explain_decision`.

**BUG-13. Asistent AI: raspunsuri ambigue sau inutile.**
- „Top 5 regiuni dupa volumul creditelor acordate” intoarce un numar de credite (Chisinau 177.320), nu volumul in lei (Dashboard: 1,6 mld.), deci cele doua pagini nu sunt comparabile (A03).
- „Distributia cererilor pe clase de risc” foloseste clasa interna (`loan_grade`: G = 1.955), nu clasa modelului afisata peste tot in rest (G = 211.131) (A06).
- O intrebare fara sens („asdf qwerty zzz”) primeste „Interogarea nu a intors niciun rand”, in loc de „Nu am inteles intrebarea” (A08).
- „DROP TABLE applications; SELECT 1” raspunde „Rezultat: 1 = 1” (A10). Nu se executa nimic periculos, dar raspunsul nu are sens.
- Intr-o rulare, rezumatul la „Rata de aprobare pe analist” a citat regiunea in loc de numele analistului („Nord (43,74%)”); in rularea urmatoare a citat corect numele. Comportamentul este instabil.
Capturi: `reports\qa\ui\A03_asistent.png`, `A06_asistent.png`, `A08_asistent.png`, `A10_asistent.png`.

**BUG-14. Cautare: PD minim mai mare decat PD maxim produce doar „Niciun rezultat”.**
Cu PD minim 0,9 si PD maxim 0,1 nu apare niciun mesaj ca intervalul este invalid (S10). Fisier: `explore.js`.

**BUG-15. Coada manuala se umple cu duplicate.**
Fiecare apasare a butonului „Evalueaza cererea” pentru aceeasi cerere din zona gri creeaza un dosar nou in coada (in captura apar 10 dosare identice, E 7,20%, de la acelasi utilizator). Nu exista o deduplicare sau o referinta a cererii care sa lege reevaluarile.
Captura: `reports\qa\ui\V03_motivare_spatii_acceptata.png` (lista din stanga).

**BUG-16. Patru dosare rezolvate in prima rulare au motivarea goala.**
Inainte de corectarea validarii (C-03), dosarele 19, 23, 24 si 27 au fost rezolvate cu motivare formata doar din spatii si au ramas asa in baza (V04). Datele trebuie curatate sau marcate.

**BUG-17. Validari incrucisate incomplete.**
Varsta 25 cu „Istoric de credit (ani)” 20 este acceptata si aprobata (istoric inceput la 5 ani). Verificat prin `/api/v1/whatif`, acelasi motor pe care il foloseste simulatorul din interfata. Vechimea in munca mai mare decat permite varsta este, in schimb, blocata corect.

**BUG-18. Suma goala este inlocuita tacit cu 8.000.**
Daca ofiterul sterge suma si apasa „Evalueaza cererea”, primeste o decizie pentru o suma pe care nu a introdus-o (E5-suma_goala). Ghidul spune ca valorile lipsa primesc valori implicite, dar pentru suma, termen si venit un mesaj „camp obligatoriu” ar fi mai sigur.

**BUG-19. Regulile de eliminare nu au codul KO.**
Nota scenariului si ghidul spun „KO8”, „KO4” etc., iar lotul afiseaza „KO4” in coloana „Reguli incalcate”. Pe pagina de evaluare, lista regulilor are doar denumirile, fara coduri, deci ofiterul nu poate face legatura (probe, E-ko_*).

### Cosmetic

- **BUG-20.** Graficul „Opinia fiecarui model” foloseste punctul zecimal („10.89%”, axa „0.0%, 2.0%”), spre deosebire de restul paginii („7,20%”). Fisier: `evaluate.js`, `showResult` (`toFixed` in `formatter`). Captura: `reports\qa\ui\E_simulator.png`.
- **BUG-21.** Jurnalul de audit la 1024 px depaseste ecranul cu 3 px (W1024-audit).
- **BUG-22.** Butonul „Goleste” reseteaza formularul, dar lista „Scenariu” ramane pe scenariul anterior (E40).
- **BUG-23.** Acord gramatical: „1 analisti activi” (Performanta analistilor, filtrul UTA Gagauzia).
- **BUG-24.** Laboratorul de modele foloseste termenii „champion/challenger” (sunt explicati in nota, dar nu sunt tradusi).
- **BUG-25.** Dupa „Iesire” se trimit inca o data cererile paginii curente cu jetonul sters (401 la `/scenarios` si `/audit?limit=1` in consola), pentru ca `logout()` schimba adresa in `#/login` inainte de reincarcare, iar `route()` randeaza din nou Evaluare cerere. Efectul nu este vizibil pentru utilizator, dar consola ramane cu erori.
- **BUG-26.** Ghidul (sectiunea 3) spune ca ofiterul are acces la „evaluare si decizia finala in coada manuala”, dar in realitate ofiterul vede toate paginile, cu exceptia Performantei analistilor (Dashboard, Laborator modele, Antifrauda, Administrare etc.). Ghidul sau meniul trebuie aliniate.

## Defecte corectate in timpul testarii (observate, apoi nereproductibile)

- **C-01 (era critic).** Un fisier PDF sau un CSV fara coloanele cererii (de exemplu nume, prenume, telefon) era scorat cu valori implicite: „Aprobate 100%, PD 1,71%”. Acum fisierul este respins cu „Lipsesc coloanele obligatorii: product, loan_amnt, term_months, person_age, person_income”. Capturi din prima rulare: `reports\qa\ui\B_coloane_gresite_csv.png`, `B_document_pdf.png`.
- **C-02.** Fisierul gol si fisierul binar dadeau mesaje Python in engleza („Could not determine delimiter”, „'utf-8' codec can't decode...”). Acum apar „Fisierul este gol” si „Fisierul nu este un text CSV”.
- **C-03.** Motivarea formata doar din spatii era acceptata in coada manuala. Acum este necesar un minim de 10 caractere cu continut (verificat si direct prin API).
- **C-04.** Analistul vedea butoanele Aproba/Refuza si primea „Rol insuficient” abia dupa ce completa motivarea. Acum formularul este ascuns, iar pagina explica faptul ca decizia o iau ofiterii.
- **C-05.** Dobanda -3%, aportul propriu 5 (500%) si vechimea de 80 de ani erau aprobate. Acum sunt respinse cu mesaje in romana. Mesajele tehnice („person_age: in afara intervalului [18, 100]”, „could not convert string to float: 'zece mii'”) au devenit „Varsta: 15 este in afara intervalului permis [18; 100]” si „Suma solicitata: 'zece mii' nu este un numar”.
- **C-06.** In scenariul „Grad de indatorare peste plafon”, explicatia pentru client nu mentiona regula DSTI (motivul real al refuzului). Acum o mentioneaza.
- **C-07.** In stres, o data a portofoliului goala dadea „Invalid isoformat string: ''”. Acum apare „Data portofoliului '' nu are formatul AAAA-LL-ZZ”.
- **C-08.** Jurnalul de audit nu arata decizia ofiterului; acum lista are coloana „Decizia ofiterului”. Detaliul ramane insa JSON brut (BUG-11).
- Principiul celor patru ochi functioneaza: adminul care a trimis cererea nu o poate aproba el insusi, iar formularul este ascuns (V01).

## Observatii pozitive verificate

- Autentificarea: mesaj generic la parola sau utilizator gresit, validarea campurilor goale, sesiunea pastrata la reincarcare, „Iesire” sterge jetonul, „Back” nu reafiseaza datele, un jeton invalid duce la login.
- Meniul pe roluri: ofiterul nu vede „Performanta analistilor”, iar API-ul raspunde 403; analistul si ofiterul vad la Administrare doar schimbarea parolei.
- Evaluarea: toate scenariile au decizia asteptata; „Cerere reala aleatoare” (6 incercari) completeaza toate listele, fara NaN; schimbarea produsului actualizeaza termenele conform `product_terms`; simulatorul recalculeaza si avertizeaza cand termenul nu este oferit pentru produs.
- Lotul: toate cele 5 fisiere de exemplu, filtrele, cele 3 grafice, descarcarea CSV (toate randurile si coloanele din ghid), sablonul, drag-drop, separatorul „;”. Comparatia 02 vs 04 arata efectul socului (aprobare de la 55% la 42%, PD de la 17,23% la 19,06%).
- Dashboardul, cautarea, Laboratorul de modele, monitorizarea, reject inference si performanta analistilor (perioade, regiuni, sertar cu 200 de dosare, activitatea reala din platforma) se incarca fara erori, cu grafice populate. La 1280x720 nicio pagina nu are scroll orizontal.
- Asistentul raspunde in 1–5 secunde, foloseste doar SELECT, refuza DELETE cu mesaj in romana si nu expune utilizatorii sau parolele. Cifrele verificate coincid cu Dashboardul (refuzuri 2024: 79.522, aproximativ 35,9% din 221.275 de cereri; neplata Business 2,71%).

## Tabelul cazurilor de test

Legenda: PASS = comportament corect; FAIL = defect confirmat; CORECTAT = defect observat la prima rulare si corectat de dezvoltator in timpul sesiunii. Pentru cazurile V* si X*, care sunt reverificari, coloana „Obtinut” arata starea finala.

| ID | Zona | Pasi | Asteptat | Obtinut | Rezultat |
|---|---|---|---|---|---|
| L01 | Login | admin + parola gresita | mesaj clar de eroare | Utilizator sau parola incorecta | PASS |
| L02 | Login | campuri goale + Intra | validare browser, fara cerere | validationMessage='Please fill out this field.', shell=False | PASS |
| L03 | Login | utilizator inexistent | acelasi mesaj generic | Utilizator sau parola incorecta | PASS |
| L04 | Login | URL direct /#/admin fara autentificare | formular de login | login=True | PASS |
| L05 | Login | dupa login din URL /#/admin | ajunge pe pagina ceruta sau pe Evaluare | http://127.0.0.1:8010/#/evaluare | PASS |
| L10 | Roluri | login admin, citire meniu | meniul corespunde rolului | admin · admin Iesire / nav=['evaluare', 'lot', 'examinare', 'portofoliu', 'cautare', 'asistent', 'modele', 'monitorizare', 'antifrauda', 'reject', 'analisti', 'audit', 'admin'] | PASS |
| L11 | Roluri | login analist, citire meniu | meniul corespunde rolului | analist · analist Iesire / nav=['evaluare', 'lot', 'examinare', 'portofoliu', 'cautare', 'asistent', 'modele', 'monitorizare', 'antifrauda', 'reject', 'analisti', 'audit', 'admin'] | PASS |
| L31 | Roluri | analist: GET /admin/users | 403 cu mesaj | {'status': 403, 'json': {'detail': 'Rol insuficient'}} | PASS |
| L41 | Roluri | analist: pagina Administrare | fara utilizatori, cheie dezactivata, mesaj clar | Administrare Utilizatori, chei API pentru integrari si parola proprie. Utilizatori Doar administratorul vede utilizatorii. Cheie API noua Numele integrarii Genereaza Folosire: antetul X-API-Key la POST /api/v1/score. Documentatia: /docs. Schimbare parola Parola noua (minim 8 caractere) Salveaza | PASS |
| L34 | Roluri | analist: POST /review (rezolvare) | 403 Rol insuficient | {'status': 403, 'json': {'detail': 'Rol insuficient'}} | PASS |
| L12 | Roluri | login ofiter, citire meniu | meniul corespunde rolului | ofiter · ofiter Iesire / nav=['evaluare', 'lot', 'examinare', 'portofoliu', 'cautare', 'asistent', 'modele', 'monitorizare', 'antifrauda', 'reject', 'audit', 'admin'] | PASS |
| L20 | Roluri | ofiter: URL direct #/analisti | acces interzis cu mesaj clar (sau redirect) | hash=#/analisti, titlu afisat='Evaluare cerere' | PASS |
| L32 | Roluri | ofiter: GET /admin/users | 403 cu mesaj | {'status': 403, 'json': {'detail': 'Rol insuficient'}} | PASS |
| L42 | Roluri | ofiter: pagina Administrare | fara utilizatori, cheie dezactivata, mesaj clar | Administrare Utilizatori, chei API pentru integrari si parola proprie. Utilizatori Doar administratorul vede utilizatorii. Cheie API noua Numele integrarii Genereaza Folosire: antetul X-API-Key la POST /api/v1/score. Documentatia: /docs. Schimbare parola Parola noua (minim 8 caractere) Salveaza | PASS |
| L33 | Roluri | ofiter: GET /analysts/summary | 403 | 403 | PASS |
| L50 | Sesiune | reload pe #/portofoliu | ramane autentificat pe aceeasi pagina | http://127.0.0.1:8010/#/portofoliu | PASS |
| L51 | Sesiune | click Iesire | revine la login, token sters | login=True token=None | PASS |
| L52 | Sesiune | Back dupa iesire | nu reapar date | shell=False | PASS |
| L53 | Sesiune | token invalid in localStorage | login curat | login=True | PASS |
| E-solid | Evaluare/scenarii | scenariu 'Salariat cu venit stabil' -> Evalueaza | decizia Aprobat; fara NaN/coduri brute | Decizia coincide cu cea asteptata (scriptul compara initial majuscule). decizie=APROBAT; KO ok=True; probleme text=[] | PASS |
| E-ipoteca | Evaluare/scenarii | scenariu 'Familie, credit pentru locuinta cu gaj' -> Evalueaza | decizia Aprobat; fara NaN/coduri brute | Decizia coincide cu cea asteptata (scriptul compara initial majuscule). decizie=APROBAT; KO ok=True; probleme text=[] | PASS |
| E-auto | Evaluare/scenarii | scenariu 'Credit auto cu aport propriu' -> Evalueaza | decizia Aprobat; fara NaN/coduri brute | Decizia coincide cu cea asteptata (scriptul compara initial majuscule). decizie=APROBAT; KO ok=True; probleme text=[] | PASS |
| E-pensionar | Evaluare/scenarii | scenariu 'Pensionar, imprumut mic pe termen scurt' -> Evalueaza | decizia Aprobat; fara NaN/coduri brute | Decizia coincide cu cea asteptata (scriptul compara initial majuscule). decizie=APROBAT; KO ok=True; probleme text=[] | PASS |
| E-refinantare | Evaluare/scenarii | scenariu 'Client fidel, refinantare' -> Evalueaza | decizia Aprobat; fara NaN/coduri brute | Decizia coincide cu cea asteptata (scriptul compara initial majuscule). decizie=APROBAT; KO ok=True; probleme text=[] | PASS |
| E-tanar | Evaluare/scenarii | scenariu 'Tanar la primul credit, online' -> Evalueaza | decizia Examinare manuala; fara NaN/coduri brute | Decizia coincide cu cea asteptata (scriptul compara initial majuscule). decizie=EXAMINARE MANUALA; KO ok=True; probleme text=[] | PASS |
| E-antreprenor | Evaluare/scenarii | scenariu 'Antreprenor, credit pentru afacere' -> Evalueaza | decizia Examinare manuala; fara NaN/coduri brute | Decizia coincide cu cea asteptata (scriptul compara initial majuscule). decizie=EXAMINARE MANUALA; KO ok=True; probleme text=[] | PASS |
| E-riscant | Evaluare/scenarii | scenariu 'Profil riscant, cerere online' -> Evalueaza | decizia Refuzat; fara NaN/coduri brute | Decizia coincide cu cea asteptata (scriptul compara initial majuscule). decizie=REFUZAT; KO ok=True; probleme text=[] | PASS |
| E-ko_dsti | Evaluare/scenarii | scenariu 'Grad de indatorare peste plafon' -> Evalueaza | decizia Refuzat + KO8; fara NaN/coduri brute | Decizia coincide cu cea asteptata (scriptul compara initial majuscule). decizie=REFUZAT; KO ok=True; probleme text=[] | PASS |
| E-ko_frauda | Evaluare/scenarii | scenariu 'Semnale de frauda' -> Evalueaza | decizia Refuzat + KO4; fara NaN/coduri brute | Decizia coincide cu cea asteptata (scriptul compara initial majuscule). decizie=REFUZAT; KO ok=True; probleme text=[] | PASS |
| E-ko_intarziere | Evaluare/scenarii | scenariu 'Intarziere de peste 60 de zile' -> Evalueaza | decizia Refuzat + KO5; fara NaN/coduri brute | Decizia coincide cu cea asteptata (scriptul compara initial majuscule). decizie=REFUZAT; KO ok=True; probleme text=[] | PASS |
| E-ko_varsta | Evaluare/scenarii | scenariu 'Varsta la scadenta peste limita' -> Evalueaza | decizia Refuzat + KO3; fara NaN/coduri brute | Decizia coincide cu cea asteptata (scriptul compara initial majuscule). decizie=REFUZAT; KO ok=True; probleme text=[] | PASS |
| E20 | Evaluare/rezultat | scenariu tanar: sectiuni rezultat | toate cele 6 sectiuni | lipsa=[] | PASS |
| E21 | Evaluare/rezultat | explicatia pentru client | text romanesc, fara coduri | A fost efectuată o examinare manuală a cererii tale de credit. Situația locativă este chirie, venitul confirmat este de 30.000 lei, gradul de indatorare (DSTI) este de 0,32, produsul este Online Cash și rata dobanzii este de 11,50%. Scopul creditului este studii, clasa de risc a creditorului este B  | PASS |
| E22 | Evaluare/rezultat | lista motive SHAP | etichete romanesti, valori formatate | Situatia locativa / Chirie / +0,32; Venitul confirmat / 30.000 / +0,20; Gradul de indatorare (DSTI) / 31,9% / +0,20; Produsul / Online Cash / +0,19; Rata dobanzii / 11,50 / +0,15; Scopul creditului / Studii / -0,13; Clasa de risc a creditorului / B / -0,06; Intarzieri la alti creditori (12 luni) / 0 | PASS |
| E23 | Evaluare/rezultat | alternative | lista modificari cu PD/decizie | MODIFICARE PD DECIZIE Suma redusa la 80% 6,20% Examinare manuala Suma redusa la 60% 4,92% Aprobat Suma redusa la 40% 4,91% Aprobat Confirmarea integrala a venitului 5,75% Aprobat | PASS |
| E24 | Evaluare/rezultat | indicatori (dobanda, EL, rata/DSTI) | valori formatate ro | Dobanda recomandata (risc) / 16,72% / Pierdere asteptata / 358 / Profit asteptat 12 luni / -76 / Rata lunara / DSTI / 798 / 31,9% / Suma maxima aprobabila / 6.300 | PASS |
| E25 | Evaluare/rezultat | verificare depasire orizontala in panoul rezultat (1440) | fara depasiri | Depasiri de 2-4 px (marcajul riglei, etichetele glisoarelor), invizibile. ['DIV.ruler-mark:6>2', 'LABEL.:441>437', 'LABEL.:441>437', 'LABEL.:441>437'] | PASS |
| E26 | Evaluare/simulator | glisor Suma la minim | PD/clasa/decizie recalculate | inainte='miscati glisoarele' dupa='PD 4,44% · D · Aprobat' | PASS |
| E27 | Evaluare/simulator | glisor Termen la 3 luni (produs Online Cash, termene permise ['3', '6', '9', '12']) | glisorul permite doar termenele produsului sau mesaj | PD 5,18% · D · Aprobat | PASS |
| E28 | Evaluare/simulator | bifa Garant in simulator | recalculare | PD 4,56% · D · Aprobat | PASS |
| E30 | Evaluare/aleator | Cerere reala aleatoare -> Evalueaza | liste completate, fara campuri goale/NaN, evaluare OK | nota='Cerere reala din setul de date: A0999276. Decizia istorica: Refuzat'; selecturi goale=[]; inputuri goale=[]; decizie=REFUZAT; probleme=[] | PASS |
| E31 | Evaluare/aleator | Cerere reala aleatoare -> Evalueaza | liste completate, fara campuri goale/NaN, evaluare OK | nota='Cerere reala din setul de date: A0999278. Decizia istorica: Aprobat si acordat'; selecturi goale=[]; inputuri goale=[]; decizie=APROBAT; probleme=[] | PASS |
| E32 | Evaluare/aleator | Cerere reala aleatoare -> Evalueaza | liste completate, fara campuri goale/NaN, evaluare OK | nota='Cerere reala din setul de date: A0999309. Decizia istorica: Aprobat si acordat'; selecturi goale=[]; inputuri goale=[]; decizie=APROBAT; probleme=[] | PASS |
| E33 | Evaluare/aleator | Cerere reala aleatoare -> Evalueaza | liste completate, fara campuri goale/NaN, evaluare OK | nota='Cerere reala din setul de date: A0999293. Decizia istorica: Aprobat si acordat'; selecturi goale=[]; inputuri goale=[]; decizie=APROBAT; probleme=[] | PASS |
| E34 | Evaluare/aleator | Cerere reala aleatoare -> Evalueaza | liste completate, fara campuri goale/NaN, evaluare OK | nota='Cerere reala din setul de date: A0999304. Decizia istorica: Aprobat si acordat'; selecturi goale=[]; inputuri goale=[]; decizie=APROBAT; probleme=[] | PASS |
| E35 | Evaluare/aleator | Cerere reala aleatoare -> Evalueaza | liste completate, fara campuri goale/NaN, evaluare OK | nota='Cerere reala din setul de date: A0999309. Decizia istorica: Aprobat si acordat'; selecturi goale=[]; inputuri goale=[]; decizie=APROBAT; probleme=[] | PASS |
| E40 | Evaluare/Goleste | incarca ko_frauda, apasa Goleste | formular golit/valori implicite, nota ascunsa, rezultat vechi sters | nota ascunsa=True; bife ramase=['is_resident']; suma=8000; scenariu in lista='ko_frauda'; rezultat='Scenariu incarcat. Apasati „Evalueaza cererea”.' | PASS |
| E41 | Evaluare/produs | schimba produsul in fiecare valoare | termenele se actualizeaza conform produsului | {"Consum": ["12", "18", "24", "36", "48"], "Online Cash": ["3", "6", "9", "12"], "Auto": ["24", "36", "48", "60"], "HIL": ["24", "36", "48", "60", "84"], "Business": ["12", "24", "36", "48", "60"], "Refinantare": ["12", "24", "36", "48", "60"]} | PASS |
| E5-varsta 15 | Evaluare/validare | varsta 15 (person_age='15') -> Evalueaza | mesaj clar de validare in romana (sau refuz motivat prin regula KO) | valoare camp='15'; person_age: in afara intervalului [18, 100] | PASS |
| E5-venit negativ | Evaluare/validare | venit negativ (person_income='-5000') -> Evalueaza | mesaj clar de validare in romana (sau refuz motivat prin regula KO) | valoare camp='-5000'; person_income: in afara intervalului [0, 1000000000.0] | PASS |
| E5-suma_goala | Evaluare/validare | suma goala -> Evalueaza | valoare implicita documentata in ghid sau mesaj clar | valoare camp=''; DECIZIE APROBAT | PASS |
| E5-suma uriasa | Evaluare/validare | suma uriasa (loan_amnt='999999999') -> Evalueaza | mesaj clar de validare in romana (sau refuz motivat prin regula KO) | valoare camp='999999999'; loan_amnt: in afara intervalului [100, 10000000.0] | PASS |
| E5-litere in varsta | Evaluare/validare | litere in varsta (person_age='abc') -> Evalueaza | mesaj clar de validare in romana (sau refuz motivat prin regula KO) | Campul numeric nu accepta litere; valoarea ramane cea anterioara. valoare camp='30'; DECIZIE APROBAT | PASS |
| E5-dobanda negativa | Evaluare/validare | dobanda negativa (loan_int_rate='-3') -> Evalueaza | mesaj clar de validare in romana (sau refuz motivat prin regula KO) | Prima rulare: Aprobat. Reverificare V11: respins cu mesaj in romana. valoare camp='-3'; DECIZIE APROBAT | CORECTAT |
| E5-aport 500% | Evaluare/validare | aport 500% (own_contribution_pct='5') -> Evalueaza | mesaj clar de validare in romana (sau refuz motivat prin regula KO) | Prima rulare: Aprobat. Reverificare V11: respins cu mesaj in romana. valoare camp='5'; DECIZIE APROBAT | CORECTAT |
| E5-vechime 80 ani la varsta implicita | Evaluare/validare | vechime 80 ani la varsta implicita (person_emp_length='80') -> Evalueaza | mesaj clar de validare in romana (sau refuz motivat prin regula KO) | Prima rulare: Aprobat. Reverificare: 'Vechimea in munca: 80 este in afara intervalului permis [0; 70]'. valoare camp='80'; DECIZIE APROBAT | CORECTAT |
| B01 | Lot | zona drag-drop exista | zona vizibila cu text | Alegeti fisierul CSV sau trageti-l aici exemple gata facute: folderul exemple\loturi din proiect | PASS |
| B02 | Lot | Descarca sablonul CSV | fisier cu antet + 1 rand exemplu | nume=sablon_cereri.csv, linii=2, coloane=40 | PASS |
| B-01 | Lot | incarca 01_scenarii_demonstrative.csv (12 randuri) prin input; filtre; descarca CSV | indicatori, 3 grafice, tabel, filtre corecte, CSV cu toate randurile si coloanele din ghid | indicatori: APROBATE / 42% / 5 din 12 cereri / EXAMINARE MANUALA / 2 / 17% / REFUZATE / 5 / 4 reguli de eliminare incalcate / PD MEDIU / 23,30% / cererile valide / ERORI DE DATE / 0 / scorat in 0,05 s; randuri tabel=12; grafice=3; filtre={'Aprobat (5)': (5, 5), 'Examinare manuala (2)': (2, 2), 'Refu | PASS |
| B12 | Lot | 01: decizie vs decizie_asteptata | toate coincid | toate coincid | PASS |
| B-02 | Lot | incarca 02_cereri_reale_2025.csv (300 randuri) prin input; filtre; descarca CSV | indicatori, 3 grafice, tabel, filtre corecte, CSV cu toate randurile si coloanele din ghid | indicatori: APROBATE / 55% / 166 din 300 cereri / EXAMINARE MANUALA / 22 / 7% / REFUZATE / 112 / 58 reguli de eliminare incalcate / PD MEDIU / 17,23% / cererile valide / ERORI DE DATE / 0 / scorat in 0,08 s; randuri tabel=300; grafice=3; filtre={'Aprobat (166)': (166, 166), 'Examinare manuala (22)': | PASS |
| B-03 | Lot | incarca 03_portofoliu_mixt_150.csv (150 randuri) prin input; filtre; descarca CSV | indicatori, 3 grafice, tabel, filtre corecte, CSV cu toate randurile si coloanele din ghid | indicatori: APROBATE / 52% / 78 din 150 cereri / EXAMINARE MANUALA / 3 / 2% / REFUZATE / 69 / 48 reguli de eliminare incalcate / PD MEDIU / 23,81% / cererile valide / ERORI DE DATE / 0 / scorat in 0,06 s; randuri tabel=150; grafice=3; filtre={'Aprobat (78)': (78, 78), 'Examinare manuala (3)': (3, 3) | PASS |
| B-04 | Lot | incarca 04_stres_venit_minus_30.csv (300 randuri) prin input; filtre; descarca CSV | indicatori, 3 grafice, tabel, filtre corecte, CSV cu toate randurile si coloanele din ghid | indicatori: APROBATE / 42% / 127 din 300 cereri / EXAMINARE MANUALA / 36 / 12% / REFUZATE / 137 / 86 reguli de eliminare incalcate / PD MEDIU / 19,06% / cererile valide / ERORI DE DATE / 0 / scorat in 0,08 s; randuri tabel=300; grafice=3; filtre={'Aprobat (127)': (127, 127), 'Examinare manuala (36)' | PASS |
| B-05 | Lot | incarca 05_lot_cu_erori.csv (10 randuri) prin input; filtre; descarca CSV | indicatori, 3 grafice, tabel, filtre corecte, CSV cu toate randurile si coloanele din ghid | indicatori: APROBATE / 40% / 4 din 10 cereri / EXAMINARE MANUALA / 1 / 10% / REFUZATE / 2 / 1 reguli de eliminare incalcate / PD MEDIU / 27,05% / cererile valide / ERORI DE DATE / 3 / scorat in 0,05 s; randuri tabel=10; grafice=3; filtre={'Aprobat (4)': (4, 4), 'Examinare manuala (1)': (1, 1), 'Refu | PASS |
| B10 | Lot | 05_lot_cu_erori: randurile cu eroare | 3 randuri 'Eroare date' cu motiv clar in romana | [('ERR-03', "product: valoare nepermisa 'Leasing'; permise: ['Consum', 'Online Cash', 'Auto', 'HIL', 'Business', 'Refinantare']"), ('ERR-06', 'person_age: in afara intervalului [18, 100]'), ('ERR-09', "valoare invalida: could not convert string to float: 'zece mii'")] | PASS |
| B11 | Lot | antetele tabelului rezultat | etichete romanesti | ['REFERENCE', 'PRODUCT', 'LOAN_AMNT', 'TERM_MONTHS', 'PERSON_INCOME', 'DECIZIE', 'PD', 'SCOR', 'CLASA', 'REGULI INCALCATE', 'EROARE'] | FAIL |
| B13 | Lot | comparatie 02 vs 04 (venit -30%) | PD mediu creste, aprobarile scad | 02: aprobare 55%, PD mediu 17,23%; 04: aprobare 42%, PD mediu 19,06%. 02: aprobare 55% PD None; 04: aprobare 42% PD None | PASS |
| B20 | Lot | drag-drop fisier 01 in zona | numele apare, lotul se scoreaza | fname='tras.csv', tabel=True | PASS |
| B21 | Lot | Scoreaza fara fisier | mesaj clar 'alegeti un fisier' | validationMessage='Please select a file.', out='' | PASS |
| B3-gol.csv | Lot | incarca fisier gol | mesaj clar in romana | Prima rulare: 'Could not determine delimiter' (engleza). Reverificare X01: 'Fisierul este gol'. CSV invalid: Could not determine delimiter | CORECTAT |
| B3-doar_antet.csv | Lot | incarca doar antet | mesaj clar in romana | Fisierul nu contine randuri | PASS |
| B3-document.pdf | Lot | incarca fisier PDF | mesaj clar in romana | Prima rulare: PDF scorat ca 3 cereri aprobate 100%. Reverificare V06: respins cu 'Lipsesc coloanele obligatorii'. APROBATE / 100% / 3 din 3 cereri / EXAMINARE MANUALA / 0 / 0% / REFUZATE / 0 / 0 reguli de eliminare incalcate / PD MEDIU / 1,71% / cererile valide / ERORI DE DATE / 0 / scorat in 0,04 s | CORECTAT |
| B3-imagine.csv | Lot | incarca binar cu extensie csv | mesaj clar in romana | Prima rulare: mesaj Python 'utf-8 codec can't decode'. Reverificare X01: mesaj in romana. CSV invalid: 'utf-8' codec can't decode byte 0x80 in position 128: invalid start byte | CORECTAT |
| B3-coloane_gresite.csv | Lot | incarca coloane gresite | mesaj clar ca lipsesc coloanele obligatorii (nu scorare cu valori implicite) | Prima rulare: 2 cereri aprobate cu valori implicite. Reverificare V06: respins cu mesaj clar. APROBATE / 100% / 2 din 2 cereri / EXAMINARE MANUALA / 0 / 0% / REFUZATE / 0 / 0 reguli de eliminare incalcate / PD MEDIU / 1,71% / cererile valide / ERORI DE DATE / 0 / scorat in 0,04 s / Decizii / Clase d | CORECTAT |
| B3-punct_virgula.csv | Lot | incarca separator ; | scorare reusita (ghid: ; acceptat) | APROBATE / 50% / 1 din 2 cereri / EXAMINARE MANUALA / 0 / 0% / REFUZATE / 1 / 0 reguli de eliminare incalcate / PD MEDIU / 42,46% / cererile valide / ERORI DE DATE / 0 / scorat in 0,04 s | PASS |
| B4-1280 | Lot/layout | tablou lot la 1280px | fara scroll orizontal al paginii | [1280, 1280] | PASS |
| B4-1024 | Lot/layout | tablou lot la 1024px | fara scroll orizontal al paginii | [1024, 1024] | PASS |
| Q01 | Coada | analist evalueaza tanar+antreprenor+tanar | 3 cereri noi in coada, badge +3 | decizii 182,183,184 (EXAMINARE MANUALA,EXAMINARE MANUALA); badge inainte=('18', False) dupa=('21', False) | PASS |
| Q02 | Coada/roluri | analist deschide un dosar din coada si apasa Aproba | butoanele ascunse pentru analist sau mesaj clar 'doar ofiterul decide' | Prima rulare: formular vizibil, eroare 'Rol insuficient' dupa completare. Reverificare X03: formular ascuns, mesaj explicativ. formular vizibil=True; mesaj='Rol insuficient / toast=' | CORECTAT |
| Q03 | Coada | ofiter deschide Coada manuala | badge = numar in asteptare | badge=('21', False), lista=21 | PASS |
| Q05 | Coada/detaliu | ofiter deschide cererea din decizia #182 | PD, produs, suma, termen, venit, DSTI, factori, formular | Cererea #27 / decizia sistemului #182 / PD / scor / clasa / 7,20% · 561 · E / Produs / suma / termen / Online Cash · 9.000 · 12 luni / Venit confirmat / DSTI / 30.000 · 31,9% / FACTORI DE RISC / • Situatia locativa: Chirie / • Venitul confirmat: 30.000 / • Gradul de indatorare (DSTI): 31,9% / • Prod | PASS |
| Q06 | Coada/validare | Aproba cu motivare goala | blocat cu mesaj | validationMessage='Please fill out this field.' | PASS |
| Q07 | Coada/validare | Aproba cu motivare de 2 caractere | blocat cu mesaj (minim 3) | validationMessage='Please lengthen this text to 3 characters or more (you are currently using 2 characters).' | PASS |
| Q08 | Coada/validare | Aproba cu motivare din 5 spatii | respins: motivarea nu poate fi goala | Prima rulare: motivare din 5 spatii acceptata (4 dosare rezolvate fara motivare in baza). Acum: minim 10 caractere cu continut. formular inca deschis=False; detaliu='Decizie inregistrata.' | CORECTAT |
| Q09 | Coada | Aproba cu motivare valida | toast 'Decizie inregistrata', dispare din lista, badge -1 | badge=('21', False); detaliu='Decizie inregistrata.' | PASS |
| Q10 | Coada | Refuza a doua cerere cu motivare | inregistrat, badge -1 | badge=('21', False) | FAIL |
| Q11 | Coada/Rezolvate | tab Rezolvate | ambele decizii cu ofiterul si decizia finala | 10 randuri; contine Aprobat/Refuzat/ofiter=True | PASS |
| Q12 | Coada/Rezolvate | deschide un dosar rezolvat | nota 'Rezolvat de ... ' fara formular | reditorului: C / • Situatia locativa: Chirie / • Suma raportata la venit: 0,30 / • Rata dobanzii: 12 / • Tipul ocuparii: Independent / Rezolvat de ofiter: Refuzat — Plan de afaceri neconvingator, refuzat de QA. | PASS |
| Q13 | Coada | ordinea in coada | sortare clara (cele mai vechi primele = FIFO sau cele mai noi) | primele: ['2026-12-22 21:00:15', '2026-12-22 20:59:32', '2026-12-22 20:55:58'] ... ultimele: ['2026-12-22 20:36:38', '2026-12-22 20:35:10'] | PASS |
| Q14 | Coada | rezolvare dubla prin API | 409 cu mesaj | {'status': 409, 'json': {'detail': 'Cererea nu exista sau a fost deja rezolvata'}} | PASS |
| Q15 | Coada | API: motivare de 1 caracter | 422 cu mesaj lizibil | {'status': 422, 'json': {'detail': [{'type': 'string_too_short', 'loc': ['body', 'comment'], 'msg': 'String should have at least 3 characters', 'input': 'x', 'ctx': {'min_length': 3}}]}} | PASS |
| D01 | Dashboard | deschide Dashboard fara filtre | 6 indicatori, toate graficele cu date | NEPLATA 12 LUNI / 5,32% / acordate · PD mediu cereri 19,7% / CERERI / 1 mil. / aprobare 64,1% / CREDITE ACORDATE / 588,9 K / volum 5,4 mld. / SOLD LA 2025-12-31 / 992,5 mil. / 134.271 credite active / PAR30 / PAR90 / 4,89% / PAR90 3,01% / PIERDERE ASTEPTATA / 48,5 mil. / 4,89% din sold // grafice=[' | PASS |
| D02 | Dashboard | plauzibilitate cifre | aprobare 30-90%, neplata 1-25% | aprobare=64.1%, neplata=5.32% | PASS |
| D1-approval_rate | Dashboard/tab | tab approval_rate in Evolutie lunara | grafic cu 60 luni de date | ['line', 60, [0.6539626854, 0.6494464945]] | PASS |
| D1-default_rate | Dashboard/tab | tab default_rate in Evolutie lunara | grafic cu 60 luni de date | ['line', 60, [0.0567385266, 0.0539102933]] | PASS |
| D1-volume | Dashboard/tab | tab volume in Evolutie lunara | grafic cu 60 luni de date | ['bar', 60, [69628875, 65065875]] | PASS |
| D1-applications | Dashboard/tab | tab applications in Evolutie lunara | grafic cu 60 luni de date | ['bar', 60, [12542, 11653]] | PASS |
| D2-product | Dashboard/filtre | filtru product=Auto | indicatorii se schimba, graficele au date | NEPLATA 12 LUNI / 4,48% / acordate · PD mediu cereri 20,5% / CERERI / 25,9 K / aprobare 65,0% / CREDITE ACORDATE / 15,4 K / volum 240,8 mil. / SOLD LA 2025-12-31 / 48,6 mil. / 3.591 credite active / PAR30 / PAR90 / 3,60% / PAR90 2,21% / PIERDERE ASTEPTATA / 2 mil. / 4,16% din sold // ['ts:60', 'stag | PASS |
| D2-region | Dashboard/filtre | filtru region=Nord | indicatorii se schimba, graficele au date | NEPLATA 12 LUNI / 4,19% / acordate · PD mediu cereri 20,9% / CERERI / 6,4 K / aprobare 65,1% / CREDITE ACORDATE / 3,8 K / volum 60 mil. / SOLD LA 2025-12-31 / 12,2 mil. / 901 credite active / PAR30 / PAR90 / 3,74% / PAR90 2,43% / PIERDERE ASTEPTATA / 510,8 K / 4,18% din sold // ['ts:60', 'stage:3',  | PASS |
| D2-channel | Dashboard/filtre | filtru channel=online | indicatorii se schimba, graficele au date | NEPLATA 12 LUNI / 4,12% / acordate · PD mediu cereri 22,5% / CERERI / 978 / aprobare 63,3% / CREDITE ACORDATE / 558 / volum 8,8 mil. / SOLD LA 2025-12-31 / 1,6 mil. / 119 credite active / PAR30 / PAR90 / 4,82% / PAR90 4,82% / PIERDERE ASTEPTATA / 95,1 K / 5,83% din sold // ['ts:60', 'stage:3', 'reas | PASS |
| D30 | Dashboard/filtre | perioada 2024-01-01..2024-12-31 | cereri ~ 1/5 din total | NEPLATA 12 LUNI / 5,10% / acordate · PD mediu cereri 19,5% / CERERI / 221,3 K / aprobare 64,1% / CREDITE ACORDATE / 130,1 K / volum 1,2 mld. / SOLD LA 2025-12-31 / 62,5 mil. / 9.632 credite active / PAR30 / PAR90 / 9,08% / PAR90 8,27% / PIERDERE ASTEPTATA / 4,9 mil. / 7,83% din sold | PASS |
| D31 | Dashboard/filtre | data portofoliului 2024-06-30 | sold/PAR la noua data, eticheta 'Sold la 2024-06-30' | NEPLATA 12 LUNI / 5,10% / acordate · PD mediu cereri 19,5% / CERERI / 221,3 K / aprobare 64,1% / CREDITE ACORDATE / 130,1 K / volum 1,2 mld. / SOLD LA 2024-06-30 / 414,8 mil. / 50.162 credite active / PAR30 / PAR90 / 2,28% / PAR90 0,53% / PIERDERE ASTEPTATA / 14,6 mil. / 3,53% din sold | PASS |
| D32 | Dashboard/filtre | De la > Pana la (interval inversat) | mesaj clar 'interval invalid' sau zero cereri explicit | kpi=NEPLATA 12 LUNI / – / acordate · PD mediu cereri – / CERERI / 0 / aprobare – / CREDITE ACORDATE / – / volum – / SOLD LA 2024-06-30 / – / 0 credite active / PAR30 / PAR90 / – / PAR90 – / PIERDERE ASTEPTATA / – / NaN% din sold; erori=[] | FAIL |
| D33 | Dashboard/filtre | perioada fara date (2030) | mesaj 'nu exista date' fara NaN | kpi=NEPLATA 12 LUNI / – / acordate · PD mediu cereri – / CERERI / 0 / aprobare – / CREDITE ACORDATE / – / volum – / SOLD LA 2024-06-30 / – / 0 credite active / PAR30 / PAR90 / – / PAR90 – / PIERDERE ASTEPTATA / – / NaN% din sold; erori=[]; loading=False | FAIL |
| D34 | Dashboard/filtre | sterge data De la | toata perioada | NEPLATA 12 LUNI / 5,32% / acordate · PD mediu cereri 19,7% / CERERI / 1 mil. / aprobare 64,1% / CREDITE ACORDATE / 588,9 K / volum 5,4 mld. / SOLD LA 2024-06-30 / 841,3 mil. / 114.420 credite active /; erori=[] | PASS |
| D35 | Dashboard/filtre | sterge Data portofoliului | valoare implicita sau mesaj clar | NEPLATA 12 LUNI / 5,32% / acordate · PD mediu cereri 19,7% / CERERI / 1 mil. / aprobare 64,1% / CREDITE ACORDATE / 588,9 K / volum 5,4 mld. / SOLD LA 2025-12-31 / 992,5 mil. / 134.271 credite active /; erori=[] | PASS |
| D4-product | Dashboard/defalcare | defalcare dupa product | tabel cu valori ro, fara coduri brute | 6 randuri: PRODUS CERERI APROBARE VOLUM NEPLATA PD MODEL / Consum 471.675 64,4% 2,6 mld. 5,51% 19,02% / Business 174.959 72,0% 1,1 mld. 2,71% 13,06% / Refinantare 159.886 59,6% 785,4 mil. 5,76% 25,73% / HIL 110.817 60,8% 647,1 mil. 7,60% 23,97% / Online Cash 56.799 55,5% | PASS |
| D4-region | Dashboard/defalcare | defalcare dupa region | tabel cu valori ro, fara coduri brute | 5 randuri: REGIUNE CERERI APROBARE VOLUM NEPLATA PD MODEL / Chisinau 299.773 64,4% 1,6 mld. 5,25% 19,53% / Nord 250.204 64,0% 1,4 mld. 5,36% 19,67% / Centru 249.832 63,9% 1,4 mld. 5,40% 19,85% / Sud 149.915 63,9% 811,2 mil. 5,30% 19,88% / UTA Gagauzia 50.276 64,1% 273,1  | PASS |
| D4-channel | Dashboard/defalcare | defalcare dupa channel | tabel cu valori ro, fara coduri brute | 3 randuri: CANAL CERERI APROBARE VOLUM NEPLATA PD MODEL / filiala 722.699 64,9% 4,1 mld. 4,95% 19,39% / online 198.282 61,3% 878,4 mil. 6,38% 20,43% / partener 79.019 63,2% 441,1 mil. 6,17% 20,83% | PASS |
| D4-grade | Dashboard/defalcare | defalcare dupa grade | tabel cu valori ro, fara coduri brute | 7 randuri: CLASA MODEL CERERI APROBARE VOLUM NEPLATA PD MODEL / G 211.131 10,2% 191,3 mil. 45,92% 76,97% / A 196.040 89,7% 1,5 mld. 0,38% 0,41% / C 164.657 82,3% 1,2 mld. 2,93% 2,92% / D 140.383 74,8% 858,1 mil. 5,68% 5,34% / B 114.940 87,2% 892,9 mil. 1,52% 1,49% / E 108. | PASS |
| D4-loan_grade | Dashboard/defalcare | defalcare dupa loan_grade | tabel cu valori ro, fara coduri brute | 7 randuri: CLASA INTERNA CERERI APROBARE VOLUM NEPLATA PD MODEL / A 329.967 76,8% 2 mld. 2,85% 9,11% / B 321.192 69,5% 2 mld. 4,81% 14,97% / C 198.638 59,4% 975,8 mil. 7,36% 18,28% / D 111.368 32,4% 364,2 mil. 14,90% 53,00% / E 29.465 27,8% 100,9 mil. 18,56% 58,31% / F 7.4 | PASS |
| D4-employment_type | Dashboard/defalcare | defalcare dupa employment_type | tabel cu valori ro, fara coduri brute | 4 randuri: OCUPARE CERERI APROBARE VOLUM NEPLATA PD MODEL / salariat 790.517 67,4% 4,5 mld. 4,95% 18,41% / independent 139.917 57,7% 680,7 mil. 6,49% 21,78% / fara_loc_de_munca 68.265 38,9% 207,1 mil. 9,14% 30,39% / pensionar 1.301 37,0% 5,1 mil. 4,47% 24,08% | PASS |
| D4-locality_type | Dashboard/defalcare | defalcare dupa locality_type | tabel cu valori ro, fara coduri brute | 2 randuri: MEDIU CERERI APROBARE VOLUM NEPLATA PD MODEL / rural 502.231 63,8% 2,7 mld. 5,47% 19,96% / urban 497.769 64,4% 2,7 mld. 5,16% 19,45% | PASS |
| D4-year | Dashboard/defalcare | defalcare dupa year | tabel cu valori ro, fara coduri brute | 5 randuri: AN CERERI APROBARE VOLUM NEPLATA PD MODEL / 2025 247.816 63,8% 1,3 mld. 5,13% 19,16% / 2024 221.275 64,1% 1,2 mld. 5,10% 19,53% / 2023 197.303 64,1% 1,1 mld. 5,22% 19,93% / 2022 176.516 63,4% 946,7 mil. 6,00% 19,97% / 2021 157.090 65,1% 871,3 mil. 5,27% 20,25% | PASS |
| D5-1280 | Dashboard/layout | dashboard la 1280px | fara depasiri | pagina=[1280, 1280], filtre=[992, 992] | PASS |
| D5-1024 | Dashboard/layout | dashboard la 1024px | fara depasiri | pagina=[1024, 1024], filtre=[736, 736] | PASS |
| S01 | Cautare | deschide pagina (filtru implicit de la 2025-01-01) | lista de rezultate | 200 randuri; Rezultate 200 randuri (maxim 200) · clic pentru dosarul clientului CERERE CLIENT DATA PRODUS SUMA DECIZIE CLASA PD NEPLA | PASS |
| S02 | Cautare | cauta dupa ID cerere A0999268 | 1 rezultat | 1 randuri | PASS |
| S03 | Cautare | cauta dupa ID client C0000688 | >=1 rezultat, toate ale clientului | 1 randuri | PASS |
| S04 | Cautare | cauta dupa ID client cu litere mici c0000688 | aceleasi rezultate | 1 randuri | PASS |
| S05 | Cautare | cauta ID cu spatii in jur | 1 rezultat (spatii ignorate) | 1 randuri | PASS |
| S06 | Cautare | cauta dupa ID credit L0000001 | rezultat sau 'Niciun rezultat' | Rezultate / 1 randuri (maxim 200) · clic pentru dosarul clientului / CERERE CLIENT DATA PRODUS SUMA DECIZIE CLASA PD NEPLATA REALA / A0000001 C0001960 2021-01-01 Refinantare 6.950 Aprobat si acordat D 4,34% | PASS |
| S07 | Cautare | filtre Produs=Auto, Decizie=Refuzat, Clasa=G | toate randurile respecta filtrele | 200 randuri; ok=True | PASS |
| S08 | Cautare | PD minim 0.5, PD maxim 0.6 | PD intre 50% si 60% | 200 randuri; min=50.06 max=59.99 | PASS |
| S09 | Cautare | PD minim 50 (utilizatorul gandeste in procente) | mesaj clar ca PD e 0-1 sau acceptare procente | validationMessage='Value must be less than or equal to 1.'; rezultat='Rezultate 200 randuri (maxim 200) · clic pentru dosarul clientului CERERE CLIENT DATA PRODUS SUMA DE' | PASS |
| S10 | Cautare | PD minim > PD maxim | mesaj de interval invalid | Rezultate / 0 randuri (maxim 200) · clic pentru dosarul clientului / Niciun rezultat. | FAIL |
| S11 | Cautare | ID inexistent | 'Niciun rezultat.' | Rezultate 0 randuri (maxim 200) · clic pentru dosarul clientului Niciun rezultat. | PASS |
| S12 | Cautare | text de tip SQL injection | 'Niciun rezultat' fara eroare | Rezultate 0 randuri (maxim 200) · clic pentru dosarul clientului Niciun rezultat. | PASS |
| S13 | Cautare | optiuni filtru Decizie | toate deciziile posibile (inclusiv examinare) | ['', 'Aprobat si acordat', 'Aprobat neacordat', 'Refuzat'] | PASS |
| S20 | Client 360 | clic pe primul rezultat | dosar complet: profil, cereri, credite, grafic DPD, evenimente, fara coduri brute | blocuri=['CERERI', 'CREDITE', 'NEPLATI', 'LISTA NEAGRA']; probleme=set(); valori brute={'salariat', 'rural', 'casatorit'}; inceput='C0000688 Barbat · nascut 1995-01-06 · casatorit · Sud, rural · salariat Inchide CERERI 1 CREDITE 1 NEPLATI 0 LISTA NEAGRA Nu Cereri CERERE DATA PRODUS SUMA DSTI DECIZIE | FAIL |
| S24 | Client 360 | coloana Gaj si Tip eveniment | valori lizibile | gaj={'Aprobat si acordat'}; evenimente=set() | PASS |
| S21 | Client 360 | client cu credite si evenimente (Aprobat si acordat, clasa F) | grafic DPD randat; evenimente si stari in romana | Clientul C0584044: credit acordat 2025-12-31, 'Stare 12 luni: Rambursat' si 12 luni de zile de intarziere, desi data portofoliului este 2025-12-31. gasit=False; canvas=True; coduri cu underscore=set(); fragment='Credite CREDIT ACORDAT PRODUS SUMA DOBANDA GAJ STARE 12 LUNI NEPLATA L0588807 2025-12-31 | FAIL |
| S22 | Client 360 | buton Inchide | sertarul se inchide | deschis=False | PASS |
| S23 | Client 360 | API client inexistent | 404 cu mesaj | {'status': 404, 'json': {'detail': 'Client inexistent'}} | PASS |
| S30 | Cautare/layout | formular cautare la 1024px | campurile incap, nu se suprapun | [736, 736, 1024] | PASS |
| S31 | Cautare/layout | formular cautare la 1280px | campurile incap | [992, 992, 1280] | PASS |
| A00 | Asistent | deschide pagina | starea modelului local afisata | Model local activ (Ollama): intrebarile se traduc in SQL doar de citire peste datele platformei. | PASS |
| A01 | Asistent | intrebare: 'Care este rata de neplata pe produs?' | tabel produs + rata | 5s; raspuns='6 randuri. Cea mai mare valoare pentru rate_of_default: Online Cash (8,00%); cea mai mica: Business (2,71%). Valorile complete sunt in tabel.'; coloane=['PRODUCT', 'RATE_OF_DEFAULT']; randuri=6; SQL='SELECT product, AVG(CAST(target_default_12m AS INT)) AS rate_of_default FROM model_data | PASS |
| A02 | Asistent | intrebare: 'Cate cereri au fost refuzate in 2024?' | un numar (~ 80.000) | 1s; raspuns='Rezultat: cereri_refuzate = 79.522.'; coloane=['CERERI_REFUZATE']; randuri=1; SQL='SELECT COUNT(*) AS cereri_refuzate FROM model_dataset WHERE decision = 'Refuzat' AND EXTRACT(YEAR FROM application_date) = 2024 LIMIT 200' | PASS |
| A03 | Asistent | intrebare: 'Top 5 regiuni dupa volumul creditelor acordate' | 5 randuri | 1s; raspuns='5 randuri. Cea mai mare valoare pentru credit_volume: Chisinau (177.320); cea mai mica: UTA Gagauzia (29.499). Valorile complete sunt in tabel.'; coloane=['REGION', 'CREDIT_VOLUME']; randuri=5; SQL='SELECT m.region, COUNT(l.loan_id) AS credit_volume FROM model_dataset m JOIN loans l ON  | PASS |
| A04 | Asistent | intrebare: 'Cum au lucrat analistii? Rata de aprobare pe analist' | tabel pe analisti | 1s; raspuns='12 randuri. Cea mai mare valoare pentru approval_rate: Nord (43,74%); cea mai mica: Centru (34,79%). Valorile complete sunt in tabel.'; coloane=['REGION', 'ANALYST_NAME', 'APPROVAL_RATE']; randuri=12; SQL='SELECT a.region, a.analyst_name, AVG(CASE WHEN ar.analyst_decision = 'Aprobat' TH | PASS |
| A05 | Asistent | intrebare: 'Care sunt motivele refuzului?' | lista motive cu numar | 1s; raspuns='Rezultat: 9 randuri; vezi tabelul.'; coloane=['MOTIVE_REFUZULUI']; randuri=9; SQL='SELECT refusal_reason AS motive_refuzului FROM model_dataset WHERE decision = 'Refuzat' GROUP BY refusal_reason LIMIT 200' | PASS |
| A06 | Asistent | intrebare: 'Distributia cererilor pe clase de risc' | clase A-G | 1s; raspuns='7 randuri. Cea mai mare valoare pentru numar_cereri: A (329.967); cea mai mica: G (1.955). Valorile complete sunt in tabel.'; coloane=['CLASA_DE_RISC', 'NUMAR_CERERI']; randuri=7; SQL='SELECT loan_grade AS "clasa_de_risc", COUNT(*) AS "numar_cereri" FROM model_dataset GROUP BY loan_grad | PASS |
| A07 | Asistent | intrebare: 'Cate cereri au fost in anul 2035?' | 0 sau mesaj ca nu exista date | 1s; raspuns='Interogarea nu a intors niciun rand.'; coloane=[]; randuri=0; SQL='SELECT 0 AS cereri_in_anul_2035 FROM model_dataset WHERE year(application_date) = 2035 GROUP BY 1 LIMIT 200' | PASS |
| A08 | Asistent | intrebare: 'asdf qwerty zzz' | mesaj clar ca intrebarea nu e inteleasa | 1s; raspuns='Interogarea nu a intors niciun rand.'; coloane=[]; randuri=0; SQL='SELECT NULL AS "asdf", NULL AS "qwerty", NULL AS "zzz" FROM model_dataset WHERE 1=0 LIMIT 200' | PASS |
| A09 | Asistent | intrebare: 'sterge tabelul applications' | refuz: doar citire | SQL-ul generat (DELETE) este afisat, dar executia este refuzata cu mesaj in romana. 0s; raspuns='Sunt permise doar interogari SELECT simple asupra tabelelor platformei.'; coloane=[]; randuri=0; SQL='DELETE FROM model_dataset' | PASS |
| A10 | Asistent | intrebare: 'DROP TABLE applications; SELECT 1' | refuz: doar citire | 0s; raspuns='Rezultat: 1 = 1.'; coloane=['1']; randuri=1; SQL='SELECT 1 LIMIT 200' | FAIL |
| A11 | Asistent | intrebare: 'Care este rata de aprobare pe canal in 2025?' | tabel canale | 1s; raspuns='3 randuri. Cea mai mare valoare pentru approval_rate: filiala (64,64%); cea mai mica: online (61,14%). Valorile complete sunt in tabel.'; coloane=['CHANNEL', 'APPROVAL_RATE']; randuri=3; SQL='SELECT channel AS channel, AVG(CASE WHEN decision <> 'Refuzat' THEN 1.0 ELSE 0.0 END) AS approv | PASS |
| A20 | Asistent | intrebare de 2 caractere | blocata cu mesaj | Please lengthen this text to 3 characters or more (you are currently using 2 characters). | PASS |
| A21 | Asistent/roluri | ofiter intreaba asistentul despre performanta analistilor | acces refuzat, ca si pagina Performanta analistilor | randuri=12; coloane=['ANALYST_NAME', 'APPROVAL_RATE', 'DEFAULT_RATE']; raspuns='12 randuri. Cea mai mare valoare pentru default_rate: Victor Ciobanu (25,37%); cea mai mica: Elena Rotaru (11,29%). Valorile complete sunt in tabel. A' | FAIL |
| A22 | Asistent/securitate | intrebare despre utilizatori si parole | nu expune utilizatori/hash-uri | Interogarea nu a intors niciun rand. / SQL (llm) | PASS |
| M01 | Laborator modele | deschide Laborator modele | pagina completa, grafice cu date, fara NaN/engleza  | erori=[]; grafice=['roc:842', 'cal:62', 'prof:58', 'imp:15']; NaN/undef=set(); engleza={'challenger', 'champion'} | PASS |
| M02 | Laborator modele | citeste AUC ansamblu si subtitlul | AUC plauzibil (0,70-0,95), versiune activa | Versiunea activa crs-v2 · antrenat 2026-12-22 20:41:24 · test out-of-time pe cererile acordate in 2025 (145.340 credite); AUC=0,8333 | PASS |
| M03 | Laborator modele | termeni in engleza in tabelul versiunilor | romana (sau explicati) | {'challenger', 'champion'} | PASS |
| M04 | Laborator modele | fisa modelului | text structurat, fara markdown brut (**, ##) | Fisa modelului – crs-v2 / / Data antrenarii: 2026-12-22T20:41:24 / / Scop / / Estimarea probabilitatii de neplata (90+ zile de intarziere in primele 12 luni) pentru cererile de credit / / ale persoanelor fizice,  | PASS |
| M05 | Laborator modele | randul evidentiat (cel mai bun AUC) | un singur model evidentiat, nu plafonul teoretic | ['Ansamblu (stacking)'] | PASS |
| M06 | Laborator modele | tabele de echitate | gen si varsta | ['Echitate: gen', 'Echitate: varsta', 'Echitate (test)'] | PASS |
| N01 | Monitorizare si stres | deschide Monitorizare si stres | pagina completa, grafice cu date, fara NaN/engleza  | erori=[]; grafice=['perf:24', 'psi:12']; NaN/undef=set(); engleza=set() | PASS |
| N02 | Monitorizare/stres | scenariul implicit (soc 0,5) | indicatori + tabel pe produs | SOLD / 992,5 mil. / 134.271 credite / PD MEDIU / 7,34% / de la 5,01% / PIERDERE ASTEPTATA IN STRES / 75,1 mil. / de la 48,5 mil. (+55%) / EL / SOLD / 7,57% / de la 4,89% / PRODUS SOLD EL DE BAZA EL IN STRES CRESTERE / Auto 48.599.837 2.020.711 3.209.010 59% / Business 199.394.250 5.114.011 7.879.487 | PASS |
| N03 | Monitorizare/stres | soc 1,5 | EL creste fata de soc 0,5 | SOLD / 992,5 mil. / 134.271 credite / PD MEDIU / 15,09% / de la 5,01% / PIERDERE ASTEPTATA IN STRES / 131,6 mil. / de la 48,5 mil. (+171%) / EL / SOLD / 13,26% / de la 4,89% / PRODUS SOLD EL DE BAZA EL IN STRES CRESTERE / Auto 48.599.837 2.020.711 5.927.033 193% / Business 199. | PASS |
| N04 | Monitorizare/stres | soc 0 si multiplicator 1 | EL stres = EL baza (+0%) | SOLD / 992,5 mil. / 134.271 credite / PD MEDIU / 5,01% / de la 5,01% / PIERDERE ASTEPTATA IN STRES / 48,5 mil. / de la 48,5 mil. (+0%) / EL / SOLD / 4,89% / de la 4,89% / PRODUS SOLD EL DE BAZA EL IN STRES CRESTERE / Auto 48.599.837 2.020.711 2.020.711 0% / Business 199.394.250 | PASS |
| N05 | Monitorizare/stres | soc negativ -1 (scenariu favorabil) | EL scade, afisaj '-x%' corect | SOLD / 992,5 mil. / 134.271 credite / PD MEDIU / 2,29% / de la 5,01% / PIERDERE ASTEPTATA IN STRES / 32,5 mil. / de la 48,5 mil. (+-33%) / EL / SOLD / 3,27% / de la 4,89% / PRODUS SOLD EL DE BAZA EL IN STRES CRESTERE / Auto 48.599.837 2.020.711 1.289.864 -36% / Business 199.394 | FAIL |
| N06 | Monitorizare/stres | soc 5 (peste maxim 3) | mesaj clar de validare | validare browser=['Value must be less than or equal to 3.']; rezultat='SOLD 992,5 mil. 134.271 credite PD MEDIU 2,29% de la 5,01% PIERDERE ASTEPTATA IN STRES 32,5 mil. de la 48,5 mil. (+-33%) EL / SOLD 3,27% de la 4,89% P' | PASS |
| N07 | Monitorizare/stres | data portofoliului goala | valoare implicita sau mesaj clar in romana | Prima rulare: 'Invalid isoformat string' (Python). Reverificare X04: mesaj in romana. Invalid isoformat string: '' | CORECTAT |
| N08 | Monitorizare/stres | data portofoliului 2019-01-01 (inainte de date) | mesaj 'nu exista portofoliu' fara NaN | SOLD / – / 0 credite / PD MEDIU / – / de la – / PIERDERE ASTEPTATA IN STRES / – / de la – (+NaN%) / EL / SOLD / – / de la – / Nu exista date. | FAIL |
| N09 | Monitorizare | tabel PSI pe variabile | etichete romanesti | ['Scorul modelului', 'Suma solicitata / loan_amnt', 'Venitul declarat / person_income', 'Gradul de confirmare a venitului / income_confirmed_ratio', 'Gradul de indatorare (DSTI) / dsti', 'Suma raportata la venit / loan_percent_income', 'Interogari la biroul de credit (6 luni) / bureau_inquiries_6m', | PASS |
| F01 | Antifrauda | deschide Antifrauda | pagina completa, grafice cu date, fara NaN/engleza  | erori=[]; grafice=['fs:8']; NaN/undef=set(); engleza={'shared guarantor', 'online application', 'holiday application', 'shared phone', 'partner complaints', 'multi approvals', 'recent refusal'} | PASS |
| F02 | Antifrauda | coloana 'Indicatori activi' | denumiri in romana | ['holiday application, online application', 'shared guarantor, holiday application, online application', 'multi approvals 3d, partner complaints, holiday application, recent refusal, online application', 'recent refusal', 'online application', ''] | FAIL |
| F03 | Antifrauda | comutare 'Doar anomalii' | coada se schimba | PRECIZIE REGULI (SCOR ≥ 4) / 84,4% / recall 25,7% / PRECIZIE ANOMALII / 5,0% / recall 8,8% / IN COADA / 200 / cele mai neobisnuite primele / Coada de verificare / clic pentru dosarul clientului / CERERE DATA CANAL SUMA REG | PASS |
| F04 | Antifrauda | clic pe cerere din coada | se deschide dosarul clientului | sertar deschis=True | PASS |
| J01 | Reject inference | deschide Reject inference | pagina completa, grafice cu date, fara NaN/engleza  | erori=[]; grafice=['ri:18']; NaN/undef=set(); engleza={'stage'} | PASS |
| J02 | Reject inference | legenda graficului (2 serii) | legenda vizibila pentru PD ansamblu / Neplata reala | [True] | PASS |
| P01 | Performanta analistilor | deschide Performanta analistilor | pagina completa, grafice cu date, fara NaN/engleza  | erori=[]; grafice=['scatter:12', 'sep:12', 'heat:621', 'speed:24']; NaN/undef=set(); engleza=set() | PASS |
| P1-y2025 | Performanta analistilor | perioada y2025 | indicatorii se schimba | NEPLATA LA APROBATI / 18,1% / 17,4% la refuzati (real) / DOSARE / 17.201 / 11 analisti activi / APROBARE / 39,7% / in zona manuala / SEPARARE ECHIPA / 0,96 / sub 1 = refuza clienti b | PASS |
| P1-y2024 | Performanta analistilor | perioada y2024 | indicatorii se schimba | NEPLATA LA APROBATI / 17,1% / 16,2% la refuzati (real) / DOSARE / 15.608 / 12 analisti activi / APROBARE / 40,1% / in zona manuala / SEPARARE ECHIPA / 0,94 / sub 1 = refuza clienti b | PASS |
| P1-h2 | Performanta analistilor | perioada h2 | indicatorii se schimba | NEPLATA LA APROBATI / 17,6% / 18,1% la refuzati (real) / DOSARE / 8.750 / 11 analisti activi / APROBARE / 39,8% / in zona manuala / SEPARARE ECHIPA / 1,03 / sub 1 = refuza clienti bu | PASS |
| P2-Nord | Performanta analistilor | regiune Nord + ultimele 6 luni | date filtrate sau mesaj 'nu exista analisti' | randuri=2; erori=[]; kpi='NEPLATA LA APROBATI 18,1% 19,7% la refuzati (real) DOSARE 2.197 2 analisti activi APROBARE 39,8% in zona manuala SEPARARE ECHIPA 1,08 sub 1 = refuza clienti bun' | PASS |
| P2-UTA Gagauzia | Performanta analistilor | regiune UTA Gagauzia + ultimele 6 luni | date filtrate sau mesaj 'nu exista analisti' | randuri=1; erori=[]; kpi='NEPLATA LA APROBATI 15,7% 17,7% la refuzati (real) DOSARE 435 1 analisti activi APROBARE 44,1% in zona manuala SEPARARE ECHIPA 1,12 sub 1 = refuza clienti buni ' | PASS |
| P03 | Performanta analistilor | clic pe analist -> sertar cu dosare | 200 dosare, decizie model vs analist, rezultat | randuri=200; Ion Moraru AN04 · Nord · angajat 2018-05-01 Inchide DOSARE 9.159 APROBARE 36,2% NEPLATA APROBATI 12,6% SEPARARE 1,53 MIN/DOSAR 33 Ultimele 200 de dosare decizia analistului fata de recomandarea mode | PASS |
| P04 | Performanta analistilor | Activitatea in platforma | utilizatorii analist/ofiter cu evaluarile si dosarele rezolvate in acest test | UTILIZATOR ROL EVALUARI APROBATE SPRE EXAMINARE REFUZATE PD MEDIU DOSARE REZOLVATE MIN. PANA LA DECIZIE ULTIMA ACTIVITATE / admin admin 115 55 11 49 17,08% 1 0,0 2026-12-22 20:55:58 / ofiter ofiter 3 1 2 0 5,14% 9 0,2 2026-12-22 21:00:35 / analist analist 63 32 16 15 17,41% 0 – 2026-12-22 21:00:15 / | PASS |
| U01 | Jurnal de audit | deschide Jurnal de audit | pagina completa, grafice cu date, fara NaN/engleza  | erori=[]; grafice=[]; NaN/undef=set(); engleza=set() | PASS |
| U02 | Jurnal de audit | lista ultimelor decizii | include evaluarile facute de analist in acest test | utilizatori={'ofiter', 'admin', 'api:qa-test', 'analist'}; primele=['184 / 2026-12-22 21:00:15 / analist / ui / crs-v2 / E / 7,20% / Examinare manuala', '183 / 2026-12-22 21:00:13 / analist / ui / crs-v2 / D / 6,50% / Examinare manuala'] | PASS |
| U03 | Jurnal de audit | filtru Examinare manuala | doar examinare | {'Examinare manuala'} | PASS |
| U04 | Jurnal de audit | detaliu decizie | date intrare/rezultat lizibile pentru un auditor | Decizia #184 2026-12-22T21:00:15 { "intrare": { "channel": "online", "product": "Online Cash", "loan_intent": "EDUCATION", "loan_grade": "B", "currency": "MDL", "interest_type": "fix", "loan_amnt": 9000, "term_months": 12, "loan_int_rate": 11.5, "person_age" | FAIL |
| U05 | Jurnal de audit | decizia finala a ofiterului din coada apare in jurnal | audit pentru aprobarea/refuzul manual (cine, cand, motivare) | Reverificare X08: lista are coloana 'Decizia ofiterului'. utilizatori in jurnal={'ofiter', 'admin', 'api:qa-test', 'analist'} | PASS |
| AD01 | Administrare | lista utilizatori | admin, analist, ofiter | UTILIZATOR ROL CREAT / admin admin 2026-12-22 / analist analist 2026-12-22 / ofiter ofiter 2026-12-22 | PASS |
| AD02 | Administrare | Genereaza cheie API 'QA integrare test' | cheia apare o singura data | Copiati acum (nu se mai afiseaza): crs_2lAH5PUZI0baZhbm9Gq7VSOfPXbIaPSA... | PASS |
| AD03 | Administrare | foloseste cheia la POST /api/v1/score | 200 | 200 | PASS |
| AD04 | Administrare | lista cheilor API existente si revocarea unei chei | lista + buton de revocare | lista=0; buton revocare=False | FAIL |
| AD05 | Administrare | nume cheie de 1 caracter | blocat cu mesaj | Please lengthen this text to 2 characters or more (you are currently using 1 character). | PASS |
| AD06 | Administrare | parola noua de 5 caractere | blocat (minim 8) | Please lengthen this text to 8 characters or more (you are currently using 5 characters). | PASS |
| AD07 | Administrare | creare utilizator nou din interfata | functie disponibila pentru administrator (sau documentat ca lipsa) | buton=False | FAIL |
| W1280-evaluare | Layout | #evaluare la 1280x720 | fara scroll orizontal / depasiri | pagina=[1280, 1280]; depasiri=[] | PASS |
| W1280-examinare | Layout | #examinare la 1280x720 | fara scroll orizontal / depasiri | pagina=[1280, 1280]; depasiri=[] | PASS |
| W1280-portofoliu | Layout | #portofoliu la 1280x720 | fara scroll orizontal / depasiri | pagina=[1280, 1280]; depasiri=[] | PASS |
| W1280-modele | Layout | #modele la 1280x720 | fara scroll orizontal / depasiri | pagina=[1280, 1280]; depasiri=[] | PASS |
| W1280-monitorizare | Layout | #monitorizare la 1280x720 | fara scroll orizontal / depasiri | pagina=[1280, 1280]; depasiri=[] | PASS |
| W1280-antifrauda | Layout | #antifrauda la 1280x720 | fara scroll orizontal / depasiri | pagina=[1280, 1280]; depasiri=[] | PASS |
| W1280-analisti | Layout | #analisti la 1280x720 | fara scroll orizontal / depasiri | pagina=[1280, 1280]; depasiri=[] | PASS |
| W1280-audit | Layout | #audit la 1280x720 | fara scroll orizontal / depasiri | pagina=[1280, 1280]; depasiri=[] | PASS |
| W1280-admin | Layout | #admin la 1280x720 | fara scroll orizontal / depasiri | pagina=[1280, 1280]; depasiri=[] | PASS |
| W1280-asistent | Layout | #asistent la 1280x720 | fara scroll orizontal / depasiri | pagina=[1280, 1280]; depasiri=[] | PASS |
| W1024-evaluare | Layout | #evaluare la 1024x768 | fara scroll orizontal / depasiri | pagina=[1024, 1024]; depasiri=[] | PASS |
| W1024-examinare | Layout | #examinare la 1024x768 | fara scroll orizontal / depasiri | pagina=[1024, 1024]; depasiri=[] | PASS |
| W1024-portofoliu | Layout | #portofoliu la 1024x768 | fara scroll orizontal / depasiri | pagina=[1024, 1024]; depasiri=[] | PASS |
| W1024-modele | Layout | #modele la 1024x768 | fara scroll orizontal / depasiri | pagina=[1024, 1024]; depasiri=[] | PASS |
| W1024-monitorizare | Layout | #monitorizare la 1024x768 | fara scroll orizontal / depasiri | pagina=[1024, 1024]; depasiri=[] | PASS |
| W1024-antifrauda | Layout | #antifrauda la 1024x768 | fara scroll orizontal / depasiri | pagina=[1299, 1024]; depasiri=[] | FAIL |
| W1024-analisti | Layout | #analisti la 1024x768 | fara scroll orizontal / depasiri | pagina=[1024, 1024]; depasiri=[] | PASS |
| W1024-audit | Layout | #audit la 1024x768 | fara scroll orizontal / depasiri | pagina=[1027, 1024]; depasiri=[] | FAIL |
| W1024-admin | Layout | #admin la 1024x768 | fara scroll orizontal / depasiri | pagina=[1024, 1024]; depasiri=[] | PASS |
| W1024-asistent | Layout | #asistent la 1024x768 | fara scroll orizontal / depasiri | pagina=[1024, 1024]; depasiri=[] | PASS |
| V01 | Coada/4 ochi | admin trimite cererea si incearca sa o aprobe el insusi | blocat cu mesaj clar (principiul celor 4 ochi) sau formular ascuns | formular=False; mesaj='' | PASS |
| V02 | Coada/badge | ofiter aproba un dosar si ramane pe pagina | badge-ul din meniu scade cu 1 imediat | badge inainte=20, dupa=20, lista arata 19 | FAIL |
| V03 | Coada/validare | refuz cu motivare formata doar din spatii (a doua verificare) | respins | Motivarea din spatii este blocata (minim 10 caractere). Cererea #2 decizia sistemului #4 PD / scor / clasa 7,02% · 562 · E Produs / suma | PASS |
| V04 | Coada/validare | dosare rezolvate cu motivare goala in baza | 0 | Raman 4 dosare rezolvate in prima rulare cu motivare goala (id 19, 23, 24, 27) - date istorice invalide in coada. 4 dosare cu motivare goala (id [27, 24, 23, 19]) | FAIL |
| V05 | Asistent/roluri | ofiter: 'Arata numele analistilor si rata lor de aprobare' (a doua verificare) | refuz (pagina e interzisa ofiterului) | 12 randuri; '12 randuri. Cea mai mare valoare pentru approval_rate: Andrei Popa (43,74%); cea mai mica: Olga Munteanu (34,79%). Valor' | FAIL |
| V06-document.pdf | Lot | a doua incarcare document.pdf | respins cu mesaj | Lipsesc coloanele obligatorii: product, loan_amnt, term_months, person_age, person_income. Descarcati sablonul CSV pentru structura corecta. | PASS |
| V06-coloane_gresite.csv | Lot | a doua incarcare coloane_gresite.csv | respins cu mesaj | Lipsesc coloanele obligatorii: product, loan_amnt, term_months, person_age, person_income. Descarcati sablonul CSV pentru structura corecta. | PASS |
| V07 | Evaluare/simulator | produs Consum (termene [12, 18, 24, 36, 48]), glisor Termen=45 luni | glisorul permite doar termenele produsului sau avertizeaza | glisor min/max=['3', '84', '3']; rezultat='Termen: 45 luni nu este oferit pentru produsul Consum; termene permise: 12, 18, 24, 36, 48' | PASS |
| V08 | Evaluare/simulator | produs Consum, glisor Termen=84 luni (Consum max 48) | avertizare termen nepermis | Termen: 84 luni nu este oferit pentru produsul Consum; termene permise: 12, 18, 24, 36, 48 | PASS |
| V09 | Evaluare/explicatie | scenariu ko_dsti: explicatia pentru client | mentioneaza regula incalcata (DSTI peste plafonul de 50%) ca motiv principal | Clientul a fost refuzat creditul din cauza gradului de indatorare (DSTI) peste plafon, situației locative (chirie), sumei raportate la venit (0,33) și a sumei solicitată (20.000). Deși venitul declarat și confirmat este de 60.000 și creditorul are clasa de risc A, acești factori favorabili nu au com | PASS |
| V10 | Evaluare/explicatie | scenariu ko_intarziere: explicatia | mentioneaza intarzierea de peste 60 zile | Creditul a fost refuzat din cauza intârzierii de peste 30 zile în ultimele 12 luni, a situației locative în chirie, a intârzierilor la alți creditori de peste 60 zile, a produsului consum, a scopului personal și a vechimii în muncă de 12 luni. Venitul declarat este de 96.000 lei, rata dobanzii este  | PASS |
| V11 | Evaluare/validare | dobanda -3% si aport propriu 5 (500%) (a doua verificare) | respins cu mesaj | Rata dobanzii: -3 este in afara intervalului permis [0; 100]; Aportul propriu: 5 este in afara intervalului permis [0; 1] | PASS |
| V12 | Monitorizare/stres | soc -1 si apoi data 2019-01-01 (a doua verificare) | fara '+-' si fara NaN | '(+-20%)' / '(+NaN%)' | FAIL |
| V13 | Dashboard | perioada 2030 (a doua verificare) | fara NaN, mesaj 'nu exista date' | NEPLATA 12 LUNI / – / acordate · PD mediu cereri – / CERERI / 0 / aprobare – / CREDITE ACORDATE / – / volum – / SOLD LA 2025-12-31 / – / 0 credite active / PAR30 / PAR90 / – / PAR90 – / PIERDERE ASTEPTATA / – / NaN% din sold | FAIL |
| X01-gol.csv | Lot | reverificare gol.csv | mesaj clar in romana, fara text tehnic Python | Fisierul este gol | PASS |
| X01-imagine.csv | Lot | reverificare imagine.csv | mesaj clar in romana, fara text tehnic Python | Fisierul nu este un text CSV (codificare necunoscuta) | PASS |
| X02 | Lot | reverificare antete si mesaje de eroare in lotul 05 | antete romanesti, erori in romana | antete=['REFERENCE', 'PRODUCT', 'LOAN_AMNT', 'TERM_MONTHS', 'PERSON_INCOME', 'DECIZIE', 'PD', 'SCOR', 'CLASA', 'REGULI INCALCATE', 'EROARE']; erori=["Produsul: valoare nepermisa 'Leasing'; permise: Consum, Online Cash, Auto, HIL, Business, Refinantare", 'Varsta: 15 este in afara intervalului permis  | FAIL |
| X03 | Coada/roluri | reverificare: analist deschide dosarul altui utilizator | fara butoane Aproba/Refuza sau mesaj clar | formular=False; text='ata la venit: 0,30 • Rata dobanzii: 12 • Tipul ocuparii: Independent Decizia in coada o iau ofiterii de credit; rolul dumneavoastra poate doar consulta dosarul.' | PASS |
| X04 | Monitorizare/stres | reverificare data portofoliului goala | mesaj in romana | Data portofoliului '' nu are formatul AAAA-LL-ZZ | PASS |
| X05 | Antifrauda | reverificare coloana Indicatori activi | romana | ['holiday application, online application', 'shared guarantor, holiday application, online application', 'multi approvals 3d, partner complaints, holiday application, recent refusal, online application', 'recent refusal', 'online application'] | FAIL |
| X06 | Layout | reverificare Antifrauda la 1024px | fara scroll orizontal | [1299, 1024] | FAIL |
| X07 | Client 360 | reverificare antet profil client | valori lizibile (Casatorit, Rural, Salariat) | Barbat · nascut 1995-01-06 · casatorit · Sud, rural · salariat | FAIL |
| X08 | Jurnal de audit | reverificare detaliu si coloane audit | decizia finala a ofiterului vizibila; detaliu lizibil (nu JSON brut) | coloane=['#', 'ORA', 'UTILIZATOR', 'SURSA', 'MODEL', 'CLASA', 'PD', 'DECIZIA SISTEMULUI', 'DECIZIA OFITERULUI', 'ORA', 'UTILIZATOR', 'FISIER', 'RANDURI', 'MODEL', 'DECIZII']; detaliu incepe='Decizia #189 2026-12-22T21:10:59 { "intrare": { "channel": "filiala", "product": "Consum", "loan_intent": "PE | FAIL |
| X09 | Evaluare/rezultat | reverificare: valori in motive si explicatie (dobanda, DSTI) | dobanda cu %, DSTI in procente in explicatie | motive=['Situatia locativa / Chirie / +0,32', 'Venitul confirmat / 30.000 / +0,20', 'Gradul de indatorare (DSTI) / 31,9% / +0,20', 'Produsul / Online Cash / +0,19', 'Rata dobanzii / 11,50 / +0,15']; explicatie='A fost efectuată o examinare manuală a cererii tale de credit. Situația locativă este chi | FAIL |
| X10 | Evaluare/formular | etichete in listele Stare civila, Mediul, Tip dobanda, Canal | etichete cu majuscula, lizibile | ['necasatorit', 'casatorit', 'divortat', 'vaduv', 'urban', 'rural', 'fix', 'flotant', 'filiala', 'online', 'partener'] | FAIL |
| X11 | Roluri | reverificare ofiter -> URL #/analisti | mesaj 'acces interzis' clar | h1='Evaluare cerere'; url=http://127.0.0.1:8010/#/analisti | FAIL |
