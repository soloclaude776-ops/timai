"""Saca el texto de un documento: PDF, Word, Excel, PowerPoint y OpenDocument. Lo usan la app y el servidor (celular).

`leer(nombre, datos)` devuelve (texto, nota). Los archivos de Office son un zip con XML, así que alcanza con lo que trae
Python; para PDF se usa pypdf. Todo tiene tope de tamaño, de páginas y de tiempo: el archivo puede venir de cualquier lado.
"""

import io
import re
import time
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime, timedelta

TOPE_BYTES = 15_000_000
TOPE_TEXTO = 100_000
TOPE_PAGINAS = 400
TOPE_SEGUNDOS = 25
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
VIEJOS = {"doc": "Word", "xls": "Excel", "ppt": "PowerPoint"}


class ErrorLectura(Exception):
    pass


def leer(nombre, datos, tope=TOPE_TEXTO):
    if len(datos) > TOPE_BYTES:
        raise ErrorLectura(f"«{nombre}» es muy grande. Puedo leer archivos de hasta {TOPE_BYTES // 1_000_000} MB.")
    fin = nombre.lower().rsplit(".", 1)[-1]
    if fin in VIEJOS:
        raise ErrorLectura(f"«{nombre}» es de un {VIEJOS[fin]} viejo. Abrilo y guardalo como .{fin}x, y ahí sí lo leo.")
    try:
        if datos[:1024].lstrip().startswith(b"%PDF") or fin == "pdf":
            texto, nota = _pdf(nombre, datos, tope)
        else:
            with zipfile.ZipFile(io.BytesIO(datos)) as z:
                if sum(i.file_size for i in z.infolist()) > 25_000_000:
                    raise ErrorLectura(f"«{nombre}» es demasiado grande por dentro.")
                partes = {"docx": _docx, "xlsx": _xlsx, "pptx": _pptx, "odt": _odf, "ods": _odf, "odp": _odf}[fin](z)
                texto, nota = _juntar(partes, tope, nombre)
    except ErrorLectura:
        raise
    except KeyError:
        raise ErrorLectura(f"No sé leer «{nombre}». Leo fotos, PDF, Word, Excel, PowerPoint, textos y código.")
    except Exception:   # archivo roto, cortado o que no es lo que dice ser
        raise ErrorLectura(f"No pude abrir «{nombre}». Fijate que no esté dañado ni tenga contraseña.")
    texto = re.sub(r"[ \t]+\n", "\n", re.sub(r"\n{3,}", "\n\n", texto.replace("\x00", ""))).strip()
    if not texto:
        raise ErrorLectura(f"«{nombre}» no tiene texto para leer." + (" Parece escaneado: mandame las hojas como fotos." if fin == "pdf" else ""))
    return texto, nota


def _juntar(partes, tope, nombre):
    salida, usado = [], 0
    for p in partes:
        if usado + len(p) > tope:
            return "\n".join(salida + [p[:tope - usado]]), f"«{nombre}» es largo: leí la primera parte."
        salida.append(p)
        usado += len(p) + 1
    return "\n".join(salida), ""


def _pdf(nombre, datos, tope):
    from pypdf import PdfReader
    lector = PdfReader(io.BytesIO(datos))
    if lector.is_encrypted and not lector.decrypt(""):
        raise ErrorLectura(f"«{nombre}» tiene contraseña. Guardá una copia sin contraseña y la leo.")
    total, salida, usado, desde = len(lector.pages), [], 0, time.monotonic()
    for n in range(min(total, TOPE_PAGINAS)):
        try:
            t = lector.pages[n].extract_text() or ""
        except Exception:   # una página rara no arruina el resto
            t = ""
        if t.strip():
            t = re.sub(r"(\w)-\n(\w)", r"\1\2", t)
            salida.append(f"[Página {n + 1}]\n{t[:max(0, tope - usado)]}")
            usado += len(t)
        if usado >= tope or time.monotonic() - desde > TOPE_SEGUNDOS:
            break
    leidas = n + 1 if total else 0
    return "\n\n".join(salida), f"«{nombre}» es largo: leí las primeras {leidas} páginas de {total}." if leidas < total else ""


def _xml(z, ruta):
    return ET.fromstring(z.read(ruta)) if ruta in z.namelist() else ET.Element("nada")


# ---------------------------------------------------------------- Word
def _parrafo(p):
    return "".join((n.text or "") if n.tag == W + "t" else "\t" if n.tag == W + "tab" else "\n" if n.tag in (W + "br", W + "cr") else "" for n in p.iter())


def _docx(z):
    def bloques(nodo):
        for b in nodo:
            if b.tag == W + "p":
                estilo = b.find(f"{W}pPr/{W}pStyle")
                nivel = re.search(r"(?:heading|t[ií]tulo|ttulo)\s*(\d)?", estilo.get(W + "val", ""), re.I) if estilo is not None else None
                yield ("\n" + "#" * min(4, int(nivel.group(1) or 1)) + " " if nivel else "- " if b.find(f"{W}pPr/{W}numPr") is not None else "") + _parrafo(b)
            elif b.tag == W + "tbl":
                for f in b.iter(W + "tr"):
                    yield "| " + " | ".join(" ".join(_parrafo(p) for p in c.iter(W + "p")).strip() for c in f.findall(W + "tc")) + " |"
            elif b.tag in (W + "sdt", W + "sdtContent"):
                yield from bloques(b)
    cuerpo = _xml(z, "word/document.xml").find(W + "body")
    return bloques(cuerpo if cuerpo is not None else [])


# ---------------------------------------------------------------- Excel
def _xlsx(z):
    comunes = ["".join(t.text or "" for t in si.iter(S + "t")) for si in _xml(z, "xl/sharedStrings.xml").iter(S + "si")]
    estilos = _xml(z, "xl/styles.xml")
    propios = {f.get("numFmtId"): f.get("formatCode", "") for f in estilos.iter(S + "numFmt")}
    xfs = estilos.find(S + "cellXfs")
    es_fecha = [x.get("numFmtId") in {"14", "15", "16", "17", "22"} or bool(re.search(r"[dy]", re.sub(r'"[^"]*"|\[[^\]]*\]', "", propios.get(x.get("numFmtId"), "")), re.I))
                for x in (xfs if xfs is not None else [])]
    destinos = {r.get("Id"): r.get("Target", "").lstrip("/") for r in _xml(z, "xl/_rels/workbook.xml.rels")}

    def valor(c):
        v, tipo = c.find(S + "v"), c.get("t")
        if tipo == "inlineStr":
            return "".join(t.text or "" for t in c.iter(S + "t"))
        if v is None or v.text is None:
            return ""
        if tipo == "s":
            return comunes[int(v.text)] if int(v.text) < len(comunes) else ""
        if tipo == "b":
            return "sí" if v.text == "1" else "no"
        if tipo is None or tipo == "n":
            n, s = float(v.text), int(c.get("s") or 0)
            if s < len(es_fecha) and es_fecha[s] and 0 < n < 2_958_466:
                f = datetime(1899, 12, 30) + timedelta(days=n)
                return f"{f:%d/%m/%Y}" + (f" {f:%H:%M}" if n % 1 else "")
            return f"{n:.10g}"
        return v.text

    for hoja in _xml(z, "xl/workbook.xml").iter(S + "sheet"):
        destino = destinos.get(hoja.get(R + "id"), "")
        yield f"\n[Hoja «{hoja.get('name')}»]"
        for fila in _xml(z, destino if destino.startswith("xl/") else "xl/" + destino).iter(S + "row"):
            celdas = {}
            for c in fila.findall(S + "c"):
                letras, i = re.match(r"[A-Z]{0,3}", c.get("r") or "").group(), 0
                for x in letras:
                    i = i * 26 + ord(x) - 64
                celdas[(i or len(celdas) + 1) - 1] = valor(c)[:2000].replace("\n", " ")
            if any(v.strip() for v in celdas.values()):
                yield " | ".join(celdas.get(i, "") for i in range(min(max(celdas) + 1, 60)))


# ---------------------------------------------------------------- PowerPoint y OpenDocument
def _pptx(z):
    laminas = sorted((int(m.group(1)), n) for n in z.namelist() if (m := re.fullmatch(r"ppt/slides/slide(\d+)\.xml", n)))
    for i, (_, ruta) in enumerate(laminas, 1):
        yield f"\n[Lámina {i}]"
        for p in _xml(z, ruta).iter(A + "p"):
            t = "".join(x.text or "" for x in p.iter(A + "t")).strip()
            if t:
                yield t


def _odf(z):
    for n in _xml(z, "content.xml").iter():
        if n.tag.endswith("}h"):
            yield "\n# " + "".join(n.itertext())
        elif n.tag.endswith("}p"):
            yield "".join(n.itertext())
