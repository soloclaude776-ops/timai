"""La voz de Timai fuera de la ventana: la paleta habla con las mismas voces naturales que la app.

Las voces naturales las trae Edge y ningún otro programa de Windows puede pedirlas. Por eso se abre un Edge sin ventana con una sola
página nuestra (web/vocero.html), que espera lo que hay que decir. Se prende cuando hace falta y se apaga solo si no se usa.
Si no hay Edge, o tarda demasiado, quedan las voces de Windows (acceso_rapido.py).
"""
import ctypes
import logging
import subprocess
import threading
import time
from ctypes import wintypes as w

from .config import CARPETA
from .ventana import buscar_edge

log = logging.getLogger("timai.vocero")
OCIOSO, ARRANQUE, EMPEZAR = 900, 8, 6   # segundos: sin hablar para apagarlo · lo que tarda en abrir · lo que tarda en sonar


class _Limites(ctypes.Structure):       # JOBOBJECT_EXTENDED_LIMIT_INFORMATION
    _fields_ = [("a", ctypes.c_int64 * 2), ("banderas", w.DWORD), ("b", ctypes.c_size_t * 2), ("c", w.DWORD), ("d", ctypes.c_size_t),
                ("e", w.DWORD * 2), ("io", ctypes.c_uint64 * 6), ("f", ctypes.c_size_t * 4)]


def _grupo(proceso):
    """Edge abre varios procesos: van todos en un grupo que Windows cierra junto con Timai, aunque Timai se corte de golpe."""
    k = ctypes.WinDLL("kernel32")
    k.CreateJobObjectW.restype = w.HANDLE
    k.CreateJobObjectW.argtypes = [w.LPVOID, w.LPCWSTR]
    k.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, w.LPVOID, w.DWORD]
    k.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
    g, lim = k.CreateJobObjectW(None, None), _Limites(banderas=0x2000)   # KILL_ON_JOB_CLOSE
    k.SetInformationJobObject(g, 9, ctypes.byref(lim), ctypes.sizeof(lim))
    k.AssignProcessToJobObject(g, int(proceso._handle))
    return g


class Vocero:
    def __init__(self):
        self.url = ""                       # la pone iniciar.py; vacía, no se usa
        self.mandar = None                  # la pone el servidor mientras la página está conectada
        self.lista = threading.Event()
        self._proceso = self._job = None
        self._candado, self._n, self._fallos = threading.Lock(), 0, 0
        self._ultimo, self._empezo, self._termino = 0.0, threading.Event(), threading.Event()
        self._termino.set()

    # ------------------------------------------------------------------ prender y apagar
    def calentar(self, cfg=None):
        """Se llama apenas se abre el micrófono: cuando haya que contestar, la voz ya está despierta."""
        if self.prender() and self.mandar:
            self.mandar({"que": "calentar", "nombre": (cfg or {}).get("nombre", "")})

    def prender(self):
        self._ultimo = time.time()
        with self._candado:
            if self._proceso and self._proceso.poll() is None:
                return True
            edge = buscar_edge() if self.url and self._fallos < 3 else None
            if not edge:
                return False
            self.lista.clear()
            try:
                self._proceso = p = subprocess.Popen(
                    [edge, "--headless=new", f"--user-data-dir={CARPETA / 'vocero'}", "--autoplay-policy=no-user-gesture-required",
                     "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--disable-sync",
                     "--disable-background-timer-throttling", "--disable-renderer-backgrounding", f"{self.url}/vocero.html"],
                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
                self._job = _grupo(p)
            except OSError as e:
                log.info("No pude abrir la voz natural: %s", e)
                self._proceso = None
                return False
        threading.Thread(target=self._vigilar, args=(p,), daemon=True, name="vocero").start()
        return True

    def _vigilar(self, p):
        while p.poll() is None:
            time.sleep(5)
            if time.time() - self._ultimo > OCIOSO and self._termino.is_set():
                self.apagar()

    def apagar(self):
        with self._candado:
            p, g, self._proceso, self._job = self._proceso, self._job, None, None
        self.lista.clear()
        self._termino.set()
        if g:
            k = ctypes.WinDLL("kernel32")
            k.TerminateJobObject.argtypes, k.CloseHandle.argtypes = [w.HANDLE, w.UINT], [w.HANDLE]
            k.TerminateJobObject(g, 0)
            k.CloseHandle(g)
        elif p and p.poll() is None:
            p.kill()

    # ------------------------------------------------------------------ hablar
    def esperar(self):
        """True cuando la página está lista para hablar."""
        if self.prender() and self.lista.wait(ARRANQUE):
            return True
        self._fallos += 1
        return False

    def decir(self, turno, texto, fin, cfg=None):
        """`texto` es todo lo escrito hasta ahora: la página va diciendo las frases que ya están completas. `fin`: no viene más."""
        self._ultimo = time.time()
        if turno != self._n:
            self._n = turno
            self._empezo.clear()
            self._termino.clear()
        if self.mandar:
            self.mandar({"que": "decir", "n": turno, "texto": texto[:4000], "fin": fin, "nombre": (cfg or {}).get("nombre", ""), "velocidad": (cfg or {}).get("velocidad", 1)})

    def empezo(self):
        if self._empezo.wait(EMPEZAR):
            self._fallos = 0
            return True
        self._fallos += 1
        return False

    def termino(self, segundos=120):
        return self._termino.wait(segundos)

    def callar(self):
        self._termino.set()
        if self.mandar:
            self.mandar({"que": "callar"})

    def llega(self, d):
        """Lo que cuenta la página: cuándo empezó y cuándo terminó cada cosa."""
        if d.get("n") == self._n:
            self._empezo.set()
            if d.get("que") == "termino":
                self._termino.set()


vocero = Vocero()
