"""Acceso rápido de Timai (estilo «quick entry»): una pastilla flotante siempre arriba que se
abre como barra para escribirle o hablarle a Timai, y responde ahí mismo.

  Ctrl+Alt+T  abrir / cerrar la barra (desde cualquier programa)
  Enter       enviar · Esc  cerrar · clic derecho  menú · arrastrar la carita  mover

La pastilla muestra el estado de la impresora con una línea de progreso. Cuando termina una pieza,
se abre sola con «¿La saco?» y botones. Si le hablás (micrófono → Whisper de Groq), contesta en voz alta.
"""

import ctypes
import io
import logging
import math
import os
import queue
import random
import re
import subprocess
import threading
import time
import tkinter as tk
import wave
import webbrowser
from ctypes import wintypes

from PIL import Image, ImageDraw, ImageTk

from .vocero import vocero

log = logging.getLogger("timai.acceso")

TEMAS = {
    "oscuro": {"fondo": "#1f2326", "borde": "#384047", "texto": "#eef2f4", "tenue": "#9aa8b4", "campo": "#2a3035",
               "acento": "#2dd4bf", "acento_txt": "#04201d", "boton": "#2f363c", "peligro": "#f97066"},
    "claro": {"fondo": "#ffffff", "borde": "#d5dce3", "texto": "#14202b", "tenue": "#5b6b79", "campo": "#f3f5f7",
              "acento": "#0f766e", "acento_txt": "#ffffff", "boton": "#eef2f6", "peligro": "#b42318"},
}
FUENTE = "Segoe UI"


def _tema_windows():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return "claro" if winreg.QueryValueEx(k, "AppsUseLightTheme")[0] else "oscuro"
    except OSError:
        return "oscuro"


# ====================================================================== voz (micrófono y parlante)
SILENCIO = 0.8   # segundos callado para entender que terminaste de hablar


class SinMicrofono(Exception):
    pass


def grabar_frase(al_nivel=None, maximo=10.0):
    """Graba hasta que dejás de hablar. Devuelve WAV (bytes) o b'' si no hubo voz."""
    try:
        import sounddevice as sd
        sd.query_devices(kind="input")
    except Exception:
        raise SinMicrofono("No encuentro un micrófono. Conectá los auriculares o un micrófono y probá de nuevo.")
    from array import array
    fs = 16000
    partes, hubo_voz, ultimo_sonido, inicio, ruido = [], False, time.time(), time.time(), 120.0
    with sd.RawInputStream(samplerate=fs, channels=1, dtype="int16", blocksize=1600) as flujo:
        while True:
            crudo, _ = flujo.read(1600)
            bloque = bytes(crudo)
            partes.append(bloque)
            muestras = array("h", bloque)
            rms = math.sqrt(sum(m * m for m in muestras) / max(1, len(muestras)))
            if al_nivel:
                al_nivel(min(1.0, rms / 3000))
            ahora = time.time()
            # Se acomoda al ruido del lugar: con un ventilador prendido no se queda esperando un silencio que no llega.
            if rms > max(380, ruido * 2.4):
                hubo_voz, ultimo_sonido = True, ahora
            else:
                ruido += (min(rms, 1500) - ruido) * 0.15
            if (hubo_voz and ahora - ultimo_sonido > SILENCIO) or (not hubo_voz and ahora - inicio > 5) \
                    or ahora - inicio > maximo:
                break
    if not hubo_voz:
        return b""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(fs)
        w.writeframes(b"".join(partes))
    return buf.getvalue()


def para_voz(texto):
    t = re.sub(r"^(PIEZA_EN_CAMA|FILAMENTO): ", "", texto or "")
    t = re.sub(r"[«»\"]", "", t)
    t = re.sub(r"(\d+)\s*°C?", r"\1 grados", t)
    t = re.sub(r"(\d+)\s*%", r"\1 por ciento", t)
    t = re.sub(r"\.gcode(\.3mf)?|\.3mf", "", t).replace("_", " ").replace("·", ",")
    t = re.sub(r"\(.*?\)", "", t)
    lineas = [re.sub(r"^[•\-]\s*", "", l).strip() for l in t.split("\n") if l.strip()]
    if len(lineas) > 6:
        lineas = lineas[:6] + [f"Y {len(lineas) - 6} más."]
    return ". ".join(lineas)[:450]


# La voz natural (vocero.py) y, si no se puede, la de Windows. Todo pasa en otro hilo: la paleta no espera.
_turno, _dicho = 0, None


class Dicho:
    """Algo que se dice en voz alta. Con `sigue()` va hablando mientras la respuesta se escribe; `fin()` trae el texto entero."""

    def __init__(self, cfg=None):
        global _turno, _dicho
        callar()
        _turno += 1
        self.turno, self.cfg, self.activo, self.proceso = _turno, cfg or {}, True, None
        self.texto, self.cerrado, self._hay = "", False, threading.Event()
        _dicho = self
        threading.Thread(target=self._correr, daemon=True, name="voz").start()

    def sigue(self, texto):
        self.texto = texto
        self._hay.set()

    def fin(self, texto):
        self.texto, self.cerrado = texto, True
        self._hay.set()

    def cortar(self):
        self.activo = False
        self._hay.set()
        if self.proceso and self.proceso.poll() is None:
            self.proceso.kill()
        vocero.callar()

    def _correr(self):
        try:
            natural = vocero.esperar()
            while self.activo:
                self._hay.wait()
                self._hay.clear()
                cerrado = self.cerrado
                if self.activo and natural:
                    vocero.decir(self.turno, self.texto, cerrado, self.cfg)
                if cerrado:
                    break
            if self.activo and natural and vocero.empezo():
                vocero.termino()
            elif self.activo:
                vocero.callar()
                self._de_windows()
        finally:
            self.activo = False

    def _de_windows(self):
        script = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                  "$v = $s.GetInstalledVoices() | ForEach-Object { $_.VoiceInfo } | "
                  "Where-Object { $_.Culture.Name -like 'es-*' } | Sort-Object { $_.Culture.Name -ne 'es-MX' } | "
                  "Select-Object -First 1; if ($v) { $s.SelectVoice($v.Name) }; $s.Speak($env:TIMAI_TEXTO)")
        try:
            self.proceso = subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                                            env={**os.environ, "TIMAI_TEXTO": para_voz(self.texto)}, creationflags=0x08000000)
            if not self.activo:
                self.proceso.kill()
            self.proceso.wait()
        except OSError:
            pass


def hablar(texto, cfg=None):
    Dicho(cfg).fin(texto)


def hablando():
    return bool(_dicho and _dicho.activo)


def callar():
    if hablando():
        _dicho.cortar()


# ====================================================================== atajo global
def escuchar_atajo(cola, mods=0x2 | 0x1 | 0x4000, tecla=0x54):  # Ctrl + Alt + T, sin repetición
    u = ctypes.windll.user32
    if not u.RegisterHotKey(None, 1, mods, tecla):
        log.warning("No pude registrar el atajo Ctrl+Alt+T (¿lo usa otro programa?)")
        cola.put(("atajo_fallo", None))
        return
    msg = wintypes.MSG()
    while u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        if msg.message == 0x0312:  # WM_HOTKEY
            cola.put(("atajo", None))


# ====================================================================== carita animada
def carita(tam, mirada=(0, 0), apertura=1.0, animo="normal", fondo="#1f2326", progreso=None, led="#47cd89"):
    k = 3
    S = tam * k
    img = Image.new("RGB", (S, S), fondo)
    d = ImageDraw.Draw(img)
    m = S * 0.06
    d.rounded_rectangle((m, m, S - m, S - m), radius=S * 0.28, fill="#0f766e")
    d.rounded_rectangle((S * 0.17, S * 0.2, S * 0.83, S * 0.72), radius=S * 0.16, fill="#051a18")
    gx, gy = mirada
    for lado in (-1, 1):
        ex, ey = S * 0.5 + lado * S * 0.15 + gx * S * 0.06, S * 0.45 + gy * S * 0.05
        w, h = S * 0.065, S * 0.1 * max(0.12, apertura)
        if animo == "feliz":
            d.arc((ex - S * 0.08, ey - S * 0.05, ex + S * 0.08, ey + S * 0.09), 200, 340, fill="#5eead4",
                  width=int(S * 0.035))
        elif animo == "dormido" or apertura < 0.15:
            d.arc((ex - S * 0.07, ey - S * 0.07, ex + S * 0.07, ey + S * 0.03), 20, 160, fill="#5eead4",
                  width=int(S * 0.03))
        else:
            d.ellipse((ex - w, ey - h, ex + w, ey + h), fill="#5eead4")
    if progreso is not None:
        d.rounded_rectangle((S * 0.22, S * 0.78, S * 0.78, S * 0.85), radius=S * 0.03, fill="#0b4f4a")
        d.rounded_rectangle((S * 0.22, S * 0.78, S * 0.22 + S * 0.56 * max(0.06, progreso / 100), S * 0.85),
                            radius=S * 0.03, fill="#fbbf24")
    d.ellipse((S * 0.76, S * 0.08, S * 0.92, S * 0.24), fill=led, outline=fondo, width=int(S * 0.02))
    return img.resize((tam, tam), Image.LANCZOS)


# ====================================================================== ventana
class AccesoRapido:
    ANCHO_PASTILLA = 290
    ANCHO_BARRA = 600

    def __init__(self, nucleo, abrir_app, salir, abrir_voz=None):
        self.nucleo, self.abrir_app, self.salir = nucleo, abrir_app, salir
        self.cola = queue.Queue()
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            pass
        self.root = r = tk.Tk()
        self.esc = r.winfo_fpixels("1i") / 96
        self.c = TEMAS[_tema_windows()]
        r.title("Timai")
        r.overrideredirect(True)
        r.attributes("-topmost", True)
        r.configure(bg=self.c["borde"])

        self.abierta = False
        self.estado = nucleo.impresora.estado()
        self.pregunta = nucleo.retiro.pregunta
        self.respuesta = None            # {"texto", "botones": [(etiqueta, fn, principal)], "hasta"}
        self.escuchando = False
        self.pensando = False
        self.por_voz = False
        self.arrastre = None
        self.mirada, self.mirada_obj = [0.0, 0.0], [0.0, 0.0]
        self.prox_parpadeo, self.parpadeo = time.time() + 2, 0.0
        self.prox_mirada = time.time() + 1
        self.cerrar_en = None
        self.atajo_ok = True

        self._construir()
        cfg = nucleo.config.get("flotante") or {}
        sw = r.winfo_screenwidth()
        self.x = cfg.get("x_barra", (sw - self._px(self.ANCHO_PASTILLA)) // 2)
        self.y = cfg.get("y_barra", self._px(14))
        self._aplicar_tamano()
        self._redondear()

        nucleo.eventos.suscribir(lambda t, d: self.cola.put((t, d)),
                                 ["aviso", "pregunta_retiro", "impresion_fin", "impresion_inicio"])
        threading.Thread(target=escuchar_atajo, args=(self.cola,), daemon=True, name="atajo").start()
        if self.pregunta and not self.pregunta.get("programado_para"):
            self._mostrar_pregunta(self.pregunta)
        r.after(60, self._tic)
        r.after(3000, self._arriba)

    def _px(self, v):
        return int(v * self.esc)

    def correr(self):
        self.root.mainloop()

    # ------------------------------------------------------------------ construcción
    def _construir(self):
        c, r = self.c, self.root
        self.marco = tk.Frame(r, bg=c["fondo"])
        self.marco.pack(fill="both", expand=True, padx=1, pady=1)

        fila = tk.Frame(self.marco, bg=c["fondo"])
        fila.pack(fill="x", padx=self._px(8), pady=(self._px(7), self._px(5)))
        self.cara = tk.Label(fila, bg=c["fondo"], bd=0, cursor="fleur")
        self.cara.pack(side="left")

        # pastilla: dos líneas de estado
        self.textos = tk.Frame(fila, bg=c["fondo"])
        self.titulo = tk.Label(self.textos, text="Timai", bg=c["fondo"], fg=c["texto"],
                               font=(FUENTE, 10, "bold"), anchor="w")
        self.sub = tk.Label(self.textos, text="", bg=c["fondo"], fg=c["tenue"], font=(FUENTE, 9), anchor="w")
        self.titulo.pack(fill="x")
        self.sub.pack(fill="x")

        # barra: campo de texto
        self.campo = tk.Entry(fila, bg=c["campo"], fg=c["texto"], insertbackground=c["texto"], relief="flat",
                              font=(FUENTE, 12), highlightthickness=0, bd=0)
        self.placeholder = "Preguntale a Timai…"
        self.campo.bind("<Return>", lambda e: self._enviar())
        self.campo.bind("<Escape>", lambda e: self.cerrar())
        self.campo.bind("<FocusIn>", lambda e: self._sacar_placeholder())
        self.campo.bind("<Key>", lambda e: self._tocado())

        self.b_mic = self._boton(fila, "\uE720", self._microfono, ancho=3, letra="Segoe MDL2 Assets")   # el micrófono de Windows
        self.b_enviar = self._boton(fila, "➤", self._enviar, ancho=3, principal=True)
        self.b_abrir = self._boton(fila, "⌄", self.abrir, ancho=2)
        self.b_cerrar = self._boton(fila, "✕", self.cerrar, ancho=2)

        # línea de progreso (abajo de todo, en la pastilla)
        self.linea = tk.Canvas(self.marco, height=self._px(3), bg=c["fondo"], highlightthickness=0, bd=0)

        # zona de respuesta
        self.zona = tk.Frame(self.marco, bg=c["fondo"])
        self.estado_lbl = tk.Label(self.zona, text="", bg=c["fondo"], fg=c["tenue"], font=(FUENTE, 9), anchor="w")
        self.estado_lbl.pack(fill="x", padx=self._px(14))
        self.texto = tk.Label(self.zona, text="", bg=c["fondo"], fg=c["texto"], font=(FUENTE, 11), anchor="nw",
                              justify="left", wraplength=self._px(self.ANCHO_BARRA - 40))
        self.botones = tk.Frame(self.zona, bg=c["fondo"])
        self.pie = tk.Label(self.zona, text="Ctrl+Alt+T abre y cierra · Enter envía · Esc cierra", bg=c["fondo"],
                            fg=c["tenue"], font=(FUENTE, 8), anchor="w")

        for w in (self.cara, self.titulo, self.sub, self.textos):
            w.bind("<ButtonPress-1>", self._apretar)
            w.bind("<B1-Motion>", self._mover)
            w.bind("<ButtonRelease-1>", self._soltar)
        for w in (self.cara, self.titulo, self.sub, self.textos, self.marco, fila):
            w.bind("<ButtonPress-3>", self._menu)

        self.menu = tk.Menu(self.root, tearoff=0)
        self.menu.add_command(label="Abrir Timai Desktop completo", command=self.abrir_app)
        self.menu.add_command(label="¿Cómo va?", command=lambda: self._preguntar("¿cómo va?"))
        self.menu.add_command(label="Prender / apagar luz", command=self._luz)
        self.menu.add_separator()
        self.menu.add_command(label="Esconder 1 hora", command=self._esconder)
        self.menu.add_command(label="Cerrar Timai Desktop", command=self.salir)
        self._pintar_cara()

    def _boton(self, padre, texto, fn, ancho=3, principal=False, letra=FUENTE):
        c = self.c
        b = tk.Label(padre, text=texto, bg=c["acento"] if principal else c["boton"],
                     fg=c["acento_txt"] if principal else c["texto"], font=(letra, 11), width=ancho, cursor="hand2",
                     padx=self._px(2), pady=self._px(3))
        b.bind("<Button-1>", lambda e: fn())
        return b

    def _redondear(self):
        """Bordes redondeados nativos de Windows 11."""
        try:
            self.root.update_idletasks()
            hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id())
            pref = ctypes.c_int(2)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(wintypes.HWND(hwnd), 33, ctypes.byref(pref), 4)
        except Exception:
            pass

    # ------------------------------------------------------------------ abrir / cerrar
    def abrir(self, enfocar=True):
        if not self.abierta:
            self.abierta = True
            # la barra se abre centrada respecto de la pastilla
            self.x = max(0, self.x - (self._px(self.ANCHO_BARRA) - self._px(self.ANCHO_PASTILLA)) // 2)
        self._aplicar_tamano()
        if enfocar:
            self._enfocar()

    def cerrar(self):
        if self.abierta:
            self.abierta = False
            self.x += (self._px(self.ANCHO_BARRA) - self._px(self.ANCHO_PASTILLA)) // 2
            self.respuesta = None if not (self.pregunta and not self.pregunta.get("programado_para")) else self.respuesta
            callar()
        self._aplicar_tamano()

    def _enfocar(self):
        try:
            hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id())
            ctypes.windll.user32.SetForegroundWindow(hwnd)
        except Exception:
            pass
        self.root.focus_force()
        self.campo.focus_set()
        self._sacar_placeholder()

    def _sacar_placeholder(self):
        if self.campo.get() == self.placeholder:
            self.campo.delete(0, "end")
            self.campo.configure(fg=self.c["texto"])

    def _poner_placeholder(self):
        if not self.campo.get():
            self.campo.insert(0, self.placeholder)
            self.campo.configure(fg=self.c["tenue"])

    def _aplicar_tamano(self):
        for w in (self.textos, self.campo, self.b_mic, self.b_enviar, self.b_abrir, self.b_cerrar):
            w.pack_forget()
        self.zona.pack_forget()
        self.linea.pack_forget()
        if self.abierta:
            self.campo.pack(side="left", fill="x", expand=True, padx=(self._px(10), self._px(6)), ipady=self._px(6))
            self.b_cerrar.pack(side="right", padx=(self._px(4), 0))
            self.b_enviar.pack(side="right", padx=(self._px(4), 0))
            self.b_mic.pack(side="right")
            self.zona.pack(fill="x", pady=(0, self._px(8)))
            self._pintar_respuesta()
            if not self.campo.get():
                self._poner_placeholder()
            ancho = self._px(self.ANCHO_BARRA)
        else:
            self.textos.pack(side="left", fill="x", expand=True, padx=(self._px(10), self._px(4)))
            self.b_abrir.pack(side="right")
            self.linea.pack(fill="x", side="bottom")
            ancho = self._px(self.ANCHO_PASTILLA)
        self.root.update_idletasks()
        alto = self.marco.winfo_reqheight() + 2
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        self.x = min(max(0, self.x), sw - ancho)
        self.y = min(max(0, self.y), sh - alto)
        self.root.geometry(f"{ancho}x{alto}+{int(self.x)}+{int(self.y)}")

    # ------------------------------------------------------------------ respuesta y botones
    def _pintar_respuesta(self):
        for w in self.botones.winfo_children():
            w.destroy()
        self.texto.pack_forget()
        self.botones.pack_forget()
        self.pie.pack_forget()
        r = self.respuesta
        if self.escuchando:
            self._mostrar_texto("Te escucho… (hablá y hacé una pausa)")
        elif self.pensando:
            self._mostrar_texto("Pensando…")
        elif r:
            self._mostrar_texto(r["texto"])
            if r.get("botones"):
                self.botones.pack(fill="x", padx=self._px(14), pady=(self._px(8), 0))
                for etiqueta, fn, principal in r["botones"]:
                    b = self._boton(self.botones, etiqueta, fn, ancho=0, principal=principal)
                    b.configure(padx=self._px(12), font=(FUENTE, 10, "bold"))
                    b.pack(side="left", padx=(0, self._px(6)))
        self.pie.pack(fill="x", padx=self._px(14), pady=(self._px(8), 0))

    def _mostrar_texto(self, texto):
        self.texto.configure(text=texto)
        self.texto.pack(fill="x", padx=self._px(14), pady=(self._px(6), 0))

    def _mostrar(self, texto, botones=None, hablar_tambien=False, segundos=None):
        self.respuesta = {"texto": texto, "botones": botones or []}
        self.pensando = False
        if not self.abierta:
            self.abrir(enfocar=False)
        self._aplicar_tamano()
        if hablar_tambien and self.nucleo.config.get("voz").get("responder_hablando", True):
            hablar(texto, self.nucleo.config.get("voz"))
        self.cerrar_en = time.time() + segundos if segundos else None

    def _mostrar_pregunta(self, p):
        self._mostrar(p.get("texto") or "Terminó la pieza. ¿La saco?", [
            ("Sí, sacala", lambda: self._retiro("si"), True),
            ("No", lambda: self._retiro("no"), False),
            ("En 10 min", lambda: self._retiro("luego"), False)], hablar_tambien=True)

    def _retiro(self, respuesta):
        self.respuesta = None
        self._hilo(lambda: self.nucleo.ejecutar("retiro", {"respuesta": respuesta, "minutos": 10}))

    # ------------------------------------------------------------------ preguntar a Timai
    def _tocado(self):
        self.cerrar_en = None

    def _enviar(self):
        texto = self.campo.get().strip()
        if not texto or texto == self.placeholder:
            return
        self.campo.delete(0, "end")
        self.por_voz = False
        self._preguntar(texto)

    def _preguntar(self, texto):
        callar()
        self.pensando = True
        self.respuesta = None
        if not self.abierta:
            self.abrir(enfocar=False)
        self._aplicar_tamano()
        por_voz = self.por_voz

        def hacer():
            r = self.nucleo.chat(texto)
            self.cola.put(("respuesta", (texto, r, por_voz)))
        threading.Thread(target=hacer, daemon=True).start()

    def _al_responder(self, pregunta, r, por_voz):
        texto = r.get("texto") or "Listo."
        botones = []
        if r.get("confirmar"):
            conf = r["confirmar"]
            botones = [("Sí", lambda: self._confirmar(conf["accion"], conf["args"]), True),
                       ("No", lambda: self._mostrar("Ok, no hago nada.", segundos=6), False)]
        mw = (r.get("datos") or {}).get("makerworld")
        if mw:
            texto = texto.split("\n")[-1]
            titulos = [m["titulo"] for m in mw["modelos"][:4]]
            if titulos:
                texto += "\n• " + "\n• ".join(titulos)
            botones = [("Ver en MakerWorld", lambda: webbrowser.open(mw["enlace"]), True),
                       ("Abrir la app", self.abrir_app, False)]
        self._mostrar(texto, botones, hablar_tambien=por_voz, segundos=None if botones else 25)

    def _confirmar(self, accion, args, extra=None):
        self.pensando = True
        self._aplicar_tamano()

        def hacer():
            r = self.nucleo.ejecutar(accion, {**args, **(extra or {})})
            self.cola.put(("confirmado", (accion, args, r)))
        threading.Thread(target=hacer, daemon=True).start()

    def _al_confirmar(self, accion, args, r):
        texto = r.get("texto", "")
        if not r.get("ok") and texto.startswith("PIEZA_EN_CAMA"):
            self._mostrar("Parece que la pieza anterior sigue en la cama. ¿Ya la sacaste?", [
                ("Sí, imprimí", lambda: self._confirmar(accion, args, {"forzar": True}), True),
                ("No", lambda: self._mostrar("Ok, no imprimo.", segundos=6), False)])
        elif not r.get("ok") and texto.startswith("FILAMENTO"):
            self._mostrar(texto.replace("FILAMENTO: ", "") + " ¿Imprimo igual?", [
                ("Imprimir igual", lambda: self._confirmar(accion, args, {"forzar_filamento": True}), True),
                ("No", lambda: self._mostrar("Ok, no imprimo.", segundos=6), False)])
        else:
            self._mostrar(texto, hablar_tambien=self.por_voz, segundos=12)

    # ------------------------------------------------------------------ micrófono
    def _microfono(self):
        if self.escuchando:
            return
        callar()
        self.escuchando = True
        self.respuesta = None
        if not self.abierta:
            self.abrir(enfocar=False)
        self._aplicar_tamano()

        def hacer():
            try:
                wav = grabar_frase()
                if not wav:
                    self.cola.put(("voz_error", "No escuché nada. Tocá el micrófono y hablá."))
                    return
                self.cola.put(("voz_procesando", None))
                texto = self.nucleo.transcribir(wav, "audio/wav")
                self.cola.put(("voz_texto", texto))
            except SinMicrofono as e:
                self.cola.put(("voz_error", str(e)))
            except Exception as e:
                self.cola.put(("voz_error", f"No pude entender el audio: {e}"))
        threading.Thread(target=hacer, daemon=True).start()

    # ------------------------------------------------------------------ eventos
    def _evento(self, tipo, datos):
        if tipo == "atajo":
            if self.abierta and self.root.focus_get() is not None:
                self.cerrar()
            else:
                self.abrir()
        elif tipo == "atajo_fallo":
            self.atajo_ok = False
        elif tipo == "respuesta":
            self._al_responder(*datos)
        elif tipo == "confirmado":
            self._al_confirmar(*datos)
        elif tipo == "voz_procesando":
            self.escuchando, self.pensando = False, True
            self._aplicar_tamano()
        elif tipo == "voz_texto":
            self.escuchando = False
            if datos:
                self.por_voz = True
                self._preguntar(datos)
                self.campo.delete(0, "end")
                self.campo.insert(0, datos)
                self.campo.configure(fg=self.c["tenue"])
            else:
                self._mostrar("No te entendí. Probá de nuevo.", segundos=6)
        elif tipo == "voz_error":
            self.escuchando = False
            self._mostrar(datos, segundos=10)
        elif tipo == "pregunta_retiro":
            self.pregunta = datos
            if datos and not datos.get("programado_para"):
                self._mostrar_pregunta(datos)
            elif self.respuesta and any(b[0] == "Sí, sacala" for b in self.respuesta.get("botones", [])):
                self.respuesta = None
                self._aplicar_tamano()
        elif tipo == "aviso":
            if self.respuesta and self.respuesta.get("botones") and datos.get("nivel") in ("info", "ok"):
                return
            if datos.get("nivel") in ("ok", "alerta", "error"):
                self._mostrar(datos["texto"], hablar_tambien=datos.get("nivel") != "info", segundos=15)

    # ------------------------------------------------------------------ mover y menú
    def _apretar(self, ev):
        self.arrastre = (ev.x_root, ev.y_root, self.x, self.y, False)

    def _mover(self, ev):
        if not self.arrastre:
            return
        x0, y0, wx, wy, movido = self.arrastre
        dx, dy = ev.x_root - x0, ev.y_root - y0
        if movido or abs(dx) + abs(dy) > 4:
            self.arrastre = (x0, y0, wx, wy, True)
            self.x, self.y = wx + dx, wy + dy
            self.root.geometry(f"+{int(self.x)}+{int(self.y)}")

    def _soltar(self, ev):
        if self.arrastre and not self.arrastre[4]:
            self.cerrar() if self.abierta else self.abrir()
        elif self.arrastre:
            x = self.x + ((self._px(self.ANCHO_BARRA) - self._px(self.ANCHO_PASTILLA)) // 2 if self.abierta else 0)
            self.nucleo.config.actualizar({"flotante": {"x_barra": int(x), "y_barra": int(self.y)}})
        self.arrastre = None

    def _menu(self, ev):
        self.menu.tk_popup(ev.x_root, ev.y_root)

    def _luz(self):
        self._hilo(lambda: self.nucleo.ejecutar("luz", {"prender": self.estado.get("luz") != "on"}))

    def _hilo(self, fn):
        def hacer():
            r = fn()
            if isinstance(r, dict) and r.get("texto"):
                self.cola.put(("aviso", {"texto": r["texto"], "nivel": "ok" if r.get("ok") else "alerta"}))
        threading.Thread(target=hacer, daemon=True).start()

    def _esconder(self):
        self.root.withdraw()
        self.root.after(3600 * 1000, self.root.deiconify)

    def _arriba(self):
        self.root.attributes("-topmost", True)
        self.root.after(3000, self._arriba)

    # ------------------------------------------------------------------ ciclo
    def _tic(self):
        while True:
            try:
                tipo, datos = self.cola.get_nowait()
            except queue.Empty:
                break
            try:
                self._evento(tipo, datos)
            except Exception:
                log.exception("Error en el acceso rápido")
        self.estado = self.nucleo.impresora.estado()
        if self.cerrar_en and time.time() > self.cerrar_en and self.root.focus_get() is None:
            self.cerrar_en = None
            self.cerrar()
        self._pintar_estado()
        self._pintar_cara()
        if self.abierta:
            self.estado_lbl.configure(text=self._linea_estado())
        self.root.after(80, self._tic)

    def _linea_estado(self):
        e = self.estado
        if not e["conectada"]:
            return f"Sin impresora · {e['detalle_conexion']}"
        if e["estado"] in ("RUNNING", "PREPARE", "PAUSE"):
            h, m = divmod(e["minutos_restantes"], 60)
            falta = (f"{h} h {m:02d} min" if h else f"{m} min") if e["minutos_restantes"] else ""
            return f"A1 · {e['estado_texto']} {e['progreso']}%" + (f" · faltan {falta}" if falta else "")
        return f"A1 · {e['estado_texto']} · boquilla {e['boquilla'] or 0:.0f}° · cama {e['cama'] or 0:.0f}°"

    def _pintar_estado(self):
        e = self.estado
        if not e["conectada"]:
            titulo, sub = "Timai", "Sin impresora conectada"
        elif e["estado"] in ("RUNNING", "PREPARE", "PAUSE"):
            titulo = ("En pausa" if e["estado"] == "PAUSE" else "Imprimiendo") + f" · {e['progreso']}%"
            h, m = divmod(e["minutos_restantes"], 60)
            sub = (f"Faltan {h} h {m:02d} min" if h else f"Faltan {m} min") if e["minutos_restantes"] else e["archivo"]
        else:
            titulo = f"Timai · {e['estado_texto']}"
            sub = "Ctrl+Alt+T para hablarme" if self.atajo_ok else "Clic para hablarme"
        self.titulo.configure(text=titulo)
        self.sub.configure(text=sub)
        if not self.abierta:
            self.linea.delete("all")
            if e["estado"] in ("RUNNING", "PREPARE", "PAUSE"):
                ancho = self.linea.winfo_width()
                self.linea.create_rectangle(0, 0, ancho * e["progreso"] / 100, self._px(3),
                                            fill="#fbbf24" if e["estado"] != "PAUSE" else self.c["tenue"], width=0)

    def _pintar_cara(self):
        ahora = time.time()
        e = self.estado
        # mirada: hacia el mouse si está cerca, si no, vistazos al azar
        px, py = self.root.winfo_pointerxy()
        cx, cy = self.root.winfo_rootx() + self._px(28), self.root.winfo_rooty() + self._px(26)
        dx, dy = px - cx, py - cy
        dist = math.hypot(dx, dy)
        if dist < self._px(500):
            f = min(1, dist / self._px(120))
            self.mirada_obj = [dx / max(dist, 1) * f, dy / max(dist, 1) * f]
        elif ahora > self.prox_mirada:
            self.mirada_obj = [random.uniform(-1, 1), random.uniform(-0.6, 0.6)] if random.random() > 0.4 else [0, 0]
            self.prox_mirada = ahora + random.uniform(1.5, 4)
        for i in (0, 1):
            self.mirada[i] += (self.mirada_obj[i] - self.mirada[i]) * 0.35
        if ahora > self.prox_parpadeo:
            self.parpadeo = ahora
            self.prox_parpadeo = ahora + random.uniform(2.5, 6)
        fase = ahora - self.parpadeo
        apertura = abs(math.cos(fase / 0.16 * math.pi)) if fase < 0.16 else 1.0
        if not e["conectada"]:
            animo = "dormido"
        elif self.pregunta and not self.pregunta.get("programado_para"):
            animo = "feliz"
        else:
            animo = "normal"
        imprimiendo = e["estado"] in ("RUNNING", "PREPARE", "PAUSE")
        led = "#94a3b8" if not e["conectada"] else ("#fbbf24" if imprimiendo and int(ahora * 2) % 2 else "#47cd89")
        if self.escuchando:
            led = "#f04438"
        img = carita(self._px(40), tuple(self.mirada), apertura, animo, self.c["fondo"],
                     e["progreso"] if imprimiendo else None, led)
        self._foto = ImageTk.PhotoImage(img)
        self.cara.configure(image=self._foto)
