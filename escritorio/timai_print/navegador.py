"""Navegador de Timai (WebView2 de Windows): al costado, adentro de la ventana de Timai, o en una ventana aparte.

Al costado es una ventana sin bordes que Windows mantiene pegada a la de Timai (es su «dueña»): se mueve, se achica y se minimiza con
ella. Arriba va la barra, en el medio la página y abajo la charla sobre la página. Aparte, la columna va a la izquierda y la página al lado.

Corre en su propio proceso («iniciar.py --navegador»): si una página se cuelga, Timai sigue. La columna es web/navegador.html y le habla a
este proceso con chrome.webview.postMessage({que, …}); la página ajena no puede. Timai lee una página cuando la persona aprieta un botón, y
solo toca y escribe cuando le piden que navegue (piloto.py y webview/manos.js: ahí están los frenos).
"""
import ctypes
import ipaddress
import json
import logging
import os
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path
from ctypes import POINTER, WINFUNCTYPE, byref, c_int, c_uint32, c_void_p, c_wchar_p
from ctypes import wintypes as w
from urllib.parse import quote, urlsplit

from .webview2 import al, cdp, crear_entorno, crear_vista, fallo, ir, leer, manejador, met, pedir, soltar, texto

log = logging.getLogger("timai.navegador")

PIEZAS = Path(__file__).resolve().parent / "webview"
DLL = PIEZAS / "WebView2Loader.dll"
ANCHO_TIMAI = 410
PARTE = 0.52          # cuánto de la ventana de Timai ocupa al costado (igual que body.con-nav en estilo.css)
MINIMO = 900          # con una ventana más angosta no entra: se abre aparte
VETADOS = (".exe", ".msi", ".msix", ".appx", ".bat", ".cmd", ".com", ".scr", ".pif", ".ps1", ".vbs", ".js", ".jse", ".wsf",
           ".hta", ".lnk", ".reg", ".jar", ".dll", ".cpl", ".iso", ".img", ".vhd", ".url", ".chm")
# Redes locales: cada pedido que calce con esto pasa por «permitida()». El resto no paga ese costo.
LOCALES = ("*://localhost*", "*://*.localhost*", "*://127.*", "*://0.*", "*://10.*", "*://192.168.*", "*://169.254.*",
           "*://172.1?.*", "*://172.2?.*", "*://172.3?.*", "*://[*")
u32 = ctypes.WinDLL("user32")
LRESULT, WNDPROC = ctypes.c_ssize_t, WINFUNCTYPE(ctypes.c_ssize_t, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
u32.DefWindowProcW.argtypes, u32.DefWindowProcW.restype = [w.HWND, w.UINT, w.WPARAM, w.LPARAM], LRESULT
u32.CreateWindowExW.restype = w.HWND
u32.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, c_int, c_int, c_int, c_int, w.HWND, w.HMENU, w.HINSTANCE, w.LPVOID]
u32.SetWindowPos.argtypes = [w.HWND, w.HWND, c_int, c_int, c_int, c_int, w.UINT]
u32.GetClientRect.argtypes = [w.HWND, POINTER(w.RECT)]
u32.GetDpiForWindow.argtypes, u32.GetDpiForWindow.restype = [w.HWND], w.UINT
for f in (u32.DestroyWindow, u32.IsWindowVisible):
    f.argtypes = [w.HWND]
u32.ShowWindow.argtypes = [w.HWND, c_int]
u32.SetForegroundWindow.argtypes = u32.IsIconic.argtypes = [w.HWND]
u32.IsWindow.argtypes = [w.HWND]
u32.FindWindowExW.argtypes, u32.FindWindowExW.restype = [w.HWND, w.HWND, w.LPCWSTR, w.LPCWSTR], w.HWND
u32.GetWindowRect.argtypes = [w.HWND, POINTER(w.RECT)]
u32.GetWindowThreadProcessId.argtypes = [w.HWND, POINTER(w.DWORD)]
u32.SetTimer.argtypes = [w.HWND, ctypes.c_size_t, w.UINT, c_void_p]
HOOK = WINFUNCTYPE(None, w.HANDLE, w.DWORD, w.HWND, w.LONG, w.LONG, w.DWORD, w.DWORD)
u32.SetWinEventHook.argtypes, u32.SetWinEventHook.restype = [w.DWORD, w.DWORD, w.HMODULE, HOOK, w.DWORD, w.DWORD, w.DWORD], w.HANDLE
u32.SetWindowTextW.argtypes = [w.HWND, w.LPCWSTR]
u32.SendMessageW.argtypes, u32.SendMessageW.restype = [w.HWND, w.UINT, w.WPARAM, w.LPARAM], LRESULT
u32.LoadImageW.argtypes, u32.LoadImageW.restype = [w.HINSTANCE, w.LPCWSTR, w.UINT, c_int, c_int, w.UINT], w.HANDLE


class WNDCLASS(ctypes.Structure):
    _fields_ = [("style", w.UINT), ("proc", WNDPROC), ("a", c_int), ("b", c_int), ("inst", w.HINSTANCE), ("icono", w.HANDLE),
                ("cursor", w.HANDLE), ("fondo", w.HANDLE), ("menu", w.LPCWSTR), ("nombre", w.LPCWSTR)]


def lugar(duenia):
    """El rectángulo de la página adentro de la ventana de Timai (sin su barra de título), en píxeles de pantalla."""
    r = w.RECT()
    u32.GetWindowRect(u32.FindWindowExW(duenia, None, "Chrome_RenderWidgetHostHWND", None) or duenia, byref(r))
    return r


def entra(duenia):
    """¿Hay lugar para ponerlo al costado de esa ventana?"""
    if not duenia or not u32.IsWindow(duenia) or u32.IsIconic(duenia):
        return False
    r = lugar(duenia)
    return (r.right - r.left) * 96 / (u32.GetDpiForWindow(duenia) or 96) >= MINIMO


class Navegador:
    def __init__(self, interfaz, datos, oculta=False, dll=DLL, duenia=0):
        self.duenia, self.hueco, self.tapada = duenia, None, False
        self.interfaz, self.ficha, self.oculta = interfaz, "", oculta
        self.ancha = True                                  # sin página abierta, la columna ocupa toda la ventana
        self.fallo = ""
        self.origen = "{0.scheme}://{0.netloc}".format(urlsplit(interfaz))
        self.pasada = ""
        self.puerto = urlsplit(interfaz).port
        self.ui = self.web = self.cui = self.cweb = self.env = None
        ctypes.OleDLL("ole32").CoInitializeEx(None, 2)     # hilo de ventana (STA)
        u32.SetProcessDpiAwarenessContext(c_void_p(-4))    # nítido en cada pantalla
        self._proc = WNDPROC(self._ventana)                # hay que guardarlo: si Python lo borra, se cae
        c = WNDCLASS(proc=self._proc, nombre="NavegadorTimai", fondo=6)
        u32.RegisterClassW(byref(c))
        if duenia:                                         # WS_POPUP | WS_CLIPCHILDREN, sin bordes y con dueña
            self.h = u32.CreateWindowExW(0, c.nombre, "Navegador · Timai", 0x82000000, 0, 0, 600, 600, duenia, None, None, None)
            self._sigo = HOOK(lambda k, e, h, *x: self._seguir() if h == duenia else None)
            pid = w.DWORD()
            u32.GetWindowThreadProcessId(duenia, byref(pid))
            u32.SetWinEventHook(0x800B, 0x800B, None, self._sigo, pid.value, 0, 0)   # EVENT_OBJECT_LOCATIONCHANGE
            u32.SetTimer(self.h, 1, 400, None)
            self._seguir()
        else:
            self.h = u32.CreateWindowExW(0, c.nombre, "Navegador · Timai", 0x02CF0000, -2147483648, -2147483648, 1280, 860,
                                         None, None, None, None)   # WS_OVERLAPPEDWINDOW | WS_CLIPCHILDREN, todavía sin mostrar
        for grande, lado in ((0, 16), (1, 32)):
            if icono := u32.LoadImageW(None, str(Path(__file__).parent / "web" / "icono.ico"), 1, lado, lado, 0x10):
                u32.SendMessageW(self.h, 0x80, grande, icono)
        crear_entorno(dll, datos, self._entorno)

    # ------------------------------------------------------------------ ventana
    def _seguir(self):
        """Se pone en su lugar adentro de la ventana de Timai."""
        if not u32.IsWindow(self.duenia):
            return u32.DestroyWindow(self.h)
        if u32.IsIconic(self.duenia):
            return
        r = lugar(self.duenia)
        x = r.left + round((r.right - r.left) * (1 - PARTE))
        donde = (x, r.top, r.right - x, r.bottom - r.top)
        if donde != getattr(self, "_donde", None):
            self._donde = donde
            u32.SetWindowPos(self.h, None, *donde, 0x14)   # sin activarla ni cambiarla de orden

    def _ventana(self, h, m, wp, lp):
        if m == 0x0113 and self.duenia:                    # WM_TIMER
            self._seguir()
            return 0
        if m == 0x0005:                                    # WM_SIZE (1 = minimizada: se pausa el dibujo)
            for c in (self.cui, self.cweb):
                if c:
                    met(c, 4, w.BOOL)(wp != 1 and not (c is self.cweb and self.ancha))
            self._acomodar()
        elif m == 0x0003 and self.cweb:                    # WM_MOVE: los menús desplegables quedan en su lugar
            for c in (self.cui, self.cweb):
                met(c, 23)()
        elif m == 0x0007 and self.cweb:                    # WM_SETFOCUS
            met(self.cui if self.ancha else self.cweb, 12, c_int)(0)
        elif m == 0x02E0:                                  # WM_DPICHANGED: Windows sugiere el tamaño nuevo
            r = ctypes.cast(lp, POINTER(w.RECT))[0]
            u32.SetWindowPos(h, None, r.left, r.top, r.right - r.left, r.bottom - r.top, 0x14)
        elif m == 0x0002:                                  # WM_DESTROY
            for c in (self.cweb, self.cui):
                if c:
                    met(c, 24)()                           # Close
            self.cui = self.cweb = None
            u32.PostQuitMessage(0)
            return 0
        return u32.DefWindowProcW(h, m, wp, lp)

    def _acomodar(self):
        if not (self.cui and self.cweb):
            return
        r = w.RECT()
        u32.GetClientRect(self.h, byref(r))
        if self.duenia:                                    # la interfaz ocupa todo y la página va en el hueco que ella deja
            met(self.cui, 6, w.RECT)(w.RECT(0, 0, r.right, r.bottom))
            ver = bool(self.hueco) and not self.ancha and not self.tapada
            if ver:
                k = u32.GetDpiForWindow(self.h) / 96
                x, y, ancho, alto = (round(v * k) for v in self.hueco)
                met(self.cweb, 6, w.RECT)(w.RECT(x, y, x + ancho, y + alto))
            met(self.cweb, 4, w.BOOL)(ver)
            hija, q = None, w.RECT()
            while ver and (hija := u32.FindWindowExW(self.h, hija, None, None)):   # la interfaz, que ocupa todo, va debajo de la página
                u32.GetClientRect(hija, byref(q))
                if (q.right, q.bottom) == (r.right, r.bottom):
                    u32.SetWindowPos(hija, 1, 0, 0, 0, 0, 0x13)
                    break
            return
        x = r.right if self.ancha else min(round(ANCHO_TIMAI * u32.GetDpiForWindow(self.h) / 96), r.right // 2)
        met(self.cui, 6, w.RECT)(w.RECT(0, 0, x, r.bottom))
        met(self.cweb, 4, w.BOOL)(not self.ancha)
        if not self.ancha:
            met(self.cweb, 6, w.RECT)(w.RECT(x, 0, r.right, r.bottom))

    # ------------------------------------------------------------------ vistas
    def _entorno(self, env, hr):
        if not env:
            if hr & 0xFFFFFFFF != 0x80004004:              # cancelado: la persona lo cerró mientras abría, y no hay que abrirle otro
                self.fallo = hex(hr)                       # sin WebView2: correr() termina y se abre el navegador común
            return u32.PostQuitMessage(0)
        self.env = env
        crear_vista(env, self.h, "timai", self._lista_ui)
        crear_vista(env, self.h, "navegador", self._lista_web)

    def _lista_ui(self, ctl, vista, hr):
        if not ctl:
            return self._entorno(None, hr)
        self.cui, self.ui = ctl, vista
        al(vista, 34, self._mensaje)
        al(vista, 44, lambda s, a: met(a, 6, w.BOOL)(True))            # nuestra interfaz no abre ventanas
        al(vista, 7, lambda s, a: None if texto(a, 3).startswith(self.origen + "/") else met(a, 8, w.BOOL)(True))
        ir(vista, self.interfaz)
        self._mostrar()

    def _lista_web(self, ctl, vista, hr):
        if not ctl:
            return self._entorno(None, hr)
        self.cweb, self.web = ctl, vista
        aj = leer(vista, 3)
        for n in (6, 16):                                  # IsWebMessageEnabled, AreHostObjectsAllowed
            met(aj, n, w.BOOL)(False)
        s4 = pedir(aj, "Settings4")
        for n in (26, 28):                                 # guardar contraseñas, autocompletar datos
            met(s4, n, w.BOOL)(False)
        f = pedir(vista, "WebView2_22")
        for patron in LOCALES + (f"*:{self.puerto}/*", "http://*"):
            met(f, 123, c_wchar_p, c_int, c_uint32)(patron, 0, 0xFFFFFFFF)   # página, marcos y «workers»
        al(vista, 55, self._pedido)
        al(vista, 7, self._navega)                         # NavigationStarting
        al(vista, 17, lambda s, a: self._navega(s, a, True))   # FrameNavigationStarting
        al(vista, 15, self._termino)                       # NavigationCompleted
        al(vista, 13, lambda s, a: self.avisar("donde", url=texto(s, 4), atras=bool(leer(s, 38, w.BOOL)), adelante=bool(leer(s, 39, w.BOOL))))
        al(vista, 46, self._titulo)
        al(vista, 23, self._permiso)
        al(vista, 44, self._ventana_nueva)
        al(vista, 25, lambda s, a: self.avisar("se_cayo", clase=leer(a, 3, c_int)))
        al(pedir(vista, "WebView2_4"), 75, self._descarga)
        al(pedir(vista, "WebView2_18"), 117, self._otro_programa)
        ir(vista, "about:blank")
        self._mostrar()

    def _mostrar(self):
        if self.cui and self.cweb:
            self._acomodar()
            met(self.cui, 4, w.BOOL)(True)
            if not self.oculta:
                u32.ShowWindow(self.h, 1)

    # ------------------------------------------------------------------ reglas de la página ajena
    def permitida(self, url):
        try:
            u = urlsplit(url)
            anfitrion, puerto = (u.hostname or "").rstrip("."), u.port
        except ValueError:
            return False
        if u.scheme in ("about", "data", "blob"):
            return True
        if u.scheme not in ("http", "https"):
            return False
        try:
            ip = ipaddress.ip_address(anfitrion)
            local = not (getattr(ip, "ipv4_mapped", None) or ip).is_global
        except ValueError:
            local = anfitrion == "localhost" or anfitrion.endswith(".localhost")
        if not local and puerto != self.puerto:
            # Sin https, un nombre de internet puede apuntar a un aparato de la casa (router, impresora) y por el texto no se nota.
            return u.scheme == "https"
        return local and bool(self.ficha) and puerto == self.puerto and u.path.startswith(f"/vista/{self.ficha}/")

    def segura(self, url):
        """La misma dirección con https, si venía sin."""
        return "https" + url[4:] if url[:5].lower() == "http:" and not self.permitida(url) else url

    def _navega(self, s, a, marco=False):
        url = texto(a, 3)
        if self.permitida(url):
            if not marco:
                self.avisar("cargando", url=url)
            return
        met(a, 8, w.BOOL)(True)                            # put_Cancel
        otra = self.segura(url)
        if not marco and self.permitida(otra) and otra != self.pasada:
            self.pasada = otra                             # una sola vez: hay sitios que devuelven de https a http sin fin
            ir(self.web, otra)
        else:
            self.avisar("bloqueada", url=url[:300], sin_https=self.permitida(otra))

    def _titulo(self, s, a):
        t = texto(s, 48)[:200]
        self.avisar("titulo", titulo=t)
        u32.SetWindowTextW(self.h, f"{t} · Timai" if t and not self.ancha else "Navegador · Timai")

    def _termino(self, s, a):
        ok = bool(leer(a, 3, w.BOOL))
        if ok:
            self.pasada = ""
        self.avisar("termino", ok=ok, error=leer(a, 4, c_int))

    def _pedido(self, s, a):
        p = leer(a, 3)
        if not self.permitida(texto(p, 3)):
            r = c_void_p()
            met(self.env, 4, c_void_p, c_int, c_wchar_p, c_wchar_p, POINTER(c_void_p))(None, 403, "Bloqueado", "", byref(r))
            met(a, 5, c_void_p)(r)                         # put_Response
            soltar(r)
        soltar(p)

    def _permiso(self, s, a):
        met(a, 7, c_int)(2)                                # DENY a todo: ubicación, micrófono, cámara, avisos…
        self.avisar("permiso_negado", clase=leer(a, 4, c_int))

    def _ventana_nueva(self, s, a):
        met(a, 6, w.BOOL)(True)                            # nunca ventanas sueltas
        url = self.segura(texto(a, 3))
        if leer(a, 8, w.BOOL) and self.permitida(url) and url.startswith("http"):
            ir(self.web, url)                              # si la abrió la persona, sigue en la misma vista

    def _otro_programa(self, s, a):
        met(a, 7, w.BOOL)(True)                            # put_Cancel: una página no abre programas (mailto:, ms-…:)
        self.avisar("programa_bloqueado", url=texto(a, 3)[:100])

    def _descarga(self, s, a):
        nombre = os.path.basename(texto(a, 6))
        if nombre.lower().endswith(VETADOS):
            met(a, 5, w.BOOL)(True)                        # put_Cancel
            met(a, 9, w.BOOL)(True)                        # put_Handled
            self.avisar("descarga_bloqueada", nombre=nombre)

    # ------------------------------------------------------------------ órdenes de la interfaz
    def avisar(self, que, **datos):
        if self.ui:
            met(self.ui, 32, c_wchar_p)(json.dumps({"que": que, **datos}))   # PostWebMessageAsJson

    def _mensaje(self, s, a):
        if not texto(a, 3).startswith(self.origen + "/"):  # get_Source: solo nuestra propia página
            return
        d = json.loads(texto(a, 4))
        que = d.get("que")
        if que == "ir":
            url, self.pasada = str(d.get("url", "")), ""
            if url.startswith("/vista/"):                  # una página hecha en Timai: solo esa carpeta de esta PC queda permitida
                self.ficha = url.split("/")[2]
                url = self.origen + url
            url = self.segura(url)
            if not self.permitida(url):
                return self.avisar("bloqueada", url=url[:300], sin_https=False)
            self._ancho(False)
            ir(self.web, url)
            self._al_frente()
        elif que == "inicio":
            self._ancho(True)
            ir(self.web, "about:blank")
        elif que == "frente":
            self._al_frente()
        elif que == "hueco":
            self.hueco = [max(0, float(d.get(k) or 0)) for k in ("x", "y", "ancho", "alto")]
            self.tapada = bool(d.get("tapada"))            # un menú o una pregunta de Timai tiene que verse por encima
            self._acomodar()
        elif que == "cerrar":
            u32.DestroyWindow(self.h)
        elif que in ("atras", "adelante", "recargar", "parar"):
            met(self.web, {"atras": 40, "adelante": 41, "recargar": 31, "parar": 43}[que])()
        elif que in ("paleta", "senalar", "texto", "entero"):
            js = "(document.querySelector('main,article')||document.body).innerText.slice(0,%d)" % (8000 if que == "texto" else 100000) if que in ("texto", "entero") \
                else (PIEZAS / f"{que}.js").read_text(encoding="utf-8")
            self.en_mundo_aparte(js, lambda v: self.avisar(que, valor=v))
        elif que == "manos":
            self._manos(d.get("orden") if isinstance(d.get("orden"), dict) else {})
        elif que == "foto":
            c = {k: max(0, int(d.get(k) or 0)) for k in ("x", "y", "width", "height")}
            cdp(self.web, "Page.captureScreenshot", json.dumps({"format": "jpeg", "quality": 62, "clip": {**c, "scale": 480 / max(c["width"], 480)}}),
                lambda hr, t: self.avisar("foto", valor="" if hr else json.loads(t).get("data", "")))
        elif que == "borrar":
            perfil = leer(pedir(self.web, "WebView2_13"), 105)
            met(pedir(perfil, "Profile2"), 12, c_void_p)(manejador(lambda hr, b: self.avisar("borrado", ok=not fallo(hr))))
        elif que == "afuera" and str(d.get("url", "")).startswith(("https://", "http://")):
            webbrowser.open(d["url"])

    def _manos(self, orden):
        """Un paso de «Timai navega por vos». Toca y escribe como lo haría la persona, en la página que está a la vista."""
        def mandar(cola, valor):
            if not cola:
                return self.avisar("manos", valor=valor)
            (metodo, datos), *resto = cola
            cdp(self.web, metodo, json.dumps(datos), lambda hr, t: mandar(resto, valor) if not hr else self.avisar("manos", valor={"error": "no pude"}))

        def listo(v):
            v = v if isinstance(v, dict) else {"error": "no pude"}
            if orden.get("hacer") != "preparar" or not v.get("ok"):
                return self.avisar("manos", valor=v)
            if orden.get("para") == "escribir":
                cola = [("Input.insertText", {"text": str(orden.get("texto") or "")})] if orden.get("texto") else []
                if orden.get("enter"):
                    tecla = {"key": "Enter", "code": "Enter", "windowsVirtualKeyCode": 13, "text": "\r"}
                    cola += [("Input.dispatchKeyEvent", {"type": "keyDown", **tecla}), ("Input.dispatchKeyEvent", {"type": "keyUp", **tecla})]
            else:
                raton = {"x": v["x"], "y": v["y"], "button": "left", "clickCount": 1}
                cola = [("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": v["x"], "y": v["y"]}),
                        ("Input.dispatchMouseEvent", {"type": "mousePressed", **raton}), ("Input.dispatchMouseEvent", {"type": "mouseReleased", **raton})]
            mandar(cola, {"ok": True})

        self.en_mundo_aparte(f"({(PIEZAS / 'manos.js').read_text(encoding='utf-8')})({json.dumps(orden)})", listo)

    def _ancho(self, si):
        if si != self.ancha:
            self.ancha = si
            self._acomodar()

    def _al_frente(self):
        if not self.oculta:
            u32.ShowWindow(self.h, 9 if u32.IsIconic(self.h) else 5)
            u32.SetForegroundWindow(self.h)

    def en_mundo_aparte(self, js, listo):
        """Corre js sin que la página lo vea ni lo pueda cambiar (DevTools, sin puerto abierto)."""
        def error(donde, hr, t):
            self.avisar("error", donde=donde, detalle=t[:200])

        def con_marco(hr, t):
            if hr:
                return error("marco", hr, t)
            cdp(self.web, "Page.createIsolatedWorld", json.dumps({"frameId": json.loads(t)["frameTree"]["frame"]["id"], "worldName": "timai"}), con_mundo)

        def con_mundo(hr, t):
            if hr:
                return error("mundo", hr, t)
            cdp(self.web, "Runtime.evaluate", json.dumps({"expression": js, "contextId": json.loads(t)["executionContextId"],
                "awaitPromise": True, "returnByValue": True}),
                lambda hr, t: error("evaluar", hr, t) if hr else listo(json.loads(t)["result"].get("value")))

        cdp(self.web, "Page.getFrameTree", "{}", con_marco)

    def correr(self):
        m = w.MSG()
        while u32.GetMessageW(byref(m), None, 0, 0) > 0:
            u32.TranslateMessage(byref(m))
            u32.DispatchMessageW(byref(m))


def abrir(puerto, url="", tema="", oculta=False, duenia=0):
    """El proceso del navegador. Si esta PC no tiene WebView2, se abre el navegador de siempre."""
    datos = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "TimaiPrint" / "navegador"
    datos.mkdir(parents=True, exist_ok=True)
    motivo = ""
    try:
        n = Navegador(f"http://127.0.0.1:{puerto}/navegador.html?tema={quote(tema)}&ir={quote(url, safe='')}{'&costado=1' if duenia else ''}", datos, oculta, duenia=duenia)
        n.correr()
        motivo = n.fallo
    except OSError as e:
        motivo = str(e)
    if motivo:
        log.warning("Sin navegador propio (%s): abro el de siempre", motivo)
        webbrowser.open(url if url.startswith("https://") else "https://safe.duckduckgo.com/")


class Lanzador:
    """Del lado de la app: abre la ventana, o le avisa a la que ya está abierta."""

    def __init__(self, eventos):
        self.eventos, self.proceso = eventos, None
        self.pendiente = ""   # lo que hay que hacer apenas abra (Timai navega por vos)
        self.costado = False  # ¿está abierto adentro de la ventana de Timai?

    def abrir(self, puerto, url="", tema="", pedido="", modo="costado"):
        if self.proceso and self.proceso.poll() is None:
            self.eventos.publicar("navegar", {"url": url, "pedido": pedido})
            return
        self.pendiente = pedido
        orden = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, str(Path(__file__).parents[1] / "iniciar.py")]
        from . import manos_pc
        duenia = next((h for h, _ in manos_pc.ventanas() if manos_pc.es_timai(h)), 0) if modo == "costado" else 0
        duenia = duenia if entra(duenia) else 0
        self.proceso = subprocess.Popen([*orden, "--navegador", url, "--tema", tema, "--puerto", str(puerto), *(["--duenia", str(duenia)] if duenia else [])])
        if duenia:
            self.costado = True
            self.eventos.publicar("costado", {"abierto": True})
            threading.Thread(target=self._esperar, args=(self.proceso,), daemon=True).start()

    def _esperar(self, proceso):
        proceso.wait()
        if proceso is self.proceso:
            self.costado = False
            self.eventos.publicar("costado", {"abierto": False})

    def cerrar(self):
        if self.proceso and self.proceso.poll() is None:
            self.proceso.terminate()
            self.proceso.wait(5)
