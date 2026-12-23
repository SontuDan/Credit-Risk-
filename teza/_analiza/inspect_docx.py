from __future__ import annotations

import json
import re
import sys
import zipfile
from collections import Counter
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from lxml import etree

SRC = Path(r"C:\Users\sontu\OneDrive\Desktop\Master\teza\Capitolul_I_teza.docx")
OUT = Path(r"C:\Users\sontu\OneDrive\Desktop\Master\teza\_analiza")
OUT.mkdir(exist_ok=True)

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W}
def q(tag: str) -> str:
    return f"{{{W}}}{tag}"

def visible_text(el):
    parts = []
    for node in el.iter():
        if node.tag == q("t"):
            parts.append(node.text or "")
        elif node.tag == q("tab"):
            parts.append("\t")
        elif node.tag == q("br") or node.tag == q("cr"):
            parts.append("\n")
        elif node.tag == q("noBreakHyphen"):
            parts.append("\u2011")
        elif node.tag == q("softHyphen"):
            parts.append("\u00ad")
    return "".join(parts)

with zipfile.ZipFile(SRC) as z:
    names = z.namelist()
    info = {name: z.getinfo(name).file_size for name in names}
    xml = {name: z.read(name) for name in names if name.endswith(".xml") or name.endswith(".rels")}

report = []
report.append("=== ZIP CONTENTS ===")
for name in names:
    report.append(f"{name}\t{info[name]}")

doc = Document(SRC)
cp = doc.core_properties
report.append("\n=== CORE PROPERTIES ===")
for attr in ["author", "category", "comments", "content_status", "created", "identifier", "keywords", "language", "last_modified_by", "last_printed", "modified", "revision", "subject", "title", "version"]:
    report.append(f"{attr}: {getattr(cp, attr)!r}")

report.append("\n=== APP PROPERTIES ===")
if "docProps/app.xml" in xml:
    root = etree.fromstring(xml["docProps/app.xml"])
    for child in root:
        report.append(f"{etree.QName(child).localname}: {child.text!r}")

report.append("\n=== CUSTOM PROPERTIES ===")
if "docProps/custom.xml" in xml:
    root = etree.fromstring(xml["docProps/custom.xml"])
    for child in root:
        report.append(etree.tostring(child, encoding="unicode"))

report.append("\n=== SETTINGS ===")
if "word/settings.xml" in xml:
    root = etree.fromstring(xml["word/settings.xml"])
    for child in root:
        ln = etree.QName(child).localname
        if ln in {"trackRevisions", "documentProtection", "proofState", "doNotTrackMoves", "doNotTrackFormatting", "defaultTabStop", "characterSpacingControl", "documentType", "revisionView", "autoHyphenation", "evenAndOddHeaders", "mirrorMargins"}:
            report.append(f"{ln}: {dict(child.attrib)} text={child.text!r}")
    report.append("settings children: " + ", ".join(etree.QName(c).localname for c in root))

report.append("\n=== STYLES USED ===")
# Count paragraph styles in main document body
style_counts = Counter()
for p in doc.element.body.iter(q("p")):
    ps = p.find("./w:pPr/w:pStyle", NS)
    style_counts[ps.get(q("val")) if ps is not None else "(default)"] += 1
report.append(str(style_counts))

# Style definitions
report.append("\n=== STYLE DEFINITIONS ===")
for st in doc.styles:
    el = st.element
    name = st.name
    sid = el.get(q("styleId"))
    typ = el.get(q("type"))
    if typ == "paragraph":
        ppr = el.find(q("pPr"))
        outline = None
        if ppr is not None:
            ol = ppr.find(q("outlineLvl"))
            if ol is not None:
                outline = ol.get(q("val"))
        report.append(f"{sid} | {name} | outline={outline}")

# Document-wide XML stats
docxml = etree.fromstring(xml["word/document.xml"])
body = docxml.find(q("body"))
report.append("\n=== DOCUMENT XML STATS ===")
for tag in ["p", "tbl", "tr", "tc", "sdt", "ins", "del", "moveFrom", "moveTo", "commentRangeStart", "commentRangeEnd", "commentReference", "hyperlink", "bookmarkStart", "bookmarkEnd", "fldSimple", "instrText", "proofErr", "lastRenderedPageBreak", "drawing", "pict", "object", "sym", "footnoteReference", "endnoteReference", "tab", "br", "noBreakHyphen", "softHyphen", "smartTag", "sdtContent"]:
    report.append(f"w:{tag}: {len(docxml.findall('.//' + q(tag)))}")
# attributes named rsid etc.
attr_counts = Counter()
for el in docxml.iter():
    for a in el.attrib:
        if "rsid" in a.lower():
            attr_counts[etree.QName(a).localname] += 1
report.append("rsid attrs: " + str(attr_counts))
# all unique attributes on w:p
report.append("pPr children: " + str(Counter(etree.QName(c).localname for c in docxml.iter(q("pPr")) for c in c)))

# comments
report.append("\n=== COMMENTS ===")
if "word/comments.xml" in xml:
    root = etree.fromstring(xml["word/comments.xml"])
    for c in root.findall(q("comment")):
        report.append(f"id={c.get(q('id'))} author={c.get(q('author'))} initials={c.get(q('initials'))} date={c.get(q('date'))}: {visible_text(c)!r}")
else:
    report.append("(none)")

# people
if "word/people.xml" in xml:
    root = etree.fromstring(xml["word/people.xml"])
    report.append("\n=== PEOPLE ===")
    for p in root:
        report.append(etree.tostring(p, encoding="unicode"))

# headers and footers
report.append("\n=== HEADERS / FOOTERS ===")
for name in sorted(n for n in xml if re.match(r"word/(header|footer)\d*\.xml", n)):
    root = etree.fromstring(xml[name])
    report.append(f"-- {name} --")
    for p in root.iter(q("p")):
        txt = visible_text(p)
        if txt.strip():
            report.append(txt)

# footnotes / endnotes
for kind in ["footnotes", "endnotes"]:
    name = f"word/{kind}.xml"
    if name in xml:
        report.append(f"\n=== {kind.upper()} ===")
        root = etree.fromstring(xml[name])
        for note in root:
            txt = visible_text(note)
            if txt.strip():
                report.append(f"{etree.QName(note).localname} {dict(note.attrib)}: {txt!r}")

# Body block listing and paragraph details
report.append("\n=== BODY BLOCKS ===")
blocks = []
p_idx = 0
tbl_idx = 0

def describe_ppr(p):
    ppr = p.find(q("pPr"))
    if ppr is None:
        return ""
    bits = []
    for c in ppr:
        ln = etree.QName(c).localname
        if ln == "rPr":
            continue
        if ln == "numPr":
            ilvl = c.find(q("ilvl")); num = c.find(q("numId"))
            bits.append(f"numPr(ilvl={ilvl.get(q('val')) if ilvl is not None else None},numId={num.get(q('val')) if num is not None else None})")
        elif ln == "pStyle":
            bits.append(f"pStyle={c.get(q('val'))}")
        elif ln == "sectPr":
            bits.append("sectPr")
        elif ln in {"jc", "ind", "spacing", "keepNext", "keepLines", "pageBreakBefore", "widowControl", "contextualSpacing", "rPr", "tabs", "borders", "shd", "framePr", "snapToGrid", "suppressLineNumbers", "autoSpaceDE", "autoSpaceDN", "kinsoku", "wordWrap", "overflowPunct", "topLinePunct", "textDirection", "textAlignment", "outlineLvl", "divId", "cnfStyle"}:
            bits.append(f"{ln}={dict(c.attrib)}")
        else:
            bits.append(ln)
    return "; ".join(bits)

def run_desc(r):
    rpr = r.find(q("rPr"))
    fmt = []
    if rpr is not None:
        for c in rpr:
            ln = etree.QName(c).localname
            if ln in {"rFonts", "sz", "szCs", "b", "i", "u", "caps", "smallCaps", "strike", "dstrike", "vertAlign", "color", "highlight", "shd", "lang", "noProof", "rtl", "em"}:
                v = c.get(q("val")) or ""
                if ln == "rFonts":
                    v = c.get(q("ascii")) or c.get(q("hAnsi")) or c.get(q("cs")) or ""
                fmt.append(f"{ln}={v}" if v else ln)
            elif ln == "rStyle":
                fmt.append(f"rStyle={c.get(q('val'))}")
            elif ln == "lang":
                fmt.append(f"lang={c.get(q('val'))}")
            else:
                fmt.append(ln)
    txt = visible_text(r)
    special = [etree.QName(c).localname for c in r if etree.QName(c).localname != "t"]
    return f"[{','.join(fmt)}]{txt!r}" + (f" special={special}" if special else "")

def p_desc(p):
    txt = visible_text(p)
    style = p.find("./w:pPr/w:pStyle", NS)
    style_val = style.get(q("val")) if style is not None else "(default)"
    extras = []
    for tag in ["commentRangeStart", "commentRangeEnd", "commentReference", "footnoteReference", "endnoteReference", "bookmarkStart", "bookmarkEnd", "fldSimple", "instrText", "ins", "del"]:
        if p.findall(".//" + q(tag)):
            extras.append(f"{tag}:{len(p.findall('.//' + q(tag)))}")
    if p.findall(".//" + q("hyperlink")):
        extras.append(f"hyperlink:{len(p.findall('.//' + q('hyperlink')))}")
    runs = p.findall("./w:r", NS)
    return txt, style_val, extras, runs

for child in body:
    ln = etree.QName(child).localname
    if ln == "p":
        txt, style, extras, runs = p_desc(child)
        blocks.append({"kind": "p", "index": p_idx, "style": style, "text": txt, "extras": extras, "runs": [run_desc(r) for r in runs], "ppr": describe_ppr(child)})
        p_idx += 1
    elif ln == "tbl":
        rows = []
        for tr in child.findall("./w:tr", NS):
            cells = []
            for tc in tr.findall("./w:tc", NS):
                cell_paras = []
                for p in tc.findall("./w:p", NS):
                    txt, style, extras, runs = p_desc(p)
                    cell_paras.append({"text": txt, "style": style, "runs": [run_desc(r) for r in runs], "extras": extras})
                cells.append(cell_paras)
            rows.append(cells)
        blocks.append({"kind": "tbl", "index": tbl_idx, "rows": rows})
        tbl_idx += 1
    elif ln == "sdt":
        blocks.append({"kind": "sdt", "text": visible_text(child)})
    elif ln == "sectPr":
        blocks.append({"kind": "sectPr"})
    else:
        blocks.append({"kind": ln, "text": visible_text(child)})

(OUT / "blocks.json").write_text(json.dumps(blocks, ensure_ascii=False, indent=2), encoding="utf-8")

for b in blocks:
    if b["kind"] == "p":
        report.append(f"\n[P{b['index']:03d}] style={b['style']} extras={b['extras']} ppr={b['ppr']}")
        report.append(f"TEXT: {b['text']}")
        for j, r in enumerate(b["runs"]):
            report.append(f"  R{j:02d} {r}")
    elif b["kind"] == "tbl":
        report.append(f"\n[TABLE {b['index']}] rows={len(b['rows'])}")
        for ri, row in enumerate(b["rows"]):
            for ci, cell in enumerate(row):
                for pi, para in enumerate(cell):
                    report.append(f"  T{ri}C{ci}P{pi} style={para['style']} extras={para['extras']} TEXT: {para['text']}")
                    for j, r in enumerate(para["runs"]):
                        report.append(f"    R{j:02d} {r}")
    elif b["kind"] == "sdt":
        report.append(f"\n[SDT] {b['text']}")
    elif b["kind"] not in {"sectPr"}:
        report.append(f"\n[{b['kind'].upper()}] {b.get('text','')}")

# sections info
report.append("\n=== SECTIONS ===")
for i, s in enumerate(doc.sections):
    report.append(f"S{i}: start={s.start_type}, page={s.page_width.cm:.1f}x{s.page_height.cm:.1f}cm, margins L/R/T/B={s.left_margin.cm:.1f}/{s.right_margin.cm:.1f}/{s.top_margin.cm:.1f}/{s.bottom_margin.cm:.1f}, header={s.header_distance.cm:.1f}, footer={s.footer_distance.cm:.1f}")
    for kind in ["header", "first_page_header", "even_page_header", "footer", "first_page_footer", "even_page_footer"]:
        hf = getattr(s, kind)
        txt = " | ".join(p.text for p in hf.paragraphs if p.text.strip())
        if txt:
            report.append(f"  {kind}: {txt!r} linked={hf.is_linked_to_previous}")

# Inline shapes/images info
report.append("\n=== DRAWINGS / MEDIA ===")
for name in names:
    if name.startswith("word/media/"):
        report.append(f"{name}\t{info[name]} bytes")
for i, sh in enumerate(doc.inline_shapes):
    report.append(f"inline_shape {i}: type={sh.type}, {sh.width.cm:.2f}x{sh.height.cm:.2f}cm")

# Text stats
all_p_texts = [b["text"] for b in blocks if b["kind"] == "p"]
full_text = "\n".join(all_p_texts)
report.append("\n=== TEXT STATS ===")
word_re = re.compile(r"\b[\w\u0100-\u024F'-]+\b")
report.append(f"body paragraphs={len(all_p_texts)}, tables={tbl_idx}, chars={len(full_text)}, words={len(word_re.findall(full_text))}")
report.append(f"nonempty paragraphs={sum(1 for t in all_p_texts if t.strip())}")
report.append("Heading-like paragraphs:")
for b in blocks:
    if b["kind"] == "p" and b["text"].strip() and b["style"] in {"Heading1", "Heading2", "Heading3", "Title", "Subtitle", "Heading4"}:
        report.append(f"P{b['index']:03d} [{b['style']}]: {b['text']}")

(OUT / "raport.txt").write_text("\n".join(report), encoding="utf-8")
(OUT / "full_text.txt").write_text(full_text, encoding="utf-8")
print(f"Wrote report ({len(report)} lines), blocks, full text to {OUT}")
print(f"Paragraphs: {len(all_p_texts)}, tables: {tbl_idx}, chars: {len(full_text)}")
print("Core:", {k: getattr(cp, k) for k in ["author", "last_modified_by", "created", "modified", "revision", "title", "subject", "comments", "keywords", "category"]})
print("Comments:", len(docxml.findall(".//" + q("commentReference"))))
