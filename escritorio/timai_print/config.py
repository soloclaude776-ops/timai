"""Configuración de la app, guardada en %APPDATA%\\TimaiPrint\\config.json.

El código de acceso de la impresora se guarda cifrado con DPAPI de Windows (solo lo puede
descifrar tu usuario en esta PC).
"""

import base64
import copy
import ctypes
import ctypes.wintypes
import json
import re
import os
import threading
import time
from pathlib import Path

CARPETA = Path(os.environ.get("APPDATA", Path.home())) / "TimaiPrint"
ARCHIVO = CARPETA / "config.json"

# Servidor que comunica la PC con el celular. La dirección vigente se lee de timaitec.com/servidor.json;
# esta es la que se usa si esa página no responde.
RELAY_OFICIAL = "https://timai.5-189-168-144.sslip.io"
RELAY_VIEJOS = {"https://timai-print.onrender.com", "https://timai.187-4-210-106.sslip.io"}

# Datos secretos: se guardan cifrados con DPAPI y nunca se mandan a la interfaz.
SECRETOS = [("impresora", "codigo_acceso"), ("groq", "clave"), ("relay", "token"), ("ia", "gemini_clave"), ("ia", "otra_clave")]

FORMATO = 6   # sube cuando hay que acomodar configuraciones viejas (ver Config.__init__)

POR_DEFECTO = {
    "formato": FORMATO,
    "puerto_local": 8765,
    "impresora": {
        "ip": "",
        "serie": "",
        "codigo_acceso": "",  # en disco va cifrado (ver _cifrar)
        "modelo": "A1",
        # Ruta que se le pasa a la impresora para imprimir un archivo subido por FTP.
        "url_archivo": "file:///sdcard/{nombre}",
    },
    "cerebro": {
        # "auto": la IA de Timai incluida con la cuenta; si no está, la clave propia que haya; si no, órdenes fijas.
        # "nube": solo la IA de Timai. "groq" y "gemini": con clave gratis del usuario. "otra": servidor compatible.
        # "timai": el modelo propio, que todavía aprende (se prueba en el Laboratorio). "comandos": sin IA. Ver ia.py.
        "tipo": "auto",
        "url": "http://127.0.0.1:11435",
        "modelo": "timai",
        "tiempo_max_seg": 60,
    },
    "groq": {
        "clave": "",  # en disco va cifrada
        "modelo_chat": "openai/gpt-oss-120b",
        "modelo_voz": "whisper-large-v3-turbo",
    },
    "ia": {
        "gemini_clave": "",   # en disco va cifrada
        "gemini_modelo": "",  # vacío = el Flash más nuevo que haya
        "otra_url": "",
        "otra_clave": "",     # en disco va cifrada
        "otra_modelo": "",
    },
    "voz": {
        # "auto": la de Timai si hay cuenta, y si no la de Edge. "navegador": siempre la de Edge. "groq": Whisper con tu clave.
        "motor": "auto",
        "responder_hablando": True,
        "palabra_clave": "timai",
        "llamar": False,     # la paleta aparece al decir «Timai» (oido.py: se espera la palabra en la PC, sin internet)
        "nombre": "",        # la voz elegida (vacío = la mejor que haya en español)
        "velocidad": 1.0,
        "seguir": True,      # después de contestar escucha unos segundos más, sin tener que decir «Timai»
    },
    "asistente": {
        "ciudad": "Montevideo",  # para «¿qué clima hace?»
        "al_celular": False,     # con la PC apagada, los recordatorios llegan al celular (sus textos pasan por el servidor)
    },
    "perfil": {
        "sobre_vos": "",     # lo que el usuario cuenta de él y cómo quiere que le contesten
        "memoria": True,     # si Timai puede recordar cosas entre charlas
    },
    "negocio": {"precios_antes": "", "presupuestos": "", 
        "modo": "personal",  # "empresa": el menú simple para llevar un negocio (ver negocio.py)
        "nombre": "",
        "rubro": "",
        "whatsapp": "",      # como lo escribió; no va a la IA (ver negocio.con_numero)
        "moneda": "$",
        "avisar": "9",       # a qué hora avisar lo que hay que entregar ese día ("" = no avisar)
        "meta": 0,           # cuánto quiere vender por mes, en centésimos (0 = sin meta)
        "avisado": "",       # el último día que ya se revisó, para no avisar dos veces
        "fecha_avisada": "", # la última fecha para vender que ya se avisó: «Reyes 2027»
    },
    "navegador": {
        "activado": False,   # la primera vez se pregunta (regla 11.11.3 de la Store)
        "modo": "costado",   # «costado» adentro de la ventana de Timai · «aparte»
        "enlaces": False,    # abrir ahí los enlaces de las charlas
    },
    "retiro": {
        "preguntar_al_terminar": True,
    },
    # Timai flotante: mascota siempre arriba de las ventanas (posición en píxeles de pantalla).
    "flotante": {
        "visible": True,
        "estilo": "paleta",  # "paleta" (vidrio futurista, se abre con el mouse), "barra" o "mascota"
        "oculta": False,     # la sacaron de la pantalla: vuelve al llamarla o si hay un aviso
    },
    "plugins": {
        "habilitados": [],
        "opciones": {},
    },
    "relay": {
        "url": RELAY_OFICIAL,  # servidor relay
        "token": "",        # token de esta PC (cifrado en disco)
        "email": "",
        "equipo_id": None,
    },
}


# ---------------------------------------------------------------- DPAPI (Windows)
class _BLOB(ctypes.Structure):
    _fields_ = [("cbData", ctypes.wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _dpapi(datos: bytes, cifrar: bool) -> bytes:
    entrada = _BLOB(len(datos), ctypes.cast(ctypes.create_string_buffer(datos, len(datos)),
                                            ctypes.POINTER(ctypes.c_char)))
    salida = _BLOB()
    crypt32 = ctypes.windll.crypt32
    fn = crypt32.CryptProtectData if cifrar else crypt32.CryptUnprotectData
    if not fn(ctypes.byref(entrada), None, None, None, None, 0x01, ctypes.byref(salida)):
        raise OSError("DPAPI falló")
    try:
        return ctypes.string_at(salida.pbData, salida.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(salida.pbData)


def _cifrar(texto: str) -> str:
    if not texto:
        return ""
    try:
        return "dpapi:" + base64.b64encode(_dpapi(texto.encode("utf-8"), True)).decode()
    except Exception:
        return texto  # fuera de Windows: queda en texto plano


def _descifrar(texto: str) -> str:
    if not texto or not texto.startswith("dpapi:"):
        return texto or ""
    try:
        return _dpapi(base64.b64decode(texto[6:]), False).decode("utf-8")
    except Exception:
        return ""


def sanear(nuevo, base=POR_DEFECTO) -> dict:
    """Deja solo lo que tiene el mismo tipo que el valor de fábrica. Un «null» donde va una sección rompía la app hasta borrar el archivo."""
    r = {}
    for k, v in (nuevo if isinstance(nuevo, dict) else {}).items():
        b = base.get(k)
        if isinstance(b, dict):
            if isinstance(v, dict):
                r[k] = sanear(v, b)
        elif b is None or k not in base:
            r[k] = v
        elif isinstance(b, bool):
            if isinstance(v, (bool, int)):
                r[k] = bool(v)
        elif isinstance(b, (int, float)):
            if isinstance(v, str) and re.fullmatch(r"-?\d{1,11}(?:\.\d+)?", v.strip()):   # lo que manda una lista desplegable
                v = float(v) if "." in v else int(v)
            if isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v) < 1e12:   # ni infinito ni «no es un número»
                r[k] = v
        elif isinstance(b, str):
            if v is None or isinstance(v, (str, int, float)) and not isinstance(v, bool):
                r[k] = "" if v is None else str(v)
        elif isinstance(v, type(b)):
            r[k] = v
    return r


def _mezclar(base: dict, nuevo: dict) -> dict:
    for k, v in (nuevo or {}).items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _mezclar(base[k], v)
        else:
            base[k] = v
    return base


class Config:
    """Acceso thread-safe a la configuración. `datos` siempre tiene el código descifrado."""

    def __init__(self, archivo: Path = ARCHIVO):
        self.archivo = archivo
        self._lock = threading.Lock()
        self.datos = copy.deepcopy(POR_DEFECTO)
        self.roto = ""   # si el archivo estaba dañado, con qué nombre quedó guardado
        if archivo.exists():
            try:
                leido = json.loads(archivo.read_text(encoding="utf-8"))
                leido = sanear({**leido})
                viejo = leido.get("formato", 0)
                _mezclar(self.datos, {**leido, "formato": FORMATO})
                if viejo < 4 and self.datos["cerebro"].get("tipo") in ("timai", "comandos"):
                    self.datos["cerebro"]["tipo"] = "auto"   # el modelo propio pasó al Laboratorio
                if viejo < 5 and self.datos["voz"].get("motor") == "navegador":
                    self.datos["voz"]["motor"] = "auto"      # la 0.5.2 trae una que entiende mucho mejor
                if viejo < 6 and self.datos["voz"].get("velocidad") == 1.05:
                    self.datos["voz"]["velocidad"] = 1.0     # desde la 0.9.60 la voz habla más tranquila, y se elige
            except OSError:
                pass
            except (ValueError, AttributeError, TypeError):
                self.datos = copy.deepcopy(POR_DEFECTO)
                self.roto = f"config.roto-{time.strftime('%Y%m%d-%H%M%S')}.json"
                try:
                    archivo.replace(archivo.with_name(self.roto))
                except OSError:
                    self.roto = ""
        if self.datos["relay"].get("url", "").rstrip("/") in RELAY_VIEJOS:
            self.datos["relay"]["url"] = RELAY_OFICIAL
        for seccion, clave in SECRETOS:
            self.datos[seccion][clave] = _descifrar(self.datos[seccion].get(clave, ""))

    def get(self, seccion: str) -> dict:
        with self._lock:
            return copy.deepcopy(self.datos.get(seccion, {}))

    def actualizar(self, cambios: dict):
        with self._lock:
            _mezclar(self.datos, sanear(cambios))
            self._guardar()

    def _guardar(self):
        self.archivo.parent.mkdir(parents=True, exist_ok=True)
        disco = copy.deepcopy(self.datos)
        for seccion, clave in SECRETOS:
            disco[seccion][clave] = _cifrar(disco[seccion].get(clave, ""))
        tmp = self.archivo.with_suffix(".tmp")
        tmp.write_text(json.dumps(disco, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.archivo)

    def publica(self) -> dict:
        """Copia apta para mostrar en la interfaz: sin el código de acceso."""
        with self._lock:
            d = copy.deepcopy(self.datos)
        d["impresora"]["tiene_codigo"] = bool(d["impresora"].pop("codigo_acceso", ""))
        d["relay"]["tiene_token"] = bool(d["relay"].pop("token", ""))
        d["groq"]["tiene_clave"] = bool(d["groq"].pop("clave", ""))
        d["ia"]["tiene_gemini"] = bool(d["ia"].pop("gemini_clave", ""))
        d["ia"]["tiene_otra"] = bool(d["ia"].pop("otra_clave", ""))
        return d
