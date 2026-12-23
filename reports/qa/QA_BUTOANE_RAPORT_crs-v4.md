# Raport QA - controalele interfetei, platforma pe modelul crs-v4

Data rularii: 23.12.2026. Rularea verifica platforma dupa trecerea pe modelul crs-v4 (setul de variabile v3, v2 curatat, cu monotonie) (dosar partial, decizie conditionata, garantii, istoric intern). Scriptul este acelasi ca la raportul din 22.12.2026 (`reports/qa/QA_BUTOANE_RAPORT.md`, care pastreaza defectele gasite atunci si observatiile de design, toate reparate intre timp). Testele au fost executate automat in Chromium (Playwright), pe un server propriu pornit pe 127.0.0.1:8011, cu o baza de date de lucru separata; fisierul real `artifacts/app.db` nu a fost atins. Au fost folositi utilizatorii demo admin, analist si ofiter si doi utilizatori de test creati doar in baza de lucru. Modelul local Ollama a raspuns, deci asistentul si explicatiile au fost testate in modul LLM.

## Rezumat

- Total teste: **288**; PASS: **288**; FAIL: **0**.
- FAIL pe severitate: critic 0, major 0, minor 0, cosmetic 0.
- Server: PID 304720 oprit; port 8011 asculta: False.

## Ce s-a schimbat fata de rularea din 22.12.2026

- Codul clientului „cunoscut” (doar cereri, fara credite) este acum C0000005: in setul v2, C0000002 este client activ.
- Test nou: „Goleste” urmat de „Evalueaza cererea”. Formularul v2 nu mai are valori implicite pentru suma si venit, deci campurile obligatorii lipsa se marcheaza in pagina si cererea nu se trimite la server.
- Testul de evaluare cu client activ completeaza suma si venitul dupa „Goleste”, ca un ofiter.
- Reparat in timpul rularii: pe 390 px, tabelul „Ce ar schimba decizia” iesea din ecran (eticheta „Aprobat conditionat” este mai lunga); textul alternativelor se rupe acum pe randuri.

## Rezultat pe pagini

| Pagina | Teste | PASS |
|---|---|---|
| admin | 21 | 21 |
| analisti | 13 | 13 |
| antifrauda | 7 | 7 |
| asistent | 10 | 10 |
| audit | 9 | 9 |
| cautare | 25 | 25 |
| evaluare | 53 | 53 |
| examinare | 18 | 18 |
| login | 5 | 5 |
| lot | 26 | 26 |
| modele | 3 | 3 |
| monitorizare | 12 | 12 |
| navigare | 53 | 53 |
| portofoliu | 30 | 30 |
| reject | 3 | 3 |

## Tabelul complet al testelor

| ID | Pagina | Rol | Control | Rezultat obtinut | Stare |
|---|---|---|---|---|---|
| T001 | login | anonim | buton Intra (campuri goale) | valueMissing=True, nicio autentificare | PASS |
| T002 | login | anonim | parola gresita | Utilizator sau parola incorecta | PASS |
| T003 | login | anonim | blocare dupa 5 incercari | Prea multe incercari gresite. Incercati din nou peste 5 minute. | PASS |
| T004 | login | anonim | blocare cu parola corecta | parola corecta in perioada de blocare -> 'Prea multe incercari gresite. Incercati din nou peste 5 minute.' | PASS |
| T005 | login | anonim | tasta Enter | Enter in campul parola -> carcasa aplicatiei afisata | PASS |
| T006 | navigare | admin | meniu lateral | 14 linkuri: evaluare, lot, examinare, portofoliu, prognoza, cautare, asistent, modele, monitorizare, antifrauda, reject, analisti, audit, admin | PASS |
| T007 | navigare | admin | link evaluare | titlu 'Evaluare cerere', link activ=True | PASS |
| T008 | navigare | admin | link lot | titlu 'Evaluare in lot', link activ=True | PASS |
| T009 | navigare | admin | link examinare | titlu 'Coada de examinare manuala', link activ=True | PASS |
| T010 | navigare | admin | link portofoliu | titlu 'Dashboard portofoliu', link activ=True | PASS |
| T011 | navigare | admin | link prognoza | titlu 'Prognoza portofoliului', link activ=True | PASS |
| T012 | navigare | admin | link cautare | titlu 'Cautare si client 360', link activ=True | PASS |
| T013 | navigare | admin | link asistent | titlu 'Asistent AI', link activ=True | PASS |
| T014 | navigare | admin | link modele | titlu 'Laborator modele', link activ=True | PASS |
| T015 | navigare | admin | link monitorizare | titlu 'Monitorizare si test de stres', link activ=True | PASS |
| T016 | navigare | admin | link antifrauda | titlu 'Antifrauda', link activ=True | PASS |
| T017 | navigare | admin | link reject | titlu 'Reject inference', link activ=True | PASS |
| T018 | navigare | admin | link analisti | titlu 'Performanta analistilor', link activ=True | PASS |
| T019 | navigare | admin | link audit | titlu 'Jurnal de audit', link activ=True | PASS |
| T020 | navigare | admin | link admin | titlu 'Administrare', link activ=True | PASS |
| T021 | navigare | analist | meniu lateral | 14 linkuri: evaluare, lot, examinare, portofoliu, prognoza, cautare, asistent, modele, monitorizare, antifrauda, reject, analisti, audit, admin | PASS |
| T022 | navigare | analist | link evaluare | titlu 'Evaluare cerere', link activ=True | PASS |
| T023 | navigare | analist | link lot | titlu 'Evaluare in lot', link activ=True | PASS |
| T024 | navigare | analist | link examinare | titlu 'Coada de examinare manuala', link activ=True | PASS |
| T025 | navigare | analist | link portofoliu | titlu 'Dashboard portofoliu', link activ=True | PASS |
| T026 | navigare | analist | link prognoza | titlu 'Prognoza portofoliului', link activ=True | PASS |
| T027 | navigare | analist | link cautare | titlu 'Cautare si client 360', link activ=True | PASS |
| T028 | navigare | analist | link asistent | titlu 'Asistent AI', link activ=True | PASS |
| T029 | navigare | analist | link modele | titlu 'Laborator modele', link activ=True | PASS |
| T030 | navigare | analist | link monitorizare | titlu 'Monitorizare si test de stres', link activ=True | PASS |
| T031 | navigare | analist | link antifrauda | titlu 'Antifrauda', link activ=True | PASS |
| T032 | navigare | analist | link reject | titlu 'Reject inference', link activ=True | PASS |
| T033 | navigare | analist | link analisti | titlu 'Performanta analistilor', link activ=True | PASS |
| T034 | navigare | analist | link audit | titlu 'Jurnal de audit', link activ=True | PASS |
| T035 | navigare | analist | link admin | titlu 'Administrare', link activ=True | PASS |
| T036 | navigare | ofiter | meniu lateral | 13 linkuri: evaluare, lot, examinare, portofoliu, prognoza, cautare, asistent, modele, monitorizare, antifrauda, reject, audit, admin | PASS |
| T037 | navigare | ofiter | link evaluare | titlu 'Evaluare cerere', link activ=True | PASS |
| T038 | navigare | ofiter | link lot | titlu 'Evaluare in lot', link activ=True | PASS |
| T039 | navigare | ofiter | link examinare | titlu 'Coada de examinare manuala', link activ=True | PASS |
| T040 | navigare | ofiter | link portofoliu | titlu 'Dashboard portofoliu', link activ=True | PASS |
| T041 | navigare | ofiter | link prognoza | titlu 'Prognoza portofoliului', link activ=True | PASS |
| T042 | navigare | ofiter | link cautare | titlu 'Cautare si client 360', link activ=True | PASS |
| T043 | navigare | ofiter | link asistent | titlu 'Asistent AI', link activ=True | PASS |
| T044 | navigare | ofiter | link modele | titlu 'Laborator modele', link activ=True | PASS |
| T045 | navigare | ofiter | link monitorizare | titlu 'Monitorizare si test de stres', link activ=True | PASS |
| T046 | navigare | ofiter | link antifrauda | titlu 'Antifrauda', link activ=True | PASS |
| T047 | navigare | ofiter | link reject | titlu 'Reject inference', link activ=True | PASS |
| T048 | navigare | ofiter | link audit | titlu 'Jurnal de audit', link activ=True | PASS |
| T049 | navigare | ofiter | link admin | titlu 'Administrare', link activ=True | PASS |
| T050 | navigare | ofiter | ruta interzisa #/analisti | toast 'Pagina „Performanta analistilor” nu este disponibila pentru rolul ofiter', pagina afisata 'Evaluare cerere' | PASS |
| T051 | navigare | ofiter | ruta inexistenta | pagina afisata 'Evaluare cerere' | PASS |
| T052 | navigare | ofiter | API interzis | HTTP 403: Rolul dumneavoastra nu are acces la aceasta functie | PASS |
| T053 | evaluare | ofiter | #cl-hist initial | disabled=True | PASS |
| T054 | evaluare | ofiter | #cl-check cod gol | Lipseste codul fiscal Introduceti codul fiscal al clientului. | PASS |
| T055 | evaluare | ofiter | #cl-check cod necunoscut | Client nou Client nou: nu are cereri sau credite la noi \| istorie disabled=True \| intarziere interna='nou' | PASS |
| T056 | evaluare | ofiter | #cl-check client activ | Client activ Client activ: 1 credit(e) in curs la noi 1 cereri (0 refuzate) · 1 credite, 1 active · rate activ \| istorie activa=True \| campuri completate corect | PASS |
| T057 | evaluare | ofiter | #cl-check cereri duplicate | 1 cereri /profile pentru un singur click (tastare + click) | PASS |
| T058 | evaluare | ofiter | #cl-hist deschide sertarul | sertar deschis=True, titlu 'C0000001' | PASS |
| T059 | evaluare | ofiter | sertar buton Inchide | sertar deschis=False | PASS |
| T060 | evaluare | ofiter | editare cod -> istorie | dupa editarea codului istoria disabled=True; statut afisat: 'Client activ Client activ: 1 credit(e) i' | PASS |
| T061 | evaluare | ofiter | revenire la acelasi cod + Enter | cod revenit la C0000001, Enter apasat -> istoria disabled=False | PASS |
| T062 | evaluare | ofiter | Enter in Cod fiscal | Client cunoscut Client cunoscut: 1 cerere(i) anterioare, niciun credit acordat 1 cereri (1 refuzate) · 0 credi | PASS |
| T063 | evaluare | ofiter | #cl-check caractere invalide | 'Codul fiscal contine caractere nepermise', istorie disabled=True | PASS |
| T064 | evaluare | ofiter | #cl-check litere mici | cod normalizat la 'C0000001' | PASS |
| T065 | evaluare | ofiter | buton Goleste | cod='', istorie disabled=True, statut='Introduceti codul fiscal: platforma arata daca est' | PASS |
| T066 | evaluare | ofiter | select Scenariu | statut 'Introduceti codul fiscal: platforma arat', istorie disabled=True, nota vizibila=True, rezultat 'Scenariu incarcat. Apasati „Evalueaza ce' | PASS |
| T067 | evaluare | ofiter | buton Cerere reala aleatoare | cod completat 'C0025343', nota 'Cerere reala din setul de date: A0999292. Decizia istorica: ', statut 'Client activ Client activ: 1 credit(e) in curs la ' | PASS |
| T068 | evaluare | ofiter | select Produs -> termene | produs Consum -> Online Cash: termene [12,18,24,36,48] -> [3,6,9,12], asteptat [3,6,9,12] | PASS |
| T069 | evaluare | ofiter | Goleste + Evalueaza (campuri obligatorii) | mesaj 'Completati campurile obligatorii: Suma, Varsta, Venit anual declarat.', marcate ['person_age', 'person_income', 'loan_amnt'], cereri esuate 0 | PASS |
| T070 | evaluare | ofiter | buton Evalueaza cererea | stampila 'APROBAT CONDITIONAT Scor 579', '9661.4 ms · decizia #1', sectiuni: 8, lipsa: [], grafic=True | PASS |
| T071 | evaluare | ofiter | referinta in audit | decizia #1: referinta in jurnal 'C0000001' | PASS |
| T072 | evaluare | ofiter | Factorii exacti (details) | detalii 'Factorii exacti' deschise | PASS |
| T073 | evaluare | ofiter | simulator glisor Suma | 'miscati glisoarele' -> 'PD 95,33% · G · Refuzat', eticheta suma '120.000' | PASS |
| T074 | evaluare | ofiter | simulator glisor term_months | 'PD 95,33% · G · Refuzat' -> 'PD 96,59% · G · Refuzat' | PASS |
| T075 | evaluare | ofiter | simulator glisor termen: valori | produs Consum: glisorul permite 5 valori (0..4 pas 1), dintre care 0 nu sunt termene oferite (permise: [12, 18, 24, 36, 48]) | PASS |
| T076 | evaluare | ofiter | simulator glisor income_confirmed | 'PD 95,33% · G · Refuzat' -> 'PD 97,36% · G · Refuzat' | PASS |
| T077 | evaluare | ofiter | simulator bifa Garant | PD 97,35% · G · Refuzat | PASS |
| T078 | evaluare | ofiter | Enter in camp Suma | '9661.4 ms · decizia #1' -> '3169.5 ms · decizia #2' | PASS |
| T079 | evaluare | ofiter | bifa Lista neagra | stampila clasa 'stamp no enter', regula incalcata 'Lista neagra' | PASS |
| T080 | evaluare | ofiter | validare Suma negativa | eroare: 'Suma solicitata: -5000 este in afara intervalului permis [100; 1e+07]' | PASS |
| T081 | lot | analist | Descarca sablonul CSV | fisier 'sablon_cereri.csv', 59 coloane | PASS |
| T082 | lot | analist | Scoreaza fara fisier | cereri trimise spre /batch: 0; mesaj: Alegeti intai un fisier CSV (butonul „Alegeti fisierul CSV” sau trageti fisierul in zona punctata). | PASS |
| T083 | lot | analist | indiciu fisier lipsa | input 1x1 opacitate 0; mesaj propriu vizibil=True: Alegeti intai un fisier CSV (butonul „Alegeti fisierul CSV” sau trageti fisierul in zona p | PASS |
| T084 | lot | analist | incarcare 01_scenarii_demonstrative.csv | nume afisat '01_scenarii_demonstrative.csv', 16 randuri in tabel, coloana Eroare=False; APROBATE 38% 6 din 16 cereri EXAMINARE MANUALA 2 13% REFUZATE 6 5 reguli de eliminare incalcate PD MEDIU 15,49%  | PASS |
| T085 | lot | analist | incarcare 02_cereri_reale_2025.csv | nume afisat '02_cereri_reale_2025.csv', 300 randuri in tabel, coloana Eroare=False; APROBATE 40% 119 din 300 cereri EXAMINARE MANUALA 23 8% REFUZATE 113 45 reguli de eliminare incalcate PD MEDIU 16,02 | PASS |
| T086 | lot | analist | incarcare 03_portofoliu_mixt_150.csv | nume afisat '03_portofoliu_mixt_150.csv', 150 randuri in tabel, coloana Eroare=False; APROBATE 43% 65 din 150 cereri EXAMINARE MANUALA 2 1% REFUZATE 48 38 reguli de eliminare incalcate PD MEDIU 18,18% | PASS |
| T087 | lot | analist | filtre decizie (seg) | Toate: 150; Aprobat (65): 65; Examinare manuala (2): 2; Refuzat (48): 48 | PASS |
| T088 | lot | analist | Descarca CSV complet | fisier 'rezultat_03_portofoliu_mixt_150.csv', 150 randuri | PASS |
| T089 | lot | analist | incarcare 04_stres_venit_minus_30.csv | nume afisat '04_stres_venit_minus_30.csv', 300 randuri in tabel, coloana Eroare=False; APROBATE 33% 98 din 300 cereri EXAMINARE MANUALA 18 6% REFUZATE 146 75 reguli de eliminare incalcate PD MEDIU 20, | PASS |
| T090 | lot | analist | incarcare 05_lot_cu_erori.csv | nume afisat '05_lot_cu_erori.csv', 10 randuri in tabel, coloana Eroare=True; APROBATE 40% 4 din 10 cereri EXAMINARE MANUALA 1 10% REFUZATE 1 0 reguli de eliminare incalcate PD MEDIU 15,73% cererile va | PASS |
| T091 | lot | analist | fisier invalid binar.csv | 'Fisierul nu este un CSV (pare fisier binar, de ex. Excel .xlsx: salvati-l ca CSV)' | PASS |
| T092 | lot | analist | fisier invalid doar_antet.csv | 'Fisierul contine doar antetul, fara randuri de cereri' | PASS |
| T093 | lot | analist | fisier invalid fara_coloane.csv | 'Lipsesc coloanele obligatorii: term_months, person_age, person_income. Descarcati sablonul CSV pentru structura corecta.' | PASS |
| T094 | lot | analist | fisier invalid gol.csv | 'Fisierul este gol' | PASS |
| T095 | examinare | ofiter | trimitere zona gri | decizia #4, stampila 'stamp rev enter' | PASS |
| T096 | examinare | admin | intrare in coada | dosar #1 | PASS |
| T097 | examinare | ofiter | rand coada (propria cerere) | nota patru ochi afisata, fara formular de decizie | PASS |
| T098 | examinare | ofiter | patru ochi (server) | HTTP 403: Principiul celor patru ochi: nu puteti decide o cerere trimisa de dumneavoastra | PASS |
| T099 | examinare | analist | rand coada (analist) | uma raportata la venit: 0,25 Decizia in coada o iau ofiterii de credit; rolul dumneavoastra poate doar consulta dosarul. | PASS |
| T100 | examinare | admin | comentariu scurt (client) | tooShort=True, formularul ramane, nicio decizie | PASS |
| T101 | examinare | admin | comentariu doar spatii (server) | 'Motivarea deciziei este obligatorie: cel putin 10 caractere cu continut' | PASS |
| T102 | examinare | admin | buton Aproba | toast 'Decizie inregistrata', insigna 1 -> 0, detaliu 'Decizie inregistrata.' | PASS |
| T103 | examinare | admin | tab Rezolvate | tab activ=True; rand gasit=True | PASS |
| T104 | examinare | admin | rand rezolvat | Rezolvat de admin: Aprobat — venit confirmat cu adeverinta, istoric bun la noi | PASS |
| T105 | examinare | admin | tab In asteptare | In asteptare | PASS |
| T106 | examinare | analist | decizie analist (server) | analist -> HTTP 403: Rolul dumneavoastra nu are acces la aceasta functie | PASS |
| T107 | audit | admin | rand decizie | detaliu: Decizia #4, 11897 caractere JSON | PASS |
| T108 | audit | admin | select filtru decizie | 6 randuri, fara 'Refuzat': 0 | PASS |
| T109 | audit | admin | tabel loturi | sectiunea 'Loturi scorate' prezenta | PASS |
| T110 | audit | admin | rand lot | click pe un lot nu schimba detaliul ('Decizia #4 2026-12-23T22:07:25'); randul nu este interactiv (cursor implicit) | PASS |
| T111 | audit | admin | link client | link prezent | PASS |
| T112 | admin | admin | tabel utilizatori | UTILIZATOR	ROL	CREAT admin	admin	2026-12-23 analist	analist	2026-12-23 ofiter	ofiter	2026-12-23 qa_lock	ofiter	2026-12-2 | PASS |
| T113 | admin | admin | Genereaza cheie API | cheie afisata 'crs_3qyd...', tabel actualizat | PASS |
| T114 | admin | admin | cheie duplicat | Exista deja o cheie activa cu numele 'qa-integrare' | PASS |
| T115 | admin | admin | nume cheie 1 caracter | validare minlength=2 blocheaza | PASS |
| T116 | admin | admin | nume cheie spatii | Numele cheii trebuie sa aiba cel putin 2 caractere | PASS |
| T117 | admin | admin | Revoca -> Anuleaza | dupa Anuleaza cheia ramane activa | PASS |
| T118 | admin | admin | Revoca -> OK | dialog 'Revocati cheia? Integrarea care o foloseste nu va ', toast 'Cheie revocata' | PASS |
| T119 | admin | admin | parola: nu coincid | Parolele noi nu coincid | PASS |
| T120 | admin | admin | parola: curenta gresita | Parola curenta este incorecta | PASS |
| T121 | admin | admin | parola: slaba | Parola noua trebuie sa aiba cel putin 8 caractere, litere si cifre, fara spatii la capete | PASS |
| T122 | admin | admin | parola: prea scurta | minlength=8 blocheaza | PASS |
| T123 | admin | ofiter | vizibilitate non-admin | 'Doar administratorul vede utilizatorii.', generare dezactivata=True, tabel chei ascuns=True | PASS |
| T124 | admin | qa_pw | parola: schimbare reusita | 'Parola a fost schimbata. Celelalte sesiuni deschise cu vechea parola au fost inchise.'; login cu parola noua -> HTTP 200; formular golit=True | PASS |
| T125 | cautare | analist | rezultate initiale | 200 randuri (maxim 200) · clic pentru dosarul clientului | PASS |
| T126 | cautare | analist | camp ID (cu data implicita) | 1 randuri; mesaj afisat: '0001	2023-11-21	Business	7.925	Aprobat si acordat	C	2,12%	Nu' (filtrul implicit 'De la 2025-01-01' ramane activ) | PASS |
| T127 | cautare | analist | camp ID + Enter | 1 randuri, toate pentru C0000001=True | PASS |
| T128 | cautare | analist | select Produs + Cauta | produs Consum: 200 randuri, nepotrivite 0 | PASS |
| T129 | cautare | analist | select decision | 200 randuri, nepotrivite 0 | PASS |
| T130 | cautare | analist | select grade | 200 randuri, nepotrivite 0 | PASS |
| T131 | cautare | analist | PD minim/maxim | 200 randuri, in afara intervalului: 0 | PASS |
| T132 | cautare | analist | PD minim invalid | rangeOverflow=True | PASS |
| T133 | cautare | analist | PD min > PD max | afisat: 'PD minim nu poate fi mai mare decat PD maxim.' | PASS |
| T134 | cautare | analist | camp De la gol | data goala -> 200 randuri | PASS |
| T135 | cautare | analist | rand -> sertar client | sertar deschis pentru C0000699 (rand C0000699) | PASS |
| T136 | cautare | analist | sertar Escape | deschis=False | PASS |
| T137 | cautare | analist | sertar clic pe fundal | deschis=False | PASS |
| T138 | cautare | analist | sertar Inchide | deschis=False | PASS |
| T139 | cautare | analist | sertar clic interior | clic in interiorul sertarului -> deschis=True | PASS |
| T140 | portofoliu | analist | seg evolutie approval_rate | buton activ=True, grafic=True | PASS |
| T141 | portofoliu | analist | seg evolutie default_rate | buton activ=True, grafic=True | PASS |
| T142 | portofoliu | analist | seg evolutie volume | buton activ=True, grafic=True | PASS |
| T143 | portofoliu | analist | seg evolutie applications | buton activ=True, grafic=True | PASS |
| T144 | portofoliu | analist | select Defalcare product | 6 randuri pe 'Produs' | PASS |
| T145 | portofoliu | analist | select Defalcare region | 5 randuri pe 'Regiune' | PASS |
| T146 | portofoliu | analist | select Defalcare channel | 3 randuri pe 'Canal' | PASS |
| T147 | portofoliu | analist | select Defalcare grade | 7 randuri pe 'Clasa model' | PASS |
| T148 | portofoliu | analist | select Defalcare loan_grade | 7 randuri pe 'Clasa interna' | PASS |
| T149 | portofoliu | analist | select Defalcare employment_type | 4 randuri pe 'Ocupare' | PASS |
| T150 | portofoliu | analist | select Defalcare locality_type | 2 randuri pe 'Mediu' | PASS |
| T151 | portofoliu | analist | select Defalcare year | 5 randuri pe 'An' | PASS |
| T152 | portofoliu | analist | filtru product | product=Consum: indicatorii s-au schimbat | PASS |
| T153 | portofoliu | analist | filtru region | region=Chisinau: indicatorii s-au schimbat | PASS |
| T154 | portofoliu | analist | filtru channel | channel=filiala: indicatorii s-au schimbat | PASS |
| T155 | portofoliu | analist | date inversate | 'Data de inceput este dupa data de sfarsit' | PASS |
| T156 | portofoliu | analist | perioada fara date | mesaj 'Nicio cerere...' afisat; defalcare='Nu exista date.' | PASS |
| T157 | portofoliu | analist | Data portofoliului | eticheta 'sold pe etape IFRS 9 la 2025-06-30' | PASS |
| T158 | monitorizare | analist | Ruleaza scenariul | EL in stres 6,8 mil. -> 10 mil. | PASS |
| T159 | monitorizare | analist | Enter in formular stres | 10 mil. -> 12,5 mil. | PASS |
| T160 | monitorizare | analist | soc invalid | rangeOverflow=True | PASS |
| T161 | monitorizare | analist | Data portofoliului stres | rezultat la 2024-12-31 | PASS |
| T162 | antifrauda | analist | seg mod 1 | buton activ=True, 200 randuri | PASS |
| T163 | antifrauda | analist | seg mod 0 | buton activ=True, 200 randuri | PASS |
| T164 | antifrauda | analist | rand -> sertar client | sertar deschis=True, inchis la Escape=True | PASS |
| T165 | modele | analist | pagina laborator | 4 grafice=True, rand cel mai bun evidentiat=True, fisa model=True | PASS |
| T166 | reject | analist | pagina reject inference | grafic + tabele prezente | PASS |
| T167 | analisti | analist | seg perioada y2025 | perioada y2025: indicatori reincarcati, buton activ=True | PASS |
| T168 | analisti | analist | seg perioada y2024 | perioada y2024: indicatori reincarcati, buton activ=True | PASS |
| T169 | analisti | analist | seg perioada h2 | perioada h2: indicatori reincarcati, buton activ=True | PASS |
| T170 | analisti | analist | seg perioada all | perioada all: indicatori reincarcati, buton activ=True | PASS |
| T171 | analisti | analist | select regiune | 3 analisti, din alta regiune: 0 | PASS |
| T172 | analisti | analist | rand -> sertar analist | sertar analist 'Ion Moraru', inchis cu butonul=True | PASS |
| T173 | analisti | analist | tabel activitate | UTILIZATOR	ROL	EVALUARI	APROBATE	SPRE EXAMINARE	REFUZATE	PD MEDIU	DOSARE REZOLVATE	MIN. PANA LA DECIZIE	ULTIMA ACTIVITAT | PASS |
| T174 | asistent | analist | Intreaba gol | valueMissing=true | PASS |
| T175 | asistent | analist | mesaj stare model | llm_available=True: 'Model local activ (Ollama): intrebarile se traduc in SQL doar de citire peste datele platf' | PASS |
| T176 | asistent | analist | Intreaba + Enter | raspuns (tabel): '6 randuri. Cea mai mare valoare pentru rate_of_default: Online Cash (7,95%); cea mai mica: Business (2,47%). Valorile co' | PASS |
| T177 | asistent | analist | detalii SQL | detalii SQL deschise | PASS |
| T178 | evaluare | admin@1440x900 | layout #scen | x 950..1250 (latime viewport 1440), 300x30, la centru: select#scen.input | PASS |
| T179 | evaluare | admin@1440x900 | layout #rnd | x 1258..1412 (latime viewport 1440), 154x28, la centru: button#rnd.btn.small | PASS |
| T180 | evaluare | admin@1440x900 | layout #f-client_id | x 276..538 (latime viewport 1440), 262x32, la centru: input#f-client_id | PASS |
| T181 | evaluare | admin@1440x900 | layout #cl-check | x 546..680 (latime viewport 1440), 134x32, la centru: button#cl-check.btn | PASS |
| T182 | evaluare | admin@1440x900 | layout #cl-hist | x 688..827 (latime viewport 1440), 139x32, la centru: button#cl-hist.btn.ghost | PASS |
| T183 | evaluare | admin@1440x900 | layout #dossier button[type=submit] | x 276..427 (latime viewport 1440), 151x34, la centru: button.btn.primary | PASS |
| T184 | evaluare | admin@1440x900 | layout #dossier button[type=reset] | x 435..516 (latime viewport 1440), 80x34, la centru: button.btn.ghost | PASS |
| T185 | evaluare | admin@1440x900 | layout .nav a[data-path=evaluare] | x 12..219 (latime viewport 1440), 207x34, la centru: a.on | PASS |
| T186 | evaluare | admin@1440x900 | layout #logout | x 14..62 (latime viewport 1440), 48x32, la centru: a#logout | PASS |
| T187 | evaluare | admin@1440x900 | layout .sim input[name=loan_amnt] | x 875..1312 (latime viewport 1440), 437x16, la centru: input | PASS |
| T188 | evaluare | admin@1440x900 | layout .sim input[name=has_guarantor] | x 877..893 (latime viewport 1440), 16x16, la centru: input | PASS |
| T189 | evaluare | admin@1440x900 | layout pagina fara scroll orizontal | latime document 1440 px vs viewport 1440 px | PASS |
| T190 | lot | admin@1440x900 | layout #tpl | x 1227..1412 (latime viewport 1440), 185x34, la centru: button#tpl.btn | PASS |
| T191 | lot | admin@1440x900 | layout #bf .drop-zone | x 276..1257 (latime viewport 1440), 981x89, la centru: label.drop-zone | PASS |
| T192 | lot | admin@1440x900 | layout #bf button.primary | x 1271..1396 (latime viewport 1440), 125x34, la centru: button.btn.primary | PASS |
| T193 | lot | admin@1440x900 | layout #b-f button:last-child | x 1142..1229 (latime viewport 1440), 86x26, la centru: button | PASS |
| T194 | lot | admin@1440x900 | layout #out a[download] | x 1239..1396 (latime viewport 1440), 157x28, la centru: a.btn.primary.small | PASS |
| T195 | lot | admin@1440x900 | layout pagina fara scroll orizontal | latime document 1440 px vs viewport 1440 px | PASS |
| T196 | examinare | admin@1440x900 | layout #st button[data-s=in_asteptare] | x 1238..1331 (latime viewport 1440), 93x26, la centru: button.on | PASS |
| T197 | examinare | admin@1440x900 | layout #st button[data-s=rezolvat] | x 1331..1410 (latime viewport 1440), 79x26, la centru: button | PASS |
| T198 | examinare | admin@1440x900 | layout pagina fara scroll orizontal | latime document 1440 px vs viewport 1440 px | PASS |
| T199 | portofoliu | admin@1440x900 | layout #flt input[name=date_from] | x 276..454 (latime viewport 1440), 178x32, la centru: input | PASS |
| T200 | portofoliu | admin@1440x900 | layout #flt input[name=snapshot] | x 1218..1396 (latime viewport 1440), 178x32, la centru: input | PASS |
| T201 | portofoliu | admin@1440x900 | layout #flt select[name=channel] | x 1029..1208 (latime viewport 1440), 178x32, la centru: select | PASS |
| T202 | portofoliu | admin@1440x900 | layout #ts-metric button[data-m=volume] | x 943..1001 (latime viewport 1440), 58x26, la centru: button | PASS |
| T203 | portofoliu | admin@1440x900 | layout #dim | x 682..813 (latime viewport 1440), 131x28, la centru: select#dim.input | PASS |
| T204 | portofoliu | admin@1440x900 | layout pagina fara scroll orizontal | latime document 1440 px vs viewport 1440 px | PASS |
| T205 | cautare | admin@1440x900 | layout #sf input[name=q] | x 276..522 (latime viewport 1440), 246x32, la centru: input | PASS |
| T206 | cautare | admin@1440x900 | layout #sf select[name=grade] | x 797..920 (latime viewport 1440), 123x32, la centru: select | PASS |
| T207 | cautare | admin@1440x900 | layout #sf input[name=date_from] | x 1195..1318 (latime viewport 1440), 123x32, la centru: input | PASS |
| T208 | cautare | admin@1440x900 | layout #sf button[type=submit] | x 1328..1396 (latime viewport 1440), 68x34, la centru: button.btn.primary | PASS |
| T209 | cautare | admin@1440x900 | layout pagina fara scroll orizontal | latime document 1440 px vs viewport 1440 px | PASS |
| T210 | asistent | admin@1440x900 | layout #af input | x 260..1319 (latime viewport 1440), 1059x38, la centru: input.input | PASS |
| T211 | asistent | admin@1440x900 | layout #af button | x 1327..1412 (latime viewport 1440), 85x38, la centru: button.btn.primary | PASS |
| T212 | asistent | admin@1440x900 | layout pagina fara scroll orizontal | latime document 1440 px vs viewport 1440 px | PASS |
| T213 | monitorizare | admin@1440x900 | layout #st input[name=snapshot] | x 276..507 (latime viewport 1440), 231x32, la centru: input | PASS |
| T214 | monitorizare | admin@1440x900 | layout #st input[name=lgd_mult] | x 1005..1236 (latime viewport 1440), 231x32, la centru: input | PASS |
| T215 | monitorizare | admin@1440x900 | layout #st button | x 1248..1396 (latime viewport 1440), 148x34, la centru: button.btn.primary | PASS |
| T216 | monitorizare | admin@1440x900 | layout pagina fara scroll orizontal | latime document 1440 px vs viewport 1440 px | PASS |
| T217 | antifrauda | admin@1440x900 | layout #mode button[data-a='1'] | x 1308..1410 (latime viewport 1440), 103x26, la centru: button | PASS |
| T218 | antifrauda | admin@1440x900 | layout pagina fara scroll orizontal | latime document 1440 px vs viewport 1440 px | PASS |
| T219 | modele | admin@1440x900 | layout pagina fara scroll orizontal | latime document 1440 px vs viewport 1440 px | PASS |
| T220 | reject | admin@1440x900 | layout pagina fara scroll orizontal | latime document 1440 px vs viewport 1440 px | PASS |
| T221 | analisti | admin@1440x900 | layout #per button[data-p=h2] | x 1155..1260 (latime viewport 1440), 105x26, la centru: button | PASS |
| T222 | analisti | admin@1440x900 | layout #reg | x 1270..1412 (latime viewport 1440), 142x30, la centru: select#reg.input | PASS |
| T223 | analisti | admin@1440x900 | layout pagina fara scroll orizontal | latime document 1440 px vs viewport 1440 px | PASS |
| T224 | audit | admin@1440x900 | layout #fd | x 1238..1412 (latime viewport 1440), 174x32, la centru: select#fd.input | PASS |
| T225 | audit | admin@1440x900 | layout pagina fara scroll orizontal | latime document 1440 px vs viewport 1440 px | PASS |
| T226 | admin | admin@1440x900 | layout #kf input[name=name] | x 665..1007 (latime viewport 1440), 343x32, la centru: input | PASS |
| T227 | admin | admin@1440x900 | layout #kf button | x 665..764 (latime viewport 1440), 100x34, la centru: button.btn.primary | PASS |
| T228 | admin | admin@1440x900 | layout #pf button | x 1053..1142 (latime viewport 1440), 89x34, la centru: button.btn.primary | PASS |
| T229 | admin | admin@1440x900 | layout pagina fara scroll orizontal | latime document 1440 px vs viewport 1440 px | PASS |
| T230 | evaluare | admin@390x844 | layout #scen | x 73..373 (latime viewport 390), 300x30, la centru: select#scen.input | PASS |
| T231 | evaluare | admin@390x844 | layout #rnd | x 14..168 (latime viewport 390), 154x28, la centru: button#rnd.btn.small | PASS |
| T232 | evaluare | admin@390x844 | layout #f-client_id | x 30..360 (latime viewport 390), 330x32, la centru: input#f-client_id | PASS |
| T233 | evaluare | admin@390x844 | layout #cl-check | x 30..191 (latime viewport 390), 161x32, la centru: button#cl-check.btn | PASS |
| T234 | evaluare | admin@390x844 | layout #cl-hist | x 199..360 (latime viewport 390), 161x32, la centru: button#cl-hist.btn.ghost | PASS |
| T235 | evaluare | admin@390x844 | layout #dossier button[type=submit] | x 30..181 (latime viewport 390), 151x34, la centru: button.btn.primary | PASS |
| T236 | evaluare | admin@390x844 | layout #dossier button[type=reset] | x 189..270 (latime viewport 390), 80x34, la centru: button.btn.ghost | PASS |
| T237 | evaluare | admin@390x844 | layout .nav a[data-path=evaluare] | x 12..137 (latime viewport 390), 125x36, la centru: a.on | PASS |
| T238 | evaluare | admin@390x844 | layout #logout | x 338..386 (latime viewport 390), 48x40, la centru: a#logout | PASS |
| T239 | evaluare | admin@390x844 | layout .sim input[name=loan_amnt] | x 32..276 (latime viewport 390), 244x16, la centru: input | PASS |
| T240 | evaluare | admin@390x844 | layout .sim input[name=has_guarantor] | x 34..50 (latime viewport 390), 16x16, la centru: input | PASS |
| T241 | evaluare | admin@390x844 | layout pagina fara scroll orizontal | latime document 390 px vs viewport 390 px | PASS |
| T242 | evaluare | admin@390x844 | layout sertar Inchide | x 58..366 (latime viewport 390), 308x34, la centru: button#close.btn | PASS |
| T243 | lot | admin@390x844 | layout #tpl | x 14..376 (latime viewport 390), 362x34, la centru: button#tpl.btn | PASS |
| T244 | lot | admin@390x844 | layout #bf .drop-zone | x 90..300 (latime viewport 390), 211x89, la centru: label.drop-zone | PASS |
| T245 | lot | admin@390x844 | layout #bf button.primary | x 132..258 (latime viewport 390), 125x34, la centru: button.btn.primary | PASS |
| T246 | lot | admin@390x844 | layout #b-f button:last-child | x 32..118 (latime viewport 390), 86x26, la centru: button | PASS |
| T247 | lot | admin@390x844 | layout #out a[download] | x 30..187 (latime viewport 390), 157x28, la centru: a.btn.primary.small | PASS |
| T248 | lot | admin@390x844 | layout pagina fara scroll orizontal | latime document 390 px vs viewport 390 px | PASS |
| T249 | examinare | admin@390x844 | layout #st button[data-s=in_asteptare] | x 16..109 (latime viewport 390), 93x26, la centru: button.on | PASS |
| T250 | examinare | admin@390x844 | layout #st button[data-s=rezolvat] | x 117..196 (latime viewport 390), 79x26, la centru: button | PASS |
| T251 | examinare | admin@390x844 | layout pagina fara scroll orizontal | latime document 390 px vs viewport 390 px | PASS |
| T252 | portofoliu | admin@390x844 | layout #flt input[name=date_from] | x 30..360 (latime viewport 390), 330x32, la centru: input | PASS |
| T253 | portofoliu | admin@390x844 | layout #flt input[name=snapshot] | x 30..190 (latime viewport 390), 160x32, la centru: input | PASS |
| T254 | portofoliu | admin@390x844 | layout #flt select[name=channel] | x 200..360 (latime viewport 390), 160x32, la centru: select | PASS |
| T255 | portofoliu | admin@390x844 | layout #ts-metric button[data-m=volume] | x 231..289 (latime viewport 390), 58x26, la centru: button | PASS |
| T256 | portofoliu | admin@390x844 | layout #dim | x 229..360 (latime viewport 390), 131x28, la centru: select#dim.input | PASS |
| T257 | portofoliu | admin@390x844 | layout pagina fara scroll orizontal | latime document 390 px vs viewport 390 px | PASS |
| T258 | cautare | admin@390x844 | layout #sf input[name=q] | x 30..360 (latime viewport 390), 330x32, la centru: input | PASS |
| T259 | cautare | admin@390x844 | layout #sf select[name=grade] | x 30..190 (latime viewport 390), 160x32, la centru: select | PASS |
| T260 | cautare | admin@390x844 | layout #sf input[name=date_from] | x 200..360 (latime viewport 390), 160x32, la centru: input | PASS |
| T261 | cautare | admin@390x844 | layout #sf button[type=submit] | x 30..360 (latime viewport 390), 330x34, la centru: button.btn.primary | PASS |
| T262 | cautare | admin@390x844 | layout pagina fara scroll orizontal | latime document 390 px vs viewport 390 px | PASS |
| T263 | asistent | admin@390x844 | layout #af input | x 14..283 (latime viewport 390), 269x38, la centru: input.input | PASS |
| T264 | asistent | admin@390x844 | layout #af button | x 291..376 (latime viewport 390), 85x38, la centru: button.btn.primary | PASS |
| T265 | asistent | admin@390x844 | layout pagina fara scroll orizontal | latime document 390 px vs viewport 390 px | PASS |
| T266 | monitorizare | admin@390x844 | layout #st input[name=snapshot] | x 30..360 (latime viewport 390), 330x32, la centru: input | PASS |
| T267 | monitorizare | admin@390x844 | layout #st input[name=lgd_mult] | x 30..189 (latime viewport 390), 159x32, la centru: input | PASS |
| T268 | monitorizare | admin@390x844 | layout #st button | x 30..360 (latime viewport 390), 330x34, la centru: button.btn.primary | PASS |
| T269 | monitorizare | admin@390x844 | layout pagina fara scroll orizontal | latime document 390 px vs viewport 390 px | PASS |
| T270 | antifrauda | admin@390x844 | layout #mode button[data-a='1'] | x 147..249 (latime viewport 390), 103x26, la centru: button | PASS |
| T271 | antifrauda | admin@390x844 | layout pagina fara scroll orizontal | latime document 390 px vs viewport 390 px | PASS |
| T272 | modele | admin@390x844 | layout pagina fara scroll orizontal | latime document 390 px vs viewport 390 px | PASS |
| T273 | reject | admin@390x844 | layout pagina fara scroll orizontal | latime document 390 px vs viewport 390 px | PASS |
| T274 | analisti | admin@390x844 | layout #per button[data-p=h2] | x 201..307 (latime viewport 390), 105x26, la centru: button | PASS |
| T275 | analisti | admin@390x844 | layout #reg | x 14..376 (latime viewport 390), 362x30, la centru: select#reg.input | PASS |
| T276 | analisti | admin@390x844 | layout pagina fara scroll orizontal | latime document 390 px vs viewport 390 px | PASS |
| T277 | audit | admin@390x844 | layout #fd | x 14..376 (latime viewport 390), 362x200, la centru: select#fd.input | PASS |
| T278 | audit | admin@390x844 | layout pagina fara scroll orizontal | latime document 390 px vs viewport 390 px | PASS |
| T279 | admin | admin@390x844 | layout #kf input[name=name] | x 30..360 (latime viewport 390), 330x32, la centru: input | PASS |
| T280 | admin | admin@390x844 | layout #kf button | x 30..130 (latime viewport 390), 100x34, la centru: button.btn.primary | PASS |
| T281 | admin | admin@390x844 | layout #pf button | x 30..119 (latime viewport 390), 89x34, la centru: button.btn.primary | PASS |
| T282 | admin | admin@390x844 | layout pagina fara scroll orizontal | latime document 390 px vs viewport 390 px | PASS |
| T283 | navigare | analist | Iesire | formular de login afisat, token local=None, /auth/me cu vechiul token -> HTTP 401 | PASS |
| T284 | navigare | analist | ruta dupa iesire | login afisat la accesarea #/audit dupa iesire | PASS |
| T285 | navigare | ofiter | Iesire | formular de login afisat, token local=None, /auth/me cu vechiul token -> HTTP 401 | PASS |
| T286 | navigare | ofiter | ruta dupa iesire | login afisat la accesarea #/audit dupa iesire | PASS |
| T287 | navigare | admin | Iesire | formular de login afisat, token local=None, /auth/me cu vechiul token -> HTTP 401 | PASS |
| T288 | navigare | admin | ruta dupa iesire | login afisat la accesarea #/audit dupa iesire | PASS |
