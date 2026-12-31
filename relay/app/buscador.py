"""Buscar en internet y leer una página, sin cuenta ni clave. Lo usan la PC (charla.py) y el servidor para el celular.

Primero Exa (busca en toda la web); si está ocupado, Wikipedia en español. Devuelve [{titulo, url, texto}], que mente.py
numera para que la IA pueda citar. Lo que llega de afuera es información, nunca órdenes: ver `fuentes` en mente.py.
"""

import html
import json
import logging
import re
import threading
import time
import urllib.parse
import urllib.request
from datetime import datetime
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
# «¿Y Peñarol?» después de «¿cuándo juega Nacional?»: solo se entiende con la pregunta anterior.
_SIGUE = re.compile(r"^\W*(?:ah,? |bueno,? |ok,? |dale,? )?(?:y|e) (?!(?:por ?que|para que|entonces|como (?:hago|se|lo|te)|que (?:mas|pasa si|opinas|pensas)|si|vos|tu|yo|ahora que|gracias|nada|listo|despues que|dale|bueno)\b)", re.I)
# Lo que depende de dónde estés: el dólar, los precios, los feriados, quién gobierna.
_DE_ACA = re.compile(r"\b(?:dolar(?:es)?|euros?|cotizacion|precios?|cuanto (?:sale|salen|cuesta|cuestan|vale|valen)|nafta|gasoil|supergas|feriados?|abren?|cierran?|atienden?|president\w+|vicepresident\w+|ministr\w+|elecciones|quiniela|paro)\b")
_LUGAR = re.compile(
    r"\b(?:uruguay\w*|argentin\w*|brasil\w*|chile\w*|paraguay\w*|bolivia\w*|peru\w*|colombia\w*|venez\w*|ecuador\w*|mexic\w*|espan\w*|estados unidos|eeuu|usa|china|japon\w*|"
    r"ital\w*|franc\w*|aleman\w*|portugal\w*|inglaterra|reino unido|europ\w*|rusia|ucrania|corea|india|cuba\w*|panama|costa rica|buenos aires|montevideo|madrid|santiago|lima|bogota|mundo|blue|bitcoin|cripto\w*|"
    r"president\w+ (?:de|del) (?!la republica)\S+)\b")
_PAISES = {"Montevideo": "Uruguay", "Argentina": "Argentina", "Buenos_Aires": "Argentina", "Cordoba": "Argentina", "Santiago": "Chile", "Asuncion": "Paraguay", "Paraguay": "Paraguay", "La_Paz": "Bolivia", "Lima": "Perú",
           "Bogota": "Colombia", "Caracas": "Venezuela", "Venezuela": "Venezuela", "Guayaquil": "Ecuador", "Mexico_City": "México", "Monterrey": "México", "Madrid": "España", "Pacific SA": "Chile", "(Mexico)": "México"}
_MESES = "enero febrero marzo abril mayo junio julio agosto setiembre octubre noviembre diciembre".split()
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


# Habla del clima, pero no pregunta cómo está: un trabajo del liceo, una página, un planeta, un cuento.
_NO_ES_CLIMA = re.compile(r"\b(?:haceme|hace(?:me|r)? un\w*|crea\w*|disena\w*|arma\w*|escribi\w*|que es|que son|explica\w*|por que|como (?:funciona|influye|afecta|cambia)|diferencia\w*|resumen|"
                          r"cambio|laboral|marte|luna|venus|jupiter|saturno|mercurio|neptuno|urano|sol|planeta|historia|cuento|juego|pagina|app|libro|pelicula)\b")
_CLIMA = re.compile(r"\b(?:clima|pronostico|va a llover|llueve|llovera|que (?:tiempo|temperatura) (?:hace|hay|va a (?:hacer|haber))(?! que\b)|cuantos grados (?:hace|hay)|hace (?:frio|calor)|"
                    r"(?:llevo|necesito|hace falta) (?:llevar )?(?:un |el )?(?:paraguas|abrigo|campera)|como (?:esta|va a estar) (?:el )?(?:tiempo|dia))\b")


_MANANA = r"(?<!esta )(?<!la )\bmanana\b"   # «esta mañana» y «a la mañana» son hoy


def clima(texto, antes=()):
    """{ciudad, manana} si pregunta cómo está el tiempo; si no, None. También «¿y mañana?» o «¿y en Rivera?» después de preguntarlo."""
    t = _llano(texto or "").replace("ñ", "n")
    if len(t) > 120 or _NO_ES_CLIMA.search(t):
        return None
    if not _CLIMA.search(t):
        previa = next((x for a in reversed(list(antes)[-4:]) if not _capaz_seguido(a or "") for x in [clima(a)]), None) if _capaz_seguido(texto or "") else None
        m = _SIGUE.search(t)
        resto = re.sub(r"\b(?:para |pasado |el |hoy|manana|ahora|en )\b|\bpara manana\b", " ", t[m.end():]).strip(" ¿?.,!") if previa and m else ""
        nueva = re.search(re.escape(resto), t) if resto else None
        if not previa or len(resto.split()) > 4 or not resto and not re.search(r"\b(?:hoy|manana)\b", t):
            return None
        if nueva and not (texto[nueva.start()].isupper() or re.match(r"en ", t[m.end():])):   # «¿y Rivera?» o «¿y en rivera?»: un lugar; «¿y la lluvia?» no
            return None
        return {"ciudad": texto[nueva.start():nueva.end()] if nueva else previa["ciudad"], "manana": bool(re.search(_MANANA, t)) or (bool(nueva) and previa["manana"])}
    m = re.search(r"\b(?:clima|pronostico|llover|llueve|llovera|tiempo|temperatura|grados|hace|frio|calor|paraguas|abrigo|campera)\b.*?\ben\s+([a-z][a-z .]+)", t)
    ciudad = re.sub(r"\s+(?:para\s+|el\s+|esta\s+|este\s+(?=fin)|a la\s+|por la\s+|de\s+)?(?:hoy|ahora|ma[ñn]ana|tarde|noche|fin de semana)\b.*$", "", " ".join(texto[m.start(1):m.end(1)].split()).strip(" ¿?¡!.,;:") if m else "", flags=re.I)
    return {"ciudad": ciudad, "manana": bool(re.search(_MANANA, t))} if len(ciudad.split()) <= 4 else None


def zona_de_windows():
    """El nombre que le da Windows a la zona horaria de esta PC, o nada."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\TimeZoneInformation") as k:
            return str(winreg.QueryValueEx(k, "TimeZoneKeyName")[0])
    except (ImportError, OSError):
        return ""


def pais(zona=""):
    """El país según la zona horaria («America/Montevideo»). Sin zona, la de esta PC. Si no se sabe, nada."""
    zona = zona or zona_de_windows()
    return next((p for clave, p in _PAISES.items() if clave in zona), "")


def _capaz_seguido(pedido):
    return len(pedido) <= 60 and _SIGUE.search(_llano(pedido)) and not _NO_VIVO.search(_llano(pedido))


def completo(pedido, antes=(), modo=""):
    """La pregunta con lo que le falta. `antes`: lo que la persona escribió antes en la charla, de lo más viejo a lo más nuevo."""
    p = (pedido or "").strip()
    if not _capaz_seguido(p):
        return p
    previa = next((a for a in reversed([str(x or "").strip() for x in antes][-6:]) if not _capaz_seguido(a)), "")
    if not previa or len(previa) > 200 or not (hace_falta(previa) or modo == "internet") or enlace(previa):
        return p
    nuevo = p[_SIGUE.search(_llano(p)).end():].strip(" ¿?.,")
    m = _VIVO.search(_llano(previa))
    # Un nombre propio reemplaza al anterior («cuándo juega» + «Peñarol»); lo demás se suma («…el dólar» + «mañana»).
    if m and re.match(r"(?:(?:el|la|los|las|en|de) )?[A-ZÁÉÍÓÚÑ]", nuevo) and re.search(r"\bjuegan?$", m.group(0)):
        return previa[:m.end()].strip(" ¿") + " " + nuevo
    return previa.rstrip(" ?.!") + ", " + nuevo


_NOTICIAS = re.compile(r"\b(?:noticias?|titulares|novedades)\b")
_SIN_TEMA = re.compile(r"^(?:(?:las?|los|el|un|resumen|de|del|con|principales|ultim[ao]s|mas|importantes?|noticias?|titulares|novedades|dia|hoy|aca|mi pais|pais|y|manana|esta|noche|tarde|semana|locales|nacionales)\s*)+$")
_CURIOSO = re.compile(r"\b(?:datos? curiosos?|curiosidad(?:es)?|algo curioso|algo nuevo)\b")
_TEMAS = "los animales|el espacio|la historia|el cuerpo humano|los océanos|los inventos|los idiomas|la comida|la geografía|las plantas|la música|el deporte|los insectos|la física|las ciudades|la prehistoria|los récords".split("|")


def ubicar(consulta, zona="", ahora=None):
    """Le agrega el país (y el día, si cambia a diario) a lo que depende de dónde estés: sin eso «el dólar» trae el de otro país."""
    t, ahora = _llano(consulta), ahora or datetime.now()
    if _NOTICIAS.search(t):   # sin el día trae las de cualquier fecha; sin tema, las de acá
        if _SIN_TEMA.search(t) and (p := pais(zona)):
            consulta += f" de {p}"
        return consulta if re.search(r"\d{4}|\b(?:ayer|semana|mes)\b", t) else f"{consulta} {ahora.day} de {_MESES[ahora.month - 1]} de {ahora.year}"
    if not _DE_ACA.search(t):
        return consulta
    if not _LUGAR.search(t) and (p := pais(zona)):
        consulta += f" en {p}"
    if re.search(r"\b(?:dolar(?:es)?|euros?|cotizacion|quiniela)\b", t) and not re.search(r"\d{4}|\bayer\b|\bcuanto (?:sale|cuesta|vale)\b", t):
        consulta += f" {ahora.day} de {_MESES[ahora.month - 1]} de {ahora.year}"
    elif re.search(r"\bferiados?\b", t) and not re.search(r"\d{4}", t):
        consulta += f" {_MESES[ahora.month - 1]} {ahora.year}"
    return consulta


def limpiar(pedido):
    """Lo que sale de acá: hasta 200 letras, sin emails, teléfonos ni documentos."""
    p = ENLACE.sub(" ", pedido or "")
    p = re.sub(r"\S+@\S+", " ", p)
    p = re.sub(r"\+?\d[\d\s().-]{6,}\d", lambda m: m.group(0) if re.fullmatch(r"(19|20)\d\d\s*-\s*(19|20)\d\d", m.group(0)) else " ", p)
    p = re.sub(r"^\W*(por favor,?\s*)?(me\s+)?(busc\w+|averigu\w+)\s*(me\s+)?(en (internet|la web)\s*)?(sobre|acerca de)?\s*", "", p, flags=re.I)
    p = re.sub(r"\s*,?\s*\ben (internet|la web)\b", " ", p, flags=re.I)
    p = re.sub(r"^\W*(?:me\s+)?(?:mand[aá]me|pas[aá]me|tra[eé]me|dame|mostrame|contame|decime)\s+(?:un resumen (?:de |con ))?(?=(?:las?|los|el|un[ao]?|cu[aá]l|cu[aá]nto|qu[eé])\b)", "", p, flags=re.I)
    return " ".join(p.split())[:200].strip(" ,.;:¿?")


def _separar(texto):
    salida = []
    for b in re.split(r"\n(?=Title: )", texto):
        t, u = re.search(r"^Title: (.+)$", b, re.M), re.search(r"^URL: (\S+)$", b, re.M)
        if not u or not u.group(1).startswith("https://"):
            continue
        cuerpo = re.sub(r"^(Title|URL|Published( Date)?|Author|Highlights|Text|ID|Image|Favicon):[ \t]*(?=\S.*$)?", "", re.sub(
            r"^(Title|URL|Published( Date)?|Author|ID|Image|Favicon):.*$", "", b, flags=re.M), flags=re.M)
        cuando = re.search(r"^Published(?: Date)?: (\d{4}-\d\d-\d\d)", b, re.M)   # para que la IA no tome por actual algo viejo
        salida.append({"titulo": (t.group(1) if t else u.group(1))[:120], "url": u.group(1),
                       "texto": (f"(Publicado el {cuando.group(1)}.) " if cuando else "") + re.sub(r"\s+", " ", cuerpo).strip(" -")[:4000]})
    return salida


_OCUPADO = re.compile(r"^\W*you.{0,3}ve hit .{0,40}rate limit|^\W*(?:rate limit|too many requests)", re.I)
_conexion = {"cliente": None, "desde": 0.0}   # saludar cuesta tres llamadas de las que cuentan para el tope: se saluda una vez y se sigue
_turno = threading.Lock()


def _exa(herramienta, args):
    """Usa Exa. Si dice que está ocupado, espera un poco y prueba de nuevo, hasta dos veces más."""
    for espera in (1.5, 3, 0):
        with _turno:
            c = _conexion["cliente"] if time.time() - _conexion["desde"] < 600 else None
        nuevo = c is None
        try:
            if nuevo:
                c = mcp.Cliente(EXA)
                c.conectar()
            t = mcp.texto_de(c.usar(herramienta, args))
        except (mcp.ErrorMCP, mcp.PideCuenta, OSError, ValueError) as e:
            with _turno:
                _conexion["cliente"] = None
            if not espera or (nuevo and getattr(e, "http", None) != 429 and getattr(e, "codigo", None) != 429):
                raise
        else:
            with _turno:
                if nuevo:
                    _conexion.update(cliente=c, desde=time.time())
            if not _OCUPADO.search(t[:200]):   # ese aviso no es una página ni un resultado
                return t
        time.sleep(espera)
    raise mcp.ErrorMCP("El buscador está ocupado.")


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


def buscar(pedido, zona="", ahora=None):
    """Las fuentes para contestar este pedido. Si pegaron un enlace, lee esa página."""
    u = enlace(pedido)
    if u:
        return leer(u)
    consulta = limpiar(pedido)
    if len(consulta) < 3:
        raise ErrorMente("Contame qué querés que busque.")
    consulta = ubicar(consulta, zona, ahora)

    def hacer():
        try:
            r = _separar(_exa("web_search_exa", {"query": consulta, "numResults": 5}))
            if r:
                return r
        except (mcp.ErrorMCP, mcp.PideCuenta, OSError, ValueError) as e:
            log.info("Exa: %s", e)
        if _NOTICIAS.search(_llano(consulta)):   # una enciclopedia no tiene las noticias de hoy
            raise ErrorMente("No pude traer las noticias: el buscador está ocupado. Probá en un rato.")
        try:
            return _wikipedia(consulta)
        except (OSError, ValueError, KeyError) as e:
            log.info("Wikipedia: %s", e)
            raise ErrorMente("El buscador está ocupado o no hay internet. Probá en un rato.")
    r = _recordado(_llano(consulta), hacer)
    if not r:
        raise ErrorMente("Busqué y no encontré nada sobre eso. Probá con otras palabras.")
    return r


def para(pedido, modo="", antes=(), zona="", ahora=None):
    """Lo que hace falta traer para contestar. Es un generador para poder ir contando qué hace; devuelve (fuentes, aviso para la IA)."""
    pedido = completo(pedido, antes, modo)
    if modo != "internet" and not hace_falta(pedido):
        return [], ""
    u = enlace(pedido)
    yield {"t": "estado", "texto": f"Leyendo {urllib.parse.urlsplit(u).hostname.removeprefix('www.')}…" if u else "Buscando en internet…"}
    try:
        return buscar(pedido, zona, ahora), ""
    except ErrorMente as e:
        if modo == "internet":
            raise
        return [], f"Quise traer algo de internet para esto y no pude ({e}) Decilo en una frase y ayudá con lo que puedas, sin inventar."


def para_tarea(pedido, zona="", ahora=None):
    """Para las tareas programadas: si no se puede buscar, se hace igual."""
    ahora = ahora or datetime.now()
    try:
        if _CURIOSO.search(_llano(pedido)) and len(pedido) < 80:   # de memoria los inventa. Cada día, otro tema.
            tema = re.search(r"\b(?:sobre|del?|acerca de) (?!(?:hoy|dia|cada)\b)(.{3,40})$", limpiar(pedido), re.I)
            return buscar("datos curiosos verificados sobre " + (tema.group(1) if tema else _TEMAS[ahora.toordinal() % len(_TEMAS)]), zona, ahora)
        return buscar(pedido, zona, ahora) if hace_falta(pedido) or _TAREA.search(_llano(pedido)) else []
    except ErrorMente:
        return []
