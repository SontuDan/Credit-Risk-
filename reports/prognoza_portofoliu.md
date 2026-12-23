# Prognoza portofoliului

Generat 2026-12-23 19:43:49 de `src/crs/forecast.py`, din datele `data/synthetic/v2`. Un punct al fiecarei serii este o luna. Test retrospectiv: antrenare 2021-2024, test 2025 (12 luni). Prognoza: urmatoarele 12 luni, interval de incredere 80%.

Erorile: MAE = eroarea absoluta medie (in unitatea seriei), RMSE = radacina erorii patratice medii, MAPE = eroarea procentuala absoluta medie. Modelul recomandat are MAPE minim in test.

## Cereri depuse pe luna

Ordinele SARIMA alese dupa AIC: (0,1,1)(0,1,1)[12] pe antrenare, (2,1,0)(1,1,0)[12] pe toata istoria.

| Model | MAE | RMSE | MAPE | Prognoza medie 12 luni |
|---|---|---|---|---|
| Naiv sezonier | 2.212 | 2.238 | 10,66% | 20.652 |
| ETS (Holt-Winters) | 701 | 774 | 3,34% | 23.143 |
| SARIMA | 513 | 552 | 2,45% | 22.953 |
| Prophet (recomandat) | 363 | 397 | 1,74% | 23.100 |

## Suma debursata pe luna

Ordinele SARIMA alese dupa AIC: (2,1,1)(1,1,0)[12] pe antrenare, (2,1,1)(1,1,0)[12] pe toata istoria.

| Model | MAE | RMSE | MAPE | Prognoza medie 12 luni |
|---|---|---|---|---|
| Naiv sezonier | 11.781.352 | 12.810.650 | 11,05% | 104.410.202 |
| ETS (Holt-Winters) | 4.741.585 | 7.023.413 | 4,26% | 120.072.017 |
| SARIMA | 2.947.237 | 5.222.753 | 2,61% | 121.559.016 |
| Prophet (recomandat) | 2.692.541 | 5.082.900 | 2,39% | 118.436.845 |

## Rata de neplata 12 luni pe cohorta lunii

Ordinele SARIMA alese dupa AIC: (1,0,0)(0,1,0)[12] pe antrenare, (1,0,0)(0,1,0)[12] pe toata istoria.

| Model | MAE | RMSE | MAPE | Prognoza medie 12 luni |
|---|---|---|---|---|
| Naiv sezonier (recomandat) | 0,189 pp | 0,218 pp | 3,89% | 4,89% |
| ETS (Holt-Winters) | 0,215 pp | 0,260 pp | 4,31% | 4,94% |
| SARIMA | 0,206 pp | 0,252 pp | 4,19% | 5,00% |
| Prophet | 0,372 pp | 0,437 pp | 7,48% | 4,63% |

## PAR30 la sfarsitul lunii (credite in primele 12 luni)

Ordinele SARIMA alese dupa AIC: (1,0,0)(0,1,0)[12] pe antrenare, (1,0,0)(0,1,0)[12] pe toata istoria.

| Model | MAE | RMSE | MAPE | Prognoza medie 12 luni |
|---|---|---|---|---|
| Naiv sezonier (recomandat) | 0,087 pp | 0,100 pp | 1,85% | 4,70% |
| ETS (Holt-Winters) | 0,145 pp | 0,169 pp | 3,07% | 4,48% |
| SARIMA | 0,273 pp | 0,298 pp | 5,79% | 4,51% |
| Prophet | 0,179 pp | 0,194 pp | 3,80% | 4,67% |

## Limite

- Seriile au 48-60 de luni; intervalele de incredere sunt largi si se citesc ca ordine de marime.
- Datele sunt sintetice: sezonalitatea anuala si socul macroeconomic din 2022 sunt parametri ai generatorului. Modelele le regasesc, ceea ce valideaza metoda, nu prezice o economie reala.
- Rata de neplata pe cohorta este complet observata pentru toate lunile, deoarece setul urmareste fiecare credit 12 luni. Intr-o institutie reala ultimele 12 cohorte ar fi incomplete si s-ar exclude sau s-ar estima separat.
