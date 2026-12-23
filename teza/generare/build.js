// Construieste Capitolul I in format DOCX dupa regulile ghidului TIMI (sectiunea 3.6.1).
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, HeadingLevel, AlignmentType, Footer, PageNumber,
  Table, TableRow, TableCell, WidthType, BorderStyle, ShadingType, ImageRun, LevelFormat,
  FootnoteReferenceRun, TabStopType, Tab, VerticalAlign,
} = require("docx");

const SRC = require("./surse");
const CONTENT = require("./continut");
const IMG_DIR = process.argv[2];
const OUT = process.argv[3];

const FONT = "Times New Roman";
const TEXT_W = 11906 - 1701 - 850; // A4 minus marginile 30 mm si 15 mm, in DXA
const LINE15 = { line: 360, lineRule: "auto", before: 0, after: 0 };

// ---------------- note de subsol
const footnotes = {};
let fnId = 0;
const seen = new Set();
const cited = new Set();
function makeFootnote(spec) {
  const [key, loc = ""] = spec.split("|");
  const s = SRC[key];
  if (!s) throw new Error("Sursa necunoscuta: " + key);
  cited.add(key);
  let base = seen.has(key) ? s.short : s.full;
  seen.add(key);
  const L = loc.trim();
  const dup = L && base.includes(L);
  if (!/cit\.$/.test(base)) base = base.replace(/\.\s*$/, "");
  const text = L && !dup ? `${base}${/cit\.$/.test(base) ? ',' : ','} ${L}.` : (/\.$/.test(base) ? base : `${base}.`);
  fnId += 1;
  footnotes[fnId] = {
    children: [new Paragraph({
      alignment: AlignmentType.LEFT,
      spacing: { line: 240, before: 0, after: 0 },
      children: [new TextRun({ font: FONT, size: 20, text: " " }), ...runs(text, { size: 20 }, false)],
    })],
  };
  return new FootnoteReferenceRun(fnId);
}

// ---------------- marcaje inline
const TOKEN = /(\{\{[^}]+\}\}|\*\*[^*]+\*\*|_[^_\s][^_]*_|~[^~]+~|\^[^^]+\^)/;
function runs(text, base = {}, allowFn = true) {
  const out = [];
  for (const part of text.split(TOKEN)) {
    if (!part) continue;
    const o = { font: FONT, ...base };
    if (part.startsWith("{{") && allowFn) { out.push(makeFootnote(part.slice(2, -2))); continue; }
    if (part.startsWith("**")) out.push(new TextRun({ ...o, text: part.slice(2, -2), bold: true }));
    else if (part.startsWith("_") && part.endsWith("_") && part.length > 2) out.push(new TextRun({ ...o, text: part.slice(1, -1), italics: true }));
    else if (part.startsWith("~") && part.length > 2) out.push(new TextRun({ ...o, text: part.slice(1, -1), subScript: true }));
    else if (part.startsWith("^") && part.length > 2) out.push(new TextRun({ ...o, text: part.slice(1, -1), superScript: true }));
    else out.push(new TextRun({ ...o, text: part }));
  }
  return out;
}

// ---------------- blocuri
const body = (text) => new Paragraph({
  alignment: AlignmentType.JUSTIFIED, spacing: LINE15, indent: { firstLine: 709 }, children: runs(text),
});

function heading(level, text) {
  const map = { 1: HeadingLevel.HEADING_1, 2: HeadingLevel.HEADING_2, 3: HeadingLevel.HEADING_3 };
  return new Paragraph({ heading: map[level], children: runs(text, {}, false) });
}

function formula(expr, num) {
  return new Paragraph({
    spacing: { line: 360, lineRule: "auto", before: 120, after: 120 },
    tabStops: [{ type: TabStopType.CENTER, position: Math.round(TEXT_W / 2) }, { type: TabStopType.RIGHT, position: TEXT_W }],
    keepNext: true,
    children: [new TextRun({ font: FONT, children: [new Tab()] }), ...runs(expr, { italics: true }, false),
      new TextRun({ font: FONT, children: [new Tab(), num] })],
  });
}

const unde = (text) => new Paragraph({
  alignment: AlignmentType.JUSTIFIED, spacing: { ...LINE15, after: 120 }, children: runs(text),
});

function bullets(items) {
  return items.map((t) => new Paragraph({
    alignment: AlignmentType.JUSTIFIED, spacing: LINE15, numbering: { reference: "liniuta", level: 0 }, children: runs(t),
  }));
}

const border = { style: BorderStyle.SINGLE, size: 4, color: "000000" };
const borders = { top: border, bottom: border, left: border, right: border };
function cell(text, w, header) {
  return new TableCell({
    width: { size: w, type: WidthType.DXA }, borders, verticalAlign: VerticalAlign.CENTER,
    shading: header ? { fill: "E7E7E7", type: ShadingType.CLEAR, color: "auto" } : undefined,
    margins: { top: 40, bottom: 40, left: 80, right: 80 },
    children: [new Paragraph({
      alignment: header ? AlignmentType.CENTER : AlignmentType.LEFT, spacing: { line: 240, before: 0, after: 0 },
      children: runs(text, { size: 20, bold: !!header }, false),
    })],
  });
}

function table(t) {
  const total = t.widths.reduce((a, b) => a + b, 0);
  const widths = t.widths.map((w) => Math.round((w * TEXT_W) / total));
  widths[widths.length - 1] += TEXT_W - widths.reduce((a, b) => a + b, 0);
  return [
    new Paragraph({ alignment: AlignmentType.RIGHT, spacing: { line: 360, lineRule: "auto", before: 120, after: 0 }, keepNext: true,
      children: [new TextRun({ font: FONT, text: `Tabelul ${t.n}`, italics: true })] }),
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { line: 360, lineRule: "auto", before: 0, after: 60 }, keepNext: true,
      children: [new TextRun({ font: FONT, text: t.title, bold: true })] }),
    new Table({
      width: { size: TEXT_W, type: WidthType.DXA }, columnWidths: widths,
      rows: [
        new TableRow({ tableHeader: true, children: t.header.map((h, i) => cell(h, widths[i], true)) }),
        ...t.rows.map((r) => new TableRow({ cantSplit: true, children: r.map((c, i) => cell(c, widths[i], false)) })),
      ],
    }),
    new Paragraph({ alignment: AlignmentType.JUSTIFIED, spacing: { line: 240, before: 60, after: 200 },
      children: runs("Sursa: " + t.source, { size: 20 }) }),
  ];
}

function pngSize(file) {
  const b = fs.readFileSync(file);
  return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) };
}
function figure(f) {
  const file = path.join(IMG_DIR, f.file);
  const { w, h } = pngSize(file);
  const wpx = Math.round((f.widthCm / 2.54) * 96);
  const hpx = Math.round((wpx * h) / w);
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 120, after: 60 }, keepNext: true,
      children: [new ImageRun({ type: "png", data: fs.readFileSync(file), transformation: { width: wpx, height: hpx },
        altText: { title: `Figura ${f.n}`, description: f.title, name: `fig${f.n}` } })] }),
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { line: 360, lineRule: "auto", before: 0, after: 0 }, keepNext: true,
      children: [new TextRun({ font: FONT, text: `Figura ${f.n}. ${f.title}`, bold: true })] }),
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { line: 240, before: 0, after: 200 },
      children: runs("Sursa: " + f.source, { size: 20 }) }),
  ];
}

// ---------------- asamblare
const children = [];
for (const [type, a, b] of CONTENT) {
  if (type === "h1") children.push(heading(1, a));
  else if (type === "h2") children.push(heading(2, a));
  else if (type === "h3") children.push(a.startsWith("Concluzii") ? heading(2, a) : heading(3, a));
  else if (type === "p") children.push(body(a));
  else if (type === "f") children.push(formula(a, b));
  else if (type === "unde") children.push(unde(a));
  else if (type === "ul") children.push(...bullets(a));
  else if (type === "tab") children.push(...table(a));
  else if (type === "fig") children.push(...figure(a));
  else throw new Error("Bloc necunoscut: " + type);
}

const bib = [];
// lista surselor capitolului (SM ISO 690:2012, ordine alfabetica), document separat
bib.push(new Paragraph({ heading: HeadingLevel.HEADING_2,
  children: [new TextRun({ font: FONT, text: "Lista surselor bibliografice ale capitolului I" })] }));
const keys = [...cited].sort((x, y) => SRC[x].sort.localeCompare(SRC[y].sort, "ro"));
for (const k of keys) {
  bib.push(new Paragraph({
    alignment: AlignmentType.LEFT, spacing: { line: 360, lineRule: "auto", before: 0, after: 60 },
    numbering: { reference: "biblio", level: 0 }, children: runs(SRC[k].full, {}, false),
  }));
}

const makeDoc = (title, kids, notes) => new Document({
  creator: "Autorul tezei",
  title,
  styles: {
    default: { document: { run: { font: FONT, size: 24 }, paragraph: { spacing: LINE15 } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 32, bold: true, allCaps: true },
        paragraph: { alignment: AlignmentType.CENTER, spacing: { before: 0, after: 360, line: 360 }, keepNext: true, pageBreakBefore: true, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 28, bold: true },
        paragraph: { alignment: AlignmentType.CENTER, spacing: { before: 360, after: 240, line: 360 }, keepNext: true, outlineLevel: 1 } },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 24, bold: true },
        paragraph: { alignment: AlignmentType.JUSTIFIED, indent: { firstLine: 709 }, spacing: { before: 240, after: 120, line: 360 }, keepNext: true, outlineLevel: 2 } },
      { id: "FootnoteText", name: "footnote text", basedOn: "Normal", run: { font: FONT, size: 20 }, paragraph: { spacing: { line: 240, before: 0, after: 0 } } },
    ],
  },
  numbering: {
    config: [
      { reference: "liniuta", levels: [{ level: 0, format: LevelFormat.BULLET, text: "–", alignment: AlignmentType.LEFT,
        style: { paragraph: { indent: { left: 993, hanging: 284 } }, run: { font: FONT } } }] },
      { reference: "biblio", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT,
        style: { paragraph: { indent: { left: 567, hanging: 567 } }, run: { font: FONT } } }] },
    ],
  },
  footnotes: notes,
  sections: [{
    properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1417, bottom: 1417, left: 1701, right: 850, footer: 567 } } },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.RIGHT,
      children: [new TextRun({ font: FONT, size: 24, children: [PageNumber.CURRENT] })] })] }) },
    children: kids,
  }],
});
const doc = makeDoc("Capitolul I – Fundamente teoretice și analiza soluțiilor de evaluare a riscului de credit", children, footnotes);
const bibDoc = makeDoc("Lista surselor bibliografice ale capitolului I", bib, {});
const BIB_OUT = path.join(path.dirname(OUT), "Lista_surselor_capitolul_I.docx");

Packer.toBuffer(bibDoc).then((bb) => fs.writeFileSync(BIB_OUT, bb));
Packer.toBuffer(doc).then((buf) => {
  fs.writeFileSync(OUT, buf);
  console.log(`scris ${OUT}: ${fnId} note de subsol, ${keys.length} surse in bibliografie`);
  const unused = Object.keys(SRC).filter((k) => !cited.has(k));
  if (unused.length) console.log("surse necitate:", unused.join(", "));
});
