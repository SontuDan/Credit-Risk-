# Fine-tuning si curba de invatare

Selectia s-a facut dupa AUC pe validarea B (2024 iul-dec); setul de test 2025 nu a fost folosit.

Plafonul teoretic (AUC al probabilitatii reale de neplata pe validarea B): **0.82696**.

## Cel mai bun model de fiecare tip

| Model | AUC crs-v1 | AUC dupa tuning | Castig | Hiperparametri |
|---|---|---|---|---|
| lightgbm | 0.81861 | 0.81959 | +0.00098 | `{"learning_rate": 0.02, "num_leaves": 15, "min_child_samples": 50, "subsample": 0.8, "colsample_bytree": 1.0, "reg_lambda": 5.0}` |
| xgboost | 0.8178 | 0.8178 | +0.00000 | `{"learning_rate": 0.03, "max_depth": 6, "min_child_weight": 5, "subsample": 0.8, "colsample_bytree": 0.8, "reg_lambda": 1.0}` |
| catboost | 0.81714 | 0.8176 | +0.00046 | `{"iterations": 3000, "learning_rate": 0.06, "depth": 5, "l2_leaf_reg": 3}` |
| mlp | 0.78743 | 0.78858 | +0.00115 | `{"hidden": [512, 256, 64], "dropout": 0.3, "lr": 0.001, "weight_decay": 0.0001, "epochs": 30, "batch": 4096, "patience": 4}` |

## Curba de invatare (LightGBM)

| Cota din antrenare | Randuri | AUC validare B |
|---|---|---|
| 5% | 15,672 | 0.78123 |
| 10% | 31,345 | 0.79392 |
| 25% | 78,363 | 0.80778 |
| 50% | 156,726 | 0.81412 |
| 75% | 235,089 | 0.8173 |
| 100% | 313,453 | 0.81892 |

## Concluzie

Castigul de AUC intre 50% si 100% din date: +0.00480. Distanta dintre cel mai bun model si plafonul teoretic: +0.00737.
Marirea setului de date: **poate ajuta**.
