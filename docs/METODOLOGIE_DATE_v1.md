# Metodologia setului de date sintetic v1

Data: 2026-12-21
Cod: `src/synth/` (configurare în `config.py`, generare în `generate.py`, verificare în `validate.py`)
Date: `data/synthetic/v1/` (format Parquet), dicționar în `docs/DICTIONAR_DATE_v1.md`

## 1. Sursa

Setul Kaggle „Credit Risk Dataset” (laotse) a fost descărcat din oglinda OpenML, setul 43454, cu licența CC0.
- **Amprenta SHA-256 a fișierului:** `9da0a023...5e22` (valoarea completă e în `manifest.json`).
- **Conținut:** 32.581 de rânduri și 12 coloane. Ținta este `loan_status`, cu o rată de neplată de 21,82%.
- **Probleme constatate:**
  - 165 de rânduri duplicate;
  - vârste imposibile, până la 144 de ani;
  - vechime în muncă de până la 123 de ani;
  - valori lipsă: 895 la `person_emp_length` și 3.116 la `loan_int_rate`.

### Curățarea (`src/load_kaggle.py`)
- Se elimină duplicatele exacte.
- Se păstrează doar vârstele între 18 și 100 de ani.
- Se păstrează doar înregistrările în care vechimea în muncă nu depășește vârsta minus 14 ani.
- Valorile lipsă se păstrează.

După curățare rămân 32.409 rânduri.

## 2. Structura setului (v1)

| Tabel | Ce reprezintă un rând | Număr de rânduri |
|---|---|---|
| clients | un client | 819.669 |
| applications | o cerere de credit | 1.000.000 |
| ground_truth | o cerere (valori neobservabile în realitate) | 1.000.000 |
| loans | un credit acordat | 588.941 |
| collateral | un gaj al unui credit | 229.569 |
| performance | un credit într-o lună (primele 12 luni) | 6.743.043 |
| events | un eveniment al unui credit | 67.611 |
| model_dataset | o cerere, cu ținta și atributele clientului | 1.000.000 |

Structura tabelelor și regulile de business urmează modelul unei organizații de creditare nebancară din Republica Moldova:
- dimensiunile client și credit;
- evoluția zilnică a soldului;
- clasificarea BNM;
- codurile de gaj din raportul BNM;
- regulile de eligibilitate;
- indicatorii antifraudă.

Datele de clienți reali nu au fost folosite. S-au preluat doar structura și logica.

## 3. Procesul de generare

1. **Clienți și cereri.**
   - Fiecare client are 1–5 cereri: 1 plus o valoare dintr-o distribuție Poisson cu media 0,22, deci în medie 1,22 cereri pe client.
   - Datele cererilor sunt cuprinse între 01.01.2021 și 31.12.2025, iar volumul crește cu 12% pe an.
2. **Variabilele Kaggle** se obțin prin bootstrap netezit. Fiecărui client i se atribuie aleator un rând Kaggle curățat, apoi:
   - vârsta se modifică cu ±2 ani;
   - venitul se înmulțește cu un factor lognormal cu σ = 0,15;
   - suma se înmulțește cu un factor lognormal cu σ = 0,10;
   - dobânda primește un zgomot de ±0,3 p.p., limitat la intervalul observat al clasei de risc;
   - variabilele categoriale rămân neschimbate;
   - valorile lipsă se păstrează, deci proporția lor rămâne cea din Kaggle.

   La cererile repetate, scopul creditului se schimbă cu probabilitatea de 30%. Vârsta, venitul și vechimea cresc cu timpul scurs de la prima cerere.
3. **Variabilele noi** se generează în funcție de variabilele existente:
   - starea civilă și persoanele în întreținere, în funcție de vârstă;
   - tipul ocupării, în funcție de vârstă și vechime;
   - venitul confirmat, ca raport dintr-o distribuție Beta care depinde de tipul ocupării;
   - produsul și canalul, în funcție de scopul creditului și de sumă;
   - termenul, în funcție de produs;
   - datele din biroul de credit, în funcție de istoricul de neplată și de efectul individual al clientului;
   - gajul și garantul, în funcție de produs;
   - rata lunară (anuitate) și gradul de îndatorare DSTI;
   - frauda (0,57% din cereri), cu 7 indicatori antifraudă.
4. **Probabilitatea reală de neplată (PD).** Se pornește de la un model de gradient boosting antrenat pe Kaggle, cu cele 11 variabile originale. La log-șansa lui se adaugă:
   - efectele variabilelor noi (valorile sunt în `config.py`, `EFFECTS`);
   - un efect al ciclului economic: un șoc în 2022, perioada inflației ridicate, plus sezonalitate;
   - un efect individual al clientului, cu σ = 0,35.

   O constantă calibrată prin bisecție aduce rata medie de neplată pe solicitanți la ~22%, nivelul din Kaggle. Neplata reală se trage din distribuția Bernoulli(PD). Fraudele sunt întotdeauna neplăți. Genul nu are niciun efect asupra riscului, ca analiza echității să aibă un reper cunoscut.
5. **Decizia de creditare** are trei pași:
   - regulile de eliminare, aplicate în ordine;
   - scorul existent al instituției, un model intenționat imperfect: panta 0,55 și zgomot cu σ = 1,1 pe log-șansă. Cererile cu PD sub 0,20 se aprobă, iar cele peste 0,35 se refuză. Cele dintre praguri trec la examinare manuală, unde se aprobă 40%;
   - 8% dintre clienții aprobați renunță la credit.
6. **Evoluția lunară a creditelor acordate.**
   - Creditele cu neplată încep să întârzie într-o lună s între 1 și 9 și depășesc 90 de zile în luna s + 3. Fraudele întârzie de la prima rată.
   - 18% dintre celelalte credite au un episod de 1–3 luni de întârziere urmat de recuperare. La creditele lungi, episodul poate fi încă deschis în luna 12.
   - Din aceste traiectorii se calculează: soldul (anuitate, cu ratele neplătite), grupa de întârziere, PAR30/90, etapa IFRS 9, categoria BNM și starea creditului.
   - **Evenimente:** rambursare anticipată (8%), restructurare (25% dintre episoadele de 2 luni sau mai lungi recuperate), acțiune în instanță (50% dintre neplăți).
   - **LGD efectiv** se trage dintr-o distribuție Beta, cu media dependentă de gaj: 0,30 pentru imobile, 0,40 pentru autovehicule, 0,60 când există doar fidejusiune și 0,75 fără gaj.

## 4. Ținta

- **`target_default_12m`:** 90+ zile de întârziere în primele 12 luni de la acordare. Este definită doar pentru creditele acordate.
- **`gt_true_default_12m`:** neplata reală, cunoscută și pentru cererile refuzate. Se folosește doar pentru a evalua metodele de reject inference, niciodată ca predictor.

## 5. Rezultatele validării (setul complet, 2026-12-21)

| Criteriu | Rezultat |
|---|---|
| Număr de cereri | 1.000.000, identificatori unici |
| Integritate referențială | toate cheile sunt valide |
| Rata reală de neplată la solicitanți | 22,21% (Kaggle: 21,82%) |
| Rata de aprobare | 64,06% |
| Neplata la creditele acordate | 5,32% |
| Neplata reală la cererile refuzate | 52,35% |
| TSTR: model antrenat pe datele sintetice, testat pe Kaggle | AUC 0,940 (referință, validare încrucișată pe Kaggle: AUC 0,946) |
| Diferența la valorile lipsă față de Kaggle | ≤ 0,03 p.p. |
| Coerența evoluției lunare cu ținta | da |
| Neplata pe clase A–G (strict crescătoare) | 0,108; 0,172; 0,215; 0,569; 0,622; 0,673; 0,931 |

**Neplata observată pe ani:** 5,27% (2021); 6,00% (2022, anul șocului); 5,22% (2023); 5,10% (2024); 5,13% (2025).

**Neplata observată pe produse:**

| Produs | Neplată |
|---|---|
| Business | 2,7% |
| Auto | 4,5% |
| Consum | 5,5% |
| Refinanțare | 5,8% |
| HIL | 7,6% |
| Online Cash | 8,0% |

Rezultatele complete sunt în `reports/validare_v1.md`. Profilul descriptiv se obține cu `src/synth/profile_synth.py`.

## 6. Presupuneri de verificat

1. **Plafonul DSTI (50%) și pragul de venit minim** trebuie comparate cu Decizia CNPF 20/5/2022 privind creditarea responsabilă.
2. **Corespondența dintre zilele de întârziere și categoria BNM** (0 / 1–30 / 31–60 / 61–90 / >90) este provizorie și trebuie verificată în regulamentul CNPF privind clasificarea activelor. Procentele de provizionare nu sunt modelate.
3. **Sumele sunt în unitățile setului Kaggle**, nu în MDL. Rapoartele (DSTI, LTV, raportul sumă/venit) nu depind de unitatea monetară.
4. **Mărimea efectelor variabilelor noi** este stabilită pe baza logicii de business, nu estimată din date reale. Teza trebuie să prezinte acest lucru ca limită a studiului.

## 7. Reproducere

```
py -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe src\synth\generate.py
.venv\Scripts\python.exe src\synth\validate.py
```

Generarea este deterministă (seed 42) și durează aproximativ 25 de secunde.

Rulare de probă, fără a modifica v1: `$env:SYNTH_N='50000'`, înainte de generare. Rezultatul se scrie în `data/synthetic/_test/`.
