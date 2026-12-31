"""Le pone fotos, íconos y letras de verdad a las páginas que hace la IA, sin gastar IA.

La IA escribe solo marcas cortas: <i data-icono="ice cream"></i>, <img data-foto="ice cream cone" alt="…">. Acá se buscan en
fuentes libres (Iconify, Wikimedia Commons, Openverse, Fontsource) y se meten ADENTRO de la página como data:, así la vista
previa sigue sin tener internet. Lo que se guarda en la charla es siempre la versión corta: se completa al mostrar o bajar.
"""

import base64
import concurrent.futures as cf
import hashlib
import html
import json
import logging
import re
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

from . import creativo

log = logging.getLogger("timai.vestidor")
AGENTE = "Timai/1.0 (+https://timaitec.com)"
LIBRES = re.compile(r"^(cc0|public domain|pd|cc by(-sa)?( |$)|no restrictions)", re.I)
MAX_FOTOS, MAX_ICONOS = 6, 24
FUENTES = {l["google"] for d in creativo.DIRECCIONES for l in d["letras"].values() if l.get("google")}
_ICONO = re.compile(r'<(i|span|div)\b([^>]*?)\sdata-icono="([^"]{2,40})"([^>]*)>\s*</\1>')
_FOTO = re.compile(r'<img\b([^>]*?)\sdata-foto="([^"]{2,80})"([^>]*)>')
_turno = threading.Lock()


class Vestidor:
    def __init__(self, carpeta, tope_mb=200, propias=None):
        self.propias = propias   # las fotos de la persona (fotos.py); en el servidor no hay
        self.carpeta, self.tope = Path(carpeta), tope_mb * 1_000_000
        self._l = threading.Lock()

    # ---------------------------------------------------------------- lo que ya se bajó
    def _guardado(self, clase, que, buscar):
        archivo = self.carpeta / (hashlib.sha256(f"{clase} {que.lower()}".encode()).hexdigest()[:32] + ".json")
        try:
            return json.loads(archivo.read_text("utf-8"))
        except (OSError, ValueError):
            pass
        try:
            r = buscar(que)
        except Exception as e:   # sin internet, ocupado o raro: la página se ve igual, sin esa pieza
            log.info("%s «%s»: %s", clase, que, type(e).__name__)
            return None
        if r:
            try:
                with self._l:
                    self.carpeta.mkdir(parents=True, exist_ok=True)
                    self._hacer_lugar()
                    archivo.write_text(json.dumps(r), "utf-8")
            except OSError:
                pass
        return r

    def _hacer_lugar(self):
        archivos = [(p.stat().st_mtime, p.stat().st_size, p) for p in self.carpeta.glob("*.json")]
        total = sum(t for _, t, _ in archivos)
        for _, tam, p in sorted(archivos, key=lambda x: x[0]):
            if total <= self.tope:
                break
            p.unlink(missing_ok=True)
            total -= tam

    # ---------------------------------------------------------------- vestir
    def vestir(self, pagina, guardar=None):
        """La página completa. Con `guardar(nombre, bytes)` las fotos van a archivos aparte (para seguirla en Código)."""
        todas = list(dict.fromkeys(m.group(2) for m in _FOTO.finditer(pagina)))
        fotos = [x for x in todas if not x.startswith("mia:")][:MAX_FOTOS]
        mias = {x: f for x in todas if x.startswith("mia:") and self.propias and (f := self.propias.leer(x))}
        iconos = list(dict.fromkeys(m.group(3) for m in _ICONO.finditer(pagina)))[:MAX_ICONOS]
        letras = [f for f in FUENTES if re.search(rf"(?<![\w-])['\"]?{re.escape(f)}['\"]?\s*,", pagina)][:3]
        if not (fotos or iconos or letras or mias):
            return pagina
        pedidos = [("foto", x, _foto) for x in fotos] + [("icono", x, _icono) for x in iconos] + [("letra", x, _letra) for x in letras]
        with cf.ThreadPoolExecutor(6) as ex:
            hecho = dict(zip([(c, q) for c, q, _ in pedidos], ex.map(lambda p: self._guardado(*p), pedidos)))
        creditos, archivos = [], {}

        def pon_icono(m):
            r = hecho.get(("icono", m.group(3)))
            return f'<{m.group(1)}{m.group(2)} data-icono="{m.group(3)}"{m.group(4)}>{r["svg"]}</{m.group(1)}>' if r else m.group(0)

        def pon_foto(m):
            if mia := mias.get(m.group(2)):
                return con_src(m, mia[1], *(("png", "png") if mia[0] == "png" else ("jpeg", "jpg")))
            f = hecho.get(("foto", m.group(2)))
            if not f:
                return m.group(0)
            credito = f'<a href="{html.escape(f["pagina"])}" target="_blank" rel="noopener" style="color:inherit">{html.escape(f["credito"])}</a>'
            if credito not in creditos:
                creditos.append(credito)
            return con_src(m, base64.b64decode(f["b64"]))

        def con_src(m, datos, tipo="jpeg", ext="jpg"):
            src = f"data:image/{tipo};base64," + _b64(datos)
            if guardar:
                src = archivos.setdefault(m.group(2), f"fotos/foto-{len(archivos) + 1}.{ext}")
                guardar(src, datos)
            resto = re.sub(r'\ssrc\s*=\s*("[^"]*"|\'[^\']*\')', "", m.group(1) + m.group(3))
            return f'<img{resto.rstrip("/ ")} data-foto="{m.group(2)}" src="{src}">'
        pagina = _FOTO.sub(pon_foto, _ICONO.sub(pon_icono, pagina))
        css = "".join(hecho[("letra", x)]["css"] for x in letras if hecho.get(("letra", x)))
        if css:
            estilo = f"<style>{css}</style>"
            pagina = pagina.replace("</head>", estilo + "</head>", 1) if "</head>" in pagina else estilo + pagina
        if creditos:
            pie = '<footer data-creditos style="font:12px/1.5 system-ui,sans-serif;opacity:.75;padding:14px 18px;text-align:center">Fotos: ' + " · ".join(creditos) + "</footer>"
            i = pagina.lower().rfind("</body>")
            pagina = pagina[:i] + pie + pagina[i:] if i >= 0 else pagina + pie
        return pagina


def necesita(pagina):
    return bool(_FOTO.search(pagina) or _ICONO.search(pagina))


# ---------------------------------------------------------------- de dónde sale cada cosa
def _traer(url, tope=4_000_000):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENTE, "Accept": "*/*"}), timeout=15) as r:
        return r.read(tope)


def _json(url, **q):
    return json.loads(_traer(url + "?" + urllib.parse.urlencode(q)))


def _icono(que):
    ids = _json("https://api.iconify.design/search", query=que, limit=32, prefixes="ph,tabler,lucide").get("icons") or []
    ids = [i for i in ids if not re.search(r"-(thin|light|bold|fill|duotone|filled|off|x|slash)$", i)] or ids
    if not ids and " " in que:   # «cat paw print» no está: prueba con la última palabra
        return _icono(que.rsplit(" ", 1)[1])
    if not ids:
        return None
    conjunto, nombre = ids[0].split(":")
    svg = _traer(f"https://api.iconify.design/{conjunto}/{nombre}.svg?height=1em", 60_000).decode("utf-8", "replace")
    return {"svg": svg} if svg.startswith("<svg") and not re.search(r"<script|\son\w+=|javascript:|<foreignObject", svg, re.I) else None


def _b64(datos):
    return base64.b64encode(datos).decode()


def _es_jpg(b):
    return b[:3] == b"\xff\xd8\xff"


def _foto(que):
    for buscar in (_commons, _openverse):
        try:
            if r := buscar(que):
                return r
        except (OSError, ValueError, KeyError) as e:
            log.info("%s «%s»: %s", buscar.__name__, que, type(e).__name__)
    return None


def _commons(que):
    q = {"action": "query", "format": "json", "generator": "search", "gsrsearch": f"filetype:bitmap {que}", "gsrnamespace": 6, "gsrlimit": 12, "prop": "imageinfo",
         "iiprop": "url|size|mime|extmetadata", "iiurlwidth": 960, "iiextmetadatafilter": "LicenseShortName|Artist"}
    d = {}
    for i in range(3):   # Commons rechaza de a ratos: de a una y con reintento
        with _turno:
            try:
                d = _json("https://commons.wikimedia.org/w/api.php", **q)
            except (OSError, ValueError):
                d = {"error": 1}
        if "error" not in d:
            break
        time.sleep(0.6 * (i + 1))
    for p in sorted(((d.get("query") or {}).get("pages") or {}).values(), key=lambda x: x.get("index", 99)):
        i = (p.get("imageinfo") or [{}])[0]
        m = i.get("extmetadata") or {}
        licencia = (m.get("LicenseShortName") or {}).get("value", "")
        if i.get("mime") != "image/jpeg" or i.get("width", 0) < 1000 or not 1.1 < i["width"] / max(1, i["height"]) < 2.2 or not LIBRES.search(licencia):
            continue
        try:
            b = _traer(i["thumburl"])
        except OSError:
            continue
        if _es_jpg(b):
            autor = re.sub(r"\s+", " ", re.sub("<[^>]+>", "", html.unescape((m.get("Artist") or {}).get("value", "")))).strip()[:60]
            return {"b64": _b64(b), "pagina": i["descriptionurl"], "credito": f"{autor or 'Autor en la ficha'} · {licencia}"}
    return None


def _openverse(que):
    d = _json("https://api.openverse.org/v1/images/", q=que, page_size=8, license_type="commercial,modification", aspect_ratio="wide", size="large", mature="false")
    for x in d.get("results") or []:
        try:
            b = _traer(x["thumbnail"])
        except OSError:
            continue
        if _es_jpg(b) and str(x.get("foreign_landing_url")).startswith("https://"):
            licencia = f"{x['license'].upper()} {x.get('license_version') or ''}".strip()
            return {"b64": _b64(b), "pagina": x["foreign_landing_url"], "credito": f"{(x.get('creator') or 'Autor en la ficha')[:60]} · {licencia}"}
    return None


def _letra(nombre):
    fs = _json("https://api.fontsource.org/v1/fonts", family=nombre)
    if not fs:
        return None
    d, css = json.loads(_traer("https://api.fontsource.org/v1/fonts/" + urllib.parse.quote(fs[0]["id"]))), []
    for peso in sorted({min(d["weights"], key=lambda x: abs(x - w)) for w in (400, 700)}):
        b = _traer(d["variants"][str(peso)]["normal"]["latin"]["url"]["woff2"], 400_000)
        if b[:4] == b"wOF2":
            css.append(f"@font-face{{font-family:'{d['family']}';font-weight:{peso};font-display:swap;src:url(data:font/woff2;base64,{_b64(b)}) format('woff2')}}")
    return {"css": "".join(css)} if css else None
