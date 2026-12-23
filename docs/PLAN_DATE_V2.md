# Planul setului sintetic v2 și al modelului crs-v3

Acest document descrie baza de date sintetică extinsă (v2) și modificările modelului care o folosește (crs-v3). Setul v1 și modelul crs-v2 rămân neschimbate, iar generatorul v1 (`src/synth/generate.py`) continuă să producă exact aceleași date.

## 1. De ce o versiune nouă

Setul v1 descrie fiecare cerere ca și cum dosarul ar fi fost complet în momentul deciziei. În practică, o instituție de creditare decide adesea pe un dosar parțial. Venitul poate fi doar declarat, fără confirmare. Gajul poate fi doar propus, fără raport de evaluare. Raportul biroului de credit poate lipsi.

Platforma trebuie să lucreze cu astfel de dosare fără să inventeze valori. Pentru asta, modelul trebuie antrenat pe date în care lipsurile apar la fel ca în realitate. Setul v1 avea și o singură informație despre gaj („are gaj: da/nu”), pe când riscul real depinde de tipul bunului și de valoarea lui evaluată.

Structura tabelelor urmează raportarea către BNM din proiectul `universal/bnm`:
- garanțiile pe tipuri E–U, cu valori separate (coloanele 16–33 și 56);
- RCG și RSDV (coloanele 54 și 57);
- venitul net lunar (coloana 55);
- perioada de grație (coloana 58);
- categoria de clasificare și provizioanele (coloanele 40–42).

Modelul relațional se inspiră din setul public Home Credit Default Risk: cerere, raport de birou cu creditele externe, plăți ale ratelor.

## 2. Tabelele și granularitatea lor

| Tabel | Un rând înseamnă | Noutate față de v1 |
|---|---|---|
| `products` | un produs de credit | nou: limite de sumă, termene, dobânzi, LTV maxim, gaj obligatoriu |
| `branches` | o filială (inclusiv canalul online) | nou |
| `employees` | un angajat (ofițer, analist, membru de comitet, evaluator) | nou |
| `clients` | un client | plus filiala de bază |
| `applications` | o cerere de credit, în starea dosarului la momentul deciziei | coloane noi pentru venit, gaj, birou și completitudinea dosarului; câmpurile neconfirmate sunt goale |
| `income_sources` | o sursă de venit declarată într-o cerere | nou: sumă declarată, sumă confirmată, metoda și data confirmării |
| `application_collateral` | un bun propus în gaj la o cerere | nou: tip BNM, valoare declarată, valoare evaluată, reducere (haircut), data evaluării, evaluator |
| `guarantors` | un fidejusor al unei cereri | nou: venit, relația cu solicitantul |
| `bureau_reports` | o interogare a biroului de credit pentru o cerere | nou: disponibilitate, interogări, credite active, datorie totală |
| `bureau_loans` | un credit extern raportat de birou | nou: tip creditor, sumă, rată lunară, întârziere maximă |
| `application_status_history` | o schimbare de statut a cererii | nou: depusă, documente cerute, venit confirmat, gaj evaluat, scorată, comitet, decizie, debursată sau anulată |
| `committee_protocol` | o ședință de comitet pentru o cerere examinată manual | nou: decizie și numărul de voturi |
| `ground_truth` | o cerere (valori neobservabile) | neschimbat |
| `loans` | un credit acordat | plus perioada de grație, DAE, filiala, valorile finale ale venitului și ale gajului |
| `collateral` | un gaj al unui credit | valoarea de piață este cea evaluată |
| `repayment_schedule` | o rată planificată, în primele 12 luni | nou |
| `payments` | o plată efectivă a unei rate | nou, coerent cu zilele de întârziere |
| `performance` | un credit într-o lună | plus provizionul BNM și pierderea așteptată IFRS 9 |
| `collection_actions` | o acțiune de colectare într-o lună de întârziere | nou: SMS, apel, scrisoare, vizită, preaviz, instanță; rezultatul acțiunii |
| `restructurings` | o restructurare a unui credit | nou: tip și luni de amânare |
| `events` | un eveniment al unui credit | neschimbat |
| `model_dataset` | o cerere, cu variabilele din momentul deciziei, ținta și adevărul de bază | coloanele noi ale cererii |

## 3. Lipsurile din momentul deciziei

Lipsurile nu sunt aleatoare. Ele depind de profilul clientului, ca în realitate.

1. **Venitul neconfirmat.** Probabilitatea ca venitul să nu fie confirmat la decizie crește în aceste cazuri:
   - pentru independenți și pentru persoanele fără loc de muncă;
   - pe canalul online și la creditul Online Cash;
   - când partea din venit care se poate confirma este mică (selecție adversă).

   Când venitul nu este confirmat, câmpurile `income_confirmed` și `income_confirmed_ratio` sunt goale. DSTI se calculează pe venitul declarat și este marcat ca preliminar (`dsti_basis = declarat`).
2. **Gajul neevaluat.** Pentru o parte din cererile cu gaj, decizia se ia înaintea raportului de evaluare. Valoarea declarată de client există, dar valoarea evaluată și LTV-ul evaluat sunt goale. Clientul supraestimează în medie valoarea bunului.
3. **Raportul biroului lipsă.** Pentru o mică parte din cereri raportul nu este disponibil, din lipsa consimțământului sau din motive tehnice. Câmpurile de birou sunt goale, iar categoriile au valoarea `necunoscut`.
4. **Vechimea în muncă și dobânda.** Acestea au, ca în v1, lipsurile din setul Kaggle.

## 4. Efectele noi asupra riscului real

Riscul real se construiește ca în v1, cu aceste schimbări:
- **Gajul real** reduce riscul cu atât mai mult cu cât acoperirea este mai mare (LTV mai mic). Un LTV peste 90% adaugă risc.
- **Fidejusorul** reduce riscul proporțional cu venitul lui raportat la venitul solicitantului.
- **Sursa principală de venit:**
  - remitențele și veniturile din afaceri adaugă risc;
  - pensia și chiria îl reduc puțin.
- **Pierderea în caz de neplată (LGD)** depinde de tipul gajului și de LTV-ul evaluat.

Venitul neconfirmat nu are un efect separat. Riscul vine din partea reală, neobservată, a venitului care se poate confirma. De aceea lipsa confirmării este informativă, dar nu determină singură rezultatul.

## 4a. Istoricul intern al clientului (clienți activi și reveniți)

În prima variantă a setului v2, istoricul intern al unui client repetat (întârzierea maximă la noi, restructurarea, Stage 2/3, refuzurile) se extrăgea aleator. Nu provenea din creditele reale ale clientului. Varianta curentă calculează istoricul din tabelele însele:
- Cererile se simulează în valuri, după numărul de ordine al cererii clientului (cel mult 5). Cererea a *j*-a vede doar creditele acordate la cererile 1..*j*-1 ale aceluiași client, înainte de data cererii. Contează doar lunile încheiate înainte de această dată.
- Fiecare cerere are de la început traiectoria pe care ar avea-o creditul dacă s-ar acorda. Aceeași traiectorie produce apoi tabelele `performance`, `payments` și `restructurings`. Astfel, soldul și întârzierea văzute la o cerere nouă sunt exact cele din tabelul lunar.
- Variabilele noi ale cererii sunt:
  - relația: nou, activ (are un credit deschis) sau revenit (toate creditele închise);
  - numărul de credite anterioare și de credite active;
  - soldul curent și ratele lunare la noi; ratele intră și în datoriile existente, deci și în DSTI;
  - ponderea lunilor plătite la timp;
  - lunile de la ultimul credit;
  - neplata anterioară.
- Variabilele vechi `prev_max_dpd_internal`, `restructured_24m`, `ever_stage23` și `refusals_12m` sunt acum calculate, nu extrase.
- Tabelul nou `internal_exposure` are un rând pentru fiecare pereche (cerere, credit anterior al clientului). Rândul arată starea creditului la data cererii: soldul, ratele, zilele de întârziere și ponderea lunilor plătite la timp.
- Tabelul `loans` primește relația clientului la acordare, ca să se vadă creditele acordate clienților deja activi.

Efectul asupra riscului real păstrează mărimile din v1: istoricul fără întârzieri scade riscul, iar întârzierile de peste 30 de zile, restructurarea și Stage 2/3 îl cresc. La acestea se adaugă trăsătura persistentă a clientului, care leagă creditele aceluiași client între ele. Verificarea G13 confirmă că agregatele coincid cu detaliul și cu tabelul `performance`. Verificarea G14 confirmă că întârzierile anterioare cresc neplata reală (0,324 față de 0,065).

## 5. Decizia instituției și debursarea

Decizia istorică urmează regulile din v1. Regula „Venit insuficient” se aplică pe venitul confirmat, iar dacă acesta lipsește, pe venitul declarat. O cerere aprobată cu venit neconfirmat sau cu gaj neevaluat se debursează doar după completarea dosarului:
- dacă venitul confirmat ulterior este sub 60% din cel declarat, creditul nu se acordă;
- dacă LTV-ul evaluat depășește plafonul produsului, creditul nu se acordă.

În ambele cazuri, cererea rămâne „Aprobat neacordat”.

## 6. Modelul crs-v3 și decizia preliminară

- Modelul crs-v3 folosește variabilele v1 plus variabilele noi ale dosarului. Valorile lipsă rămân lipsă: modelele pe arbori le tratează nativ, scorecard-ul are o categorie separată pentru lipsă, iar rețeaua neuronală primește indicatori de lipsă.
- Lista de variabile se păstrează împreună cu fiecare versiune de model. Astfel, crs-v2 și crs-v3 pot fi încărcate amândouă.
- În platformă sunt obligatorii doar produsul, suma, termenul, vârsta și venitul declarat. Celelalte câmpuri pot rămâne necunoscute și nu primesc valori inventate.
- Dacă PD-ul indică aprobare, dar lipsește o informație critică, decizia devine „Aprobat condiționat: necesită documente”, cu lista exactă a documentelor. Informații critice înseamnă venitul confirmat și, pentru creditele cu gaj, raportul de evaluare. Un refuz clar rămâne refuz.

### 6a. Implementarea în motorul platformei (`src/crs/engine.py`)

Motorul alege comportamentul după setul de variabile al modelului încărcat. Cu crs-v2 (setul v1) nu se schimbă nimic. Cu crs-v3 (setul v2) se aplică regulile de mai jos.
- Câmpurile lipsă rămân lipsă. Excepții sunt doar valorile cunoscute de instituție (canalul, valuta, tipul dobânzii) și istoricul unui client fără credite la noi. Datoriile externe nedeclarate se iau ca 0. Fiecare presupunere apare în lista `assumptions` a rezultatului.
- Starea dosarului se deduce din ce s-a completat: venitul confirmat înseamnă venit verificat, valoarea evaluată înseamnă gaj evaluat, iar un câmp din raportul de birou înseamnă raport disponibil. Contradicțiile sunt erori de date.
- Câmpurile derivate se calculează ca în generatorul v2:
  - DSTI se calculează pe venitul confirmat sau, dacă acesta lipsește, pe cel declarat;
  - datoria existentă înseamnă datoria externă plus ratele interne;
  - LTV-ul evaluat și acoperirea se calculează după reducerea aplicată tipului de gaj;
  - completitudinea dosarului se calculează pe aceleași patru elemente;
  - când dobânda lipsește, se folosește mediana pe clasa de risc.
- Verificarea pe 3.000 de cereri reale din testul 2025 arată aceleași valori derivate și același PD. Diferența medie de PD este 0,00004 și vine doar din rotunjirea raportului venitului.
- Regula nouă KO9 refuză cererea dacă LTV-ul evaluat depășește plafonul produsului. Pragul de venit (KO7) se aplică pe aceeași bază ca DSTI.
- Decizia „Aprobat conditionat” are o listă de documente (`missing_documents`), fiecare cu condiția de acordare:
  - pentru venit, venitul confirmat minim este cel mai mare dintre trei praguri: 60% din venitul declarat, pragul KO7 și venitul care păstrează DSTI sub plafon;
  - pentru gaj, valoarea evaluată minimă este suma împărțită la LTV-ul maxim al produsului.
- O categorie lipsă care nu are valoarea „necunoscut” ajunge la model ca valoare nevăzută la antrenare. LightGBM și XGBoost o tratează ca lipsă, iar CatBoost ca o categorie nouă.
- Corectură după activarea crs-v3 (23.12.2026): în setul de antrenare v2 lipsesc doar 15 variabile (raportul de birou, venitul confirmat, valorile gajului, fidejusorul, vechimea, dobânda și istoricul intern detaliat). Celelalte nu lipsesc niciodată, deci un câmp necompletat de acest fel ducea modelul în afara datelor învățate. De exemplu, o cerere minimă ieșea refuzată, cu PD 9,6%, doar pentru că lipsea clasa de risc. Motorul combină acum cele două versiuni:
  - lipsurile reale rămân lipsă, ca în v2;
  - datele despre client care nu lipsesc niciodată la antrenare (clasa de risc, scopul, starea civilă, regiunea, mediul, tipul ocupării, persoanele în întreținere, rezidența, sursa venitului) primesc valoarea tipică a setului, ca valorile implicite din v1. Presupunerea apare în rezultat;
  - clasa de risc lipsă se deduce din dobândă, dacă dobânda este dată (clasa cu mediana dobânzii cea mai apropiată); altfel se ia clasa B, mediana;
  - pentru situația locativă nu există o valoare neutră, pentru că chiria interacționează puternic cu raportul sumă/venit. PD-ul este aici media PD-urilor pe toate situațiile, ponderată cu frecvența lor în setul de antrenare (probabilitatea totală). Media pe clase s-a încercat și la clasa de risc, dar a dat rezultate mai slabe (AUC 0,826 față de 0,833 cu clasa B), pentru că clasa depinde mult de restul dosarului;
  - dacă s-a presupus clasa de risc, tipul ocupării sau situația locativă, o aprobare devine „Aprobat conditionat”, cu documentul „Completarea datelor clientului”.
- Efectul corecturii, măsurat pe 5.000 de cereri acordate din testul 2025 cărora li s-au șters aceste date:

  | Varianta | AUC | PD mediu | Rată de aprobare |
  |---|---|---|---|
  | Dosar complet | 0,842 | 0,047 | 79% |
  | Date lipsă trimise modelului ca necunoscute (înainte) | 0,755 | 0,134 | 35% |
  | Date lipsă completate (acum) | 0,784 | 0,066 | 79% |

  Neplata reală a eșantionului este 0,055. Pe dosarele complete, deciziile nu se schimbă. Testele `test_unknown_never_missing_fields_are_completed` și `test_unknown_home_ownership_is_marginalized` din `tests/test_engine_v3.py` verifică regula.

## 7. Comparația cu crs-v2

Ambele modele se evaluează pe același test: cererile acordate în 2025 din setul v2, cu împărțirea pe perioade folosită și până acum. Modelul crs-v2 primește coloanele pe care le cunoaște, inclusiv lipsurile reale. Așa se vede cât câștigă un model antrenat pe dosare parțiale față de unul antrenat pe dosare complete.
