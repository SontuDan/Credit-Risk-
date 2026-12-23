"""Capturile de ecran pentru ghidul de utilizare (docs/ghid/*.png).

Rulare, cu platforma pornita:
    $env:CRS_BASE="http://127.0.0.1:8000"; .venv\\Scripts\\python.exe scripts\\guide_screens.py
Foloseste doar browserul Chromium al Playwright (fara acces la restul ecranului).
"""
import os
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = os.environ.get("CRS_BASE", "http://127.0.0.1:8000")
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "ghid"


def settle(page, ms=900):
    try:
        page.wait_for_function("!document.querySelector('#main .loading')", timeout=60000)
    except Exception:
        pass
    page.wait_for_timeout(ms)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        shot = lambda name, full=False: page.screenshot(path=str(OUT / f"{name}.png"), full_page=full)

        page.goto(BASE)
        page.wait_for_selector("#u")
        page.fill("#u", "analist")
        page.fill("#p", "Analist#2026")
        shot("01_autentificare")
        page.click("button[type=submit]")
        page.wait_for_selector(".shell")
        settle(page)
        # campul "Cod fiscal": un client activ din setul sintetic, cu statutul si completarea automata
        page.fill("#f-client_id", "C0316348")
        page.click("#cl-check")
        page.wait_for_selector("#cl-status .pill", timeout=30000)
        page.wait_for_timeout(600)
        shot("02_evaluare_formular")

        page.select_option("#scen", "solid")
        page.click("#dossier button[type=submit]")
        page.wait_for_selector(".stamp", timeout=60000)
        settle(page, 1200)
        page.locator("#result").screenshot(path=str(OUT / "03_evaluare_rezultat.png"))

        page.select_option("#scen", "tanar")
        page.click("#dossier button[type=submit]")
        page.wait_for_selector(".stamp.rev", timeout=60000)
        settle(page, 1200)
        page.locator("#result .sheet").first.screenshot(path=str(OUT / "04_examinare_manuala.png"))

        # dosar incomplet (setul v2): venitul nu este inca confirmat -> aprobare conditionata cu documentele necesare
        page.select_option("#scen", "venit_neconfirmat")
        page.click("#dossier button[type=submit]")
        page.wait_for_selector("#result .docs-needed", timeout=60000)
        settle(page, 1200)
        page.locator("#result .sheet").nth(0).screenshot(path=str(OUT / "13_aprobat_conditionat.png"))
        page.locator("#result .docs-needed").screenshot(path=str(OUT / "13b_documente_necesare.png"))

        page.goto(f"{BASE}/#/lot")
        page.wait_for_selector("#bf")
        page.set_input_files("#file", str(ROOT / "exemple" / "loturi" / "01_scenarii_demonstrative.csv"))
        shot("05_lot_incarcare")
        page.click("#bf button.primary")
        page.wait_for_selector("#b-tbl table", timeout=60000)
        settle(page, 1200)
        shot("06_lot_rezultat", full=True)

        page.goto(f"{BASE}/#/portofoliu")
        settle(page, 1500)
        shot("08_dashboard")
        page.goto(f"{BASE}/#/prognoza")
        settle(page, 1500)
        shot("14_prognoza")
        page.goto(f"{BASE}/#/asistent")
        settle(page)
        page.fill("#af input[name=q]", "Care este rata de neplata pe produs?")
        page.click("#af button")
        page.wait_for_function("!document.querySelector('#chat .loading')", timeout=90000)
        page.wait_for_timeout(800)
        shot("09_asistent")
        page.goto(f"{BASE}/#/modele")
        settle(page, 1500)
        shot("10_modele")
        page.goto(f"{BASE}/#/analisti")
        settle(page, 1500)
        shot("11_analisti", full=True)

        # coada manuala: ofiterul decide
        page.click("#logout")
        page.wait_for_selector("#u")
        page.fill("#u", "ofiter")
        page.fill("#p", "Ofiter#2026")
        page.click("button[type=submit]")
        page.wait_for_selector(".shell")
        page.goto(f"{BASE}/#/examinare")
        page.wait_for_selector("#list tr.click", timeout=30000)
        page.click("#list tr.click")
        page.wait_for_selector("#rf", timeout=30000)
        page.fill("#rf textarea", "Venit confirmat cu adeverinta de salariu; aprob.")
        settle(page, 600)
        shot("07_coada_manuala")

        # administrarea completa (utilizatori, chei API) o vede doar administratorul
        page.click("#logout")
        page.wait_for_selector("#u")
        page.fill("#u", "admin")
        page.fill("#p", "Admin#2026")
        page.click("button[type=submit]")
        page.wait_for_selector(".shell")
        page.goto(f"{BASE}/#/admin")
        settle(page)
        shot("12_administrare", full=True)
        b.close()
    print("\n".join(sorted(f.name for f in OUT.glob("*.png"))))


if __name__ == "__main__":
    main()
