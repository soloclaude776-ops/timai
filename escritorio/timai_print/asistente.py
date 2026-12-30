"""Asistente para la PC: funciona sin impresora y sin IA.

- entender(texto): reconoce el pedido y devuelve (accion, args) o None.
- Asistente: ejecuta esas acciones (abrir programas, buscar, hora, clima, cuentas, recordatorios).

Solo abre cosas y busca: nunca borra, mueve ni modifica archivos de la PC.
"""

import ast
import difflib
import http.client
import json
import locale
import logging
import operator
import os
import re
import subprocess
import threading
import time
import unicodedata
import urllib.parse
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import agenda, buscador

log = logging.getLogger("timai.asistente")

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
         "octubre", "noviembre", "diciembre"]

SITIOS = {
    "youtube": "https://www.youtube.com", "google": "https://www.google.com", "gmail": "https://mail.google.com",
    "instagram": "https://www.instagram.com", "facebook": "https://www.facebook.com", "tiktok": "https://www.tiktok.com",
    "netflix": "https://www.netflix.com", "whatsapp": "https://web.whatsapp.com", "makerworld": "https://makerworld.com",
    "wikipedia": "https://es.wikipedia.org", "github": "https://github.com", "timaitec": "https://timaitec.com",
    "timai tec": "https://timaitec.com", "mercado libre": "https://www.mercadolibre.com.uy", "spotify": "https://open.spotify.com",
    "youtube music": "https://music.youtube.com", "maps": "https://www.google.com/maps", "google maps": "https://www.google.com/maps",
    "pinterest": "https://www.pinterest.com", "discord": "https://discord.com/app", "duolingo": "https://www.duolingo.com", "canva": "https://www.canva.com",
    "drive": "https://drive.google.com", "google drive": "https://drive.google.com", "twitch": "https://www.twitch.tv", "x": "https://x.com",
    "linkedin": "https://www.linkedin.com", "chatgpt": "https://chatgpt.com", "pedidos ya": "https://www.pedidosya.com.uy", "pedidosya": "https://www.pedidosya.com.uy",
}

# Dónde se puede buscar algo directo: (cómo se dice, dirección). Se abre la página o la app, sin cuenta ni permisos.
BUSCA_EN = {
    "youtube": ("YouTube", "https://www.youtube.com/results?search_query={}"), "google": ("Google", "https://www.google.com/search?q={}"),
    "spotify": ("Spotify", "https://open.spotify.com/search/{}"), "youtube music": ("YouTube Music", "https://music.youtube.com/search?q={}"),
    "netflix": ("Netflix", "https://www.netflix.com/search?q={}"), "mercado libre": ("Mercado Libre", "https://listado.mercadolibre.com.uy/{}"),
    "maps": ("Google Maps", "https://www.google.com/maps/search/{}"), "wikipedia": ("Wikipedia", "https://es.wikipedia.org/w/index.php?search={}"),
    "tiktok": ("TikTok", "https://www.tiktok.com/search?q={}"), "pinterest": ("Pinterest", "https://www.pinterest.com/search/pins/?q={}"),
}
_EN = r"(youtube music|youtube|spotify|netflix|mercado ?libre|google maps|maps|wikipedia|tiktok|pinterest|google|internet|la web)"


def _sitio(s):
    s = {"mercadolibre": "mercado libre", "google maps": "maps"}.get(s, s)
    return s if s in BUSCA_EN else "google"


# Nombres comunes → cómo figura el programa en el menú Inicio (español o inglés).
APODOS = {
    "calculadora": ["calculadora", "calculator"], "bloc de notas": ["bloc de notas", "notepad"],
    "notas": ["bloc de notas", "notepad"], "navegador": ["microsoft edge", "google chrome"],
    "chrome": ["google chrome"], "edge": ["microsoft edge"], "word": ["word"], "excel": ["excel"],
    "archivos": ["explorador de archivos", "file explorer"], "explorador": ["explorador de archivos", "file explorer"],
    "configuracion": ["configuracion", "settings"], "ajustes": ["configuracion", "settings"],
    "bambu": ["bambu studio"], "camara": ["camara", "camera"], "consola": ["terminal", "simbolo del sistema"],
}

CARPETAS = {"escritorio": "Desktop", "documentos": "Documents", "descargas": "Downloads",
            "imagenes": "Pictures", "fotos": "Pictures", "videos": "Videos", "musica": "Music"}

# Un archivo de estos se muestra en su carpeta en vez de ejecutarse.
EJECUTABLES = {".exe", ".msi", ".bat", ".cmd", ".com", ".scr", ".ps1", ".vbs", ".vbe", ".js", ".jse", ".wsf",
               ".hta", ".lnk", ".url", ".reg", ".jar", ".pif", ".cpl", ".msc", ".msix", ".appx", ".py", ".pyw"}

CLIMA = {0: "despejado", 1: "casi despejado", 2: "algo nublado", 3: "nublado", 45: "con niebla", 48: "con niebla",
         51: "con llovizna", 53: "con llovizna", 55: "con llovizna", 61: "con lluvia suave", 63: "con lluvia",
         65: "con lluvia fuerte", 71: "con nieve", 73: "con nieve", 75: "con nieve fuerte", 80: "con chaparrones",
         81: "con chaparrones", 82: "con chaparrones fuertes", 95: "con tormenta", 96: "con tormenta y granizo",
         99: "con tormenta y granizo"}

class ErrorAsistente(Exception):
    pass


def plano(texto):
    """Minúsculas y sin tildes, con el MISMO largo que el original (para poder cortar el texto original)."""
    salida = []
    for c in texto:
        base = unicodedata.normalize("NFD", c)[0].lower()
        salida.append(base if len(base) == 1 else c)
    return "".join(salida)


def _limpiar(texto):
    return re.sub(r"\s+", " ", texto).strip(" ¿?¡!.,;:")


# ---------------------------------------------------------------- entender
def entender(texto, ahora=None):
    """Devuelve (accion, args) si es un pedido para la PC, o None."""
    texto = re.sub(r"^\W*timai\b[\s,:]*", "", texto.strip(), flags=re.I)
    t = plano(texto)

    r = agenda.entender(texto, t, ahora or datetime.now())
    if r:
        return r

    m = re.search(rf"\b(?:busca\w*|googlea\w*)\s+(?:en\s+)?{_EN}\s+(.+)", t)
    if m:
        return "buscar_web", {"texto": _limpiar(texto[m.start(2):]), "sitio": _sitio(m.group(1))}
    m = re.search(rf"\bbusca\w*\s+(.+?)\s+en\s+{_EN}\W*$", t)
    if m:
        return "buscar_web", {"texto": _limpiar(texto[m.start(1):m.end(1)]), "sitio": _sitio(m.group(2))}
    m = re.match(r"\W*(?:pone(?:me|le)?|pon|reproduci(?:me)?|quiero (?:escuchar|oir)|hace(?:me)? sonar)\s+(?:musica de |la cancion |el tema |algo de |a )?(.+?)\s+en\s+(spotify|youtube music|youtube)\W*$", t)
    if m:
        return "buscar_web", {"texto": _limpiar(texto[m.start(1):m.end(1)]), "sitio": m.group(2)}
    m = re.search(r"\bgooglea\w*\s+(.+)", t)
    if m:
        return "buscar_web", {"texto": _limpiar(texto[m.start(1):]), "sitio": "google"}

    m = re.search(r"\b(?:busca\w*|encontra\w*|donde esta)\s+(?:el |mi |un |los |mis )?"
                  r"(?:archivos?|documentos?|pdf)\s+(?:de |del |que se llama |llamado )?(.+)", t)
    if m and "tarjeta" not in t:
        return "buscar_archivos", {"texto": _limpiar(texto[m.start(1):])}

    m = re.match(r"\W*(?:abri|abrime|abre|abrir|ejecuta)\s+(?:el |la |los |las |mi |mis )?(.+)", t)
    if m and not re.match(r"(?:con|paso|un[ao]?\s+\S+\s+\S+\s+\S+)\b", m.group(1)) and not re.search(r"[:\n]\s", m.group(1)):
        return "abrir", {"nombre": _limpiar(texto[m.start(1):])}   # «abrí un debate sobre el clima» es para la IA

    m = re.search(r"\b(?:que hora (?:es|son|sera|tenes|tenemos)|(?:decime|me decis|sabes) la hora|la hora es)\b(.*)", t) or re.fullmatch(r"\W*(?:la )?hora()\W*", t)
    if m:
        donde = re.fullmatch(r"\s*(?:ahora\s+)?en\s+([a-z][a-z .]{1,40}?)(?:\s+ahora)?\W*", m.group(1))
        if donde:
            return "hora", {"ciudad": _limpiar(texto[m.start(1) + donde.start(1):m.start(1) + donde.end(1)])}
        if re.fullmatch(r"\W*(?:(?:ahora|ya|aca|por favor|che|timai)\W*)*", m.group(1)):
            return "hora", {}
    if re.search(r"\b(?:que dia es(?: hoy)?|que fecha (?:es|tenemos)(?: hoy)?|a que fecha estamos(?: hoy)?|(?:la )?fecha de hoy)\W*$", t):
        return "hora", {"fecha": True}

    if (c := buscador.clima(texto)) is not None:
        return "clima", c

    m = re.search(r"\b(?:cuanto es|cuanto da|calcula\w*)\s+(.+)", t)
    if m and _en_cuenta(m.group(1)):   # «cuánto es la mitad de un tercio» la piensa la IA
        return "calcular", {"cuenta": _limpiar(m.group(1))}
    return None


# ---------------------------------------------------------------- cuentas
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.Pow: operator.pow, ast.USub: operator.neg, ast.UAdd: operator.pos}


def _en_cuenta(cuenta):
    """La cuenta con números y signos, o None si hay algo que no es una cuenta."""
    c = re.sub(r"^(el|la)\s+", "", plano(cuenta))
    c = re.sub(r"(\d+(?:[.,]\d+)?)\s*(?:%|por ciento)\s+de\s+", r"\1/100*", c)
    for patron, op in ((r"\bdividido(?: por| entre)?\b", "/"), (r"\belevado a(?: la)?\b", "**"), (r"\bpor\b", "*"),
                       (r"(?<=\d)\s*x\s*(?=\d)", "*"), (r"\bmas\b", "+"), (r"\bmenos\b", "-"), (r"\^", "**")):
        c = re.sub(patron, op, c)
    c = c.replace(",", ".").replace("÷", "/").replace("×", "*").strip(" ?¿!¡=")
    return c if re.fullmatch(r"[\d\s.+\-*/()]{1,80}", c) and re.search(r"\d", c) else None


def calcular(cuenta):
    c = _en_cuenta(cuenta)
    if not c:
        raise ErrorAsistente("No entendí la cuenta. Probá con «cuánto es 25 por 4».")

    def ev(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Pow) and (abs(b) > 64 or abs(a) > 1e6):
                raise ErrorAsistente("Ese número es demasiado grande para mí.")
            return _OPS[type(n.op)](a, b)
        if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.operand))
        raise ErrorAsistente("No entendí la cuenta.")
    try:
        r = ev(ast.parse(c, mode="eval").body)
    except ZeroDivisionError:
        raise ErrorAsistente("No se puede dividir por cero.")
    except (SyntaxError, OverflowError):
        raise ErrorAsistente("No entendí la cuenta. Probá con «cuánto es 25 por 4».")
    return str(int(r)) if float(r).is_integer() else f"{r:.6g}".replace(".", ",")


# ---------------------------------------------------------------- ejecutar
class Asistente:
    def __init__(self, config, eventos, carpeta):
        self.config, self.eventos = config, eventos
        self.archivo = Path(carpeta) / "recordatorios.json"
        self._lock = threading.Lock()
        self._programas = None
        self._sono = None          # (cuándo, qué) lo último que sonó, por si dice «posponela»
        self._pendiente = None     # (cuándo se preguntó, qué recordar, tipo) si falta saber para cuándo
        self._encontrados = set()  # solo se pueden abrir archivos que salieron en una búsqueda
        self._parar = threading.Event()
        try:
            self.lista = json.loads(self.archivo.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.lista = []

    def arrancar(self):
        threading.Thread(target=self._reloj, daemon=True, name="recordatorios").start()
        threading.Thread(target=self.programas, daemon=True, name="programas").start()

    def detener(self):
        self._parar.set()

    # ---- programas y páginas
    def programas(self):
        """{nombre normalizado: (nombre, id)} de todo lo que hay en el menú Inicio."""
        if self._programas is None:
            try:
                r = subprocess.run(
                    ["powershell", "-NoProfile", "-NonInteractive", "-Command",
                     "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-StartApps | ConvertTo-Json -Compress"],
                    capture_output=True, timeout=30, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                datos = json.loads(r.stdout.decode("utf-8-sig"))
                datos = datos if isinstance(datos, list) else [datos]
                self._programas = {plano(d["Name"]): (d["Name"], d["AppID"]) for d in datos}
            except Exception:
                log.exception("No pude leer los programas del menú Inicio")
                return {}
        return self._programas

    def _programa(self, nombre):
        apps, n = self.programas(), plano(nombre)
        for buscado in APODOS.get(n, []) + [n]:
            if buscado in apps:
                return apps[buscado]
            palabra = re.compile(rf"\b{re.escape(buscado)}\b")
            con = [k for k in apps if palabra.search(k) and not re.search(r"desinstal|uninstall", k)]
            if con:
                return apps[min(con, key=len)]
        parecido = difflib.get_close_matches(n, list(apps), 1, 0.8)
        return apps[parecido[0]] if parecido else None

    def abrir(self, nombre=""):
        n = plano(nombre)
        carpeta = CARPETAS.get(re.sub(r"^carpeta (de )?(mis |las )?", "", n))
        if carpeta:
            self._lanzar(self._carpeta(carpeta))
            return f"Abro {nombre}."
        if re.fullmatch(r"(https?://)?[\w-]+(\.[\w-]+)+(/\S*)?", nombre) and not re.search(r"\.(exe|bat|cmd|lnk)$", n):
            self._lanzar(nombre if n.startswith("http") else "https://" + nombre)
            return f"Abro {nombre}."
        app = self._programa(nombre)
        if app:
            subprocess.Popen(["explorer.exe", "shell:AppsFolder\\" + app[1]])
            return f"Abro {app[0]}."
        if n in SITIOS:
            self._lanzar(SITIOS[n])
            return f"Abro {nombre}."
        raise ErrorAsistente(f"No encontré «{nombre}» entre tus programas. Fijate cómo se llama en el menú Inicio.")

    def _lanzar(self, que):
        os.startfile(str(que))

    @staticmethod
    def _carpeta(nombre):
        """Carpeta del usuario, aunque OneDrive la haya movido."""
        casa = Path.home()
        nube = os.environ.get("OneDrive")
        candidatas = ([Path(nube) / nombre] if nube else []) + [casa / nombre]
        if nube:
            en_es = {"Desktop": "Escritorio", "Documents": "Documentos", "Pictures": "Imágenes"}.get(nombre)
            if en_es:
                candidatas.insert(1, Path(nube) / en_es)
        return next((c for c in candidatas if c.is_dir()), casa)

    def buscar_web(self, texto="", sitio="google"):
        if not texto:
            raise ErrorAsistente("Decime qué querés buscar.")
        nombre, url = BUSCA_EN.get(sitio) or BUSCA_EN["google"]
        self._lanzar(url.format(urllib.parse.quote(texto, safe="")))
        return f"Busco «{texto}» en {nombre}."

    # ---- archivos
    def buscar_archivos(self, texto=""):
        palabras = [p for p in plano(texto).split() if p not in ("de", "del", "la", "el", "los", "las", "en", "y")]
        if not palabras:
            raise ErrorAsistente("Decime el nombre del archivo.")
        limite, hallados, vistas = time.time() + 6, [], set()
        for nombre in dict.fromkeys(CARPETAS.values()):
            for carpeta in {self._carpeta(nombre), Path.home() / nombre}:
                if carpeta in vistas or carpeta == Path.home() or not carpeta.is_dir():
                    continue
                vistas.add(carpeta)
                for raiz, dirs, archivos in os.walk(carpeta):
                    dirs[:] = [d for d in dirs if not d.startswith((".", "$")) and d not in ("node_modules", "__pycache__", ".venv")]
                    for a in archivos:
                        if all(p in plano(a) for p in palabras):
                            ruta = os.path.join(raiz, a)
                            try:
                                hallados.append((os.path.getmtime(ruta), ruta))
                            except OSError:
                                pass
                    if time.time() > limite:
                        break
        rutas = [r for _, r in sorted(hallados, reverse=True)[:8]]
        self._encontrados.update(rutas)
        return [{"nombre": os.path.basename(r), "carpeta": os.path.basename(os.path.dirname(r)), "ruta": r} for r in rutas]

    def abrir_archivo(self, ruta=""):
        if ruta not in self._encontrados or not os.path.isfile(ruta):
            raise ErrorAsistente("Ese archivo ya no está. Buscalo de nuevo.")
        if os.path.splitext(ruta)[1].lower() in EJECUTABLES:
            subprocess.Popen(f'explorer.exe /select,"{ruta}"')
            return "Es un programa: te muestro dónde está y lo abrís vos."
        self._lanzar(ruta)
        return f"Abro «{os.path.basename(ruta)}»."

    # ---- hora y clima
    @staticmethod
    def hora(fecha=False, ciudad=""):
        if ciudad:
            return Asistente._hora_en(ciudad)
        a = datetime.now()
        if fecha:
            return f"Hoy es {DIAS[a.weekday()]} {a.day} de {MESES[a.month - 1]} de {a.year}."
        return f"{'Es' if a.hour in (1, 13) else 'Son'} las {a:%H:%M}.".replace("Es las", "Es la")

    @staticmethod
    def _hora_en(ciudad):
        try:
            g = Asistente._json("https://geocoding-api.open-meteo.com/v1/search?count=1&language=es&name=" + urllib.parse.quote(ciudad))
            if not g.get("results"):
                raise ErrorAsistente(f"No encontré «{ciudad}». Probá con el nombre de una ciudad.")
            lugar = g["results"][0]
            d = Asistente._json("https://api.open-meteo.com/v1/forecast?timezone=auto&forecast_days=1&current=temperature_2m"
                                f"&latitude={lugar['latitude']}&longitude={lugar['longitude']}")
        except OSError:
            raise ErrorAsistente("No pude averiguar la hora de ahí. Fijate si hay internet.")
        a, aca = datetime.now(timezone.utc) + timedelta(seconds=d["utc_offset_seconds"]), datetime.now()
        dia = {1: " (allá ya es mañana)", -1: " (allá todavía es ayer)"}.get((a.date() - aca.date()).days, "")
        pais = f", {lugar['country']}" if lugar.get("country") and lugar["country"] != lugar["name"] else ""
        return f"En {lugar['name']}{pais} {'es' if a.hour in (1, 13) else 'son'} las {a:%H:%M}{dia}.".replace("es las", "es la")

    def clima(self, ciudad="", manana=False):
        ciudad = ciudad or (self.config.get("asistente") or {}).get("ciudad") or "Montevideo"
        try:
            g = self._json("https://geocoding-api.open-meteo.com/v1/search?count=10&language=es&name="
                           + urllib.parse.quote(ciudad))
            if not g.get("results"):
                raise ErrorAsistente(f"No encontré la ciudad «{ciudad}».")
            # Hay muchas ciudades que se llaman igual: primero la del país de esta PC.
            pais = (locale.getlocale()[0] or "").split("_")[-1].upper()
            nombres = {"URUGUAY": "UY", "ARGENTINA": "AR"}
            pais = nombres.get(pais, pais)
            lugar = next((x for x in g["results"] if x.get("country_code") == pais), g["results"][0])
            d = self._json("https://api.open-meteo.com/v1/forecast?timezone=auto&forecast_days=2"
                           f"&latitude={lugar['latitude']}&longitude={lugar['longitude']}"
                           "&current=temperature_2m,weather_code"
                           "&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max")
        except OSError:
            raise ErrorAsistente("No pude consultar el clima. Fijate si hay internet.")
        hoy = d["daily"]
        if manana:
            return (f"Mañana en {lugar['name']}: mínima {hoy['temperature_2m_min'][1]:.0f}, máxima "
                    f"{hoy['temperature_2m_max'][1]:.0f} °C y {hoy['precipitation_probability_max'][1] or 0:.0f}% "
                    "de probabilidad de lluvia.")
        return (f"En {lugar['name']} hay {d['current']['temperature_2m']:.0f} °C, "
                f"{CLIMA.get(d['current']['weather_code'], 'con tiempo variable')}. "
                f"Hoy: mínima {hoy['temperature_2m_min'][0]:.0f}, máxima {hoy['temperature_2m_max'][0]:.0f} "
                f"y {hoy['precipitation_probability_max'][0] or 0:.0f}% de probabilidad de lluvia.")

    @staticmethod
    def _json(url):
        u = urllib.parse.urlsplit(url)
        # Primero por IPv4: en muchas casas el IPv6 está roto y hay que esperar 8 s a que falle.
        for origen in (("0.0.0.0", 0), None):
            con = http.client.HTTPSConnection(u.netloc, timeout=8, source_address=origen)
            try:
                con.request("GET", f"{u.path}?{u.query}", headers={"User-Agent": "Timai"})
                r = con.getresponse()
                if r.status != 200:
                    raise OSError(f"respuesta {r.status}")
                return json.loads(r.read())
            except (OSError, http.client.HTTPException) as e:
                error = e
            finally:
                con.close()
        raise OSError(str(error))

    # ---- recordatorios
    @staticmethod
    def _cuando(ts):
        a, hoy = datetime.fromtimestamp(ts), datetime.now().date()
        dias = (a.date() - hoy).days
        dia = {0: "hoy", 1: "mañana"}.get(dias, f"el {DIAS[a.weekday()]} {a.day}" + (f" de {agenda.MESES[a.month - 1]}" if dias > 6 else ""))
        return f"{dia} a las {a:%H:%M}"

    def recordar(self, cuando=None, texto="", tipo="recordatorio", error=None, falta=False, repite=None, mas=()):
        if error or not cuando:
            self._pendiente = (time.time(), texto, tipo) if falta else None
            raise ErrorAsistente(error or "¿Para cuándo?")
        self._pendiente = None
        with self._lock:
            if len(self.lista) + 1 + len(mas) > 200:
                raise ErrorAsistente("Ya tenés 200 recordatorios. Borrá alguno primero.")
            for c in (cuando, *mas):
                self.lista.append({"id": uuid.uuid4().hex[:8], "cuando": c, "texto": texto, "tipo": tipo, **({"repite": repite} if repite else {})})
            self.lista.sort(key=lambda r: r["cuando"])
            self._guardar()
        if repite:
            return f"Listo, te aviso {agenda.decir(repite)}" + (f": {texto}." if texto else ".") + f" La próxima es {self._cuando(cuando)}."
        falta = cuando - time.time()
        momento = f"en {round(falta)} segundos" if falta < 90 else self._cuando(cuando)
        if mas:
            momento += " y " + ", ".join(datetime.fromtimestamp(c).strftime("%H:%M") for c in mas)
        return f"Listo, te aviso {momento}" + (f": {texto}." if texto else ".")

    def _momento(self, r):
        return agenda.decir(r["repite"]).capitalize() + f" · la próxima, {self._cuando(r['cuando'])}" if r.get("repite") else self._cuando(r["cuando"])

    def completar(self, texto):
        """Timai preguntó «¿para cuándo?» y esto es la respuesta: se arma el pedido entero. Si no lo es, queda como vino."""
        p = self._pendiente
        if not p or time.time() - p[0] > 180:
            return texto
        t = plano(texto)
        texto = agenda.respuesta(texto, t)
        t = plano(texto)
        if len(t) > 70 or not agenda.tiene_cuando(t) or agenda.entender(texto, t, datetime.now()):
            return texto
        self._pendiente = None
        return f"{'alarma' if p[2] == 'alarma' else 'recordame'} {p[1]} {texto}"

    @staticmethod
    def _es_a_las(r, hora):
        """«la de las 7» puede ser la de las 07:00 o la de las 19:00."""
        h = datetime.fromtimestamp(r["cuando"]).strftime("%H:%M")
        return h == hora or int(hora[:2]) < 12 and h == f"{int(hora[:2]) + 12:02d}{hora[2:]}"

    def posponer(self, minutos=10, sino=None):
        """«Posponela»: lo último que sonó, de nuevo en un rato."""
        cuando, r = self._sono or (0, None)
        if (not r or time.time() - cuando > 3600) and sino:
            return self.mover(**sino)
        if not r or time.time() - cuando > 3600:
            raise ErrorAsistente("No sonó nada en la última hora. Decime, por ejemplo: «recordame en 10 minutos sacar la pizza».")
        self._sono = None
        return self.recordar(time.time() + max(1, min(minutos, 1440)) * 60, r["texto"], r["tipo"])

    def _sin_decir_cual(self, cual):
        """«Cancelá la alarma»: si hay una sola, es esa. Si hay más, pregunta."""
        alarmas = cual.startswith("alarma")
        van = [r for r in self.lista if (r["tipo"] == "alarma") == alarmas]
        if not van:
            raise ErrorAsistente("No tenés ninguna alarma puesta." if alarmas else "No tenés recordatorios.")
        if len(van) > 1 and cual != "alarmas":
            raise ErrorAsistente(("Tenés más de una: " if alarmas else "Tenés más de uno: ") + ", ".join(f"«{r['texto'] or r['tipo']}» ({self._cuando(r['cuando'])})" for r in van[:5]) + ". Decime cuál borro.")
        self.lista = [r for r in self.lista if r not in van]
        self._guardar()
        return f"Borré {len(van)} alarmas." if len(van) > 1 else f"Borré «{van[0]['texto'] or van[0]['tipo']}», {self._cuando(van[0]['cuando'])}."

    def olvidar(self, texto="", hora="", cual=""):
        if cual:
            with self._lock:
                return self._sin_decir_cual(cual)
        palabras = {x for x in re.findall(r"\w+", plano(texto)) if len(x) > 2}
        with self._lock:
            van = [r for r in self.lista if hora and self._es_a_las(r, hora) or palabras and palabras <= set(re.findall(r"\w+", plano(r["texto"])))]
            if not van and hora:
                raise ErrorAsistente(f"No encontré ninguno a las {hora}.")
            if hora and len(van) > 1:
                raise ErrorAsistente("Tenés más de uno a esa hora: " + ", ".join(f"«{r['texto'] or r['tipo']}» ({self._cuando(r['cuando'])})" for r in van[:5]) + ". Decime cuál borro.")
            if not van:
                raise ErrorAsistente(f"No encontré ningún recordatorio de «{texto}».")
            self.lista = [r for r in self.lista if r not in van]
            self._guardar()
        return f"Borré «{van[0]['texto'] or van[0]['tipo']}»." if len(van) == 1 else f"Borré {len(van)} recordatorios de «{texto}»."

    def mover(self, texto="", hora="", cuando=None, alarma=False, dia=True, reloj=True, clara=True):
        """Cambia para cuándo es uno que ya está. Si no queda claro cuál, pregunta en vez de adivinar."""
        palabras = {x for x in re.findall(r"\w+", plano(texto)) if len(x) > 2}
        with self._lock:
            van = [r for r in self.lista if palabras <= set(re.findall(r"\w+", plano(r["texto"])))]
            if hora:
                van = [r for r in van if self._es_a_las(r, hora)]
            if alarma and any(r["tipo"] == "alarma" for r in van):
                van = [r for r in van if r["tipo"] == "alarma"]
            if not van:
                raise ErrorAsistente("No encontré cuál querés cambiar. Pedime «mis recordatorios» y decime el nombre.")
            if len(van) > 1:
                raise ErrorAsistente("Tenés más de uno así: " + ", ".join(f"«{r['texto'] or r['tipo']}» ({self._cuando(r['cuando'])})" for r in van[:5]) + ". ¿Cuál cambio?")
            r, nueva, ahora = van[0], datetime.fromtimestamp(cuando), datetime.now()
            vieja = datetime.fromtimestamp(r["cuando"])
            if not reloj:      # «para mañana»: la misma hora
                nueva = nueva.replace(hour=vieja.hour, minute=vieja.minute)
            elif not clara:    # «a las 8»: de mañana o de tarde, como estaba
                nueva = min((nueva.replace(hour=nueva.hour % 12 + x) for x in (0, 12)), key=lambda n: abs(n.hour * 60 + n.minute - vieja.hour * 60 - vieja.minute))
            if not dia:        # solo cambió la hora: el mismo día
                nueva = vieja.replace(hour=nueva.hour, minute=nueva.minute, second=0, microsecond=0)
                if nueva <= ahora:
                    nueva = nueva.replace(year=ahora.year, month=ahora.month, day=ahora.day)
                    nueva += timedelta(days=1 if nueva <= ahora else 0)
            if nueva <= ahora:
                raise ErrorAsistente("Esa hora ya pasó. Decime otra.")
            cuando = nueva.timestamp()
            rep = dict(r.get("repite") or {})
            if rep.get("cada") or len(rep.get("horas") or []) > 1:
                raise ErrorAsistente(f"«{r['texto'] or r['tipo']}» suena varias veces por día. Borralo y pedímelo de nuevo con el horario que quieras.")
            if rep:   # si se repite, cambia la hora de todas las veces
                rep.update({"horas": [f"{nueva:%H:%M}"]} if "horas" in rep else {"hora": f"{nueva:%H:%M}"})
                r["repite"], cuando = rep, agenda.proxima(rep).timestamp()
            r["cuando"] = cuando
            self.lista.sort(key=lambda x: x["cuando"])
            self._guardar()
        return f"Listo, cambié «{r['texto'] or r['tipo']}»: {self._momento(r)[:1].lower()}{self._momento(r)[1:]}."

    def proximo(self):
        with self._lock:
            return dict(self.lista[0]) if self.lista else None

    def recordatorios(self):
        with self._lock:
            if not self.lista:
                return "No tenés recordatorios ni alarmas."
            return "Tenés:\n" + "\n".join(f"• {self._momento(r)}: {r['texto'] or r['tipo']}" for r in self.lista)

    def borrar_recordatorios(self):
        with self._lock:
            n, self.lista = len(self.lista), []
            self._guardar()
        return f"Borré {n} recordatorio{'s' if n != 1 else ''}." if n else "No había recordatorios."

    def _guardar(self):
        self.archivo.parent.mkdir(parents=True, exist_ok=True)
        temporal = self.archivo.with_suffix(".tmp")
        temporal.write_text(json.dumps(self.lista, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(temporal, self.archivo)
        self.eventos.publicar("recordatorios", self.publica())

    def publica(self):
        return [{**r, "momento": self._momento(r)} for r in self.lista]

    def borrar_recordatorio(self, id=""):
        with self._lock:
            self.lista = [r for r in self.lista if r["id"] != id]
            self._guardar()
        return "Borrado."

    def _reloj(self):
        while not self._parar.wait(1):
            try:
                self.revisar()
            except Exception:  # un error puntual no puede dejar mudas las alarmas
                log.exception("No pude revisar los recordatorios")

    def revisar(self):
        ahora = time.time()
        with self._lock:
            vencidos = [r for r in self.lista if r["cuando"] <= ahora]
            if not vencidos:
                return
            quedan = [r for r in self.lista if r["cuando"] > ahora]
            for r in vencidos:   # los que se repiten vuelven a la lista con su próxima vez
                siguiente = agenda.proxima(r["repite"], datetime.fromtimestamp(ahora)) if r.get("repite") else None
                if siguiente:
                    quedan.append({**r, "cuando": siguiente.timestamp()})
            self.lista = sorted(quedan, key=lambda r: r["cuando"])
            self._guardar()
        for r in vencidos:
            tarde = " (era " + self._cuando(r["cuando"]) + ", la PC estaba apagada)" if ahora - r["cuando"] > 120 else ""
            if (r.get("repite") or {}).get("cada") and ahora - r["cuando"] > 120:
                continue   # «cada hora» con la PC apagada: no tiene sentido avisar la que ya pasó
            self._sono = (ahora, r)
            self.eventos.publicar("recordatorio", {**r, "tarde": tarde.strip()})
            self.eventos.aviso("⏰ " + (r["texto"] or "¡Se cumplió el tiempo!") + tarde, "alerta")
            self._sonar()

    @staticmethod
    def _sonar():
        try:
            import winsound
            winsound.PlaySound("SystemExclamation", winsound.SND_ALIAS | winsound.SND_ASYNC)
        except Exception:
            pass
