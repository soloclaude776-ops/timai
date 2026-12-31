"""Taller de código: leer y cambiar los archivos de la carpeta de un proyecto.

Reglas: nunca se sale de la carpeta del proyecto, la IA solo PROPONE cambios (los acepta el usuario), antes de
pisar un archivo se guarda la versión anterior y lo que se borra va a la Papelera. No ejecuta programas.
"""

import ctypes
import ctypes.wintypes
import os
import re
import subprocess
import time
from pathlib import Path

from . import lectura, paginas
from .asistente import EJECUTABLES, Asistente

IGNORAR = {"node_modules", "__pycache__", ".git", ".venv", "venv", ".idea", ".vscode", "dist", "build", ".next",
           "$RECYCLE.BIN", "System Volume Information"}
# Archivos con claves: se pueden abrir y editar, pero nunca viajan a la IA ni los puede leer la vista previa.
SECRETO = re.compile(r"(^|/)(\.env(\..*)?|\.npmrc|\.netrc|\.git-credentials|id_(rsa|dsa|ecdsa|ed25519)|"
                     r"[^/]*(credencial|credential|secret|password|contrase)[^/]*\.(json|txt|ya?ml|ini|toml)|[^/]*\.(pem|key|pfx|p12|kdbx))$|"
                     r"(^|/)\.(git|ssh|aws)/", re.I)
# Un PDF o un Word con claves tampoco viaja, se llame como se llame la carpeta.
DOC_SECRETO = re.compile(r"credencial|credential|password|contrase|\bsecretos?\b|\b(mis|las|tus) claves\b|\bclaves\.", re.I)
DOCUMENTOS = {"pdf", "docx", "xlsx", "pptx", "odt", "ods", "odp"}
MAX_TEXTO = 400_000
MAX_ARCHIVOS = 600
RESERVADOS = re.compile(r"^(con|prn|aux|nul|com\d|lpt\d)(\..*)?$", re.I)


class ErrorTaller(Exception):
    pass


def carpeta_base():
    """Donde se crean los proyectos nuevos: Documentos\\Timai."""
    return Asistente._carpeta("Documents") / "Timai"


def crear_carpeta(nombre):
    limpio = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", nombre)
    limpio = re.sub(r"\s+", " ", limpio).strip(" .")[:60] or "Proyecto"
    if RESERVADOS.match(limpio):
        limpio += " 1"
    base, destino, n = carpeta_base(), None, 1
    while destino is None or destino.exists():
        destino = base / (limpio if n == 1 else f"{limpio} {n}")
        n += 1
    destino.mkdir(parents=True)
    return str(destino)


def validar_carpeta(ruta):
    """Una carpeta elegida por el usuario: que exista y que no sea medio disco."""
    p = Path(str(ruta))
    if not p.is_absolute() or not p.is_dir():
        raise ErrorTaller("Esa carpeta no existe.")
    p = p.resolve()
    prohibidas = {Path.home().resolve(), Path(p.anchor)}
    for v in ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramData", "APPDATA", "LOCALAPPDATA"):
        if os.environ.get(v):
            prohibidas.add(Path(os.environ[v]).resolve())
    sistema = Path(os.environ.get("SystemRoot", r"C:\Windows")).resolve()
    if p in prohibidas or p == sistema or sistema in p.parents:
        raise ErrorTaller("Elegí una carpeta más chica: esa tiene cosas del sistema o de toda tu PC.")
    return str(p)


class Taller:
    def __init__(self, almacen):
        self.almacen = almacen
        self.rehechas = {}   # (proyecto, archivo) -> lo que sacó «Deshacer»
        self._leidos = {}    # (ruta, tamaño, fecha) -> (texto, por qué no se pudo, palabras): un PDF se lee una sola vez

    def _base(self, pid):
        p = self.almacen.proyecto(pid)
        if not p:
            raise ErrorTaller("Ese proyecto no existe.")
        if not p["carpeta"] or not Path(p["carpeta"]).is_dir():
            raise ErrorTaller("La carpeta de este proyecto no está. Elegí otra en los ajustes del proyecto.")
        return Path(p["carpeta"]).resolve()

    def ruta(self, pid, ruta, escribir=False):
        base = self._base(pid)
        partes = [x for x in str(ruta or "").replace("\\", "/").split("/") if x not in ("", ".")]
        if not partes or any(x == ".." or ":" in x or RESERVADOS.match(x) or re.search(r'[<>"|?*\x00-\x1f]', x)
                             or x != x.rstrip(" .") for x in partes):
            raise ErrorTaller("Ese nombre de archivo no se puede usar.")
        p = (base / "/".join(partes)).resolve()
        if base not in p.parents:  # accesos directos o enlaces que apuntan afuera
            raise ErrorTaller("Ese archivo está fuera de la carpeta del proyecto.")
        if escribir and ".git" in (x.lower() for x in p.relative_to(base).parts):   # ya resuelta: «GIT~1» también es .git
            raise ErrorTaller("La carpeta .git no se toca desde acá.")
        return p

    # ---------------------------------------------------------------- leer
    def arbol(self, pid):
        base, salida = self._base(pid), []
        for raiz, dirs, archivos in os.walk(base):
            dirs[:] = sorted((d for d in dirs if d not in IGNORAR), key=str.lower)
            rel = Path(raiz).relative_to(base).as_posix()
            prefijo = "" if rel == "." else rel + "/"
            salida += [{"ruta": prefijo + d, "carpeta": True} for d in dirs]
            for a in sorted(archivos, key=str.lower):
                try:
                    tam = os.path.getsize(os.path.join(raiz, a))
                except OSError:
                    continue
                salida.append({"ruta": prefijo + a, "carpeta": False, "tam": tam})
            if len(salida) >= MAX_ARCHIVOS:
                return salida[:MAX_ARCHIVOS], True
        return salida, False

    def leer(self, pid, ruta):
        p = self.ruta(pid, ruta)
        if not p.is_file():
            raise ErrorTaller(f"«{ruta}» no existe.")
        if p.stat().st_size > MAX_TEXTO:
            raise ErrorTaller("Ese archivo es muy grande para abrirlo acá.")
        datos = p.read_bytes()
        if b"\0" in datos[:4000]:
            raise ErrorTaller("Ese archivo no es de texto.")
        try:
            return datos.decode("utf-8-sig")
        except UnicodeDecodeError:
            return datos.decode("cp1252", "replace")

    def _leer_o_nada(self, pid, ruta):
        return self.leer(pid, ruta) if self.ruta(pid, ruta).is_file() else None

    # ---------------------------------------------------------------- escribir
    def guardar(self, pid, ruta, contenido, esperado=None, nuevo=False):
        """`esperado`: lo que había cuando se propuso el cambio. Si el archivo cambió desde entonces, no lo pisa."""
        p = self.ruta(pid, ruta, escribir=True)
        if len(contenido) > MAX_TEXTO:
            raise ErrorTaller("El archivo es demasiado grande.")
        if nuevo and p.exists():
            raise ErrorTaller(f"Ya existe «{ruta}».")
        anterior = self._leer_o_nada(pid, ruta)
        if esperado is not None and _saltos(anterior or "") != _saltos(esperado):
            raise ErrorTaller(f"«{ruta}» cambió desde que se propuso esto. Pedilo de nuevo para no pisar tus cambios.")
        if anterior is not None and _saltos(anterior) == _saltos(contenido):
            return
        crlf = anterior is not None and b"\r\n" in p.read_bytes()
        self.almacen.guardar_version(pid, self._rel(pid, p), anterior)
        self.rehechas.pop((pid, self._rel(pid, p)), None)
        p.parent.mkdir(parents=True, exist_ok=True)
        texto = _saltos(contenido)
        temporal = p.with_name(p.name + ".timai-tmp")
        temporal.write_bytes((texto.replace("\n", "\r\n") if crlf else texto).encode("utf-8"))
        os.replace(temporal, p)
        self.almacen.tocar_proyecto(pid)

    def _rel(self, pid, p):
        return p.relative_to(self._base(pid)).as_posix()

    def deshacer(self, pid, ruta):
        p = self.ruta(pid, ruta, escribir=True)
        v = self.almacen.sacar_version(pid, self._rel(pid, p))
        if not v:
            raise ErrorTaller("No hay una versión anterior guardada de ese archivo.")
        habia = self._leer_o_nada(pid, ruta)   # lo que había queda a mano para «Rehacer», también si lo cambiaste en otro programa
        self.rehechas.setdefault((pid, self._rel(pid, p)), []).append(habia)
        if v["contenido"] is None:
            if p.exists():   # va a la Papelera: si adentro había algo tuyo, no se pierde
                a_la_papelera(p)
            return None
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(v["contenido"].encode("utf-8"))
        return v["contenido"]

    def rehacer(self, pid, ruta):
        clave = (pid, self._rel(pid, self.ruta(pid, ruta, escribir=True)))
        pila = self.rehechas.get(clave) or []
        if not pila or pila[-1] is None:
            raise ErrorTaller("No hay nada para rehacer en ese archivo.")
        contenido = pila.pop()
        self.guardar(pid, ruta, contenido)     # guardar() olvida la pila: se repone lo que quedaba
        if pila:
            self.rehechas[clave] = pila
        return contenido

    def crear_carpeta(self, pid, ruta):
        self.ruta(pid, ruta, escribir=True).mkdir(parents=True, exist_ok=True)

    def renombrar(self, pid, ruta, nueva):
        a, b = self.ruta(pid, ruta, escribir=True), self.ruta(pid, nueva, escribir=True)
        if not a.exists():
            raise ErrorTaller(f"«{ruta}» no existe.")
        if b.exists():
            raise ErrorTaller(f"Ya existe «{nueva}».")
        b.parent.mkdir(parents=True, exist_ok=True)
        a.rename(b)

    def borrar(self, pid, ruta):
        p = self.ruta(pid, ruta, escribir=True)
        if not p.exists():
            raise ErrorTaller(f"«{ruta}» no existe.")
        a_la_papelera(p)

    def mostrar(self, pid):
        subprocess.Popen(["explorer.exe", str(self._base(pid))])

    # ---------------------------------------------------------------- contexto para la IA
    def contexto(self, pid, abierto="", pedido="", tope=8000):
        """Lista de archivos + contenido de los más útiles, sin pasarse de `tope` letras."""
        arbol, cortado = self.arbol(pid)
        archivos = [a for a in arbol if not a["carpeta"]]
        lista = "\n".join(a["ruta"] for a in archivos[:150]) or "(la carpeta está vacía)"
        if cortado or len(archivos) > 150:
            lista += "\n(hay más archivos)"
        texto, usados = f"Archivos del proyecto:\n{lista[:tope // 4]}\n", []

        def puntaje(a):
            nombre = a["ruta"].rsplit("/", 1)[-1].lower()
            return (a["ruta"] != abierto, nombre not in pedido.lower(),
                    nombre not in ("index.html", "app.js", "main.py", "readme.md", "style.css", "estilo.css"), a["tam"])
        for a in sorted(archivos, key=puntaje):
            if a["tam"] > MAX_TEXTO or SECRETO.search(a["ruta"]):
                continue
            libre = tope - len(texto)
            if a["tam"] + 80 > libre and a["ruta"] != abierto:
                continue
            try:
                c = _saltos(self.leer(pid, a["ruta"]))
            except (ErrorTaller, OSError):
                continue
            if len(c) + 80 > libre:
                if a["ruta"] != abierto or libre < 500:
                    continue
                c = c[:libre - 200] + "\n(…el archivo sigue; no lo ves completo: usá <cambio> para tocar solo una parte…)"
            texto += f'\n<archivo ruta="{a["ruta"]}">\n{c}\n</archivo>\n'
            usados.append(a["ruta"])
        return texto, usados

    # ---------------------------------------------------------------- los archivos, para charlar del proyecto
    def _documento(self, pid, a, hasta):
        """(texto, por qué no, palabras que tiene) de un archivo del proyecto. `hasta`: pasada esa hora no se empieza a leer otro."""
        p = self.ruta(pid, a["ruta"])
        s, es_doc = p.stat(), _fin(a["ruta"]) in DOCUMENTOS
        clave = (str(p), s.st_size, s.st_mtime_ns)
        if clave not in self._leidos:
            if s.st_size > (lectura.TOPE_BYTES if es_doc else MAX_TEXTO):
                return "", "es muy grande" if es_doc else "", set()
            if time.monotonic() > hasta:
                return "", "no llegué a leerlo todavía", set()
            texto, pero = "", ""
            try:
                texto = lectura.leer(p.name, p.read_bytes())[0] if es_doc else _saltos(self.leer(pid, a["ruta"]))
            except lectura.ErrorLectura as e:
                pero = "parece escaneado: no tiene texto" if "no tiene texto" in str(e) else "no se pudo abrir"
            except ErrorTaller:   # una foto, un programa
                pass
            while len(self._leidos) >= MAX_ARCHIVOS:
                self._leidos.pop(next(iter(self._leidos)))
            self._leidos[clave] = (texto, pero, set(lectura._claves(texto)))
        return self._leidos[clave]

    def tiene_documentos(self, pid):
        try:
            return any(_fin(a["ruta"]) in DOCUMENTOS for a in self.arbol(pid)[0] if not a["carpeta"])
        except (ErrorTaller, OSError):
            return False

    def para_charla(self, pid, pedido="", tope=6000, segundos=25):
        """Lo mismo que `contexto`, para charlar: también lee PDF, Word, Excel y PowerPoint, elige los archivos que tienen que ver con la
        pregunta y de los largos saca las partes que sirven. Devuelve (texto, archivos usados, si nombró alguno)."""
        arbol, cortado = self.arbol(pid)
        archivos, hasta = [a for a in arbol if not a["carpeta"]], time.monotonic() + segundos
        quiere, hallados, peros = set(lectura._claves(pedido)), [], {}
        for a in archivos:
            a["nombrado"] = _nombrado(a["ruta"], pedido, quiere)
        for a in sorted(archivos, key=lambda a: (not a["nombrado"], a["tam"])):
            nombre = a["ruta"].rsplit("/", 1)[-1]
            if SECRETO.search(a["ruta"]) or DOC_SECRETO.search(nombre):
                peros[a["ruta"]] = "no lo leo: parece tener claves"
                continue
            try:
                texto, pero, a["claves"] = self._documento(pid, a, hasta)
            except (ErrorTaller, OSError):
                continue
            if pero:
                peros[a["ruta"]] = pero
            if texto.strip():
                hallados.append((a, texto))
        lista = "\n".join(a["ruta"] + (f" ({peros[a['ruta']]})" if a["ruta"] in peros else "") for a in archivos[:150]) or "(la carpeta está vacía)"
        if cortado or len(archivos) > 150:
            lista += "\n(hay más archivos)"
        salida, usados = f"Archivos del proyecto:\n{lista[:tope // 4]}\n", []
        en = {q: sum(q in a["claves"] for a, _ in hallados) for q in quiere}
        puntos = {a["ruta"]: sum(1 / en[q] for q in quiere & a["claves"]) for a, _ in hallados}   # la palabra que está en uno solo pesa más
        orden = sorted(hallados, key=lambda x: (not x[0]["nombrado"], -puntos[x[0]["ruta"]], x[0]["tam"]))
        if any(a["nombrado"] for a, _ in orden):
            orden = [x for x in orden if x[0]["nombrado"]]
        elif any(puntos.values()):
            orden = [x for x in orden if puntos[x[0]["ruta"]]]
        orden = orden[:max(1, tope // 900)]
        for n, (a, t) in enumerate(orden):
            libre = tope - len(salida) - 120
            if libre < 300:
                break
            # al que más tiene que ver le toca la mitad de lo que queda; al último, todo
            parte = libre if n == len(orden) - 1 else max(libre // 2, 400)
            va, _, como = lectura.a_medida(t, pedido, min(parte, libre))
            salto = "" if como == "todo" else " es largo: van las partes que sirven; (…) marca lo salteado" if como != "principio" else " es largo: va el principio"
            salida += f'\n<archivo ruta="{a["ruta"]}"{" nota=" + chr(34) + salto.strip() + chr(34) if salto else ""}>\n{va}\n</archivo>\n'
            usados.append(a["ruta"])
        return salida, usados, any(a["nombrado"] for a in archivos)

    # ---------------------------------------------------------------- los archivos, en la pantalla del proyecto
    def sumar(self, pid, nombre, datos):
        """Copia un archivo a la carpeta del proyecto. Nunca pisa uno que ya está: le pone un número."""
        nombre = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", str(nombre)).strip(" .")[-120:].strip(" .") or "archivo"
        base = self._base(pid)
        cuerpo, punto, fin = nombre.rpartition(".")
        if not cuerpo:
            cuerpo, punto, fin = nombre, "", ""
        for n in range(1, 1000):
            libre = nombre if n == 1 else f"{cuerpo} ({n}){punto}{fin}"
            p = self.ruta(pid, libre, escribir=True)
            try:
                with open(p, "xb") as f:
                    f.write(datos)
            except FileExistsError:
                if n == 1 and p.is_file() and p.stat().st_size == len(datos) and p.read_bytes() == datos:
                    return p.relative_to(base).as_posix(), False   # es el mismo: no hace falta otra copia
                continue
            self.almacen.tocar_proyecto(pid)
            return p.relative_to(base).as_posix(), True
        raise ErrorTaller(f"Ya hay demasiados archivos que se llaman «{nombre}».")

    def abrir(self, pid, ruta):
        """Abre un documento con el programa de Windows. Un programa solo se muestra en su carpeta."""
        p = self.ruta(pid, ruta)
        if not p.is_file():
            raise ErrorTaller(f"«{ruta}» ya no está en la carpeta.")
        if p.suffix.lower() in EJECUTABLES:
            subprocess.Popen(f'explorer.exe /select,"{p}"')
            return "Es un programa: te muestro dónde está y lo abrís vos."
        os.startfile(str(p))
        return ""

    def proponer(self, pid, respuesta):
        """Convierte la respuesta de la IA en cambios para revisar: [{ruta, antes, despues, nuevo}], y el texto suelto."""
        texto, archivos, parches = separar(respuesta)
        cambios, problemas = {}, []
        for ruta, contenido in archivos:
            try:
                antes = self._leer_o_nada(pid, ruta)
                rel = self._rel(pid, self.ruta(pid, ruta, escribir=True))
                cambios[rel] = {"ruta": rel, "antes": _saltos(antes or ""), "despues": contenido, "nuevo": antes is None}
            except ErrorTaller as e:
                problemas.append(f"{ruta}: {e}")
        for ruta, busca, pone in parches:
            try:
                rel = self._rel(pid, self.ruta(pid, ruta, escribir=True))
                if rel not in cambios:
                    antes = _saltos(self.leer(pid, rel))
                    cambios[rel] = {"ruta": rel, "antes": antes, "despues": antes, "nuevo": False}
                actual = cambios[rel]["despues"]
                if pone.strip() and pone.strip() in actual and (not busca.strip() or actual.count(busca) == 0):
                    continue   # ya estaba aceptado
                try:
                    cambios[rel]["despues"] = paginas.cambiar(actual, busca, pone)
                except paginas.NoUbicado as e:
                    raise ErrorTaller("esa parte está en más de un lugar; decime cuál." if "veces" in str(e) else "no encontré la parte exacta para cambiar; pedíselo de nuevo.")
            except ErrorTaller as e:
                problemas.append(f"{ruta}: {e}")
        return texto, [c for c in cambios.values() if c["antes"] != c["despues"] or c["nuevo"]], problemas


def _fin(ruta):
    return ruta.lower().rsplit(".", 1)[-1]


def _nombrado(ruta, pedido, quiere):
    """¿La pregunta habla de este archivo? «el resumen de historia» es «Resumen historia (2).pdf»."""
    nombre = ruta.rsplit("/", 1)[-1].lower()
    if nombre in pedido.lower():
        return True
    suyas = {c for c in lectura._claves(nombre.rsplit(".", 1)[0]) if not c.isdigit() or len(c) == 4}
    return len(suyas) > 1 and suyas <= quiere


def _saltos(t):
    return t.replace("\r\n", "\n").replace("\r", "\n")


_ARCHIVO = re.compile(r'<archivo\s+ruta="([^"\n]+)"\s*>\n?(.*?)\n?</archivo>', re.S)
_CAMBIO = re.compile(r'<cambio\s+ruta="([^"\n]+)"\s*>(.*?)</cambio>', re.S)
_PAR = re.compile(r"<buscar>\n?((?:(?!<buscar>).)*?)\n?</buscar>\s*<poner>\n?(.*?)\n?</poner>", re.S)   # puede haber varios en un mismo <cambio>


def _sin_cercas(c):
    """Algunos modelos envuelven el contenido en ```html … ```."""
    m = re.fullmatch(r"\s*```[\w+-]*\n(.*?)\n?```\s*", c, re.S)
    return m.group(1) if m else c


def separar(respuesta):
    r = _saltos(respuesta)
    parches = [(a.strip(), b, c) for a, dentro in _CAMBIO.findall(r) for b, c in _PAR.findall(dentro)]
    sin = _CAMBIO.sub("", r)
    archivos = [(a.strip(), _sin_cercas(b).rstrip("\n") + "\n") for a, b in _ARCHIVO.findall(sin)]
    texto = _ARCHIVO.sub("", sin)
    if re.search(r"<(archivo|cambio)\s+ruta=", texto):  # se cortó por largo: no proponer un archivo a medias
        texto = re.split(r"<(?:archivo|cambio)\s+ruta=", texto)[0]
    texto = re.sub(r"```[\w+-]*\s*```", "", texto)
    return re.sub(r"\n{3,}", "\n\n", texto).strip(), archivos, parches


# ---------------------------------------------------------------- Windows
class _SHFILEOPSTRUCTW(ctypes.Structure):
    _fields_ = [("hwnd", ctypes.wintypes.HWND), ("wFunc", ctypes.wintypes.UINT), ("pFrom", ctypes.wintypes.LPCWSTR),
                ("pTo", ctypes.wintypes.LPCWSTR), ("fFlags", ctypes.wintypes.WORD), ("fAnyOperationsAborted", ctypes.wintypes.BOOL),
                ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", ctypes.wintypes.LPCWSTR)]


def a_la_papelera(p: Path):
    # FO_DELETE con ALLOWUNDO | NOCONFIRMATION | SILENT | NOERRORUI | WANTNUKEWARNING: si no entra en la Papelera, no borra.
    op = _SHFILEOPSTRUCTW(None, 3, str(p) + "\0", None, 0x40 | 0x10 | 0x4 | 0x400 | 0x4000, False, None, None)
    if ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op)) or op.fAnyOperationsAborted or p.exists():
        raise ErrorTaller("Windows no me dejó mandarlo a la Papelera. ¿Está abierto en otro programa?")


def elegir_carpeta():
    """Ventana de Windows para elegir una carpeta. Devuelve la ruta o «» si se canceló."""
    ps = ("[Console]::OutputEncoding=[Text.Encoding]::UTF8; Add-Type -AssemblyName System.Windows.Forms; "
          "$f=New-Object Windows.Forms.Form -Property @{TopMost=$true;ShowInTaskbar=$false;Opacity=0;StartPosition='CenterScreen'}; $f.Show(); $f.Activate(); "
          "$d=New-Object Windows.Forms.FolderBrowserDialog; $d.Description='Elegí la carpeta del proyecto'; "
          "if($d.ShowDialog($f) -eq 'OK'){[Console]::Write($d.SelectedPath)}; $f.Close()")
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-STA", "-Command", ps], capture_output=True,
                       timeout=600, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return r.stdout.decode("utf-8", "replace").lstrip("\ufeff").strip()
