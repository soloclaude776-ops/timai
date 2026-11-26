"""Timai flotante: una mascota que queda siempre arriba de todas las ventanas.

Muestra de un vistazo qué hace la impresora (cara + barra de progreso), avisa con un globito
cuando algo pasa y pregunta «¿la saco?» con botones. Se arrastra con el mouse; clic = abrir la app
completa; clic derecho = menú. Corre en el mismo proceso que el servidor (lee el núcleo directo).
"""

import ctypes
import math
import queue
import threading
import time
import tkinter as tk

CLAVE = "#ff00fe"  # color que Windows vuelve transparente (y deja pasar los clics)
TEAL, TEAL_OSC, PANTALLA, OJO = "#0f766e", "#0b4f4a", "#08201e", "#5eead4"
AMBAR, ROJO, GRIS, BLANCO, TEXTO, BORDE = "#fbbf24", "#f04438", "#94a3b8", "#ffffff", "#14202b", "#cbd5e1"

ANCHO, ALTO = 330, 270
CX = 262  # centro horizontal de la mascota


class Flotante:
    def __init__(self, nucleo, abrir_app, salir, abrir_voz=None):
        self.nucleo = nucleo
        self.abrir_app = abrir_app
        self.abrir_voz = abrir_voz or abrir_app
        self.salir = salir
        self.cola = queue.Queue()
        self.globo = None          # {"texto", "nivel", "hasta", "botones"}
        self.pregunta = nucleo.retiro.pregunta
        self.festejo_hasta = 0
        self.t0 = time.time()
        self.parpadeo = 0
        self.arrastre = None
        self.hover = False

        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            pass
        self.root = r = tk.Tk()
        self.f = r.winfo_fpixels("1i") / 96
        r.title("Timai")
        r.overrideredirect(True)
        r.attributes("-topmost", True)
        r.configure(bg=CLAVE)
        try:
            r.attributes("-transparentcolor", CLAVE)
        except tk.TclError:
            pass
        w, h = self.s(ANCHO), self.s(ALTO)
        cfg = nucleo.config.get("flotante") or {}
        x = cfg.get("x", r.winfo_screenwidth() - w - self.s(16))
        y = cfg.get("y", r.winfo_screenheight() - h - self.s(56))
        x = min(max(0, x), r.winfo_screenwidth() - w)
        y = min(max(0, y), r.winfo_screenheight() - h)
        r.geometry(f"{w}x{h}+{x}+{y}")

        self.c = tk.Canvas(r, width=w, height=h, bg=CLAVE, highlightthickness=0, bd=0)
        self.c.pack()
        # La pantalla se redibuja varias veces por segundo, así que los clics se atienden en el
        # lienzo completo y se decide por la posición si fueron sobre la mascota.
        self.c.bind("<ButtonPress-1>", self._apretar)
        self.c.bind("<B1-Motion>", self._mover)
        self.c.bind("<ButtonRelease-1>", self._soltar)
        self.c.bind("<ButtonPress-3>", lambda ev: self._en_mascota(ev.x, ev.y) and self._menu(ev))

        self.menu = tk.Menu(r, tearoff=0)
        self.menu.add_command(label="Abrir Timai Print", command=self.abrir_app)
        self.menu.add_command(label="🎤 Hablarle a Timai (manos libres)", command=self.abrir_voz)
        self.menu.add_command(label="¿Cómo va?", command=lambda: self._accion("estado"))
        self.menu.add_command(label="Pausar", command=lambda: self._accion("pausar"))
        self.menu.add_command(label="Reanudar", command=lambda: self._accion("reanudar"))
        self.menu.add_command(label="Prender / apagar luz", command=self._luz)
        self.menu.add_separator()
        self.menu.add_command(label="Esconder 1 hora", command=self._esconder)
        self.menu.add_command(label="Cerrar Timai Print", command=self.salir)

        nucleo.eventos.suscribir(lambda t, d: self.cola.put((t, d)),
                                 ["aviso", "pregunta_retiro", "impresion_fin", "impresion_inicio"])
        if self.pregunta:
            self._mostrar_pregunta(self.pregunta)
        r.after(100, self._tic)
        r.after(2000, self._arriba)

    def s(self, v):
        return int(round(v * self.f))

    # ------------------------------------------------------------------ ciclo
    def correr(self):
        self.root.mainloop()

    def _arriba(self):
        self.root.attributes("-topmost", True)
        self.root.lift()
        self.root.after(3000, self._arriba)

    def _tic(self):
        while True:
            try:
                tipo, datos = self.cola.get_nowait()
            except queue.Empty:
                break
            self._evento(tipo, datos)
        if self.globo and self.globo.get("hasta") and time.time() > self.globo["hasta"]:
            self.globo = None
            if self.pregunta:
                self._mostrar_pregunta(self.pregunta)
        self._actualizar_hover()
        self._dibujar()
        self.root.after(80, self._tic)

    def _evento(self, tipo, datos):
        if tipo == "pregunta_retiro":
            self.pregunta = datos
            if datos and not datos.get("programado_para"):
                self._mostrar_pregunta(datos)
            elif self.globo and self.globo.get("botones"):
                self.globo = None
        elif tipo == "impresion_fin" and datos.get("resultado") == "ok":
            self.festejo_hasta = time.time() + 12
        elif tipo == "aviso":
            self.decir(datos["texto"], datos.get("nivel", "info"), 9 if len(datos["texto"]) < 90 else 14)

    def decir(self, texto, nivel="info", segundos=8):
        if self.globo and self.globo.get("botones") and nivel in ("info", "ok"):
            return  # no tapar la pregunta con avisos menores
        self.globo = {"texto": texto, "nivel": nivel, "hasta": time.time() + segundos, "botones": []}

    def _mostrar_pregunta(self, p):
        self.globo = {"texto": p.get("texto") or "Terminó la pieza. ¿La saco?", "nivel": "ok", "hasta": None,
                      "botones": [("Sí", "si", True), ("No", "no", False), ("En 10 min", "luego", False)]}

    # ------------------------------------------------------------------ acciones
    def _accion(self, accion, args=None):
        def hacer():
            r = self.nucleo.ejecutar(accion, args or {})
            self.cola.put(("aviso", {"texto": r.get("texto", ""), "nivel": "info" if r.get("ok") else "alerta"}))
        threading.Thread(target=hacer, daemon=True).start()

    def _luz(self):
        self._accion("luz", {"prender": self.nucleo.impresora.estado().get("luz") != "on"})

    def _responder(self, respuesta):
        self.globo = None
        self._accion("retiro", {"respuesta": respuesta, "minutos": 10})

    def _esconder(self):
        self.root.withdraw()
        self.root.after(3600 * 1000, self.root.deiconify)

    def _menu(self, ev):
        e = self.nucleo.impresora.estado()
        self.menu.entryconfig("Pausar", state="normal" if e["estado"] in ("RUNNING", "PREPARE") else "disabled")
        self.menu.entryconfig("Reanudar", state="normal" if e["estado"] == "PAUSE" else "disabled")
        self.menu.tk_popup(ev.x_root, ev.y_root)

    # ------------------------------------------------------------------ mouse
    def _en_mascota(self, x, y):
        return self.s(CX - 50) <= x <= self.s(CX + 50) and self.s(80) <= y <= self.s(268)

    def _apretar(self, ev):
        if not self._en_mascota(ev.x, ev.y):
            self.arrastre = None
            return
        self.arrastre = (ev.x_root, ev.y_root, self.root.winfo_x(), self.root.winfo_y(), False)

    def _mover(self, ev):
        if not self.arrastre:
            return
        x0, y0, wx, wy, movido = self.arrastre
        dx, dy = ev.x_root - x0, ev.y_root - y0
        if movido or abs(dx) + abs(dy) > 5:
            self.arrastre = (x0, y0, wx, wy, True)
            self.root.geometry(f"+{wx + dx}+{wy + dy}")

    def _soltar(self, ev):
        if self.arrastre and not self.arrastre[4]:
            self.abrir_app()
        elif self.arrastre:
            self.nucleo.config.actualizar({"flotante": {"x": self.root.winfo_x(), "y": self.root.winfo_y()}})
        self.arrastre = None

    def _actualizar_hover(self):
        px, py = self.root.winfo_pointerxy()
        self.hover = self.arrastre is None and self._en_mascota(px - self.root.winfo_rootx(),
                                                                py - self.root.winfo_rooty())

    # ------------------------------------------------------------------ dibujo
    def _animo(self, e):
        if time.time() < self.festejo_hasta or (self.pregunta and not self.pregunta.get("programado_para")):
            return "feliz"
        if not e["conectada"]:
            return "dormido"
        return {"RUNNING": "trabajando", "PREPARE": "trabajando", "PAUSE": "pausa",
                "FAILED": "error", "FINISH": "listo"}.get(e["estado"], "listo")

    def _dibujar(self):
        c, s = self.c, self.s
        c.delete("all")
        e = self.nucleo.impresora.estado()
        animo = self._animo(e)
        t = time.time() - self.t0

        dy = 0
        if animo == "feliz":
            dy = -abs(math.sin(t * 6)) * 10
        elif animo == "trabajando":
            dy = math.sin(t * 3) * 1.5
        elif animo == "dormido":
            dy = math.sin(t * 1.2) * 2

        def P(x, y):
            return s(x), s(y + dy)

        base = 120  # parte de arriba del cuerpo
        # sombra (no se mueve con el salto)
        c.create_oval(s(CX - 40), s(base + 112), s(CX + 40), s(base + 122), fill="#3b3b3b", outline="",
                      stipple="gray50", tags="mascota")
        # boquilla en la cabeza (se mueve cuando imprime)
        bx = math.sin(t * 4) * 6 if animo == "trabajando" else 0
        c.create_rectangle(*P(CX - 4, base - 18), *P(CX + 4, base), fill=GRIS, outline="", tags="mascota")
        c.create_rectangle(*P(CX - 12 + bx, base - 30), *P(CX + 12 + bx, base - 16), fill="#cbd5e1",
                           outline=TEAL_OSC, width=s(2), tags="mascota")
        c.create_polygon(*P(CX - 4 + bx, base - 16), *P(CX + 4 + bx, base - 16), *P(CX + bx, base - 10),
                         fill=AMBAR if animo == "trabajando" else GRIS, outline="", tags="mascota")
        # luz de estado
        luz = {"dormido": GRIS, "error": ROJO, "pausa": AMBAR}.get(animo, "#47cd89")
        if animo == "trabajando" and int(t * 2) % 2:
            luz = AMBAR
        c.create_oval(*P(CX + 28, base - 12), *P(CX + 38, base - 2), fill=luz, outline=TEAL_OSC, tags="mascota")
        # cuerpo
        self._redondeado(*P(CX - 45, base), *P(CX + 45, base + 98), s(18), fill=TEAL, outline=TEAL_OSC,
                         width=s(3), tags="mascota")
        # pies
        self._redondeado(*P(CX - 32, base + 96), *P(CX - 12, base + 108), s(5), fill=TEAL_OSC, tags="mascota")
        self._redondeado(*P(CX + 12, base + 96), *P(CX + 32, base + 108), s(5), fill=TEAL_OSC, tags="mascota")
        # pantalla
        self._redondeado(*P(CX - 34, base + 12), *P(CX + 34, base + 60), s(12), fill=PANTALLA, tags="mascota")
        self._cara(animo, t, P)
        # barra de progreso en la panza
        self._redondeado(*P(CX - 32, base + 70), *P(CX + 32, base + 82), s(6), fill=TEAL_OSC, tags="mascota")
        if e["estado"] in ("RUNNING", "PAUSE", "PREPARE") and e["progreso"]:
            ancho = max(10, 64 * e["progreso"] / 100)
            self._redondeado(*P(CX - 32, base + 70), *P(CX - 32 + ancho, base + 82), s(6), fill=AMBAR,
                             tags="mascota")

        # etiqueta debajo
        etiqueta = self._etiqueta(e)
        if etiqueta:
            self._pastilla(s(CX), s(base + 135), etiqueta)

        # globo
        if self.globo:
            self._globo(self.globo)
        elif self.hover:
            self._globo({"texto": self._resumen(e), "nivel": "info", "botones": []})

    def _cara(self, animo, t, P):
        c, s = self.c, self.s
        ojo_y = 120 + 30
        ojos = (CX - 15, CX + 15)
        if animo == "dormido":
            for ox in ojos:
                c.create_line(*P(ox - 7, ojo_y + 2), *P(ox + 7, ojo_y + 2), fill=OJO, width=s(3), tags="mascota")
            for i in range(3):
                fase = (t * 0.6 + i / 3) % 1
                c.create_text(s(CX + 40 + fase * 30), s(110 - fase * 45), text="z", fill="#5b6b79",
                              font=("Segoe UI", int(8 + 6 * fase), "bold"), tags="mascota")
            return
        if animo == "error":
            for ox in ojos:
                c.create_line(*P(ox - 6, ojo_y - 6), *P(ox + 6, ojo_y + 6), fill=ROJO, width=s(3), tags="mascota")
                c.create_line(*P(ox - 6, ojo_y + 6), *P(ox + 6, ojo_y - 6), fill=ROJO, width=s(3), tags="mascota")
            c.create_line(*P(CX - 8, ojo_y + 18), *P(CX + 8, ojo_y + 18), fill=OJO, width=s(2), tags="mascota")
            return
        if animo == "feliz":
            for ox in ojos:
                c.create_arc(*P(ox - 8, ojo_y - 6), *P(ox + 8, ojo_y + 10), start=0, extent=180, style="arc",
                             outline=OJO, width=s(3), tags="mascota")
            c.create_arc(*P(CX - 12, ojo_y + 2), *P(CX + 12, ojo_y + 20), start=180, extent=180, style="chord",
                         fill=OJO, outline=OJO, tags="mascota")
            return
        # ojos abiertos (listo / trabajando / pausa), con parpadeo
        parpadea = (t % 4.2) < 0.15
        mira = math.sin(t * 1.5) * 4 if animo == "trabajando" else 0
        for ox in ojos:
            if parpadea:
                c.create_line(*P(ox - 6, ojo_y), *P(ox + 6, ojo_y), fill=OJO, width=s(3), tags="mascota")
            elif animo == "pausa":
                c.create_rectangle(*P(ox - 7, ojo_y - 2), *P(ox + 7, ojo_y + 3), fill=OJO, outline="", tags="mascota")
            else:
                c.create_oval(*P(ox - 6 + mira, ojo_y - 8), *P(ox + 6 + mira, ojo_y + 8), fill=OJO, outline="",
                              tags="mascota")
        if animo == "pausa":
            c.create_line(*P(CX - 6, ojo_y + 17), *P(CX + 6, ojo_y + 17), fill=OJO, width=s(2), tags="mascota")
        else:
            c.create_arc(*P(CX - 9, ojo_y + 8), *P(CX + 9, ojo_y + 20), start=200, extent=140, style="arc",
                         outline=OJO, width=s(2), tags="mascota")

    def _etiqueta(self, e):
        if not e["conectada"]:
            return "Sin impresora"
        if e["estado"] in ("RUNNING", "PREPARE", "PAUSE"):
            h, m = divmod(e["minutos_restantes"], 60)
            resto = f" · {h} h {m:02d} m" if h else (f" · {m} min" if m else "")
            pre = "Pausa · " if e["estado"] == "PAUSE" else ""
            return f"{pre}{e['progreso']}%{resto}"
        return e["estado_texto"]

    def _resumen(self, e):
        if not e["conectada"]:
            return f"No estoy conectado a la impresora.\n{e['detalle_conexion']}\nTocame para abrir la app."
        lineas = [e["estado_texto"] + (f" — {e['etapa']}" if e["etapa"] else "")]
        if e["archivo"] and e["estado"] in ("RUNNING", "PREPARE", "PAUSE"):
            lineas.append(f"«{e['archivo']}» · capa {e['capa']}/{e['capas_total']}")
        lineas.append(f"Boquilla {e['boquilla'] or 0:.0f}° · Cama {e['cama'] or 0:.0f}°")
        lineas.append("Clic: abrir · Clic derecho: menú")
        return "\n".join(lineas)

    # ------------------------------------------------------------------ piezas gráficas
    def _redondeado(self, x1, y1, x2, y2, r, **kw):
        r = min(r, (x2 - x1) / 2, (y2 - y1) / 2)
        pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
               x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
        kw.setdefault("outline", "")
        return self.c.create_polygon(pts, smooth=True, splinesteps=12, **kw)

    def _pastilla(self, cx, cy, texto):
        t = self.c.create_text(cx, cy, text=texto, fill=TEXTO, font=("Segoe UI", 9, "bold"), tags="mascota")
        x1, y1, x2, y2 = self.c.bbox(t)
        p = self.s(8)
        r = self._redondeado(x1 - p, y1 - self.s(3), x2 + p, y2 + self.s(3), self.s(10), fill=BLANCO,
                             outline=BORDE, width=1, tags="mascota")
        self.c.tag_lower(r, t)

    def _globo(self, g):
        c, s = self.c, self.s
        color = {"ok": TEAL, "alerta": "#b54708", "error": ROJO}.get(g["nivel"], BORDE)
        x, y, ancho = s(8), s(8), s(196)
        txt = c.create_text(x + s(12), y + s(10), text=g["texto"], anchor="nw", width=ancho - s(24), fill=TEXTO,
                            font=("Segoe UI", 9))
        _, _, _, abajo = c.bbox(txt)
        botones = []
        if g["botones"]:
            bx, by = x + s(12), abajo + s(8)
            for etiqueta, valor, principal in g["botones"]:
                b = c.create_text(bx + s(10), by + s(5), text=etiqueta, anchor="nw", font=("Segoe UI", 9, "bold"),
                                  fill=BLANCO if principal else TEXTO, tags=(f"btn_{valor}",))
                bx1, by1, bx2, by2 = c.bbox(b)
                fondo = self._redondeado(bx1 - s(10), by1 - s(4), bx2 + s(10), by2 + s(4), s(8),
                                         fill=TEAL if principal else "#eef2f6", outline=TEAL if principal else BORDE,
                                         tags=(f"btn_{valor}",))
                c.tag_lower(fondo, b)
                c.tag_bind(f"btn_{valor}", "<Button-1>", lambda ev, v=valor: self._responder(v))
                c.tag_bind(f"btn_{valor}", "<Enter>", lambda ev: c.config(cursor="hand2"))
                c.tag_bind(f"btn_{valor}", "<Leave>", lambda ev: c.config(cursor=""))
                botones += [fondo, b]  # orden de apilado: primero el fondo, encima el texto
                bx = bx2 + s(16)
            abajo = by + s(30)
        alto = max(abajo + s(10), y + s(44))
        fondo = self._redondeado(x, y, x + ancho, alto, s(14), fill=BLANCO, outline=color, width=s(2))
        # colita hacia la mascota
        cola = c.create_polygon(x + ancho - s(2), alto - s(30), x + ancho + s(20), alto - s(6),
                                x + ancho - s(2), alto - s(14), fill=BLANCO, outline=color, width=s(2))
        c.tag_lower(cola)
        c.tag_lower(fondo)
        c.tag_raise(fondo, cola)
        c.tag_raise(txt)
        for b in botones:
            c.tag_raise(b)
        if not g["botones"] and g.get("hasta"):
            cerrar = c.create_text(x + ancho - s(12), y + s(8), text="×", fill=GRIS, font=("Segoe UI", 10, "bold"))
            c.tag_bind(cerrar, "<Button-1>", lambda ev: setattr(self, "globo", None))
