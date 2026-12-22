# Validarea setului sintetic v1

| Criteriu | Rezultat | Detalii |
|---|---|---|
| G1 | PASS | cereri=1,000,000, model_dataset=1,000,000, id unic=True |
| G2 | PASS | toate cheile valide |
| G3 | PASS | rata reala de neplata la solicitanti=0.2221 (interval 0,20-0,24) |
| G4 | PASS | rata de aprobare=0.6406; neplata acordati=0.0532 < neplata reala refuzati=0.5235 |
| G5 | PASS | TSTR AUC pe Kaggle=0.9399 (prag 0,80); referinta Kaggle CV AUC=0.9463 |
| G6 | PASS | diferente lipsa: person_emp_length=0.0003, loan_int_rate=0.0000 |
| G7 | PASS | default_12m = (max dpd > 90): True; default_month = prima luna >90: True |
| G8 | PASS | tabele cu nepotriviri: niciuna; coloane nedocumentate: niciuna |
| G9 | PASS | neplata pe clase A-G: A=0.108, B=0.172, C=0.215, D=0.569, E=0.622, F=0.673, G=0.931 |
