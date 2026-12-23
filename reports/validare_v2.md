# Validarea setului sintetic v2

| Criteriu | Rezultat | Detalii |
|---|---|---|
| G1 | PASS | cereri=1,000,000; id unic=True |
| G2 | PASS | toate cheile valide |
| G3 | PASS | rata reala de neplata la solicitanti=0.2220 (0,20-0,24) |
| G4 | PASS | aprobare=0.6509; neplata acordati=0.0505 < neplata reala refuzati=0.5323 |
| G5 | PASS | venit neconfirmat=0.215 (0,08-0,35); gaj neevaluat=0.439 (0,25-0,55); fara raport birou=0.030 (0,015-0,06); lipsuri coerente=True |
| G6 | PASS | default_12m = (max dpd > 90): True; luna neplatii: True |
| G7 | PASS | plati coerente cu zilele de intarziere: True; rata = principal + dobanda: True |
| G8 | PASS | acordate cu venit confirmat si gaj evaluat: True; LTV final <= plafon: True; debursare >= decizie: True |
| G9 | PASS | datele statutelor in ordine: True; primul pas 'depusa': True; ultimul pas = rezultatul cererii: True |
| G10 | PASS | nepotriviri schema: niciuna; nedocumentate: niciuna |
| G11 | PASS | neplata pe clase A-G: A=0.109, B=0.172, C=0.215, D=0.567, E=0.621, F=0.680, G=0.931 |
| G12 | PASS | PD real: gaj cu acoperire mare=0.1943 < acoperire mica=0.2316 |
| G13 | PASS | chei=True; acelasi client=True; credit inainte de cerere=True; agregate = detaliu=True; relatie coerenta=True; rata interna in datorii=True; instantaneu = performance (37,083 randuri)=True; relatia pe credit=True |
| G14 | PASS | neplata reala: istoric intern fara intarzieri=0.0645 < cu intarzieri 30+=0.3240; nou=0.898; activ=0.073; revenit=0.029 |
