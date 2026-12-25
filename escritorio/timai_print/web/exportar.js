"use strict";
// Sacar cosas de Timai: copiar con formato, PDF, Word, Excel, texto y compartir. Todo se arma acá, sin mandar nada a ningún lado.

// ------------------------------------------------------------------ zip sin comprimir: es lo que son por dentro Word y Excel
const TABLA_CRC = Array.from({ length: 256 }, (_, n) => { for (let k = 0; k < 8; k++) n = n & 1 ? 0xedb88320 ^ (n >>> 1) : n >>> 1; return n >>> 0; });
function empaquetar(archivos, tipo) {   // {ruta: texto o bytes} → Blob
  const cod = new TextEncoder(), partes = [], indice = [], n = Object.keys(archivos).length;
  let lugar = 0;
  const num = (...xs) => { const b = new Uint8Array(xs.reduce((s, [, t]) => s + t, 0)), v = new DataView(b.buffer); let i = 0; for (const [x, t] of xs) { t === 2 ? v.setUint16(i, x, true) : v.setUint32(i, x, true); i += t; } return b; };
  for (const [ruta, contenido] of Object.entries(archivos)) {
    const nombre = cod.encode(ruta), datos = typeof contenido === "string" ? cod.encode(contenido) : contenido;
    let c = ~0;
    for (const x of datos) c = TABLA_CRC[(c ^ x) & 255] ^ (c >>> 8);
    const comun = [[20, 2], [0x0800, 2], [0, 2], [0, 2], [0x5a21, 2], [~c >>> 0, 4], [datos.length, 4], [datos.length, 4], [nombre.length, 2], [0, 2]];
    const cab = num([0x04034b50, 4], ...comun);
    indice.push(num([0x02014b50, 4], [20, 2], ...comun, [0, 2], [0, 2], [0, 2], [0, 4], [lugar, 4]), nombre);
    partes.push(cab, nombre, datos);
    lugar += cab.length + nombre.length + datos.length;
  }
  const largo = indice.reduce((s, b) => s + b.length, 0);
  return new Blob([...partes, ...indice, num([0x06054b50, 4], [0, 2], [0, 2], [n, 2], [n, 2], [largo, 4], [lugar, 4], [0, 2])], { type: tipo });
}
const xml = (t) => String(t).replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f\ufffe\uffff]/g, "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const XML = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n', PARTES = "http://schemas.openxmlformats.org/package/2006", OFICINA = "http://schemas.openxmlformats.org/officeDocument/2006/relationships";
const relaciones = (lista) => `${XML}<Relationships xmlns="${PARTES}/relationships">${lista.map(([id, tipo, destino, afuera]) => `<Relationship Id="${id}" Type="${OFICINA}/${tipo}" Target="${xml(destino)}"${afuera ? ' TargetMode="External"' : ""}/>`).join("")}</Relationships>`;
const tiposDe = (extra, partes) => `${XML}<Types xmlns="${PARTES}/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>${extra}${partes.map(([ruta, t]) => `<Override PartName="${ruta}" ContentType="application/vnd.openxmlformats-officedocument.${t}+xml"/>`).join("")}</Types>`;
const nombreArchivo = (t) => (t || "Timai").replace(/[\\/:*?"<>|\n\r]+/g, " ").replace(/\s+/g, " ").trim().replace(/\.+$/, "").slice(0, 70) || "Timai";

// ------------------------------------------------------------------ Excel
const numeroDe = (t) => {   // «1.234,5», «$ 1,234.50», «12 %» → número
  const m = t.replace(/\u2212/g, "-").match(/^(-?)\s*(?:US\$|U\$S|\$U|\$|€|£)?\s*(-?[\d.,]*\d)\s*(%)?$/);
  if (!m || (/^0\d/.test(m[2]) && !/[.,]/.test(m[2]))) return null;   // 099… es un teléfono o un código
  let n = m[2];
  if (/,\d{1,2}$|^\d+,\d+$/.test(n) && !/,\d{3}(,|\.|$)/.test(n)) n = n.replace(/\./g, "").replace(",", ".");
  else if (/^-?\d{1,3}(\.\d{3})+$/.test(n)) n = n.replace(/\./g, "");
  else n = n.replace(/,/g, "");
  n = Number(m[1] + n);
  return Number.isFinite(n) ? (m[3] ? n / 100 : n) : null;
};
const columna = (i) => (i > 25 ? columna(Math.floor(i / 26) - 1) : "") + String.fromCharCode(65 + (i % 26));
function libroExcel(filas) {
  const anchos = filas.reduce((a, f) => { f.forEach((c, i) => (a[i] = Math.min(60, Math.max(a[i] || 8, c.length + 3)))); return a; }, []);
  const celda = (t, f, c) => {
    const n = f ? numeroDe(t) : null, r = `${columna(c)}${f + 1}`;
    return n != null ? `<c r="${r}"${/%$/.test(t) ? ' s="2"' : ""}><v>${n}</v></c>` : t ? `<c r="${r}" t="inlineStr"${f ? ' s="3"' : ' s="1"'}><is><t xml:space="preserve">${xml(t)}</t></is></c>` : "";
  };
  const HOJA = "http://schemas.openxmlformats.org/spreadsheetml/2006/main";
  return empaquetar({
    "[Content_Types].xml": tiposDe("", [["/xl/workbook.xml", "spreadsheetml.sheet.main"], ["/xl/worksheets/sheet1.xml", "spreadsheetml.worksheet"], ["/xl/styles.xml", "spreadsheetml.styles"]]),
    "_rels/.rels": relaciones([["r1", "officeDocument", "xl/workbook.xml"]]),
    "xl/workbook.xml": `${XML}<workbook xmlns="${HOJA}" xmlns:r="${OFICINA}"><sheets><sheet name="Timai" sheetId="1" r:id="r1"/></sheets></workbook>`,
    "xl/_rels/workbook.xml.rels": relaciones([["r1", "worksheet", "worksheets/sheet1.xml"], ["r2", "styles", "styles.xml"]]),
    "xl/styles.xml": `${XML}<styleSheet xmlns="${HOJA}"><fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts><fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FFD8EFEB"/></patternFill></fill></fills><borders count="1"><border/></borders><cellStyleXfs count="1"><xf/></cellStyleXfs><cellXfs count="4"><xf/><xf fontId="1" fillId="2" applyFont="1" applyFill="1"/><xf numFmtId="10" applyNumberFormat="1"/><xf applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf></cellXfs></styleSheet>`,
    "xl/worksheets/sheet1.xml": `${XML}<worksheet xmlns="${HOJA}"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>${anchos.map((w, i) => `<col min="${i + 1}" max="${i + 1}" width="${w}" customWidth="1"/>`).join("")}</cols><sheetData>${filas.map((f, i) => `<row r="${i + 1}">${f.map((t, c) => celda(t, i, c)).join("")}</row>`).join("")}</sheetData></worksheet>`,
  }, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet");
}
function bajarExcel(tabla, nombre = "Tabla de Timai") {
  descargar(`${nombreArchivo(nombre)}.xlsx`, libroExcel([...tabla.rows].map((f) => [...f.cells].map((c) => { if (!$("math", c)) return c.innerText.trim(); const x = c.cloneNode(true); $$("math", x).forEach((y) => y.replaceWith(y.dataset.plano || y.textContent)); return x.textContent.trim(); }))));
  aviso("Listo, quedó en Descargas.", "ok");
}

// ------------------------------------------------------------------ preparar lo que se saca
// Copia de los nodos, sin botones ni controles. Los gráficos pasan a imagen; las páginas quedan nombradas.
async function paraSacar(nodos, conFotos = true) {
  const caja = el("div"), fotos = new Map();
  for (const n of nodos) {
    const c = n.cloneNode(true), dibujos = $$("svg:not(.ico, .mapa-hilos)", n), copias = $$("svg:not(.ico, .mapa-hilos)", c);
    for (let i = 0; i < dibujos.length; i++) { const f = conFotos && dibujos[i].isConnected && await fotoSVG(dibujos[i]).catch(() => null); if (f) { copias[i].replaceWith(f); fotos.set(f, true); } }
    $$(".ficha-pagina", c).forEach((x) => x.replaceWith(el("p", {}, el("em", { textContent: `[${$("b", x)?.textContent || "Página"}: se ve en Timai]` }))));
    $$("button.quiz-op", c).forEach((x) => x.replaceWith(el("p", { textContent: x.innerText.replace(/\n/, ") ") })));
    $$("button, figcaption, .tabla-pie, .leyenda i, .globo, .quiz-avance, .mapa-hilos, .carta-pie, svg.ico", c).forEach((x) => x.remove());
    $$("[hidden]", c).forEach((x) => (x.classList.contains("tabla") && !$("img", x.parentElement) ? (x.hidden = false) : x.remove()));   // la tabla de un gráfico va solo si no salió la foto
    caja.append(c);
  }
  return caja;
}
// Un SVG de la ventana como PNG, con los colores que tiene puestos (sobre blanco).
async function fotoSVG(svg) {
  const r = svg.getBoundingClientRect(), c = svg.cloneNode(true), a = [svg, ...$$("*", svg)], b = [c, ...$$("*", c)];
  if (r.width < 40) return null;
  const tema = document.documentElement.dataset.tema;
  document.documentElement.dataset.tema = "claro";
  a.forEach((x, i) => { const s = getComputedStyle(x); for (const k of ["fill", "stroke", "stroke-width", "stroke-dasharray", "stroke-linecap", "opacity", "font-size", "font-family", "font-weight", "fill-opacity", "visibility"]) b[i].style.setProperty(k, s.getPropertyValue(k)); b[i].style.animation = "none"; });
  document.documentElement.dataset.tema = tema;
  c.setAttribute("xmlns", "http://www.w3.org/2000/svg"); c.setAttribute("width", r.width); c.setAttribute("height", r.height);
  const img = el("img", { src: `data:image/svg+xml;charset=utf-8,${encodeURIComponent(new XMLSerializer().serializeToString(c))}` });
  await img.decode();
  const l = el("canvas", { width: r.width * 2, height: r.height * 2 }), x = l.getContext("2d");
  x.fillStyle = "#fff"; x.fillRect(0, 0, l.width, l.height); x.drawImage(img, 0, 0, l.width, l.height);
  return el("img", { src: l.toDataURL("image/png"), width: r.width, height: r.height });
}

// ------------------------------------------------------------------ Word
async function documentoWord(titulo, nodos) {
  const enlaces = [], fotos = [], listas = [];
  const TITULOS = { H1: 1, H2: 1, H3: 2, H4: 3, H5: 3, H6: 3 }, W = 9360;
  const tramo = (t, f = {}) => (t ? `<w:r><w:rPr>${f.codigo ? '<w:rFonts w:ascii="Consolas" w:hAnsi="Consolas" w:cs="Consolas"/>' : ""}${f.negrita ? "<w:b/>" : ""}${f.cursiva ? "<w:i/>" : ""}${f.tachado ? "<w:strike/>" : ""}${f.enlace ? '<w:color w:val="0F766E"/><w:u w:val="single"/>' : ""}</w:rPr>${t.split("\n").map((x) => `<w:t xml:space="preserve">${xml(x)}</w:t>`).join("<w:br/>")}</w:r>` : "");
  const foto = (n) => {
    const m = n.src.match(/^data:image\/(png|jpeg);base64,(.+)$/);
    if (!m) return "";
    fotos.push([m[1], Uint8Array.from(atob(m[2]), (c) => c.charCodeAt(0))]);
    const id = fotos.length, w = Math.min(620, n.width || 620), h = Math.round(w * ((n.height || 400) / (n.width || 620))), cx = w * 9525, cy = h * 9525;
    return `<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="${cx}" cy="${cy}"/><wp:docPr id="${id}" name="Imagen ${id}"/><a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:nvPicPr><pic:cNvPr id="${id}" name="Imagen ${id}"/><pic:cNvPicPr/></pic:nvPicPr><pic:blipFill><a:blip r:embed="foto${id}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="${cx}" cy="${cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>`;
  };
  const linea = (n, f = {}) => [...n.childNodes].map((h) => {
    if (h.nodeType === 3) return tramo(f.tal ? h.data : h.data.replace(/\s+/g, " "), f);
    if (h.nodeType !== 1) return "";
    const t = h.tagName.toUpperCase();
    if (t === "BR") return "<w:r><w:br/></w:r>";
    if (t === "IMG") return foto(h);
    if (t === "INPUT") return tramo(h.checked ? "☑ " : "☐ ", f);
    if (t === "MATH") return tramo(h.dataset.plano || h.textContent, { ...f, cursiva: true });
    if (t === "A" && /^https?:/.test(h.href)) { enlaces.push(h.href); return `<w:hyperlink r:id="enlace${enlaces.length}">${linea(h, { ...f, enlace: true })}</w:hyperlink>`; }
    return linea(h, { ...f, ...({ STRONG: { negrita: true }, B: { negrita: true }, EM: { cursiva: true }, I: { cursiva: true }, S: { tachado: true }, CODE: { codigo: true } }[t] || {}) });
  }).join("");
  const parrafo = (dentro, estilo = "", mas = "") => `<w:p><w:pPr>${estilo ? `<w:pStyle w:val="${estilo}"/>` : ""}${mas}</w:pPr>${dentro}</w:p>`;
  const BLOQUE = /^(P|H[1-6]|UL|OL|LI|TABLE|PRE|BLOCKQUOTE|HR|DIV|SECTION|ARTICLE|FIGURE|HEADER|DETAILS|SUMMARY)$/;
  const lista = (n, nivel, id) => [...n.children].map((li) => {
    const sub = [...li.children].filter((x) => /^(UL|OL)$/.test(x.tagName)), propio = li.cloneNode(true);
    [...propio.children].filter((x) => /^(UL|OL)$/.test(x.tagName)).forEach((x) => x.remove());
    return parrafo(linea(propio), "Lista", `<w:numPr><w:ilvl w:val="${Math.min(3, nivel)}"/><w:numId w:val="${id}"/></w:numPr>`) + sub.map((s) => lista(s, nivel + 1, nuevaLista(s))).join("");
  }).join("");
  const nuevaLista = (n) => { listas.push([n.tagName === "OL", n.start || 1]); return listas.length; };
  const tabla = (n) => {
    const filas = [...n.rows], cols = Math.max(1, ...filas.map((f) => f.cells.length)), w = Math.floor(W / cols), raya = (l) => `<w:${l} w:val="single" w:sz="4" w:space="0" w:color="C9CEC9"/>`;
    return `<w:tbl><w:tblPr><w:tblW w:w="${W}" w:type="dxa"/><w:tblBorders>${["top", "left", "bottom", "right", "insideH", "insideV"].map(raya).join("")}</w:tblBorders><w:tblCellMar><w:left w:w="100" w:type="dxa"/><w:right w:w="100" w:type="dxa"/></w:tblCellMar></w:tblPr><w:tblGrid>${`<w:gridCol w:w="${w}"/>`.repeat(cols)}</w:tblGrid>${filas.map((f, i) => `<w:tr>${i ? "" : "<w:trPr><w:tblHeader/></w:trPr>"}${Array.from({ length: cols }, (_, c) => { const x = f.cells[c], th = x?.tagName === "TH"; return `<w:tc><w:tcPr><w:tcW w:w="${w}" w:type="dxa"/>${th ? '<w:shd w:val="clear" w:color="auto" w:fill="D8EFEB"/>' : ""}</w:tcPr>${parrafo(x ? linea(x, th ? { negrita: true } : {}) : "", "Celda")}</w:tc>`; }).join("")}</w:tr>`).join("")}</w:tbl>${parrafo("")}`;
  };
  const cuerpo = (n) => {
    let r = "", suelto = [];
    const cerrar = () => { if (suelto.some((x) => x.textContent.trim() || x.tagName === "IMG")) { const c = el("p"); c.append(...suelto.map((x) => x.cloneNode(true))); r += parrafo(linea(c)); } suelto = []; };
    for (const h of n.childNodes) {
      const t = h.nodeType === 1 ? h.tagName.toUpperCase() : "";
      if (!BLOQUE.test(t)) { suelto.push(h); continue; }
      cerrar();
      if (TITULOS[t]) r += parrafo(linea(h), `Titulo${TITULOS[t]}`);
      else if (t === "P" || t === "SUMMARY") r += parrafo(linea(h));
      else if (t === "UL" || t === "OL") r += lista(h, 0, nuevaLista(h));
      else if (t === "TABLE") r += tabla(h);
      else if (t === "PRE") r += parrafo(linea(h, { codigo: true, tal: true }), "Codigo");
      else if (t === "BLOCKQUOTE") r += [...h.children].map((x) => parrafo(linea(x), "Cita")).join("");
      else if (t === "HR") r += parrafo("", "", '<w:pBdr><w:bottom w:val="single" w:sz="6" w:space="1" w:color="C9CEC9"/></w:pBdr>');
      else r += cuerpo(h);
    }
    cerrar();
    return r;
  };
  const dentro = cuerpo(await paraSacar(nodos)), NS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"', tieneTitulo = nodos[0]?.firstElementChild?.textContent.trim() === titulo;
  const estilo = (id, nombre, ppr, rpr) => `<w:style w:type="paragraph" w:styleId="${id}"><w:name w:val="${nombre}"/><w:basedOn w:val="Normal"/><w:qFormat/><w:pPr>${ppr}</w:pPr><w:rPr>${rpr}</w:rPr></w:style>`;
  const nivel = (orden) => [0, 1, 2, 3].map((i) => `<w:lvl w:ilvl="${i}"><w:start w:val="1"/><w:numFmt w:val="${orden ? ["decimal", "lowerLetter", "lowerRoman", "decimal"][i] : "bullet"}"/><w:lvlText w:val="${orden ? `%${i + 1}.` : ["•", "◦", "▪", "•"][i]}"/><w:lvlJc w:val="left"/><w:pPr><w:ind w:left="${(i + 1) * 420}" w:hanging="320"/></w:pPr></w:lvl>`).join("");
  return empaquetar({
    "[Content_Types].xml": tiposDe('<Default Extension="png" ContentType="image/png"/><Default Extension="jpeg" ContentType="image/jpeg"/>', [["/word/document.xml", "wordprocessingml.document.main"], ["/word/styles.xml", "wordprocessingml.styles"], ["/word/numbering.xml", "wordprocessingml.numbering"]]),
    "_rels/.rels": relaciones([["r1", "officeDocument", "word/document.xml"]]),
    "word/_rels/document.xml.rels": relaciones([["r1", "styles", "styles.xml"], ["r2", "numbering", "numbering.xml"], ...enlaces.map((u, i) => [`enlace${i + 1}`, "hyperlink", u, true]), ...fotos.map(([t], i) => [`foto${i + 1}`, "image", `media/foto${i + 1}.${t}`])]),
    "word/document.xml": `${XML}<w:document ${NS} xmlns:r="${OFICINA}" xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"><w:body>${tieneTitulo ? "" : parrafo(tramo(titulo), "Titulo")}${dentro}<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1270" w:right="1270" w:bottom="1270" w:left="1270" w:header="700" w:footer="700" w:gutter="0"/></w:sectPr></w:body></w:document>`,
    "word/styles.xml": `${XML}<w:styles ${NS}><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/><w:sz w:val="22"/><w:lang w:val="es-UY"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="140" w:line="276" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults><w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>${estilo("Titulo", "Title", '<w:spacing w:after="240"/>', '<w:b/><w:sz w:val="44"/>')}${estilo("Titulo1", "heading 1", '<w:keepNext/><w:spacing w:before="320" w:after="120"/><w:outlineLvl w:val="0"/>', '<w:b/><w:color w:val="0F766E"/><w:sz w:val="32"/>')}${estilo("Titulo2", "heading 2", '<w:keepNext/><w:spacing w:before="260" w:after="100"/><w:outlineLvl w:val="1"/>', '<w:b/><w:sz w:val="27"/>')}${estilo("Titulo3", "heading 3", '<w:keepNext/><w:spacing w:before="200" w:after="80"/><w:outlineLvl w:val="2"/>', '<w:b/><w:sz w:val="23"/>')}${estilo("Lista", "List Paragraph", '<w:spacing w:after="60"/>', "")}${estilo("Celda", "Celda", '<w:spacing w:before="40" w:after="40"/>', "")}${estilo("Codigo", "Codigo", '<w:shd w:val="clear" w:color="auto" w:fill="F1F0EA"/><w:spacing w:line="240" w:lineRule="auto"/>', '<w:sz w:val="19"/>')}${estilo("Cita", "Quote", '<w:pBdr><w:left w:val="single" w:sz="18" w:space="10" w:color="0F766E"/></w:pBdr><w:ind w:left="300"/>', '<w:color w:val="5D6368"/>')}</w:styles>`,
    "word/numbering.xml": `${XML}<w:numbering ${NS}><w:abstractNum w:abstractNumId="0"><w:multiLevelType w:val="multilevel"/>${nivel(false)}</w:abstractNum><w:abstractNum w:abstractNumId="1"><w:multiLevelType w:val="multilevel"/>${nivel(true)}</w:abstractNum>${listas.map(([orden, desde], i) => `<w:num w:numId="${i + 1}"><w:abstractNumId w:val="${orden ? 1 : 0}"/>${orden ? `<w:lvlOverride w:ilvl="0"><w:startOverride w:val="${desde}"/></w:lvlOverride>` : ""}</w:num>`).join("")}</w:numbering>`,
    ...Object.fromEntries(fotos.map(([t, b], i) => [`word/media/foto${i + 1}.${t}`, b])),
  }, "application/vnd.openxmlformats-officedocument.wordprocessingml.document");
}

// ------------------------------------------------------------------ PDF: la ventana de imprimir, con «Guardar como PDF»
async function imprimir(titulo, nodos) {
  const cuerpo = await paraSacar(nodos);
  const f = el("iframe", { title: "Para imprimir", "aria-hidden": "true" });
  Object.assign(f.style, { position: "fixed", right: "200vw", width: "800px", height: "1100px", border: 0 });
  f.srcdoc = `<!doctype html><html lang="es" data-tema="claro"><head><meta charset="utf-8"><title>${xml(titulo)}</title><link rel="stylesheet" href="estilo.css"><link rel="stylesheet" href="visual.css"><style>@page{margin:17mm}html,body{height:auto;overflow:visible;background:#fff}body{font-size:11.5pt;color:#1c1f22}*{animation:none!important}h1{font-size:22pt;margin:0 0 14pt}section>h3{margin:18pt 0 6pt;color:#0f766e}pre{white-space:pre-wrap;overflow-wrap:anywhere;max-height:none!important}img{max-width:100%;height:auto}table{width:100%}tr,.visual,.codigo,li{break-inside:avoid}h2,h3,h4{break-after:avoid}a{color:#0f766e}.visual{border:0;padding:0}</style></head><body><h1>${xml(titulo)}</h1></body></html>`;
  document.body.append(f);
  await new Promise((ok) => (f.onload = ok));
  if (cuerpo.firstElementChild?.firstElementChild?.textContent.trim() === titulo) $("h1", f.contentDocument).remove();
  f.contentDocument.body.append(f.contentDocument.adoptNode(cuerpo));
  await Promise.all($$("img", f.contentDocument).map((i) => i.decode().catch(() => {})));
  f.contentWindow.addEventListener("afterprint", () => setTimeout(() => f.remove(), 500));
  f.contentWindow.focus(); f.contentWindow.print();
}

// ------------------------------------------------------------------ copiar, compartir y el menú
async function copiarConFormato(texto, nodo) {
  try {
    const c = await paraSacar([nodo], false);
    $$("*", c).forEach((x) => { for (const a of [...x.attributes]) if (a.name !== "href") x.removeAttribute(a.name); });
    await navigator.clipboard.write([new ClipboardItem({ "text/plain": new Blob([Mate.limpiar(texto).replace(/```visual[\s\S]*?```\n?/g, "").trim()], { type: "text/plain" }), "text/html": new Blob([c.innerHTML], { type: "text/html" }) })]);
    aviso("Copiado.", "ok");
  } catch (e) { copiar(texto); }
}
async function compartir(titulo, texto, archivo) {
  const datos = archivo && navigator.canShare?.({ files: [archivo] }) ? { files: [archivo], title: titulo } : { title: titulo, text: texto };
  try { await navigator.share(datos); } catch (e) { if (e.name !== "AbortError") throw new Error("No pude abrir el menú para compartir."); }
}
function menuGuardar(ancla, titulo, nodos, textoMd) {
  const texto = () => (textoMd && Mate.limpiar(textoMd)) || nodos.map((n) => n.innerText).join("\n\n"), nombre = nombreArchivo(titulo), listo = () => aviso("Listo, quedó en Descargas.", "ok");
  menu(ancla, [
    ...(app.conectores || []).filter((c) => c.envia).map((c) => ({ ico: "enchufe", logo: c.logo, texto: `Mandar a ${c.nombre}`, hacer: () => mandarA(c, titulo, texto()) })),
    navigator.share && app.celular ? { ico: "enviar", texto: "Compartir", hacer: () => intentar(() => compartir(titulo, texto())) } : null,
    { ico: "archivo", texto: app.celular ? "PDF" : "PDF o imprimir", hacer: () => intentar(() => imprimir(titulo, nodos)) },
    { ico: "texto", texto: "Word", hacer: () => intentar(async () => { descargar(`${nombre}.docx`, await documentoWord(titulo, nodos)); listo(); }) },
    { ico: "copiar", texto: "Texto simple", hacer: () => { descargar(`${nombre}.txt`, texto().replace(/\r?\n/g, "\r\n"), "text/plain;charset=utf-8"); listo(); } },
  ]);
}
