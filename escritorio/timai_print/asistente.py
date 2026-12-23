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
from datetime import datetime, timedelta
from pathlib import Path

log = logging.getLogger("timai.asistente")

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
         "octubre", "noviembre", "diciembre"]

SITIOS = {
    "youtube": "https://www.youtube.com", "google": "https://www.google.com", "gmail": "https://mail.google.com",
    "instagram": "https://www.instagram.com", "facebook": "https://www.facebook.com", "tiktok": "https://www.tiktok.com",
    "netflix": "https://www.netflix.com", "whatsapp": "https://web.whatsapp.com", "makerworld": "https://makerworld.com",
    "wikipedia": "https://es.wikipedia.org", "github": "https://github.com", "timaitec": "https://timaitec.com",
    "timai tec": "https://timaitec.com", "mercado libre": "https://www.mercadolibre.com.uy",
}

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

NUMEROS = {"un": 1, "una": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7,
           "ocho": 8, "nueve": 9, "diez": 10, "quince": 15, "veinte": 20, "treinta": 30, "cuarenta": 40,
           "media": 0.5}
_NUM = r"(\d+(?:[.,]\d+)?|" + "|".join(NUMEROS) + ")"
_DURACION = re.compile(rf"\b(?:en|de|dentro de)\s+{_NUM}\s+(segundos?|seg|minutos?|min|horas?|hs|h)\b( y media)?")
_HORA = re.compile(r"\ba las?\s+(\d{1,2})(?:\s*[:.]\s*(\d{2})|\s+y\s+(media|cuarto))?"
                   r"(?:\s*(?:hs|horas))?(?:\s+de la\s+(manana|tarde|noche))?")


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

    r = _recordatorio(texto, t, ahora or datetime.now())
    if r:
        return r

    m = re.search(r"\b(?:busca\w*|googlea\w*)\s+(?:en\s+)?(youtube|google|internet|la web)\s+(.+)", t)
    if m:
        return "buscar_web", {"texto": _limpiar(texto[m.start(2):]),
                              "sitio": "youtube" if m.group(1) == "youtube" else "google"}
    m = re.search(r"\bbusca\w*\s+(.+?)\s+en\s+(youtube|google|internet|la web)\W*$", t)
    if m:
        return "buscar_web", {"texto": _limpiar(texto[m.start(1):m.end(1)]),
                              "sitio": "youtube" if m.group(2) == "youtube" else "google"}
    m = re.search(r"\bgooglea\w*\s+(.+)", t)
    if m:
        return "buscar_web", {"texto": _limpiar(texto[m.start(1):]), "sitio": "google"}

    m = re.search(r"\b(?:busca\w*|encontra\w*|donde esta)\s+(?:el |mi |un |los |mis )?"
                  r"(?:archivos?|documentos?|pdf)\s+(?:de |del |que se llama |llamado )?(.+)", t)
    if m and "tarjeta" not in t:
        return "buscar_archivos", {"texto": _limpiar(texto[m.start(1):])}

    m = re.match(r"\W*(?:abri|abrime|abre|abrir|ejecuta)\s+(?:el |la |los |las |mi |mis )?(.+)", t)
    if m:
        return "abrir", {"nombre": _limpiar(texto[m.start(1):])}

    if re.search(r"\b(que hora|la hora es|decime la hora)\b", t):
        return "hora", {}
    if re.search(r"\b(que dia es|que fecha|fecha de hoy)\b", t):
        return "hora", {"fecha": True}

    if re.search(r"\b(clima|pronostico|va a llover|llueve|que tiempo hace|que temperatura hace|hace frio|hace calor)\b", t):
        m = re.search(r"\b(?:clima|pronostico|llover|llueve|hace|frio|calor)\b.*?\ben\s+([a-z][a-z .]+)", t)
        ciudad = _limpiar(texto[m.start(1):m.end(1)]) if m else ""
        return "clima", {"ciudad": re.sub(r"\s+(hoy|ahora|mañana|manana)$", "", ciudad, flags=re.I),
                         "manana": bool(re.search(r"\bmanana\b", t))}

    m = re.search(r"\b(?:cuanto es|cuanto da|calcula\w*)\s+(.+)", t)
    if m:
        return "calcular", {"cuenta": _limpiar(m.group(1))}
    return None


def _numero(s):
    return NUMEROS[s] if s in NUMEROS else float(s.replace(",", "."))


def _recordatorio(texto, t, ahora):
    if re.search(r"\b(que|mis|ver|mostra\w*|tengo)\b.*\b(recordatorios?|alarmas?)\b", t) and \
            not re.search(r"\b(borra|cancela|saca|elimina)", t):
        return "recordatorios", {}
    if re.search(r"\b(borra|cancela|saca|elimina)\w*\b.*\b(recordatorios?|alarmas?|temporizador(?:es)?|timers?)\b", t):
        return "borrar_recordatorios", {}

    m = re.search(r"\b(recorda(?:me|r)?|recordatorio|avisa(?:me)?|desperta(?:me)?|alarma|temporizador|timer)\b", t)
    if not m:
        return None
    con_hora = _DURACION.search(t) or _HORA.search(t)
    if not con_hora and re.search(r"\b(termin\w*|impresion|pieza|impresora)\b", t):
        return None  # «avisame cuando termine»: eso ya lo hace la impresora
    tipo = "alarma" if m.group(1).startswith(("alarma", "desperta", "temporizador", "timer")) else "recordatorio"

    tramos = [m.span()]
    d, h = _DURACION.search(t), _HORA.search(t)
    if d:
        n = _numero(d.group(1)) + (0.5 if d.group(3) else 0)
        unidad = d.group(2)[0]
        cuando = ahora + timedelta(seconds=n * {"s": 1, "m": 60, "h": 3600}[unidad])
        tramos.append(d.span())
    elif h:
        hora = int(h.group(1))
        minuto = int(h.group(2) or {"media": 30, "cuarto": 15}.get(h.group(3), 0))
        if hora > 23 or minuto > 59:
            return "recordar", {"error": "Esa hora no existe. Probá con «a las 18:30»."}
        parte = h.group(4)
        if parte in ("tarde", "noche") and hora < 12:
            hora += 12
        cuando = ahora.replace(hour=hora, minute=minuto, second=0, microsecond=0)
        dia = re.search(r"\b(pasado manana|(?<!la )manana)\b", t)
        if dia:
            cuando += timedelta(days=2 if dia.group(1).startswith("pasado") else 1)
            tramos.append(dia.span())
        elif cuando <= ahora:
            # «a las 7» dicho a las 15: si no aclaró, la próxima vez que el reloj marque las 7.
            if not parte and hora < 12 and cuando + timedelta(hours=12) > ahora and tipo == "recordatorio":
                cuando += timedelta(hours=12)
            else:
                cuando += timedelta(days=1)
        tramos.append(h.span())
    else:
        return "recordar", {"error": "¿Para cuándo? Decime «en 10 minutos» o «a las 18:30»."}

    # Lo que queda del texto original, sin el pedido ni la hora, es el mensaje.
    resto = list(texto)
    for a, b in tramos:
        resto[a:b] = " " * (b - a)
    msg = _limpiar("".join(resto))
    for _ in range(3):
        msg = _limpiar(re.sub(r"^(que|de que|de|para|por favor|un|una|pon[eé]|ponme|poneme|me)\b\s*", "", msg, flags=re.I))
    msg = _limpiar(re.sub(r"\s+(por favor|para|de|que)$", "", msg, flags=re.I))
    return "recordar", {"cuando": cuando.timestamp(), "texto": msg, "tipo": tipo}


# ---------------------------------------------------------------- cuentas
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.Pow: operator.pow, ast.USub: operator.neg, ast.UAdd: operator.pos}


def calcular(cuenta):
    c = re.sub(r"^(el|la)\s+", "", plano(cuenta))
    c = re.sub(r"(\d+(?:[.,]\d+)?)\s*(?:%|por ciento)\s+de\s+", r"\1/100*", c)
    for patron, op in ((r"\bdividido(?: por| entre)?\b", "/"), (r"\belevado a(?: la)?\b", "**"), (r"\bpor\b", "*"),
                       (r"(?<=\d)\s*x\s*(?=\d)", "*"), (r"\bmas\b", "+"), (r"\bmenos\b", "-"), (r"\^", "**")):
        c = re.sub(patron, op, c)
    c = c.replace(",", ".").replace("÷", "/").replace("×", "*").strip()
    if not re.fullmatch(r"[\d\s.+\-*/()]{1,80}", c):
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
        q = urllib.parse.quote_plus(texto)
        self._lanzar(f"https://www.youtube.com/results?search_query={q}" if sitio == "youtube"
                     else f"https://www.google.com/search?q={q}")
        return f"Busco «{texto}» en {'YouTube' if sitio == 'youtube' else 'Google'}."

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
    def hora(fecha=False):
        a = datetime.now()
        if fecha:
            return f"Hoy es {DIAS[a.weekday()]} {a.day} de {MESES[a.month - 1]} de {a.year}."
        return f"{'Es' if a.hour in (1, 13) else 'Son'} las {a:%H:%M}.".replace("Es las", "Es la")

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
        dia = {0: "hoy", 1: "mañana"}.get(dias, f"el {DIAS[a.weekday()]} {a.day}")
        return f"{dia} a las {a:%H:%M}"

    def recordar(self, cuando=None, texto="", tipo="recordatorio", error=None):
        if error or not cuando:
            raise ErrorAsistente(error or "¿Para cuándo?")
        with self._lock:
            self.lista.append({"id": uuid.uuid4().hex[:8], "cuando": cuando, "texto": texto, "tipo": tipo})
            self.lista.sort(key=lambda r: r["cuando"])
            self._guardar()
        falta = cuando - time.time()
        momento = f"en {round(falta)} segundos" if falta < 90 else self._cuando(cuando)
        return f"Listo, te aviso {momento}" + (f": {texto}." if texto else ".")

    def recordatorios(self):
        with self._lock:
            if not self.lista:
                return "No tenés recordatorios ni alarmas."
            return "Tenés:\n" + "\n".join(f"• {self._cuando(r['cuando'])}: {r['texto'] or r['tipo']}" for r in self.lista)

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
        return [{**r, "momento": self._cuando(r["cuando"])} for r in self.lista]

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
            self.lista = [r for r in self.lista if r["cuando"] > ahora]
            self._guardar()
        for r in vencidos:
            tarde = " (era " + self._cuando(r["cuando"]) + ", la PC estaba apagada)" if ahora - r["cuando"] > 120 else ""
            self.eventos.publicar("recordatorio", r)
            self.eventos.aviso("⏰ " + (r["texto"] or "¡Se cumplió el tiempo!") + tarde, "alerta")
            self._sonar()

    @staticmethod
    def _sonar():
        try:
            import winsound
            winsound.PlaySound("SystemExclamation", winsound.SND_ALIAS | winsound.SND_ASYNC)
        except Exception:
            pass
