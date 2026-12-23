# Ghid de utilizare – Credit Risk Studio

Acest ghid arată, pas cu pas, cum se pornește platforma cu Docker, cum se folosește fiecare funcție și cum se închide totul la final. Capturile de ecran sunt făcute pe versiunea actuală a platformei, cu modelul activ **crs-v2**. Toate datele din platformă sunt sintetice; nicio persoană reală nu apare în ele.

## Cuprins

1. Pornirea Docker Desktop
2. Pornirea platformei
3. Autentificarea
4. Evaluarea unei cereri
5. Scenariile de demonstrație și cererile reale
6. Evaluarea în lot (fișiere CSV)
7. Coada de examinare manuală
8. Dashboardul de portofoliu
9. Asistentul AI
10. Laboratorul de modele
11. Performanța analiștilor
12. Administrare: chei API și schimbarea parolei
13. Celelalte pagini: căutare, monitorizare, antifraudă, reject inference, audit
14. Închiderea sesiunii și oprirea Docker
15. Probleme frecvente

---

## 1. Pornirea Docker Desktop

1. Deschideți meniul Start, scrieți **Docker Desktop** și apăsați Enter.
2. Așteptați până când, în colțul din stânga jos al ferestrei Docker Desktop, apare mesajul **Engine running** (pictograma devine verde). Prima pornire după repornirea calculatorului durează de obicei 20–60 de secunde.
3. Pictograma cu balena din bara de sistem (lângă ceas) arată aceeași stare: când nu mai este animată, Docker este gata.

Verificare opțională din PowerShell:

```powershell
docker info --format "{{.ServerVersion}}"
```

Comanda afișează versiunea motorului Docker. Dacă apare o eroare de conectare, Docker Desktop nu a pornit încă.

## 2. Pornirea platformei

1. Deschideți PowerShell în folderul proiectului (în Explorer: clic dreapta pe folder → „Open in Terminal”).
2. Prima dată, și **după orice modificare a codului sursă**, rulați comanda care reconstruiește imaginea și pornește containerul:

```powershell
docker compose up -d --build
```

La pornirile următoare, fără modificări de cod, este suficient `docker compose up -d`. Dacă sărim peste `--build` după o modificare, containerul rulează în continuare imaginea veche, iar interfața nu corespunde acestui ghid.

3. Verificați starea:

```powershell
docker compose ps
```

Coloana `STATUS` trebuie să arate `Up ... (healthy)`. Starea „healthy” apare după aproximativ 20 de secunde, timpul în care se încarcă cele cinci modele. Verificarea tehnică se poate face și în browser, la http://127.0.0.1:8000/api/v1/health: răspunsul trebuie să conțină `"model_version":"crs-v2"`.

4. Deschideți în browser adresa **http://127.0.0.1:8000**.

Platforma este accesibilă doar de pe acest calculator: portul este legat la adresa `127.0.0.1`, deci alte dispozitive din rețea nu o văd. Asistentul AI folosește modelul local Ollama, care rulează tot pe acest calculator; datele nu pleacă pe internet.

## 3. Autentificarea

![Pagina de autentificare](ghid/01_autentificare.png)

Scrieți utilizatorul și parola, apoi apăsați **Intră în platformă**. Conturile de test sunt:

| Utilizator | Parolă | Rol și drepturi |
|---|---|---|
| `admin` | `Admin#2026` | administrator: toate paginile, utilizatorii, cheile API, decizia în coada manuală |
| `analist` | `Analist#2026` | analist de risc: evaluare, lot, portofoliu, modele, monitorizare, performanța analiștilor; poate consulta coada manuală, dar nu decide în ea |
| `ofiter` | `Ofiter#2026` | ofițer de credit: evaluare, lot, portofoliu și decizia finală în coada manuală; nu vede pagina „Performanța analiștilor” |

Protecția la ghicirea parolei: după **5 încercări greșite** pentru același utilizator, contul se blochează **5 minute**. Mesajul afișat spune câte minute mai sunt de așteptat; după acest interval, autentificarea cu parola corectă funcționează din nou.

Parolele inițiale trebuie schimbate (secțiunea 12) înainte ca platforma să fie folosită de altcineva decât dumneavoastră.

Numele utilizatorului conectat și rolul lui apar în stânga jos, deasupra legăturii **Ieșire**. Sub numele platformei, în stânga sus, apare versiunea modelului care decide (`model crs-v4`).

## 4. Evaluarea unei cereri

![Formularul de evaluare, cu un client activ verificat după codul fiscal](ghid/02_evaluare_formular.png)

Pagina **Evaluare cerere** este dosarul de credit. Formularul începe cu secțiunea **Clientul**, urmată de solicitant, creditul solicitat, istoricul și biroul de credit, apoi garanțiile, istoricul intern și verificările antifraudă (casete de bifat). Câmpurile marcate cu * sunt obligatorii: produsul, suma, termenul, vârsta și venitul declarat. Celelalte pot rămâne „necunoscut”, ca într-un dosar real la depunere. Dacă lipsesc informații importante, decizia este preliminară, iar platforma arată documentele care trebuie aduse și presupunerile făcute. Butonul **Golește** golește formularul; dacă apăsați **Evaluează cererea** fără câmpurile obligatorii, ele se marchează cu roșu și cererea nu se trimite.

### Clientul: codul fiscal, statutul și istoria

Câmpul **Cod fiscal** identifică clientul. În datele sintetice ale platformei, codul fiscal este codul clientului din setul de date, de forma `C0316348` (litera C urmată de șapte cifre). Scrieți codul și apăsați **Verifică clientul** (sau Enter). Platforma caută clientul la data de referință 31.12.2026 și afișează unul dintre cele patru statute:

| Statut | Ce înseamnă |
|---|---|
| **Client nou** | Codul nu are nicio cerere și niciun credit la noi. Istoricul intern se completează ca pentru un client nou. |
| **Client cunoscut** | Clientul a depus cereri, dar nu a primit niciodată un credit (de exemplu, toate au fost refuzate). |
| **Fost client** | Clientul a avut credite la noi, dar toate sunt închise. |
| **Client activ** | Clientul are cel puțin un credit în curs la noi. Ratele acestor credite se adaugă la plățile lunare existente, deci intră în calculul gradului de îndatorare. |

Lângă statut apare un rezumat: numărul de cereri și de refuzuri, creditele și cele active, ratele lunare active, întârzierea maximă și data ultimei cereri. Dacă clientul are credite cu neplată sau întârzieri de peste 30 de zile, eticheta statutului devine roșie.

Pentru un client găsit, platforma **completează automat** vârsta, situația familială, persoanele întreținute, regiunea și mediul, rezidența, ocupația, lista neagră și istoricul intern (cereri anterioare, refuzuri în 12 luni, întârzierea maximă la noi, restructurări, istoric Stage 2/3, plăți lunare existente). Câmpurile despre cererea nouă (produs, sumă, termen, venit) nu se modifică. Verificați întotdeauna câmpurile completate automat înainte de evaluare și corectați-le dacă situația reală a clientului s-a schimbat.

Butonul **Istoria clientului** devine activ după ce clientul a fost găsit și deschide fișa clientului (client 360) într-un panou lateral: cererile, creditele și comportamentul de plată. Panoul se închide cu Esc. Codul fiscal se salvează ca referință a deciziei în jurnalul de audit. La alegerea unui scenariu sau la **Golește**, statutul clientului se șterge; la **Cerere reală aleatoare**, statutul clientului cererii se afișează fără a rescrie datele cererii istorice.

În colțul din dreapta sus se află lista **Scenariu** și butonul **Cerere reală aleatoare** (secțiunea 5). La deschiderea paginii este încărcat primul scenariu, „Salariat cu venit stabil”; banda de sub titlu arată povestea lui și decizia așteptată.

Apăsați **Evaluează cererea**. În partea dreaptă apare rezultatul:

![Rezultatul evaluării](ghid/03_evaluare_rezultat.png)

- **Ștampila** arată decizia (Aprobat – verde, Aprobat condiționat și Examinare manuală – chihlimbar, Refuzat – roșu) și scorul pe scala 300–850.
- **Probabilitatea de neplată (PD)** este cifra mare. Lângă ea apar clasa de risc A–G și cele două praguri ale modelului crs-v4: **aprobare dacă PD ≤ 6,08%**, **examinare manuală dacă PD este între 6,08% și 9,11%**, refuz peste 9,11%. Rigla colorată A–G arată unde se află cererea.
- Sub ștampilă: dobânda recomandată în funcție de risc, pierderea așteptată, profitul așteptat în 12 luni, rata lunară și gradul de îndatorare (DSTI, calculat pe venitul confirmat sau, dacă acesta lipsește, pe cel declarat), LTV-ul și acoperirea cu gaj, completitudinea dosarului, suma maximă aprobabilă.
- **Aprobat condiționat: necesită documente** apare când modelul aprobă, dar dosarul este incomplet. Tabelul arată fiecare document și condiția lui: venitul minim care trebuie confirmat, valoarea minimă a evaluării gajului sau datele clientului de completat. Un refuz clar rămâne refuz.
- **Presupunerile evaluării** arată valorile folosite pentru câmpurile necunoscute (de exemplu clasa de risc tipică sau un client fără istoric la noi).
- **Explicația pentru client** este redactată de modelul AI local pe baza factorilor calculați și trebuie verificată înainte de trimitere. „Factorii exacți calculați de model” arată lista neprelucrată.
- **Regulile de eliminare** (KO1–KO9) arată dacă cererea încalcă o regulă de politică: listă neagră, vârstă minimă, vârstă la scadență, fraudă, întârziere de peste 30 de zile, restructurări, venit confirmat sub prag, grad de îndatorare peste plafon, LTV peste plafonul produsului. O regulă încălcată duce la refuz indiferent de PD.
- **Motivele deciziei** sunt contribuțiile SHAP: barele roșii cresc riscul, cele verzi îl scad.
- **Opinia fiecărui model** compară cele cinci modele (scorecard, LightGBM, XGBoost, CatBoost, rețea neuronală) cu ansamblul; `w` este ponderea fiecărui model în ansamblu.
- **Ce ar schimba decizia** arată PD-ul și decizia pentru alternative: sumă redusă, termen extins, garant, gaj.
- **Simulatorul „ce-ar fi dacă”** recalculează PD-ul în timp real când mișcați glisoarele (sumă, termen, venit) sau bifați gajul și garantul. Simulările nu se înregistrează în jurnal.

Exemplu de dosar incomplet (scenariul „Venit încă neconfirmat”): modelul aprobă, dar venitul este doar declarat, deci decizia este „Aprobat condiționat”, iar gradul de îndatorare se calculează pe venitul declarat.

![Aprobare condiționată](ghid/13_aprobat_conditionat.png)

Tabelul documentelor arată ce trebuie adus și condiția pe care trebuie să o îndeplinească, de exemplu venitul minim care trebuie confirmat:

![Documentele necesare](ghid/13b_documente_necesare.png)

Fiecare evaluare trimisă cu butonul **Evaluează cererea** se înregistrează în jurnalul de audit. O cerere cu decizia „Examinare manuală” intră automat în coada manuală (secțiunea 7).

## 5. Scenariile de demonstrație și cererile reale

Lista **Scenariu** conține 16 cereri tipice, grupate după decizia așteptată. Alegerea unui scenariu completează formularul și afișează povestea lui; apoi apăsați **Evaluează cererea**.

| Decizie așteptată | Scenarii |
|---|---|
| Aprobat | salariat cu venit stabil; familie cu credit pentru locuință cu gaj; credit auto cu aport propriu; pensionar cu împrumut mic pe termen scurt; client fidel cu refinanțare; client revenit cu plăți la timp |
| Aprobat condiționat | venit încă neconfirmat; gaj propus, încă neevaluat |
| Examinare manuală | tânăr la primul credit, online; antreprenor cu credit pentru afacere |
| Refuzat | profil riscant, cerere online; gaj evaluat sub valoarea necesară (KO9); grad de îndatorare peste plafon (KO8); semnale de fraudă (KO4); întârziere de peste 60 de zile (KO5); vârstă la scadență peste limită (KO3) |

Exemplu de cerere trimisă la examinare manuală (scenariul „Tânăr la primul credit, online”): PD-ul de 7,75% este peste pragul de aprobare și sub cel de refuz.

![Cerere trimisă la examinare manuală](ghid/04_examinare_manuala.png)

Butonul **Cerere reală aleatoare** încarcă în formular o cerere aleasă la întâmplare din setul de date (2021–2025). Banda de sub titlu arată identificatorul cererii și decizia ei istorică, pentru comparație cu decizia modelului după ce apăsați **Evaluează cererea**.

Sugestie pentru prezentare: porniți de la „Salariat cu venit stabil”, apoi alegeți „Tânăr la primul credit” sau mutați glisorul sumei în simulator și arătați cum se schimbă PD-ul, ștampila și motivele.

## 6. Evaluarea în lot (fișiere CSV)

Pagina **Evaluare în lot** scorează simultan până la 50.000 de cereri (fișier de cel mult 20 MB). Fișierele de exemplu se află în folderul proiectului `exemple\loturi`:

| Fișier | Rânduri | Ce arată |
|---|---|---|
| `01_scenarii_demonstrative.csv` | 16 | cele 16 scenarii, cu coloana `decizie_asteptata` pentru comparație |
| `02_cereri_reale_2025.csv` | 300 | cereri din perioada de test 2025, pe care modelul nu le-a văzut la antrenare |
| `03_portofoliu_mixt_150.csv` | 150 | cereri noi, variații ale scenariilor |
| `04_stres_venit_minus_30.csv` | 300 | aceleași cereri ca în fișierul 02, cu venitul confirmat redus cu 30% |
| `05_lot_cu_erori.csv` | 10 | trei rânduri cu date greșite, pentru a arăta tratarea erorilor |

Pași:

1. Trageți fișierul CSV cu mouse-ul în zona **Alegeți fișierul CSV sau trageți-l aici**, sau faceți clic pe zonă și alegeți fișierul. Numele fișierului apare în zonă.

![Încărcarea lotului](ghid/05_lot_incarcare.png)

2. Apăsați **Scorează lotul**. Apare tabloul lotului: banda de indicatori (aprobate, examinare manuală, refuzate cu numărul de reguli de eliminare încălcate, PD mediu, erori de date și durata scorării), graficele (decizii, clase de risc, distribuția PD) și tabelul rezultatelor, cu filtre pe decizie (Toate, Aprobat, Examinare manuală, Refuzat).

![Rezultatul lotului](ghid/06_lot_rezultat.png)

3. **Descarcă CSV complet** salvează rezultatul pentru toate rândurile, cu coloanele `pd`, `score`, `grade`, `knockout`, `decision`, `recommended_rate`, `error`. Fișierul se deschide direct în Excel.

Reguli pentru fișierul propriu:

- Coloanele obligatorii sunt `product`, `loan_amnt`, `term_months`, `person_age`, `person_income`. Dacă lipsește una dintre ele, lotul este respins cu un mesaj care spune ce coloană lipsește. Celelalte coloane sunt opționale; lipsa lor se tratează ca în formular (necunoscut, cu decizie preliminară și documente necesare în coloana `missing_documents`).
- Un fișier corect se construiește pornind de la **Descarcă șablonul CSV** (dreapta sus), care conține toate coloanele cunoscute.
- Separatorul poate fi virgula, punctul și virgula sau tab-ul; se deduce automat din antet. Fișierele salvate din **Excel cu setări românești** (separator `;` și virgulă zecimală, de exemplu `12,5`) sunt acceptate. Un fișier `.xlsx` trebuie mai întâi salvat ca CSV din Excel.
- Coloanele necunoscute (de exemplu `scenariu` sau `decizie_asteptata` din fișierul 01) sunt ignorate la scorare și enumerate într-o notă deasupra indicatorilor; ele rămân în tabelul rezultatelor.
- Un rând cu date greșite (de exemplu un produs inexistent sau text în locul unei sume) nu oprește lotul: primește decizia „Eroare date”, iar motivul apare în coloana `error`.

Important: cererile din zona gri ale unui lot **nu intră** în coada manuală. Lotul este o evaluare de portofoliu; el se înregistrează în jurnalul de audit, la „Loturi scorate”. Pentru ca un ofițer să decidă o anumită cerere, ea se introduce în pagina **Evaluare cerere**.

Comparați fișierele 02 și 04 pentru a arăta efectul unui șoc asupra veniturilor: PD-ul mediu crește, iar numărul aprobărilor scade.

## 7. Coada de examinare manuală

Cererile evaluate în pagina **Evaluare cerere** cu decizia „Examinare manuală” ajung automat în **Coada manuală**. Numărul celor în așteptare apare lângă numele paginii, în meniu. Decizia finală o ia un om, așa cum cere EU AI Act pentru sistemele de creditare.

![Coada manuală](ghid/07_coada_manuala.png)

1. Autentificați-vă ca `ofiter` (sau `admin`).
2. Alegeți o cerere din lista **În așteptare**; în dreapta apar PD-ul, scorul, clasa, produsul, suma, termenul, venitul confirmat, DSTI și factorii de risc.
3. Scrieți **motivarea deciziei**: este obligatorie și trebuie să aibă **cel puțin 10 caractere cu conținut** (spațiile nu se numără).
4. Apăsați **Aprobă** sau **Refuză**. Cererea trece la fila **Rezolvate**, cu decizia, ofițerul și motivarea.

Reguli de control:

- **Principiul celor patru ochi**: cine a trimis cererea nu o poate decide. Dacă deschideți o cerere trimisă chiar de dumneavoastră, formularul de decizie nu apare, ci mesajul că decizia o ia alt ofițer. De aceea, în capturile de mai sus, cererea trimisă de `analist` este decisă de `ofiter`.
- Utilizatorul `analist` poate consulta coada, dar nu poate decide.
- Dacă doi ofițeri decid aceeași cerere în același timp, doar prima decizie se înregistrează; al doilea primește mesajul că dosarul a fost deja decis.

Decizia ofițerului apare în jurnalul de audit, în coloana „Decizia ofițerului”, și în pagina „Performanța analiștilor”, la activitatea din platformă.

## 8. Dashboardul de portofoliu

![Dashboard](ghid/08_dashboard.png)

Dashboardul rezumă cele 1.000.000 de cereri din 2021–2025: neplata la 12 luni, numărul cererilor și rata de aprobare, creditele acordate, soldul, PAR30/PAR90 și pierderea așteptată. Filtrele din partea de sus (perioadă, produs, regiune, canal și **data portofoliului**) se aplică tuturor graficelor: evoluția lunară (cereri, aprobare, neplată, volum), etapele IFRS 9, defalcarea pe produs sau alt criteriu, motivele refuzului, cohortele (vintage) și matricea de tranziție.

Data portofoliului este implicit **31.12.2026**, ultima lună observată: creditele acordate în 2025 au astfel 12 luni de istoric. Soldul, PAR și etapele IFRS 9 se calculează la această dată.

Pagina **Prognoza portofoliu** arată seriile lunare (numărul cererilor, rata de neplată, PAR30) și prognoza lor pe 12 luni. Patru metode sunt comparate pe un an de test ținut deoparte: metoda naivă sezonieră, netezirea exponențială (ETS), SARIMA și Prophet. Tabelul arată erorile fiecăreia (MAE, RMSE, MAPE). Metoda cu eroarea cea mai mică este marcată „recomandat” și apare implicit în grafic; butoanele de deasupra graficului afișează prognoza oricărei alte metode. Prognoza se recalculează din linia de comandă, cu `src\crs\forecast.py`; pagina doar o afișează.

![Prognoza portofoliului](ghid/14_prognoza.png)

## 9. Asistentul AI

![Asistentul AI](ghid/09_asistent.png)

Scrieți o întrebare în limba română, de exemplu „Care este rata de neplată pe produs?” sau „Motivele refuzului”, și apăsați **Întreabă**. Modelul local transformă întrebarea într-o interogare SQL doar de citire; rezumatul cifrelor se calculează direct din rezultat, deci nu poate inventa valori. Interogarea folosită se vede deschizând „SQL”. Dacă modelul local nu rulează, subtitlul paginii spune acest lucru, iar asistentul răspunde doar la întrebările predefinite.

## 10. Laboratorul de modele

![Laboratorul de modele](ghid/10_modele.png)

Pagina arată versiunea activă (**crs-v4**) și compară cele cinci modele și ansamblul pe setul de test 2025 din setul de date v2 (134.817 credite, nevăzute la antrenare): AUC, Gini, KS, PR-AUC, Brier, PD mediu, ponderea în ansamblu și timpul de antrenare. Banda de sus arată AUC-ul ansamblului (0,8288), câștigul față de scorul actual al instituției, distanța față de plafonul teoretic (un model care ar cunoaște probabilitatea reală de neplată), rata de aprobare la prag și neplata la cererile aprobate.

Tabelul **Versiunile modelului** arată istoricul: crs-v4 este „champion” (versiunea care decide), iar crs-v3, crs-v2 și crs-v1 sunt „retras”. crs-v4 are AUC apropiat de crs-v3 (0,8288 față de 0,8294, diferență nesemnificativă), dar folosește mai puține variabile și respectă relațiile logice (vezi `reports/curatare_variabile_v3.md`). Fiecare versiune are setul ei de test; coloana „AUC pe testul platformei” le compară pe același test v2 (crs-v2: 0,8264), iar coloana „Față de activă” arată diferența doar când comparația este pe același test. Mai jos se află curbele ROC, calibrarea, curba profitului care a stabilit pragul de aprobare, importanța variabilelor, clasele de risc, echitatea pe gen și vârstă și fișa modelului (model card).

## 11. Performanța analiștilor

![Performanța analiștilor](ghid/11_analisti.png)

Pagina (vizibilă pentru `admin` și `analist`) arată cum au lucrat cei 12 analiști (cu nume fictive) la cele 76.468 de cereri examinate manual:

- **Severitate și calitate**: fiecare bulă este un analist; axa orizontală este rata de aprobare, cea verticală neplata la creditele aprobate de el. Bulele de jos sunt cele bune.
- **Puterea de separare** = neplata reală la clienții refuzați împărțită la neplata la cei aprobați. Peste 1 (verde), analistul refuză mai ales clienții care chiar nu ar fi plătit; sub 1 (roșu), refuză clienți buni și aprobă clienți răi.
- **Clasamentul** conține volumul, aprobarea, neplata, timpul pe dosar, răspunsul în 24 de ore, cererile de documente și abaterea de la recomandarea modelului. Un clic pe un rând deschide ultimele dosare ale analistului.
- **Încărcarea pe luni** și **Viteza și termenul de răspuns** arată volumul și ritmul de lucru.
- **Activitatea în platformă** conține date reale din instalarea dumneavoastră: evaluările trimise de fiecare utilizator și dosarele rezolvate în coada manuală.

Filtrele de sus aleg perioada și regiunea. Neplata reală la refuzați există doar pentru că datele sunt sintetice; într-o bancă reală ea nu se poate observa.

## 12. Administrare: chei API și schimbarea parolei

![Administrare](ghid/12_administrare.png)

Pagina **Administrare** are, pentru administrator, patru zone:

- **Utilizatori**: lista conturilor, cu rolul și data creării. Ceilalți utilizatori văd mesajul că doar administratorul vede lista.
- **Cheie API nouă**: scrieți numele integrării (de exemplu „sistem-creditare”) și apăsați **Generează**. Cheia completă se afișează **o singură dată**; copiați-o imediat. O cheie permite **doar scorarea**: antetul `X-API-Key` la `POST /api/v1/score` sau `POST /api/v1/batch`. Cu o cheie nu se pot citi portofoliul, auditul sau administrarea. Documentația API interactivă se află la http://127.0.0.1:8000/docs.
- **Chei API**: lista cheilor (numele, începutul cheii, data creării). Butonul **Revocă** dezactivează definitiv cheia, după confirmare; o cheie revocată apare cu mențiunea „revocată” și nu mai funcționează.
- **Schimbare parolă**: disponibilă pentru fiecare utilizator. Se completează **parola curentă**, parola nouă (minimum 8 caractere, cu litere și cifre, fără spații la capete, diferită de cea curentă) și repetarea ei, apoi **Salvează**. După schimbare, celelalte sesiuni deschise cu vechea parolă sunt închise.

## 13. Celelalte pagini: căutare, monitorizare, antifraudă, reject inference, audit

- **Căutare și client 360**: caută cereri după perioadă și alte criterii; un clic pe un rând deschide fișa clientului, cu cererile și creditele lui.
- **Monitorizare și stres**: stabilitatea populației (PSI) pe variabile și pe scor și testul de stres macroeconomic (șoc asupra riscului și asupra pierderii în caz de neplată), la data portofoliului aleasă.
- **Antifraudă**: coada cererilor cu scor antifraudă ridicat și anomaliile detectate cu Isolation Forest.
- **Reject inference**: estimarea riscului cererilor refuzate, pentru care neplata nu se observă.
- **Jurnal de audit**: fiecare evaluare trimisă, cu ora, utilizatorul, sursa (interfață sau API), versiunea modelului, clasa, PD-ul, **decizia sistemului** și **decizia ofițerului** (cu numele lui) sau mențiunea „în așteptare”. Lista se filtrează după decizie; un clic pe un rând arată datele de intrare și rezultatul complet. Sub listă, secțiunea **Loturi scorate** arată fiecare lot: ora, utilizatorul, fișierul, numărul de rânduri, modelul și numărul de decizii pe tip.

## 14. Închiderea sesiunii și oprirea Docker

1. În platformă, apăsați **Ieșire** (stânga jos, sub numele utilizatorului). Sesiunea se închide și jetonul de acces este șters.
2. Opriți platforma, în PowerShell, în folderul proiectului:

```powershell
docker compose down
```

Comanda oprește și șterge containerul și închide portul 8000, dar **păstrează** baza aplicației (utilizatori, parole schimbate, jurnalul deciziilor, coada manuală) în volumul Docker `crs-state`. La următorul `docker compose up -d`, totul este acolo.

3. Închideți Docker Desktop: clic dreapta pe pictograma cu balena din bara de sistem → **Quit Docker Desktop**. Astfel se eliberează memoria folosită de mașina virtuală WSL.
4. Opțional, pentru a opri și modelul AI local: clic dreapta pe pictograma Ollama din bara de sistem → **Quit Ollama**.

Atenție: `docker compose down -v` (cu `-v`) șterge și volumul `crs-state`, deci și jurnalul deciziilor și parolele schimbate. Nu folosiți `-v` decât dacă doriți o instalare curată.

## 15. Probleme frecvente

| Simptom | Cauză și soluție |
|---|---|
| `docker compose up` afișează „cannot connect to the Docker daemon” | Docker Desktop nu a pornit încă; așteptați „Engine running” și repetați comanda. |
| Interfața arată altfel decât în acest ghid | Containerul rulează o imagine veche. Rulați `docker compose up -d --build`, apoi reîncărcați pagina cu Ctrl+F5. |
| Browserul nu deschide http://127.0.0.1:8000 | Verificați `docker compose ps`; dacă starea este „starting”, așteptați 20 de secunde. Dacă portul 8000 este ocupat de `scripts\start.ps1`, opriți una dintre cele două variante. |
| „Prea multe încercări greșite” la autentificare | După 5 parole greșite contul este blocat 5 minute; așteptați intervalul afișat și folosiți parola corectă. |
| Lotul este respins cu „Lipsesc coloanele obligatorii” | Fișierul nu are una dintre coloanele `product`, `loan_amnt`, `term_months`, `person_age`, `person_income`; porniți de la **Descarcă șablonul CSV**. |
| Lotul afișează „Eroare date” la unele rânduri | Coloana `error` din rezultat spune ce valoare este greșită; corectați rândul și reîncărcați fișierul. |
| În coada manuală nu apar butoanele Aprobă și Refuză | Fie cererea a fost trimisă de dumneavoastră (principiul celor patru ochi), fie sunteți autentificat ca `analist`. Autentificați-vă cu alt cont de ofițer sau administrator. |
| Asistentul spune că modelul local nu rulează | Porniți Ollama din meniul Start; verificați cu `ollama list` că există `qwen3:4b-instruct`. |
| Butonul „Istoria clientului” este inactiv | Clientul nu a fost încă verificat sau codul fiscal nu există în date (client nou). Apăsați **Verifică clientul** după ce scrieți codul. |
| Explicația pentru client apare ca „șablon” | Este comportamentul de rezervă când Ollama nu răspunde; decizia și factorii rămân corecți. |
