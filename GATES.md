# Gates: setul de date sintetic v1 (~1 mil. cereri)

OWNS: src/**, data/synthetic/**, docs/**, reports/**

Scope: generarea setului relational sintetic v1 calibrat pe Kaggle, cu 1.000.000 de cereri, validat si documentat.

- [x] G1: applications si model_dataset au exact 1.000.000 de randuri, cu application_id unic
  CHECK: .venv\Scripts\python.exe src\synth\validate.py --gate G1
  EXPECT: G1 PASS
  EVIDENCE: 2026-12-21, rulare completa validate.py pe v1: PASS (detalii in reports/validare_v1.md)

- [x] G2: toate cheile straine si cheile primare sunt valide intre cele 8 tabele
  CHECK: .venv\Scripts\python.exe src\synth\validate.py --gate G2
  EXPECT: G2 PASS
  EVIDENCE: 2026-12-21, rulare completa validate.py pe v1: PASS (detalii in reports/validare_v1.md)

- [x] G3: rata reala de neplata la solicitanti este intre 0,20 si 0,24 (Kaggle: 0,218)
  CHECK: .venv\Scripts\python.exe src\synth\validate.py --gate G3
  EXPECT: G3 PASS
  EVIDENCE: 2026-12-21, rulare completa validate.py pe v1: PASS (detalii in reports/validare_v1.md)

- [x] G4: rata de aprobare este intre 0,50 si 0,75, iar neplata la creditele acordate este sub neplata reala a refuzatilor
  CHECK: .venv\Scripts\python.exe src\synth\validate.py --gate G4
  EXPECT: G4 PASS
  EVIDENCE: 2026-12-21, rulare completa validate.py pe v1: PASS (detalii in reports/validare_v1.md)

- [x] G5: un model antrenat pe datele sintetice atinge AUC >= 0,80 pe datele reale Kaggle (TSTR)
  CHECK: .venv\Scripts\python.exe src\synth\validate.py --gate G5
  EXPECT: G5 PASS
  EVIDENCE: 2026-12-21, rulare completa validate.py pe v1: PASS (detalii in reports/validare_v1.md)

- [x] G6: proportia valorilor lipsa (vechime, dobanda) difera de Kaggle cu cel mult 1 punct procentual
  CHECK: .venv\Scripts\python.exe src\synth\validate.py --gate G6
  EXPECT: G6 PASS
  EVIDENCE: 2026-12-21, rulare completa validate.py pe v1: PASS (detalii in reports/validare_v1.md)

- [x] G7: evolutia lunara este coerenta cu tinta: default_12m = intarziere maxima > 90 zile, iar default_month = prima luna > 90
  CHECK: .venv\Scripts\python.exe src\synth\validate.py --gate G7
  EXPECT: G7 PASS
  EVIDENCE: 2026-12-21, rulare completa validate.py pe v1: PASS (detalii in reports/validare_v1.md)

- [x] G8: fiecare coloana din fiecare tabel este documentata in docs/DICTIONAR_DATE_v1.md
  CHECK: .venv\Scripts\python.exe src\synth\validate.py --gate G8
  EXPECT: G8 PASS
  EVIDENCE: 2026-12-21, rulare completa validate.py pe v1: PASS (detalii in reports/validare_v1.md)

- [x] G9: rata de neplata creste strict de la clasa A la clasa G
  CHECK: .venv\Scripts\python.exe src\synth\validate.py --gate G9
  EXPECT: G9 PASS
  EVIDENCE: 2026-12-21, rulare completa validate.py pe v1: PASS (detalii in reports/validare_v1.md)

## Platforma Credit Risk Studio (F1-F6)

- [x] P1: testele API trec (autentificare, roluri, evaluare, lot, portofoliu, monitorizare, audit, coada manuala)
  CHECK: .venv\Scripts\python.exe -m pytest tests\test_api.py -q
  EXPECT: passed
  EVIDENCE: 2026-12-21, 19 passed dupa corecturile de interfata si etichete

- [x] P2: toate paginile interfetei se incarca fara erori JavaScript (cu serverul pornit pe 8000)
  CHECK: .venv\Scripts\python.exe tests\ui_smoke.py
  EXPECT: UI OK
  EVIDENCE: 2026-12-21, UI OK; capturi verificate vizual in reports/ui (evaluare, portofoliu, modele, monitorizare, client 360, admin)

- [x] P3: ansamblul depaseste scorul actual al institutiei pe testul out-of-time 2025
  EVIDENCE: 2026-12-21, artifacts/models/crs-v1/metrics.json: AUC ansamblu 0,8276 fata de 0,7067

- [x] P4: scriptul de pornire porneste serverul si raspunde la /api/v1/health
  EVIDENCE: 2026-12-21, scripts\start.ps1 -Port 8010: health 200 OK; scripts\rebuild.ps1 doar verificat sintactic (suprascrie datele)

- [x] P5: imaginea Docker se construieste si porneste (docker compose up -d --build)
  EVIDENCE: 2026-12-21, Docker 29.10.2: container healthy; /score identic cu rularea locala (PD 0,012951, scor 612, B); ui_smoke UI OK pe container

- [x] P6: asistentul AI local raspunde corect, cu cifre identice cu interogarea directa
  EVIDENCE: 2026-12-21, qwen3:4b-instruct prin Ollama 0.40.25: neplata pe produs (Online Cash 8,00%, Business 2,71%) si refuzuri pe ani identice cu DuckDB direct; 33 teste pytest trec

## Extinderea din 2026-12-22 (E1-E8)

- [ ] E1: cele 12 scenarii dau decizia asteptata (inclusiv regula de eliminare indicata)
  CHECK: .venv\Scripts\python.exe -m pytest tests\test_features_v2.py -q -k scenario
  EXPECT: passed

- [ ] E2: cele cinci fisiere de lot se scoreaza fara pierdere de randuri; randurile invalide primesc "Eroare date"
  CHECK: .venv\Scripts\python.exe -m pytest tests\test_features_v2.py -q -k batch
  EXPECT: passed

- [ ] E3: jurnalul analistilor acopera exact cererile manuale, fara a schimba deciziile; API-ul respecta rolurile
  CHECK: .venv\Scripts\python.exe -m pytest tests\test_features_v2.py -q -k analyst
  EXPECT: passed

- [ ] E4: suita completa de teste trece
  CHECK: .venv\Scripts\python.exe -m pytest tests -q
  EXPECT: passed

- [ ] E5: interfata (inclusiv lotul, scenariile si pagina analistilor) se incarca fara erori JavaScript
  CHECK: .venv\Scripts\python.exe tests\ui_smoke.py
  EXPECT: UI OK

- [ ] E6: fine-tuning si curba de invatare rulate; decizia despre marirea setului de date este documentata
  EVIDENCE: reports/tuning/tuning_report.md

- [ ] E7: versiunea noua a modelului este comparata cu crs-v1 pe testul 2025 si activata doar daca este mai buna

- [ ] E8: containerul Docker reconstruit porneste "healthy" si asculta doar pe 127.0.0.1:8000
