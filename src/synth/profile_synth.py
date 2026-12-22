"""Profil descriptiv al setului sintetic (agregate, fara randuri individuale).

Rulare: .venv\\Scripts\\python.exe src\\synth\\profile_synth.py [--version v1]
"""
import argparse
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="v1")
    v = ap.parse_args().version
    d = ROOT / "data" / "synthetic" / v
    md = pd.read_parquet(d / "model_dataset.parquet")
    perf = pd.read_parquet(d / "performance.parquet")
    pd.set_option("display.width", 200)
    md["year"] = pd.to_datetime(md["application_date"]).dt.year

    print("Decizii (%):", (md["decision"].value_counts(normalize=True) * 100).round(2).to_dict())
    print("Motive refuz (%):", (md["refusal_reason"].value_counts(normalize=True) * 100).round(2).to_dict())
    print("Produse (%):", (md["product"].value_counts(normalize=True) * 100).round(2).to_dict())
    print("Canale (%):", (md["channel"].value_counts(normalize=True) * 100).round(2).to_dict())
    print("Frauda (%):", round(md["gt_is_fraud"].mean() * 100, 3))
    print("\nPe an: cereri, rata aprobare, neplata reala, neplata observata")
    print(md.groupby("year").agg(n=("application_id", "size"),
                                 approval=("decision", lambda s: (s != "Refuzat").mean()),
                                 true_def=("gt_true_default_12m", "mean"),
                                 obs_def=("target_default_12m", "mean")).round(4).to_string())
    print("\nPe produs: neplata observata la creditele acordate")
    print(md[md["is_disbursed"]].groupby("product")["target_default_12m"].agg(["size", "mean"]).round(4).to_string())
    print("\nDSTI percentile:", md["dsti"].quantile([0.5, 0.9, 0.99]).round(3).to_dict())
    print("Stage IFRS in luna 12 (%):",
          (perf[perf["mob"] == 12]["ifrs_stage"].value_counts(normalize=True) * 100).round(2).to_dict())
    print("Randuri performance:", len(perf))


if __name__ == "__main__":
    main()
