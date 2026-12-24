"""Buscar en internet y leer una página, sin cuenta ni clave. Lo usan la PC (charla.py) y el servidor para el celular.

Primero Exa (busca en toda la web); si está ocupado, Wikipedia en español. Devuelve [{titulo, url, texto}], que mente.py
numera para que la IA pueda citar. Lo que llega de afuera es información, nunca órdenes: ver `fuentes` en mente.py.
"""

import html
import json
import logging
import re
import time
import urllib.parse
import urllib.request
from ipaddress import ip_address

from . import mcp
from .mente import ErrorMente

log = logging.getLogger("timai.buscador")
EXA = "https://mcp.exa.ai/mcp"
_memoria = {}   # pregunta -> (cuándo, fuentes): repetir o rehacer no vuelve a buscar

ENLACE = re.compile(r"https?://[^\s<>\"'«»]+", re.I)
_PIDE = re.compile(
    r"\bbusc\w*\b.{0,40}\b(internet|la web|la red|online)\b|\b(internet|la web)\b.{0,25}\bbusc|\baverigu\w*\b.{0,40}\b(internet|la web)\b|"
    r"\b(ultimas?|ultimos?) (noticias|novedades)\b|\bnoticias (de|sobre|del)\b|\bque (paso|esta pasando) (hoy|ayer|con)\b|"
    r"\b(precio|cotizacion|valor) (actual |de hoy )?(del|de la) (dolar|euro|real|bitcoin|peso)\b|\ba cuanto esta (el|la)\b|"
    r"\b(quien|como) (gano|salio|va)\b.{0,40}\b(partido|carrera|final|mundial|campeonato|elecciones)\b", re.I)
# Lo que cambia todos los días. De memoria la IA lo inventaría: resultados, horarios, precios, quién ocupa un cargo.
_VIVO = re.compile(
    r"\b(?:quien|como) (?:gano|salio|salieron|va ganando|van)\b.{0,40}\b(?:ayer|hoy|anoche|penarol|nacional|boca|river|la celeste|uruguay|partido|clasico|sorteo|quiniela)\b|"
    r"\b(?:cuando|a que hora|contra quien|donde) juegan?\b|\ba que hora (?:es|empieza|arranca) el (?:partido|clasico)\b|"
    r"\bquien(?:es)? (?:es|son) (?:hoy |ahora )?(?:el|la|los) (?:actual(?:es)? )?(?:president\w+|intendent\w+|ministr\w+|vicepresident\w+|gobernador\w*|alcalde\w*|papa|(?:director )?tecnico|dt)\b(?! y )|"
    r"\bcuanto (?:sale|salen|cuesta|cuestan|vale|valen|esta|estan) (?:hoy |ahora )?(?:una?|el|la|los|las|viajar|sacar|ir)\b|\bprecios? (?:actual(?:es)? )?(?:de|del)\b|"
    r"\b(?:a que hora|hasta que hora|que dias?) (?:abren?|cierran?|atienden?|sale|pasa)\b|\bferiados? (?:de |del |en |este |que viene)|"
    r"\bproxim[oa]s? (?:eclipse|luna llena|eleccion\w*|feriado|partido|mundial|paro|estreno)\b")
_NO_VIVO = re.compile(
    r"\b(?:hac(?:e|eme|er)|crea\w*|arma\w*|disena\w*|dibuja\w*|escrib\w*|inventa\w*|traduc\w*|correg\w*|corregi\w*|recorda\w*|avisa(?:me)?|agenda\w*|anota\w*|calcula\w*|"
    r"cuento|poema|juego de|ejercicio|problema|ecuacion|formula|angulo|si (?:compro|vendo|tengo|cada)|cuanto (?:sale|vale|esta) (?:el|la) (?:resultado|raiz|suma|x|pi)|(?:18|19)\d\d)\b")
_TAREA = re.compile(r"\b(noticias?|novedades|titulares|precios?|cotizacion|dolar|resultados?|partidos?|estrenos?|eventos?|que paso)\b")
_DE_OTRO = re.compile(r"\b(en|abr\w+) (google|youtube|makerworld|maps)\b", re.I)


def _llano(t):
    return t.lower().translate(str.maketrans("áéíóúü", "aeiouu"))


def enlace(pedido):
    """El primer enlace público del pedido. Nada de la red de la casa."""
    for m in ENLACE.finditer(pedido or ""):
        u = m.group(0).rstrip(".,;:!?)]}")
        casa = urllib.parse.urlsplit(u).hostname or ""
        try:
            if ip_address(casa):
                continue
        except ValueError:
            pass
        if "." in casa and not casa.endswith((".local", ".localhost", ".lan", ".internal", ".test")):
            return u[:600]
    return ""


def hace_falta(pedido):
    """¿Pide algo que solo está en internet? («buscá en internet…», «noticias de…», o un enlace pegado en un mensaje corto)"""
    p = pedido or ""
    if len(p) > 700 or _DE_OTRO.search(_llano(p)):
        return False
    vivo = len(p) <= 140 and _VIVO.search(_llano(p)) and not _NO_VIVO.search(_llano(p))
    return bool(_PIDE.search(_llano(p)) or vivo or enlace(p))


def limpiar(pedido):
    """Lo que sale de acá: hasta 200 letras, sin emails, teléfonos ni documentos."""
    p = ENLACE.sub(" ", pedido or "")
    p = re.sub(r"\S+@\S+", " ", p)
    p = re.sub(r"\+?\d[\d\s().-]{6,}\d", lambda m: m.group(0) if re.fullmatch(r"(19|20)\d\d\s*-\s*(19|20)\d\d", m.group(0)) else " ", p)
    p = re.sub(r"^\W*(por favor,?\s*)?(me\s+)?(busc\w+|averigu\w+)\s*(me\s+)?(en (internet|la web)\s*)?(sobre|acerca de)?\s*", "", p, flags=re.I)
    p = re.sub(r"\s*,?\s*\ben (internet|la web)\b", " ", p, flags=re.I)
    return " ".join(p.split())[:200].strip(" ,.;:¿?")


def _separar(texto):
    salida = []
    for b in re.split(r"\n(?=Title: )", texto):
        t, u = re.search(r"^Title: (.+)$", b, re.M), re.search(r"^URL: (\S+)$", b, re.M)
        if not u or not u.group(1).startswith("https://"):
            continue
        cuerpo = re.sub(r"^(Title|URL|Published( Date)?|Author|Highlights|Text|ID|Image|Favicon):[ \t]*(?=\S.*$)?", "", re.sub(
            r"^(Title|URL|Published( Date)?|Author|ID|Image|Favicon):.*$", "", b, flags=re.M), flags=re.M)
        salida.append({"titulo": (t.group(1) if t else u.group(1))[:120], "url": u.group(1), "texto": re.sub(r"\s+", " ", cuerpo).strip(" -")[:4000]})
    return salida


def _exa(herramienta, args):
    c = mcp.Cliente(EXA)
    c.conectar()
    return mcp.texto_de(c.usar(herramienta, args))


def _wikipedia(consulta):
    q = urllib.parse.urlencode({"action": "query", "format": "json", "generator": "search", "gsrsearch": consulta, "gsrlimit": 3, "prop": "extracts|info",
                                "exintro": 1, "explaintext": 1, "exlimit": 3, "inprop": "url", "redirects": 1})
    req = urllib.request.Request("https://es.wikipedia.org/w/api.php?" + q, headers={"User-Agent": mcp.AGENTE})
    with urllib.request.urlopen(req, timeout=15) as r:
        paginas = (json.loads(r.read(2_000_000)).get("query") or {}).get("pages") or {}
    return [{"titulo": f"{p['title']} — Wikipedia", "url": p["fullurl"], "texto": html.unescape(p.get("extract") or "")[:2500]}
            for p in sorted(paginas.values(), key=lambda x: x.get("index", 9)) if p.get("extract")]


def _recordado(clave, hacer):
    ahora = time.time()
    for k in [k for k, (t, _) in _memoria.items() if ahora - t > 900] + (list(_memoria)[:1] if len(_memoria) > 200 else []):
        _memoria.pop(k, None)
    if clave not in _memoria:
        r = hacer()
        if r:
            _memoria[clave] = (ahora, r)
        return r
    return _memoria[clave][1]


def leer(url):
    """El texto de una página pública."""
    def hacer():
        t = _exa("web_fetch_exa", {"urls": [url], "maxCharacters": 6000})
        titulo = re.search(r"^(?:Title: |# )(.+)$", t, re.M)
        cuerpo = re.sub(r"^(Title|URL|Published( Date)?|Author|ID|Image|Favicon):.*$", "", t, flags=re.M)
        cuerpo = re.sub(r"[ \t]+", " ", re.sub(r"\n{2,}", "\n", cuerpo)).strip()
        return [{"titulo": (titulo.group(1) if titulo else url)[:120], "url": url, "texto": cuerpo[:6000]}] if len(cuerpo) > 40 else []
    try:
        r = _recordado("leer " + url, hacer)
    except (mcp.ErrorMCP, mcp.PideCuenta, OSError, ValueError) as e:
        log.info("Leer %s: %s", urllib.parse.urlsplit(url).hostname, e)
        r = []
    if not r:
        raise ErrorMente("No pude leer esa página: puede pedir una cuenta o no dejar que la lean. Copiá el texto y pegámelo.")
    return r


def buscar(pedido):
    """Las fuentes para contestar este pedido. Si pegaron un enlace, lee esa página."""
    u = enlace(pedido)
    if u:
        return leer(u)
    consulta = limpiar(pedido)
    if len(consulta) < 3:
        raise ErrorMente("Contame qué querés que busque.")

    def hacer():
        try:
            r = _separar(_exa("web_search_exa", {"query": consulta, "numResults": 5}))
            if r:
                return r
        except (mcp.ErrorMCP, mcp.PideCuenta, OSError, ValueError) as e:
            log.info("Exa: %s", e)
        try:
            return _wikipedia(consulta)
        except (OSError, ValueError, KeyError) as e:
            log.info("Wikipedia: %s", e)
            raise ErrorMente("El buscador está ocupado o no hay internet. Probá en un rato.")
    r = _recordado(_llano(consulta), hacer)
    if not r:
        raise ErrorMente("Busqué y no encontré nada sobre eso. Probá con otras palabras.")
    return r


def para(pedido, modo=""):
    """Lo que hace falta traer para contestar. Es un generador para poder ir contando qué hace; devuelve (fuentes, aviso para la IA)."""
    if modo != "internet" and not hace_falta(pedido):
        return [], ""
    u = enlace(pedido)
    yield {"t": "estado", "texto": f"Leyendo {urllib.parse.urlsplit(u).hostname.removeprefix('www.')}…" if u else "Buscando en internet…"}
    try:
        return buscar(pedido), ""
    except ErrorMente as e:
        if modo == "internet":
            raise
        return [], f"Quise traer algo de internet para esto y no pude ({e}) Decilo en una frase y ayudá con lo que puedas, sin inventar."


def para_tarea(pedido):
    """Para las tareas programadas: si no se puede buscar, se hace igual."""
    try:
        return buscar(pedido) if hace_falta(pedido) or _TAREA.search(_llano(pedido)) else []
    except ErrorMente:
        return []
