"""Verificarea interfetei in browser (Chromium headless): fiecare pagina se incarca fara erori JS.

Rulare (cu serverul pornit pe 127.0.0.1:8000):
    .venv\\Scripts\\python.exe tests\\ui_smoke.py
Capturile de ecran se salveaza in reports/ui/.
"""
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = os.environ.get("CRS_BASE", "http://127.0.0.1:8000")
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "ui"
PAGES = ["evaluare", "lot", "examinare", "portofoliu", "cautare", "asistent", "modele", "monitorizare",
         "antifrauda", "reject", "analisti", "audit", "admin"]


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    problems = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={"width": 1440, "height": 900})
        page.on("pageerror", lambda e: problems.append(f"[pageerror] {page.url}: {e}"))
        page.on("console", lambda m: m.type == "error" and problems.append(f"[console] {page.url}: {m.text}"))
        page.goto(BASE)
        page.fill("#u", "admin")
        page.fill("#p", "Admin#2026")
        page.click("button[type=submit]")
        page.wait_for_selector(".shell", timeout=15000)

        page.goto(f"{BASE}/#/evaluare")
        page.wait_for_selector("#dossier")
        page.click("#dossier button[type=submit]")
        page.wait_for_selector(".stamp", timeout=30000)
        page.wait_for_timeout(800)
        page.screenshot(path=str(OUT / "evaluare_rezultat.png"), full_page=True)
        page.select_option("#scen", "riscant")
        page.click("#dossier button[type=submit]")
        page.wait_for_selector(".stamp.no", timeout=30000)
        page.wait_for_timeout(800)
        page.screenshot(path=str(OUT / "evaluare_riscant.png"), full_page=True)

        page.goto(f"{BASE}/#/lot")
        page.wait_for_selector("#bf")
        page.set_input_files("#file", str(ROOT / "exemple" / "loturi" / "03_portofoliu_mixt_150.csv"))
        page.click("#bf button.primary")
        page.wait_for_selector("#b-tbl table", timeout=60000)
        page.wait_for_timeout(800)
        page.screenshot(path=str(OUT / "lot_rezultat.png"), full_page=True)

        for name in PAGES[1:]:
            page.goto(f"{BASE}/#/{name}")
            try:
                page.wait_for_function("!document.querySelector('#main .loading')", timeout=60000)
            except Exception:
                problems.append(f"[timeout] {name}: inca se incarca dupa 60 s")
            page.wait_for_timeout(700)
            errs = page.query_selector_all("#main .error")
            for e in errs:
                problems.append(f"[eroare afisata] {name}: {e.inner_text()}")
            page.screenshot(path=str(OUT / f"{name}.png"), full_page=True)

        page.goto(f"{BASE}/#/cautare")
        page.wait_for_selector("#res tr.click", timeout=30000)
        page.click("#res tr.click")
        page.wait_for_selector("#drawer-body .ledger", timeout=30000)
        page.wait_for_timeout(600)
        page.screenshot(path=str(OUT / "client360.png"), full_page=False)
        page.keyboard.press("Escape")

        page.goto(f"{BASE}/#/analisti")
        page.wait_for_selector("#tbl tr.click", timeout=30000)
        page.click("#tbl tr.click")
        page.wait_for_selector("#drawer-body .ledger", timeout=30000)
        page.wait_for_timeout(600)
        page.screenshot(path=str(OUT / "analist_fisa.png"), full_page=False)
        b.close()
    for pr in problems:
        print(pr)
    print("UI OK" if not problems else f"UI PROBLEME: {len(problems)}")
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
