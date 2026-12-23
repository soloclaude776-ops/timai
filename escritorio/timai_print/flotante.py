"""Timai flotante: una mascota con vida que queda siempre arriba de todas las ventanas.

- Mira el mouse cuando te acercás, mira para los costados cuando está tranquilo y parpadea.
- Mientras imprime, «vigila» la impresión; cuando termina salta, festeja y te pregunta «¿la saco?».
- Si no hay nadie un rato, bosteza y se duerme; cuando volvés, se despierta sorprendido.
- La antena se bambolea con los saltos y cuando lo arrastrás; los globitos se escriben de a poco.

Clic: abre la app completa · Arrastrar: lo movés · Clic derecho: menú.
Se dibuja con mascota.py (Pillow) en una ventana «layered» de Windows con transparencia real
(bordes suaves y los clics pasan a través de las partes vacías).
"""

import ctypes
import math
import queue
import random
import threading
import time
import tkinter as tk
from ctypes import wintypes

from PIL import Image, ImageChops, ImageTk

from .mascota import ALTO, ANCHO, CX, PISO, Pose, dibujar

ROJO, AMBAR, GRIS, VERDE = (240, 68, 56), (251, 191, 36), (148, 163, 184), (71, 205, 137)
CLAVE = "#ff00fe"


# ====================================================================== ventana con transparencia real
class _BLEND(ctypes.Structure):
    _fields_ = [("BlendOp", ctypes.c_ubyte), ("BlendFlags", ctypes.c_ubyte),
                ("SourceConstantAlpha", ctypes.c_ubyte), ("AlphaFormat", ctypes.c_ubyte)]


class _BMIH(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
                ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD)]


class CapaWindows:
    """Pinta una imagen RGBA en una ventana Tk usando UpdateLayeredWindow (alfa por píxel)."""

    def __init__(self, root, ancho, alto):
        u, g = ctypes.windll.user32, ctypes.windll.gdi32
        self.u, self.g = u, g
        u.GetParent.restype = wintypes.HWND
        u.GetParent.argtypes = [wintypes.HWND]
        u.GetDC.restype = wintypes.HDC
        u.GetDC.argtypes = [wintypes.HWND]
        u.GetWindowLongPtrW.restype = ctypes.c_ssize_t
        u.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
        u.SetWindowLongPtrW.restype = ctypes.c_ssize_t
        u.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
        u.UpdateLayeredWindow.argtypes = [wintypes.HWND, wintypes.HDC, ctypes.POINTER(wintypes.POINT),
                                          ctypes.POINTER(wintypes.SIZE), wintypes.HDC, ctypes.POINTER(wintypes.POINT),
                                          wintypes.COLORREF, ctypes.POINTER(_BLEND), wintypes.DWORD]
        g.CreateCompatibleDC.restype = wintypes.HDC
        g.CreateCompatibleDC.argtypes = [wintypes.HDC]
        g.CreateDIBSection.restype = wintypes.HBITMAP
        g.CreateDIBSection.argtypes = [wintypes.HDC, ctypes.c_void_p, wintypes.UINT, ctypes.POINTER(ctypes.c_void_p),
                                       wintypes.HANDLE, wintypes.DWORD]
        g.SelectObject.restype = wintypes.HGDIOBJ
        g.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]

        root.update_idletasks()
        self.hwnd = u.GetParent(root.winfo_id()) or root.winfo_id()
        ex = u.GetWindowLongPtrW(self.hwnd, -20)
        u.SetWindowLongPtrW(self.hwnd, -20, ex | 0x80000 | 0x80 | 0x8)  # LAYERED | TOOLWINDOW | TOPMOST
        g.DeleteObject.argtypes = [wintypes.HGDIOBJ]
        self.pantalla = u.GetDC(None)
        self.mem = g.CreateCompatibleDC(self.pantalla)
        self.bmp = None
        self._crear_dib(ancho, alto)
        self.blend = _BLEND(0, 0, 255, 1)

    def _crear_dib(self, ancho, alto):
        """Bitmap de 32 bits donde se copia cada cuadro (se recrea si cambia el tamaño)."""
        g = self.g
        bmi = _BMIH(ctypes.sizeof(_BMIH), ancho, -alto, 1, 32, 0, 0, 0, 0, 0, 0)
        bits = ctypes.c_void_p()
        nuevo = g.CreateDIBSection(self.mem, ctypes.byref(bmi), 0, ctypes.byref(bits), None, 0)
        g.SelectObject(self.mem, nuevo)
        if self.bmp:
            g.DeleteObject(self.bmp)
        self.bmp, self.bits, self.ancho, self.alto = nuevo, bits, ancho, alto

    def pintar(self, imagen: Image.Image, x, y):
        if imagen.size != (self.ancho, self.alto):
            self._crear_dib(*imagen.size)
        r, gg, b, a = imagen.split()
        datos = Image.merge("RGBA", (ImageChops.multiply(b, a), ImageChops.multiply(gg, a),
                                     ImageChops.multiply(r, a), a)).tobytes()
        ctypes.memmove(self.bits, datos, len(datos))
        self.u.UpdateLayeredWindow(self.hwnd, self.pantalla, ctypes.byref(wintypes.POINT(int(x), int(y))),
                                   ctypes.byref(wintypes.SIZE(self.ancho, self.alto)), self.mem,
                                   ctypes.byref(wintypes.POINT(0, 0)), 0, ctypes.byref(self.blend), 2)


class CapaTk:
    """Plan B (si falla la transparencia real): color clave + imagen en un Label."""

    def __init__(self, root, ancho, alto):
        self.root = root
        root.configure(bg=CLAVE)
        try:
            root.attributes("-transparentcolor", CLAVE)
        except tk.TclError:
            pass
        self.label = tk.Label(root, bg=CLAVE, bd=0, highlightthickness=0)
        self.label.pack()
        self.fondo = Image.new("RGBA", (ancho, alto), (255, 0, 254, 255))
        self.foto = None

    def pintar(self, imagen, x, y):
        plano = Image.alpha_composite(self.fondo, imagen)
        alfa = imagen.getchannel("A").point(lambda v: 255 if v > 110 else 0)
        plano = Image.composite(plano, self.fondo, alfa).convert("RGB")
        self.foto = ImageTk.PhotoImage(plano)
        self.label.configure(image=self.foto)
        self.root.geometry(f"+{int(x)}+{int(y)}")


# ====================================================================== la mascota
class Flotante:
    def __init__(self, nucleo, abrir_app, salir, abrir_voz=None):
        self.nucleo = nucleo
        self.abrir_app = abrir_app
        self.abrir_voz = abrir_voz or abrir_app
        self.salir = salir
        self.cola = queue.Queue()

        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            pass
        self.root = r = tk.Tk()
        self.esc = r.winfo_fpixels("1i") / 96
        r.title("Timai")
        r.overrideredirect(True)
        r.attributes("-topmost", True)
        self.w, self.h = int(ANCHO * self.esc), int(ALTO * self.esc)
        cfg = nucleo.config.get("flotante") or {}
        sw, sh = r.winfo_screenwidth(), r.winfo_screenheight()
        self.x = min(max(0, cfg.get("x", sw - self.w - int(12 * self.esc))), sw - self.w)
        self.y = min(max(0, cfg.get("y", sh - self.h - int(48 * self.esc))), sh - self.h)
        r.geometry(f"{self.w}x{self.h}+{self.x}+{self.y}")
        try:
            self.capa = CapaWindows(r, self.w, self.h)
        except Exception:
            self.capa = CapaTk(r, self.w, self.h)

        # ---- estado de la animación
        ahora = time.time()
        self.t0 = ahora
        self.ultimo_tic = ahora
        self.mirada = [0.0, 0.0]
        self.mirada_obj = [0.0, 0.0]
        self.prox_mirada = ahora + 1
        self.prox_parpadeo = ahora + 2
        self.parpadeo_ini = 0.0
        self.doble = False
        self.salto, self.vel_salto = 0.0, 0.0
        self.aplastar, self.vel_aplastar = 1.0, 0.0
        self.antena, self.vel_antena = 0.0, 0.0
        self.saludo_hasta = 0.0
        self.sorpresa_hasta = 0.0
        self.festejo_hasta = 0.0
        self.triste_hasta = 0.0
        self.ultimo_mouse = (0, 0)
        self.ultimo_mov_mouse = ahora
        self.ultima_actividad = ahora
        self.hover = False
        self.dormido = False
        self.arrastre = None
        self.vel_arrastre = (0.0, 0.0)
        self.globo = None      # {"texto","nivel","hasta","botones","inicio","cerrar"}
        self.zonas = {}
        self.estado = nucleo.impresora.estado()
        self.ultimo_estado = 0
        self.pregunta = nucleo.retiro.pregunta
        self.ultimo_dibujo = 0
        self.oculto = False

        for ev, fn in (("<ButtonPress-1>", self._apretar), ("<B1-Motion>", self._mover),
                       ("<ButtonRelease-1>", self._soltar), ("<ButtonPress-3>", self._menu)):
            r.bind(ev, fn)

        self.menu = tk.Menu(r, tearoff=0)
        self.menu.add_command(label="Abrir Timai Desktop", command=self.abrir_app)
        self.menu.add_command(label="Hablarle a Timai (manos libres)", command=self.abrir_voz)
        self.menu.add_command(label="¿Cómo va?", command=lambda: self._accion("estado"))
        self.menu.add_command(label="Pausar", command=lambda: self._accion("pausar"))
        self.menu.add_command(label="Reanudar", command=lambda: self._accion("reanudar"))
        self.menu.add_command(label="Prender / apagar luz", command=self._luz)
        self.menu.add_separator()
        self.menu.add_command(label="Esconder 1 hora", command=self._esconder)
        self.menu.add_command(label="Cerrar Timai Desktop", command=self.salir)

        nucleo.eventos.suscribir(lambda t, d: self.cola.put((t, d)),
                                 ["aviso", "pregunta_retiro", "impresion_fin", "impresion_inicio"])
        if self.pregunta:
            self._mostrar_pregunta(self.pregunta)
        else:
            self.decir("¡Hola! Soy Timai. Tocame para abrir la app.", "info", 6)
            self.saludo_hasta = ahora + 1.6
        r.after(30, self._tic)
        r.after(2000, self._arriba)

    def correr(self):
        self.root.mainloop()

    # ------------------------------------------------------------------ eventos del núcleo
    def _evento(self, tipo, datos):
        ahora = time.time()
        self.ultima_actividad = ahora
        if tipo == "pregunta_retiro":
            self.pregunta = datos
            if datos and not datos.get("programado_para"):
                self._mostrar_pregunta(datos)
            elif self.globo and self.globo.get("botones"):
                self.globo = None
        elif tipo == "impresion_fin":
            if datos.get("resultado") == "ok":
                self.festejo_hasta = ahora + 12
                self.saludo_hasta = ahora + 2
                self._impulso(260)
            else:
                self.triste_hasta = ahora + 45
        elif tipo == "impresion_inicio":
            self.sorpresa_hasta = ahora + 0.8
            self._impulso(180)
        elif tipo == "aviso":
            n = datos.get("nivel", "info")
            self.decir(datos["texto"], n, 8 if len(datos["texto"]) < 90 else 14)
            if n in ("alerta", "error"):
                self.sorpresa_hasta = ahora + 0.8

    def decir(self, texto, nivel="info", segundos=8):
        if self.globo and self.globo.get("botones") and nivel in ("info", "ok"):
            return
        self.globo = {"texto": texto, "nivel": nivel, "hasta": time.time() + segundos + len(texto) / 40,
                      "botones": [], "inicio": time.time(), "cerrar": True}
        self._despertar()

    def _mostrar_pregunta(self, p):
        self.globo = {"texto": p.get("texto") or "Terminó la pieza. ¿La saco?", "nivel": "ok", "hasta": None,
                      "inicio": time.time(), "cerrar": False,
                      "botones": [("Sí", "si", True), ("No", "no", False), ("En 10 min", "luego", False)]}
        self._despertar()

    # ------------------------------------------------------------------ acciones
    def _accion(self, accion, args=None):
        def hacer():
            r = self.nucleo.ejecutar(accion, args or {})
            self.cola.put(("aviso", {"texto": r.get("texto", ""), "nivel": "info" if r.get("ok") else "alerta"}))
        threading.Thread(target=hacer, daemon=True).start()

    def _luz(self):
        self._accion("luz", {"prender": self.estado.get("luz") != "on"})

    def _responder(self, respuesta):
        self.globo = None
        if respuesta == "si":
            self.saludo_hasta = time.time() + 1.2
        self._accion("retiro", {"respuesta": respuesta, "minutos": 10})

    def _esconder(self):
        self.oculto = True
        self.root.withdraw()

        def volver():
            self.oculto = False
            self.root.deiconify()
        self.root.after(3600 * 1000, volver)

    def _menu(self, ev):
        if not self._en("mascota", ev.x, ev.y):
            return
        e = self.estado
        self.menu.entryconfig("Pausar", state="normal" if e["estado"] in ("RUNNING", "PREPARE") else "disabled")
        self.menu.entryconfig("Reanudar", state="normal" if e["estado"] == "PAUSE" else "disabled")
        self.menu.tk_popup(ev.x_root, ev.y_root)

    def _arriba(self):
        if not self.oculto:
            self.root.attributes("-topmost", True)
            self.root.lift()
        self.root.after(3000, self._arriba)

    # ------------------------------------------------------------------ mouse
    def _en(self, zona, x, y):
        z = self.zonas.get(zona)
        return bool(z) and z[0] <= x <= z[2] and z[1] <= y <= z[3]

    def _apretar(self, ev):
        for nombre in list(self.zonas):
            if nombre.startswith("btn_") and self._en(nombre, ev.x, ev.y):
                self._responder(nombre[4:])
                return
        if self._en("cerrar", ev.x, ev.y):
            self.globo = None
            return
        if self._en("mascota", ev.x, ev.y):
            self.arrastre = (ev.x_root, ev.y_root, self.x, self.y, False, ev.x_root, time.time())

    def _mover(self, ev):
        if not self.arrastre:
            return
        x0, y0, wx, wy, movido, ultx, ultt = self.arrastre
        dx, dy = ev.x_root - x0, ev.y_root - y0
        if movido or abs(dx) + abs(dy) > 5:
            ahora = time.time()
            self.vel_arrastre = ((ev.x_root - ultx) / max(0.001, ahora - ultt), dy)
            self.arrastre = (x0, y0, wx, wy, True, ev.x_root, ahora)
            self.x, self.y = wx + dx, wy + dy

    def _soltar(self, ev):
        if self.arrastre and not self.arrastre[4]:
            self.saludo_hasta = time.time() + 1.0
            self._impulso(150)
            self.abrir_app()
        elif self.arrastre:
            self._impulso(60)
            self.nucleo.config.actualizar({"flotante": {"x": int(self.x), "y": int(self.y)}})
            self.root.geometry(f"+{int(self.x)}+{int(self.y)}")
        self.arrastre = None
        self.vel_arrastre = (0.0, 0.0)

    # ------------------------------------------------------------------ física
    def _impulso(self, v):
        if self.salto < 2:
            self.vel_salto = v

    def _despertar(self):
        if self.dormido:
            self.dormido = False
            self.sorpresa_hasta = time.time() + 0.7
            self._impulso(140)
        self.ultima_actividad = time.time()

    # ------------------------------------------------------------------ ciclo principal
    def _tic(self):
        ahora = time.time()
        dt = min(0.1, ahora - self.ultimo_tic)
        self.ultimo_tic = ahora
        t = ahora - self.t0

        while True:
            try:
                tipo, datos = self.cola.get_nowait()
            except queue.Empty:
                break
            self._evento(tipo, datos)
        if ahora - self.ultimo_estado > 0.5:
            self.estado = self.nucleo.impresora.estado()
            self.ultimo_estado = ahora
        e = self.estado
        if self.globo and self.globo.get("hasta") and ahora > self.globo["hasta"]:
            self.globo = None
            if self.pregunta and not self.pregunta.get("programado_para"):
                self._mostrar_pregunta(self.pregunta)

        # ---- mouse: dónde está y si se movió
        px, py = self.root.winfo_pointerxy()
        if (px, py) != self.ultimo_mouse:
            self.ultimo_mouse = (px, py)
            self.ultimo_mov_mouse = ahora
        ojos_x = self.x + CX * self.esc
        ojos_y = self.y + (PISO - 62) * self.esc
        dx, dy = px - ojos_x, py - ojos_y
        dist = math.hypot(dx, dy)
        antes_hover = self.hover
        self.hover = self.arrastre is None and self._en("mascota", px - self.x, py - self.y)
        cerca = dist < 260 * self.esc and ahora - self.ultimo_mov_mouse < 2
        if self.hover or cerca:
            self._despertar()
        if self.hover and not antes_hover:
            self._impulso(110)

        imprimiendo = e["estado"] in ("RUNNING", "PREPARE")
        if imprimiendo or self.globo:
            self.ultima_actividad = ahora
        if not self.dormido and e["conectada"] and ahora - self.ultima_actividad > 180 and not self.hover:
            self.dormido = True

        # ---- ánimo
        if ahora < self.sorpresa_hasta:
            animo = "sorpresa"
        elif ahora < self.festejo_hasta or (self.pregunta and not self.pregunta.get("programado_para")):
            animo = "feliz"
        elif not e["conectada"] or self.dormido:
            animo = "dormido"
        elif ahora < self.triste_hasta:
            animo = "error"
        elif e["estado"] == "PAUSE":
            animo = "pausa"
        elif self.hover:
            animo = "atento"
        elif imprimiendo:
            animo = "trabajando"
        else:
            animo = "normal"

        # ---- mirada
        if self.arrastre and self.arrastre[4]:
            vx = self.vel_arrastre[0]
            self.mirada_obj = [max(-1, min(1, vx / 800)), 0.2]
        elif animo != "dormido" and (self.hover or (dist < 1400 * self.esc and ahora - self.ultimo_mov_mouse < 3)):
            fuerza = min(1.0, dist / (220 * self.esc))
            self.mirada_obj = [dx / max(dist, 1) * fuerza, dy / max(dist, 1) * fuerza * 0.9]
        elif ahora > self.prox_mirada:
            if imprimiendo and random.random() < 0.75:
                self.mirada_obj = [random.uniform(-1, -0.4), random.uniform(0.4, 0.9)]  # vigila la impresión
            elif random.random() < 0.35:
                self.mirada_obj = [0.0, 0.0]
            else:
                self.mirada_obj = [random.uniform(-0.9, 0.9), random.uniform(-0.6, 0.6)]
            self.prox_mirada = ahora + random.uniform(1.2, 3.8)
        rapidez = 1 - math.exp(-dt * 16)
        self.mirada[0] += (self.mirada_obj[0] - self.mirada[0]) * rapidez
        self.mirada[1] += (self.mirada_obj[1] - self.mirada[1]) * rapidez

        # ---- parpadeo
        apertura = 1.0
        if animo != "dormido":
            if ahora > self.prox_parpadeo:
                self.parpadeo_ini = ahora
                self.doble = random.random() < 0.2
                self.prox_parpadeo = ahora + random.uniform(2.2, 6.0)
            fase = ahora - self.parpadeo_ini
            dur = 0.16
            if fase < dur:
                apertura = abs(math.cos(fase / dur * math.pi))
            elif self.doble and dur + 0.08 < fase < 2 * dur + 0.08:
                apertura = abs(math.cos((fase - dur - 0.08) / dur * math.pi))

        # ---- saltos (gravedad) y aplastamiento (resorte)
        if animo == "feliz" and self.salto < 1 and self.vel_salto <= 0 and random.random() < dt * 1.6:
            self._impulso(random.uniform(150, 230))
        antes = self.salto
        self.vel_salto -= 900 * dt
        self.salto = max(0.0, self.salto + self.vel_salto * dt)
        if self.salto == 0 and antes > 0:
            self.vel_aplastar += min(3.5, abs(self.vel_salto) / 120)  # aterriza: se aplasta
            self.vel_salto = 0
        respiracion = 1 + math.sin(t * 2.3) * (0.006 if animo == "dormido" else 0.012)
        estirar = -0.06 if self.vel_salto > 60 else 0.0
        acel = (respiracion + estirar - self.aplastar) * 260 - self.vel_aplastar * 14
        self.vel_aplastar += acel * dt
        self.aplastar += self.vel_aplastar * dt

        # ---- antena (resorte con inercia)
        empuje = -self.vel_arrastre[0] / 900 if self.arrastre else 0
        empuje += self.mirada_obj[0] * 0.15 + math.sin(t * 1.4) * 0.05
        acel = (empuje - self.antena) * 120 - self.vel_antena * 6 - self.vel_salto * 0.02
        self.vel_antena += acel * dt
        self.antena = max(-0.9, min(0.9, self.antena + self.vel_antena * dt))

        # ---- globito que se escribe de a poco (y la boca se mueve mientras)
        globo, boca = None, 0.0
        if self.globo:
            visibles = int((ahora - self.globo["inicio"]) * 42)
            texto = self.globo["texto"]
            escribiendo = visibles < len(texto)
            globo = {**self.globo, "texto": texto[:max(1, visibles)],
                     "botones": self.globo["botones"] if not escribiendo else []}
            if escribiendo:
                boca = 0.5 + 0.5 * math.sin(t * 22)
        elif self.hover and not self.arrastre:
            globo = {"texto": self._resumen(e), "nivel": "info", "botones": []}

        led = {"dormido": GRIS, "error": ROJO, "pausa": AMBAR}.get(animo, VERDE)
        if not e["conectada"]:
            led = GRIS
        elif imprimiendo and int(t * 2) % 2:
            led = AMBAR

        pose = Pose(t=t, animo=animo, mirada=tuple(self.mirada), apertura=apertura, salto=self.salto,
                    aplastar=self.aplastar, antena=self.antena,
                    brazo=1.0 if ahora < self.saludo_hasta else 0.0, boca=boca,
                    progreso=e["progreso"] if e["estado"] in ("RUNNING", "PAUSE", "PREPARE") else None,
                    led=led, etiqueta=self._etiqueta(e), globo=globo,
                    chispas=ahora < self.festejo_hasta, zzz=animo == "dormido",
                    signo="!" if animo == "sorpresa" else None)

        # cuadros por segundo según cuánto se mueve
        activo = (self.hover or self.arrastre or self.salto > 0 or abs(self.vel_aplastar) > 0.05 or globo
                  or ahora - self.ultimo_mov_mouse < 2 or animo == "feliz" or apertura < 1)
        intervalo = 1 / 30 if activo else (1 / 8 if animo == "dormido" else 1 / 15)
        if not self.oculto and ahora - self.ultimo_dibujo >= intervalo * 0.9:
            imagen, self.zonas = dibujar(pose, self.esc)
            self.capa.pintar(imagen, self.x, self.y)
            self.ultimo_dibujo = ahora
        self.root.after(int(1000 / 30), self._tic)

    # ------------------------------------------------------------------ textos
    @staticmethod
    def _etiqueta(e):
        if not e["conectada"]:
            return "Sin impresora"
        if e["estado"] in ("RUNNING", "PREPARE", "PAUSE"):
            h, m = divmod(e["minutos_restantes"], 60)
            resto = f" · {h} h {m:02d} m" if h else (f" · {m} min" if m else "")
            return ("Pausa · " if e["estado"] == "PAUSE" else "") + f"{e['progreso']}%{resto}"
        return e["estado_texto"]

    @staticmethod
    def _resumen(e):
        if not e["conectada"]:
            return f"No estoy conectado a la impresora. {e['detalle_conexion']}"
        lineas = [e["estado_texto"] + (f" — {e['etapa']}" if e["etapa"] else "")]
        if e["archivo"] and e["estado"] in ("RUNNING", "PREPARE", "PAUSE"):
            lineas.append(f"«{e['archivo'].replace('.gcode', '')}» · capa {e['capa']}/{e['capas_total']}")
        lineas.append(f"Boquilla {e['boquilla'] or 0:.0f}° · Cama {e['cama'] or 0:.0f}°")
        lineas.append("Clic: abrir · Clic derecho: menú")
        return "\n".join(lineas)
