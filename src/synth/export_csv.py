"""Exportul tabelelor sintetice din Parquet in CSV, ca sa poata fi deschise si editate in VS Code sau Excel.

Parquet ramane formatul folosit de modele si de platforma. CSV-ul este o copie de lucru: modificarile facute
in el nu ajung in Parquet. Un fisier CSV are aceleasi coloane ca tabelul; un rand al CSV-ului este un rand al
tabelului (granularitatea fiecarui tabel este descrisa in dictionarul de date).

Rulare (din radacina proiectului):
    .venv\\Scripts\\python.exe src\\synth\\export_csv.py                         # mostra: primele 1.000 de randuri din fiecare tabel v2
    .venv\\Scripts\\python.exe src\\synth\\export_csv.py --version v1 --rows 5000
    .venv\\Scripts\\python.exe src\\synth\\export_csv.py --table loans --full     # un tabel intreg

Fisierele se scriu in data/synthetic/<versiune>/csv/. Separatorul este virgula, codificarea UTF-8 cu BOM
(Excel recunoaste diacriticele), datele calendaristice in formatul AAAA-LL-ZZ.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[2]
# peste aceasta dimensiune exportul complet cere confirmare explicita (--force), ca sa nu umple discul
FULL_LIMIT_ROWS = 2_000_000


def export(version: str, rows: int, table: str | None, full: bool, force: bool) -> list[tuple[str, int, Path]]:
    src = ROOT / "data" / "synthetic" / version
    if not src.is_dir():
        raise SystemExit(f"Nu exista folderul {src}")
    files = sorted(src.glob("*.parquet")) if table is None else [src / f"{table}.parquet"]
    missing = [f.name for f in files if not f.exists()]
    if missing:
        raise SystemExit(f"Tabel inexistent: {', '.join(missing)}")
    out_dir = src / "csv"
    out_dir.mkdir(exist_ok=True)
    done = []
    for f in files:
        pf = pq.ParquetFile(f)
        total = pf.metadata.num_rows
        if full and total > FULL_LIMIT_ROWS and not force:
            print(f"{f.stem}: {total:,} randuri; exportul complet ar fi foarte mare. Adaugati --force daca il doriti.")
            continue
        n = total if full else min(rows, total)
        # se citesc doar grupurile de randuri necesare, nu tot fisierul
        parts, got = [], 0
        for g in range(pf.num_row_groups):
            if got >= n:
                break
            t = pf.read_row_group(g)
            parts.append(t.slice(0, n - got))
            got += parts[-1].num_rows
        df = parts[0].to_pandas() if len(parts) == 1 else __import__("pyarrow").concat_tables(parts).to_pandas()
        suffix = "" if full else f"_primele_{n}"
        path = out_dir / f"{f.stem}{suffix}.csv"
        df.to_csv(path, index=False, encoding="utf-8-sig", date_format="%Y-%m-%d")
        done.append((f.stem, len(df), path))
        print(f"{f.stem}: {len(df):,} din {total:,} randuri -> {path.relative_to(ROOT)}")
    return done


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", default="v2", help="folderul din data/synthetic (v1, v2)")
    ap.add_argument("--rows", type=int, default=1000, help="randuri in mostra fiecarui tabel")
    ap.add_argument("--table", help="un singur tabel (numele fisierului fara .parquet)")
    ap.add_argument("--full", action="store_true", help="tot tabelul, nu doar mostra")
    ap.add_argument("--force", action="store_true", help="permite exportul complet al tabelelor foarte mari")
    a = ap.parse_args()
    export(a.version, a.rows, a.table, a.full, a.force)


if __name__ == "__main__":
    main()
