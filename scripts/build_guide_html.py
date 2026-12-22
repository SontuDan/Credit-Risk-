"""Construieste docs/GHID_UTILIZARE.html din docs/GHID_UTILIZARE.md.

Fisierul rezultat este autonom: fonturile Golos si capturile din docs/ghid
sunt incorporate ca data URI (base64), deci se deschide cu dublu clic.
Doar biblioteca standard Python.

Utilizare:
    python scripts/build_guide_html.py
"""
from __future__ import annotations

import base64
import html
import re
import sys
import unicodedata
from pathlib import Path

RADACINA = Path(__file__).resolve().parent.parent
DOCS = RADACINA / "docs"
SURSA = DOCS / "GHID_UTILIZARE.md"
IESIRE = DOCS / "GHID_UTILIZARE.html"
FONTURI = RADACINA / "web" / "fonts"
TITLU = "Ghid de utilizare – Credit Risk Studio"
MESAJ_LIPSA = "captura lipseste: rulati scripts/guide_screens.py"

MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
        ".gif": "image/gif", ".webp": "image/webp", ".svg": "image/svg+xml"}

statistici = {"incorporate": 0, "lipsa": 0}


# ---------------------------------------------------------------- utilitare
def slug(text: str) -> str:
    """Id ASCII pentru ancore: '1. Pornirea Docker' -> 's1-pornirea-docker'."""
    t = unicodedata.normalize("NFKD", text)
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    t = re.sub(r"[^a-z0-9]+", "-", t).strip("-")
    if t and t[0].isdigit():
        t = "s" + t
    return t or "sectiune"


def b64(cale: Path) -> str:
    return base64.b64encode(cale.read_bytes()).decode("ascii")


def imagine(alt: str, src: str) -> str:
    """Imagine incorporata sau caseta de inlocuire daca fisierul lipseste."""
    cale = (DOCS / src).resolve()
    alt_e = html.escape(alt, quote=True)
    if cale.is_file():
        statistici["incorporate"] += 1
        mime = MIME.get(cale.suffix.lower(), "application/octet-stream")
        return (f'<figure class="fig"><img src="data:{mime};base64,{b64(cale)}" '
                f'alt="{alt_e}" loading="lazy"><figcaption>{alt_e}</figcaption></figure>')
    statistici["lipsa"] += 1
    return (f'<figure class="fig lipsa" role="img" aria-label="{alt_e}">'
            f'<div class="ph"><strong>{alt_e}</strong>'
            f'<span>{html.escape(MESAJ_LIPSA)}</span>'
            f'<code>{html.escape(src)}</code></div></figure>')


# ---------------------------------------------------------------- inline
def inline(text: str) -> str:
    """Converteste elementele inline; textul este escapat inainte."""
    rezervate: list[str] = []

    def pastreaza(fragment: str) -> str:
        rezervate.append(fragment)
        return f"\x00{len(rezervate) - 1}\x00"

    # cod inline primul, ca sa nu fie interpretat altceva in el
    text = re.sub(r"`([^`]+)`", lambda m: pastreaza(f"<code>{html.escape(m.group(1))}</code>"), text)
    # imagini inline (rare; imaginile pe linie proprie sunt tratate ca bloc)
    text = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)", lambda m: pastreaza(imagine(m.group(1), m.group(2))), text)

    def legatura(m: re.Match) -> str:
        url = m.group(2)
        ext = ' target="_blank" rel="noopener"' if re.match(r"https?://", url) else ""
        return pastreaza(f'<a href="{html.escape(url, quote=True)}"{ext}>{inline(m.group(1))}</a>')

    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", legatura, text)
    # adrese simple http(s)://
    text = re.sub(r"https?://[^\s<>()*]+[^\s<>()*.,;:!?]",
                  lambda m: pastreaza(f'<a href="{html.escape(m.group(0), quote=True)}" '
                                      f'target="_blank" rel="noopener">{html.escape(m.group(0))}</a>'),
                  text)
    text = html.escape(text, quote=False)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", text)
    while "\x00" in text:
        text = re.sub(r"\x00(\d+)\x00", lambda m: rezervate[int(m.group(1))], text)
    return text


# ---------------------------------------------------------------- blocuri
RE_TITLU = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
RE_OL = re.compile(r"^\s*(\d+)[.)]\s+(.*)$")
RE_UL = re.compile(r"^\s*[-*+]\s+(.*)$")
RE_IMG = re.compile(r"^!\[([^\]]*)\]\(([^)\s]+)\)\s*$")
RE_HR = re.compile(r"^\s*(-{3,}|\*{3,}|_{3,})\s*$")
RE_FENCE = re.compile(r"^\s*(```+|~~~+)\s*([\w+-]*)\s*$")


def celule(linie: str) -> list[str]:
    s = linie.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", s)]


def este_separator(linie: str) -> bool:
    return bool(re.match(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$", linie))


def converteste(md: str) -> tuple[str, list[tuple[str, str]], str]:
    """Intoarce (corp_html, titluri_h2 [(id, text)], titlu_h1)."""
    linii = md.replace("\r\n", "\n").split("\n")
    iesire: list[str] = []
    titluri: list[tuple[str, str]] = []
    folosite: set[str] = set()
    h1 = ""
    paragraf: list[str] = []
    i = 0

    def inchide_paragraf() -> None:
        if paragraf:
            iesire.append(f"<p>{inline(' '.join(s.strip() for s in paragraf))}</p>")
            paragraf.clear()

    while i < len(linii):
        linie = linii[i]

        m = RE_FENCE.match(linie)
        if m:
            inchide_paragraf()
            gard, limbaj = m.group(1), m.group(2)
            cod: list[str] = []
            i += 1
            while i < len(linii) and not linii[i].strip().startswith(gard[:3]):
                cod.append(linii[i])
                i += 1
            i += 1  # gardul de inchidere
            cls = f' class="lang-{html.escape(limbaj)}"' if limbaj else ""
            eticheta = f'<span class="lang">{html.escape(limbaj)}</span>' if limbaj else ""
            iesire.append(f'<div class="code">{eticheta}<pre><code{cls}>'
                          f'{html.escape(chr(10).join(cod))}</code></pre></div>')
            continue

        if not linie.strip():
            inchide_paragraf()
            i += 1
            continue

        m = RE_TITLU.match(linie)
        if m:
            inchide_paragraf()
            nivel, text = len(m.group(1)), m.group(2)
            if nivel == 1 and not h1:
                h1 = text
            ident = slug(text)
            baza, k = ident, 2
            while ident in folosite:
                ident, k = f"{baza}-{k}", k + 1
            folosite.add(ident)
            if nivel == 2:
                titluri.append((ident, text))
            iesire.append(f'<h{nivel} id="{ident}">{inline(text)}</h{nivel}>')
            i += 1
            continue

        if RE_HR.match(linie):
            inchide_paragraf()
            iesire.append("<hr>")
            i += 1
            continue

        m = RE_IMG.match(linie.strip())
        if m:
            inchide_paragraf()
            iesire.append(imagine(m.group(1), m.group(2)))
            i += 1
            continue

        if linie.lstrip().startswith("|") and i + 1 < len(linii) and este_separator(linii[i + 1]):
            inchide_paragraf()
            antet = celule(linie)
            aliniere = []
            for c in celule(linii[i + 1]):
                if c.startswith(":") and c.endswith(":"):
                    aliniere.append(' style="text-align:center"')
                elif c.endswith(":"):
                    aliniere.append(' style="text-align:right"')
                else:
                    aliniere.append("")
            i += 2
            randuri = []
            while i < len(linii) and linii[i].lstrip().startswith("|"):
                randuri.append(celule(linii[i]))
                i += 1

            def al(j: int) -> str:
                return aliniere[j] if j < len(aliniere) else ""

            th = "".join(f"<th{al(j)}>{inline(c)}</th>" for j, c in enumerate(antet))
            tb = "".join("<tr>" + "".join(f"<td{al(j)}>{inline(c)}</td>" for j, c in enumerate(r)) + "</tr>"
                         for r in randuri)
            iesire.append(f'<div class="table-wrap"><table><thead><tr>{th}</tr></thead>'
                          f"<tbody>{tb}</tbody></table></div>")
            continue

        m_ol, m_ul = RE_OL.match(linie), RE_UL.match(linie)
        if m_ol or m_ul:
            inchide_paragraf()
            ordonata = bool(m_ol)
            regex = RE_OL if ordonata else RE_UL
            start = int(m_ol.group(1)) if m_ol else 1
            elemente: list[str] = []
            while i < len(linii):
                mm = regex.match(linii[i])
                if mm:
                    elemente.append(mm.group(2) if ordonata else mm.group(1))
                    i += 1
                elif (linii[i].strip() and elemente and linii[i][:1] in " \t"
                      and not RE_OL.match(linii[i]) and not RE_UL.match(linii[i])):
                    elemente[-1] += " " + linii[i].strip()  # continuare de element
                    i += 1
                else:
                    break
            tag = "ol" if ordonata else "ul"
            attr = f' start="{start}"' if ordonata and start != 1 else ""
            iesire.append(f"<{tag}{attr}>" + "".join(f"<li>{inline(e)}</li>" for e in elemente) + f"</{tag}>")
            continue

        paragraf.append(linie)
        i += 1

    inchide_paragraf()
    corp = "\n".join(iesire)
    return corp, titluri, h1


def leaga_cuprins(corp: str, titluri: list[tuple[str, str]]) -> str:
    """Transforma elementele listei din sectiunea Cuprins in legaturi spre sectiuni."""
    dupa_numar = {}
    for ident, text in titluri:
        m = re.match(r"^(\d+)\.\s+", text)
        if m:
            dupa_numar[m.group(1)] = ident
    m = re.search(r'(<h2 id="cuprins">.*?</h2>\s*<ol>)(.*?)(</ol>)', corp, re.S)
    if not m:
        return corp
    elemente = re.findall(r"<li>(.*?)</li>", m.group(2), re.S)
    nou = []
    for n, continut in enumerate(elemente, start=1):
        ident = dupa_numar.get(str(n))
        nou.append(f'<li><a href="#{ident}">{continut}</a></li>' if ident else f"<li>{continut}</li>")
    return corp[:m.start(2)] + "".join(nou) + corp[m.end(2):]


# ---------------------------------------------------------------- pagina
def font_face() -> str:
    reguli = []
    intervale = {
        "latin": "U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, "
                 "U+0304, U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, "
                 "U+2212, U+2215, U+FEFF, U+FFFD",
        "latin-ext": "U+0100-02BA, U+02BD-02C5, U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, "
                     "U+0304, U+0308, U+0329, U+1D00-1DBF, U+1E00-1E9F, U+1EF2-1EFF, U+2020, "
                     "U+20A0-20AB, U+20AD-20C0, U+2113, U+2C60-2C7F, U+A720-A7FF",
    }
    for subset in ("latin-ext", "latin"):
        for greutate in (400, 600):
            cale = FONTURI / f"golos-{subset}-{greutate}.woff2"
            if not cale.is_file():
                print(f"Atentie: font lipsa {cale}", file=sys.stderr)
                continue
            reguli.append(
                "@font-face{font-family:'Golos';font-style:normal;font-display:swap;"
                f"font-weight:{greutate};src:url(data:font/woff2;base64,{b64(cale)}) format('woff2');"
                f"unicode-range:{intervale[subset]};}}")
    return "\n".join(reguli)


CSS = r"""
:root{
  --paper:#f6f6f2;--sheet:#fff;--sheet-sunk:#f0f1ec;
  --ink:#1c2622;--ink-2:#4c5a53;--ink-3:#7a867f;--ink-4:#a9b2ac;
  --rule:rgba(28,38,34,.10);--rule-soft:rgba(28,38,34,.06);--rule-strong:rgba(28,38,34,.22);
  --approve:#008137;--approve-ink:#006d2f;--approve-wash:#e9f5ee;
  --review:#b26b00;--review-wash:#fbf1df;
  --ring:0 0 0 1px rgba(28,38,34,.10);
  --radius-s:5px;--radius-m:8px;--radius-l:12px;--side:248px;
}
*{box-sizing:border-box}
html{scroll-behavior:smooth;scroll-padding-top:20px}
body{margin:0;background:var(--paper);color:var(--ink);
  font:400 15px/1.6 'Golos',system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;
  -webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility}
a{color:var(--approve-ink);text-decoration:underline;text-decoration-color:rgba(0,129,55,.35);text-underline-offset:2px}
a:hover{text-decoration-color:currentColor}
a:focus-visible{outline:2px solid rgba(0,129,55,.35);outline-offset:2px;border-radius:3px}
.layout{display:grid;grid-template-columns:var(--side) minmax(0,1fr);gap:28px;max-width:1240px;margin:0 auto;padding:28px 24px 64px}
.toc{position:sticky;top:24px;align-self:start;max-height:calc(100vh - 48px);overflow:auto;
  background:var(--sheet);box-shadow:var(--ring);border-radius:var(--radius-m);padding:18px 14px 14px}
.toc .brand{font-weight:600;font-size:14px;letter-spacing:-.01em;margin:0 6px 2px}
.toc .brand-sub{font-size:12px;color:var(--ink-3);margin:0 6px 14px}
.toc .eyebrow{font-size:11px;font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:var(--ink-3);margin:0 6px 6px}
.toc ol{list-style:none;margin:0;padding:0}
.toc li a{display:flex;gap:8px;padding:5px 6px;border-radius:var(--radius-s);color:var(--ink-2);text-decoration:none;font-size:13px;line-height:1.35}
.toc li a .n{color:var(--ink-4);font-variant-numeric:tabular-nums;min-width:18px}
.toc li a:hover{background:var(--sheet-sunk);color:var(--ink)}
.toc li a.activ{background:var(--approve-wash);color:var(--approve-ink)}
.toc li a.activ .n{color:var(--approve)}
.toc .sus{display:block;margin:12px 6px 0;padding-top:12px;border-top:1px solid var(--rule-soft);font-size:12px;color:var(--ink-3);text-decoration:none}
.toc .sus:hover{color:var(--approve-ink)}
main{min-width:0}
.sheet{background:var(--sheet);box-shadow:var(--ring);border-radius:var(--radius-m);padding:40px 48px 48px;max-width:880px}
h1{font-size:30px;line-height:1.2;font-weight:600;letter-spacing:-.02em;margin:0 0 12px}
h2{font-size:21px;line-height:1.3;font-weight:600;letter-spacing:-.01em;margin:44px 0 12px;padding-top:24px;border-top:1px solid var(--rule)}
h2:first-of-type{border-top:0;padding-top:0}
h3{font-size:16px;font-weight:600;margin:28px 0 8px}
h1+p{color:var(--ink-2);font-size:16px}
p{margin:0 0 14px}
strong{font-weight:600}
ul,ol{margin:0 0 16px;padding-left:24px}
li{margin:4px 0}
li::marker{color:var(--ink-3)}
hr{border:0;border-top:1px solid var(--rule);margin:32px 0}
code{font-family:ui-monospace,'Cascadia Mono','Cascadia Code',Consolas,'SFMono-Regular',Menlo,monospace;font-size:.88em;
  background:var(--sheet-sunk);box-shadow:inset 0 0 0 1px var(--rule-soft);padding:1px 5px;border-radius:4px;color:var(--ink)}
.code{position:relative;margin:0 0 16px}
.code pre{margin:0;background:#1c2622;color:#e6ece8;border-radius:var(--radius-m);padding:14px 16px;overflow:auto;font-size:13.5px;line-height:1.55}
.code pre code{background:none;box-shadow:none;padding:0;color:inherit;font-size:inherit}
.code .lang{position:absolute;top:6px;right:10px;font-size:10px;letter-spacing:.06em;text-transform:uppercase;color:#7a867f}
.table-wrap{overflow-x:auto;margin:0 0 18px;border-radius:var(--radius-m);box-shadow:var(--ring)}
table{border-collapse:collapse;width:100%;font-size:14px;background:var(--sheet)}
th{text-align:left;font-size:11px;font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:var(--ink-3);
  padding:10px 14px;border-bottom:1px solid var(--rule);background:#fbfbf8;white-space:nowrap}
td{padding:10px 14px;border-bottom:1px solid var(--rule-soft);vertical-align:top}
tbody tr:last-child td{border-bottom:0}
tbody tr:hover td{background:#fafaf7}
.fig{margin:8px 0 22px}
.fig img{display:block;max-width:100%;height:auto;border-radius:var(--radius-m);box-shadow:var(--ring),0 6px 20px -12px rgba(28,38,34,.25);cursor:zoom-in;background:var(--sheet)}
.fig figcaption{font-size:12.5px;color:var(--ink-3);margin-top:8px}
.fig.lipsa .ph{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;text-align:center;
  min-height:200px;padding:24px;border-radius:var(--radius-m);background:repeating-linear-gradient(135deg,#fbf6ea 0 12px,#f8f0dd 12px 24px);
  box-shadow:inset 0 0 0 1px rgba(178,107,0,.35);color:var(--review)}
.fig.lipsa strong{color:var(--ink);font-size:15px}
.fig.lipsa span{font-size:13px}
.fig.lipsa code{font-size:12px;background:rgba(255,255,255,.7)}
.zoom{position:fixed;inset:0;background:rgba(28,38,34,.82);display:none;align-items:center;justify-content:center;padding:24px;z-index:10;cursor:zoom-out}
.zoom.deschis{display:flex}
.zoom img{max-width:100%;max-height:100%;border-radius:var(--radius-m);box-shadow:0 20px 60px rgba(0,0,0,.4)}
.footer{margin-top:40px;padding-top:16px;border-top:1px solid var(--rule);font-size:12.5px;color:var(--ink-3);display:flex;justify-content:space-between;gap:12px}
.footer a{color:var(--ink-3)}
@media (max-width:900px){
  .layout{grid-template-columns:1fr;padding:16px}
  .toc{position:static;max-height:none}
  .sheet{padding:28px 22px}
}
@media print{
  body{background:#fff;font-size:11pt}
  .toc,.zoom,.footer a.sus{display:none!important}
  .layout{display:block;padding:0;max-width:none}
  .sheet{box-shadow:none;padding:0;max-width:none}
  h2{break-after:avoid}
  .fig,.table-wrap,.code,tr{break-inside:avoid}
  .code pre{background:#f0f1ec;color:#1c2622;box-shadow:inset 0 0 0 1px rgba(28,38,34,.15)}
  a{color:inherit;text-decoration:none}
}
"""

JS = r"""
(function(){
  var leg=[].slice.call(document.querySelectorAll('.toc li a'));
  var tinte=leg.map(function(a){return document.getElementById(a.getAttribute('href').slice(1));});
  function actualizeaza(){
    var y=window.scrollY+80,k=-1;
    tinte.forEach(function(t,i){if(t&&t.offsetTop<=y)k=i;});
    leg.forEach(function(a,i){a.classList.toggle('activ',i===k);});
  }
  window.addEventListener('scroll',actualizeaza,{passive:true});actualizeaza();
  var z=document.createElement('div');z.className='zoom';z.innerHTML='<img alt="">';document.body.appendChild(z);
  document.querySelectorAll('.fig img').forEach(function(im){
    im.addEventListener('click',function(){z.firstChild.src=im.src;z.firstChild.alt=im.alt;z.classList.add('deschis');});
  });
  z.addEventListener('click',function(){z.classList.remove('deschis');});
  document.addEventListener('keydown',function(e){if(e.key==='Escape')z.classList.remove('deschis');});
})();
"""


def pagina(corp: str, titluri: list[tuple[str, str]], h1: str) -> str:
    elemente = []
    for ident, text in titluri:
        if ident == "cuprins":
            continue
        m = re.match(r"^(\d+)\.\s+(.*)$", text)
        n, eticheta = (m.group(1), m.group(2)) if m else ("", text)
        elemente.append(f'<li><a href="#{ident}"><span class="n">{html.escape(n)}</span>'
                        f"<span>{inline(eticheta)}</span></a></li>")
    nume = h1.split("–")[-1].strip() if "–" in h1 else "Credit Risk Studio"
    return f"""<!DOCTYPE html>
<html lang="ro">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(TITLU)}</title>
<style>
{font_face()}
{CSS}
</style>
</head>
<body id="sus">
<div class="layout">
<nav class="toc" aria-label="Cuprins">
<p class="brand">{html.escape(nume)}</p>
<p class="brand-sub">Ghid de utilizare</p>
<p class="eyebrow">Cuprins</p>
<ol>
{chr(10).join(elemente)}
</ol>
<a class="sus" href="#sus">&uarr; Inapoi sus</a>
</nav>
<main>
<article class="sheet">
{corp}
<div class="footer"><span>Generat din docs/GHID_UTILIZARE.md</span><a class="sus" href="#sus">&uarr; Inapoi sus</a></div>
</article>
</main>
</div>
<script>{JS}</script>
</body>
</html>
"""


def main() -> int:
    if not SURSA.is_file():
        print(f"Eroare: nu gasesc {SURSA}", file=sys.stderr)
        return 1
    md = SURSA.read_text(encoding="utf-8")
    corp, titluri, h1 = converteste(md)
    corp = leaga_cuprins(corp, titluri)
    IESIRE.write_text(pagina(corp, titluri, h1), encoding="utf-8", newline="\n")
    marime = IESIRE.stat().st_size
    print(f"Scris: {IESIRE}")
    print(f"Marime: {marime:,} octeti ({marime / 1024:.1f} KB)")
    print(f"Imagini incorporate: {statistici['incorporate']}, lipsa: {statistici['lipsa']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
