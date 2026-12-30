"""Paleta futurista de Timai: una pastilla de vidrio siempre arriba que toma los colores de lo que
tiene detrás, con borde de neón animado. Al pasarle el mouse por encima se despliega como paleta
para escribirle o hablarle a Timai; cuando te vas, se vuelve a cerrar sola.

  Pasar el mouse      se abre            Ctrl+Alt+T   abrir y escribir (desde cualquier programa)
  Enter               enviar             Esc          cerrar
  Arrastrar la carita mover              Clic derecho menú
  Decir «Timai»       aparece y escucha (si lo prendiste)

Es la misma charla que en la ventana grande: lo que se habla acá queda allá, y lo que necesita lugar (una página, un juego) se
hace allá. También maneja la computadora cuando se lo piden (manos_pc.py), mostrando cada paso y con «Frenar».

También es la que avisa los recordatorios: se queda hasta que tocás «Listo». Si la sacaste de la pantalla, vuelve cuando la
llamás o cuando hay algo que avisar, y después se va sola.

Se dibuja con Pillow en una ventana «layered» (transparencia real). El vidrio es una foto borrosa de
lo que hay detrás de la ventana (la ventana se excluye de las capturas para poder «ver» a través).
El campo de texto es una ventanita aparte con un Entry real, ubicada encima del campo dibujado.
"""

import ctypes
import logging
import math
import queue
import random
import re
import threading
import time
import tkinter as tk
import webbrowser
from ctypes import wintypes

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageGrab, ImageStat

from . import acceso_rapido, creativo, manos_pc, oido
from .acceso_rapido import Dicho, SinMicrofono, callar, escuchar_atajo, grabar_frase, hablar
from .asistente import plano
from .flotante import CapaWindows
from .ia import ErrorIA
from .vocero import vocero

log = logging.getLogger("timai.paleta")

ANCHO, ALTO = 640, 360          # ventana fija (lógica); la paleta se dibuja adentro, arriba al centro
CERRADA = (300, 62)
ABIERTA_ANCHO = 600
NEON = [(45, 212, 191), (34, 211, 238), (167, 139, 250), (45, 212, 191)]
OJO = (94, 234, 212)
CARBON, CREMA, ACENTO = (28, 31, 34), (244, 243, 239), (45, 212, 191)   # misma paleta que el logo


def _fuente(tam, negrita=False):
    try:
        return ImageFont.truetype("segoeuib.ttf" if negrita else "segoeui.ttf", tam)
    except OSError:
        return ImageFont.load_default()


def _recortar(texto, f, ancho):
    if f.getlength(texto) <= ancho:
        return texto
    while texto and f.getlength(texto + "…") > ancho:
        texto = texto[:-1]
    return texto.rstrip(" ·,") + "…"


IRSE = re.compile(r"\W*(?:escondete|andate|desaparece|sali de (?:ahi|la pantalla)|chau|cerrate|eso es todo|nada(?: mas)?)(?: timai)?\W*")
QUEDARSE = re.compile(r"\W*(?:quedate(?: ahi| aca)?|volve|aparece)(?: timai)?\W*")
HECHO = re.compile(r"\W*(?:listo|ya esta|ya|ya lo hice|hecho|ok|dale|gracias|bueno)(?: gracias)?\W*")
SI = re.compile(r"\W*(?:si|sip|dale|ok|okey|bueno|claro|obvio|hacelo|mandalo|adelante|de una|confirmo)(?:[ ,.]+(?:dale|por favor|hacelo|timai|claro))*\W*")
NO = re.compile(r"\W*(?:no|nop|para nada|mejor no|dejalo?|deja|cancela\w*|ni ahi)(?:[ ,.]+(?:gracias|dejalo|deja|timai|hagas nada|lo hagas))*\W*")
FRENAR = re.compile(r"\W*(?:para|para (?:ahi|eso|todo)|frena\w*|basta|detenete|deja|stop|no sigas|cancela\w*)(?: timai| ya)?\W*")
A_LA_APP = re.compile(r"^\W*(?:abr[ií](?:me)?|mostrame|pas[aá](?:me|lo)?|segu[ií](?:mos|me)?|ver)\s+(?:esto |eso |la charla )?(?:en |a |al )?(?:la app|la aplicaci[oó]n|timai(?: desktop)?|el escritorio de timai|timai completo|la ventana grande)\W*$", re.I)
EN_LA_APP = re.compile(r"[\s,]*\b(?:en|desde) (?:la app|la aplicaci[oó]n|timai desktop|la ventana grande)\b", re.I)
SEGUIDO = 20 * 60           # si pasó más, es otra charla
DESPUES = re.compile(r"\W*(?:mas tarde|despues|(?:recorda\w*|avisa\w*)?\s*(?:de nuevo )?en (\d+|diez|cinco|quince|veinte|media|una) (minutos?|hora)|en un rato)\W*")


def _suave(x):
    return x * x * (3 - 2 * x)


def _envolver(texto, f, ancho):
    out = []
    for parrafo in texto.split("\n"):
        actual = ""
        for palabra in parrafo.split(" "):
            prueba = (actual + " " + palabra).strip()
            if f.getlength(prueba) <= ancho or not actual:
                actual = prueba
            else:
                out.append(actual)
                actual = palabra
        out.append(actual)
    return out


def _tira_neon(largo):
    """Gradiente horizontal largo (se recorta desplazado para animar el borde)."""
    tira = Image.new("RGB", (largo, 1))
    px = tira.load()
    tramos = len(NEON) - 1
    for i in range(largo):
        f = (i / largo) * tramos
        j = min(int(f), tramos - 1)
        a, b, u = NEON[j], NEON[j + 1], f - j
        px[i, 0] = tuple(int(a[c] + (b[c] - a[c]) * u) for c in range(3))
    return tira


class Paleta:
    def __init__(self, nucleo, abrir_app, salir, abrir_voz=None):
        self.nucleo, self.abrir_app, self.salir = nucleo, abrir_app, salir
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
        self.W, self.H = self._px(ANCHO), self._px(ALTO)
        cfg = nucleo.config.get("flotante") or {}
        sw = r.winfo_screenwidth()
        self.x = cfg.get("x_paleta", (sw - self.W) // 2)
        self.y = cfg.get("y_paleta", self._px(4))
        r.geometry(f"{self.W}x{self.H}+{self.x}+{self.y}")
        self.capa = CapaWindows(r, self.W, self.H)
        try:  # que las capturas de pantalla no nos vean: así «vemos» lo de atrás para el vidrio
            ctypes.windll.user32.SetWindowDisplayAffinity(wintypes.HWND(self.capa.hwnd), 0x11)
        except Exception:
            pass

        # campo de texto real, en una ventanita aparte
        self.ven_campo = tk.Toplevel(r)
        self.ven_campo.overrideredirect(True)
        self.ven_campo.attributes("-topmost", True)
        self.campo = tk.Entry(self.ven_campo, relief="flat", bd=0, highlightthickness=0, font=("Segoe UI", 12))
        self.campo.pack(fill="both", expand=True)
        self.campo.bind("<Return>", lambda e: self._enviar())
        self.campo.bind("<Escape>", lambda e: self.cerrar(forzar=True))
        self.campo.bind("<Key>", lambda e: self._tocar())
        self.ven_campo.withdraw()
        self.campo_visible = False

        # estado
        ahora = time.time()
        self.t0 = ahora
        self.apertura = 0.0          # 0 cerrada · 1 abierta (animada)
        self.quiere_abierta = False
        self.fijada = False          # abierta por atajo/aviso: no se cierra al sacar el mouse
        self.ultimo_dentro = 0.0
        self.respuesta = None        # {"texto", "botones": [(etiqueta, fn, principal)], "inicio", "hasta"}
        self.pensando = self.escuchando = False
        self.por_voz = False
        self.avisos = []             # recordatorios que todavía no tocó «Listo»
        self.pendiente = []          # los botones a la vista: también se contestan hablando
        self.vuelta = 0              # número de la pregunta en curso: lo que llegue de una anterior no se muestra
        self.charla, self.charla_ultima = None, 0.0
        self.control, self.espera_control, self.contestar = None, False, None   # manejando la computadora
        self.escuchar_despues = False  # cuando termine de hablar, vuelve a escuchar (hizo una pregunta)
        self.oculta = False
        self.de_paso = False         # la sacaron de la pantalla y apareció solo por un rato
        self.vuelve = None           # hora en que vuelve sola («esconder 1 hora»)
        self.proximo_repaso, self.lo_proximo, self.con_impresora = 0.0, "", False
        self.oido = oido.Oido(lambda *a: self.cola.put(("llamado", a)), lambda m: self.cola.put(("oido_fallo", m)))
        self.estado = nucleo.impresora.estado()
        self.pregunta = nucleo.retiro.pregunta
        self.zonas = {}
        self.arrastre = None
        self.fondo = None
        self.ultimo_fondo = 0.0
        self.oscuro = True
        self.tira = _tira_neon(1600)
        self.mirada, self.mirada_obj = [0.0, 0.0], [0.0, 0.0]
        self.prox_mirada = ahora + 1
        self.prox_parpadeo, self.parpadeo = ahora + 2, 0.0
        self.salto, self.vel_salto = 0.0, 0.0
        self.hover = False
        self.atajo_ok = True
        self.ultimo_dibujo = 0.0
        self.lienzo = (self.x, self.y)

        for ev, fn in (("<ButtonPress-1>", self._apretar), ("<B1-Motion>", self._mover),
                       ("<ButtonRelease-1>", self._soltar), ("<ButtonPress-3>", self._menu)):
            r.bind(ev, fn)
        self.menu = tk.Menu(r, tearoff=0)

        nucleo.eventos.suscribir(lambda t, d: self.cola.put((t, d)),
                                 ["aviso", "recordatorio", "pregunta_retiro", "impresion_fin", "impresion_inicio", "controlar"])
        nucleo.paleta = True
        threading.Thread(target=escuchar_atajo, args=(self.cola,), daemon=True, name="atajo").start()
        if self.pregunta and not self.pregunta.get("programado_para"):
            self._mostrar_pregunta(self.pregunta)
        if cfg.get("oculta"):
            self._sacar()
        if not cfg.get("ofrecio_llamar") and not nucleo.config.get("voz").get("llamar"):
            threading.Thread(target=lambda: time.sleep(6) or oido.disponible() and self.cola.put(("ofrecer", None)), daemon=True).start()
        r.after(50, self._tic)
        r.after(3000, self._arriba)

    def _px(self, v):
        return int(round(v * self.esc))

    def correr(self):
        self.root.mainloop()

    # ------------------------------------------------------------------ abrir / cerrar
    def abrir(self, enfocar=False, fijar=False):
        if self.oculta:
            self._volver(de_paso=self.vuelve is None)
        self.quiere_abierta = True
        self.fijada = self.fijada or fijar
        self.ultimo_dentro = time.time()
        if enfocar:
            self._enfocar_pronto = True

    def cerrar(self, forzar=False):
        if forzar or not self._ocupada():
            if forzar:
                self._soltar_control()
                self._olvidar()
            self.quiere_abierta = False
            self.fijada = self.escuchar_despues = False
            if forzar and self.respuesta and self.respuesta.get("aviso") and self.avisos:
                self.avisos.pop(0)
            callar()
            if not (self.pregunta and not self.pregunta.get("programado_para")):
                self.respuesta = None

    def _ocupada(self):
        r = self.respuesta
        texto = self.campo.get().strip()
        return bool(self.pensando or self.escuchando or texto or (r and r.get("botones")))

    def _tocar(self):
        self.fijada = True

    # ------------------------------------------------------------------ preguntar
    def _enviar(self):
        texto = self.campo.get().strip()
        if not texto:
            return
        self.campo.delete(0, "end")
        self.por_voz = False
        self._preguntar(texto)

    def _preguntar(self, texto):
        callar()
        t = plano(texto)
        if self.contestar and self.contestar[1]:          # manejando la compu preguntó un dato
            c, self.contestar = self.contestar, None
            self.respuesta, self.pensando = None, True
            c[0].put(texto)
            return
        pendiente, self.pendiente = self.pendiente, []
        if len(pendiente) > 1 and (SI.fullmatch(t) or NO.fullmatch(t)) and pendiente[0][0].startswith("Sí"):
            pendiente[0 if SI.fullmatch(t) else 1][1]()
            return
        if self.control:
            if FRENAR.fullmatch(t):
                self._soltar_control()
            elif self.contestar:
                self.cola.put(("control_pregunta", ("Decime sí o no. " + self.contestar[2], False, self.contestar[0], self.por_voz)))
            else:
                self._mostrar("Todavía estoy con lo de la compu. Decime «pará» si querés que lo deje.", hablar_tambien=self.por_voz, segundos=8)
            return
        if self._entre_nosotros(t):
            return
        if self.espera_control:
            self.espera_control = False
            if not NO.fullmatch(t):
                self._controlar(texto)
            else:
                self._mostrar("Ok, no hago nada.", segundos=5)
            return
        if A_LA_APP.match(texto):
            self._ver_en_app()
            return
        if (pc := manos_pc.entender(texto)) and self._en_la_pc(pc):
            return
        if creativo.tarea_de(texto) in creativo.VISTOSAS | {"dibujo", "lamina", "proyecto", "diseno"} or EN_LA_APP.search(texto):
            self._a_la_app({"pedir": EN_LA_APP.sub("", texto).strip()})
            self._mostrar("Eso necesita lugar: lo estoy haciendo en la ventana de Timai.", hablar_tambien=self.por_voz, segundos=8)
            return
        self._olvidar()
        self.pensando, self.respuesta = True, None
        self.abrir(fijar=True)
        por_voz, vuelta = self.por_voz, self.vuelta
        cid = self.charla if time.time() - self.charla_ultima < SEGUIDO else None
        threading.Thread(target=self._charlar, args=(texto, cid, por_voz, vuelta), daemon=True).start()

    def _olvidar(self):
        """Lo que se estaba contestando ya no interesa."""
        self.vuelta += 1
        self.pensando = False
        if self.charla:
            self.nucleo.charlas.frenar(self.charla)

    def _charlar(self, texto, cid, por_voz, vuelta):
        """La misma charla que la ventana grande. Va mostrando (y diciendo) la respuesta mientras se escribe."""
        voz = self.nucleo.config.get("voz")
        habla = por_voz and voz.get("responder_hablando", True)
        llego, dicho, fin = "", None, None
        try:
            for x in self.nucleo.charlas.conversar({"texto": texto, "charla": cid, "modo": "hablada"}):
                if vuelta != self.vuelta:
                    return
                if x["t"] == "inicio":
                    self.cola.put(("charla", x["charla"]["id"]))
                elif x["t"] == "texto":
                    llego += x["v"]
                    if habla:
                        dicho = dicho or Dicho(voz)
                        dicho.sigue(llego)
                    self.cola.put(("parte", (llego, vuelta)))
                elif x["t"] == "fin":
                    fin = x
                elif x["t"] == "error":
                    fin = {"texto": x["texto"]}
        except Exception:
            log.exception("Falló la charla de la paleta")
            fin = {"texto": "Algo no anduvo. Probá de nuevo."}
        if vuelta != self.vuelta:
            return
        fin = fin or {"texto": llego}
        if dicho:
            dicho.fin(fin.get("texto") or llego)
        self.cola.put(("respuesta", (fin, por_voz, bool(dicho), vuelta)))
        self.nucleo.eventos.publicar("charlas", {})

    # ------------------------------------------------------------------ la ventana grande
    def _a_la_app(self, d):
        """Le pasa algo a la ventana de Timai y la trae al frente; si está cerrada, la abre y se lo da cuando arranca."""
        def hacer():
            if self.nucleo.a_la_app(d):
                manos_pc.timai_al_frente()
            else:
                self.nucleo.para_la_app = d
                self.abrir_app()
        threading.Thread(target=hacer, daemon=True).start()

    def _ver_en_app(self):
        fresca = self.charla and time.time() - self.charla_ultima < SEGUIDO
        self._a_la_app({"ir": f"#/chat/{self.charla}"} if fresca else {})
        self.respuesta = None
        self.fijada = False

    # ------------------------------------------------------------------ manejar la computadora
    def _en_la_pc(self, p):
        if p["que"] == "control":
            self._controlar(p["texto"])
            return True
        if pregunta := manos_pc.CONFIRMAR.get(p["que"]):
            self._mostrar(pregunta, [("Sí", lambda: self._confirmar("pc", p), True), ("No", lambda: self._mostrar("Ok, no hago nada.", segundos=5), False)],
                          hablar_tambien=self.por_voz)
            self.escuchar_despues = self.por_voz
            return True
        if p["que"] == "cerrar" and p.get("ventana") and not manos_pc.buscar_ventana(p["ventana"]):
            return False            # «cerrá X» y no hay ninguna ventana así: que lo entienda la charla
        self.pensando, self.respuesta = True, None
        por_voz = self.por_voz

        def hacer():
            self.cola.put(("hecho_pc", (self.nucleo.ejecutar("pc", p), por_voz)))
        threading.Thread(target=hacer, daemon=True).start()
        return True

    def _controlar(self, pedido):
        if self.control:
            return
        if not pedido:
            self.espera_control = True
            self._mostrar("Dale. ¿Qué querés que haga en la compu?", hablar_tambien=self.por_voz)
            self.escuchar_despues, self._enfocar_pronto = self.por_voz, not self.por_voz
            return
        if not self.nucleo.config.get("flotante").get("manos"):
            self._mostrar("Para manejar la compu leo los botones y textos de la ventana que uso, y eso pasa por la IA. No toco claves ni bancos, y pregunto antes "
                          "de enviar, comprar o borrar. Me frenás con Esc. ¿Dale?", [("Sí, dale", lambda: self._permitir(pedido), True), ("No", lambda: self._mostrar("Ok, no toco nada.", segundos=5), False)],
                          hablar_tambien=self.por_voz)
            self.escuchar_despues = self.por_voz
            return
        ia = self.nucleo.proveedor()
        if not ia:
            self._mostrar("Para eso necesito la IA. Entrá con tu cuenta de Timai en la ventana grande y la tenés gratis.", [("Abrir Timai", self.abrir_app, True)])
            return
        self._olvidar()
        por_voz = self.por_voz

        def preguntar(texto, escribir):
            r = queue.Queue()
            self.cola.put(("control_pregunta", (texto, escribir, r, por_voz)))
            while not c.parar.is_set():
                try:
                    return r.get(timeout=0.2)
                except queue.Empty:
                    pass
            return False
        c = self.control = manos_pc.Control(ia, self.nucleo.asistente, pedido, lambda t: self.cola.put(("control_paso", (t, c))), preguntar)
        self._paso("Miro qué hay en la pantalla…")

        def hacer():
            try:
                t = c.correr()
            except Exception as e:
                log.exception("Falló el control")
                t = str(e) if isinstance(e, (manos_pc.ErrorManos, ErrorIA)) else "Algo no anduvo. Lo dejé donde estaba."
            self.cola.put(("control_fin", (t, por_voz, c)))
        threading.Thread(target=hacer, daemon=True, name="control").start()

    def _permitir(self, pedido):
        self.nucleo.config.actualizar({"flotante": {"manos": True}})
        self._controlar(pedido)

    def _paso(self, texto):
        self.pensando = self.escuchando = False
        self.respuesta = {"texto": texto, "botones": [("Frenar", self._soltar_control, False)], "inicio": time.time() - 9, "hasta": None}
        self.abrir(fijar=True)

    def _soltar_control(self):
        self.contestar, self.espera_control = None, False
        if self.control:
            self.control.frenar()

    def _contestar(self, r, valor):
        self.contestar, self.respuesta = None, None
        self.pensando = True
        r.put(valor)

    def _entre_nosotros(self, t):
        """Lo que se le dice a la paleta misma: que se vaya, que se quede o que ya hiciste lo que te recordó."""
        if self.avisos:
            m = DESPUES.fullmatch(t)
            if m:
                n = {"diez": 10, "cinco": 5, "quince": 15, "veinte": 20, "media": 30, "una": 60}.get(m.group(1)) or int(m.group(1) or 10)
                self._posponer(min(n * (60 if m.group(2) == "hora" and n < 24 and m.group(1) != "una" else 1), 1440))
                return True
            if HECHO.fullmatch(t):
                self._listo()
                return True
        if IRSE.fullmatch(t):
            self.cerrar(forzar=True)
            if not t.strip(" .!").startswith(("nada", "eso", "chau", "cerrate")):
                self._sacar(guardar=True)
            return True
        if QUEDARSE.fullmatch(t):
            self._quedarse()
            self._mostrar("Acá me quedo.", hablar_tambien=self.por_voz, segundos=4)
            return True
        return False

    # ------------------------------------------------------------------ recordatorios
    def _avisar(self):
        r = self.avisos[0]
        texto = r.get("texto") or ("¡Se cumplió el tiempo!" if r.get("tipo") == "alarma" else "Tenías algo a esta hora.")
        mas = f"\nY {len(self.avisos) - 1} más." if len(self.avisos) > 1 else ""
        self._mostrar("Acordate: " + texto + (f" {r['tarde']}" if r.get("tarde") else "") + mas, [
            ("Listo", self._listo, True), ("En 10 min", lambda: self._posponer(10), False), ("En 1 hora", lambda: self._posponer(60), False)],
            hablar_tambien=not r.get("dicho"))
        r["dicho"] = True
        self.respuesta["aviso"] = True
        self.vel_salto = 260

    def _listo(self):
        callar()
        if self.avisos:
            self.avisos.pop(0)
        self.respuesta = None
        if not self.avisos:
            self.fijada, self.ultimo_dentro = False, time.time()

    def _posponer(self, minutos):
        r = self.avisos[0] if self.avisos else None
        self._listo()
        if r and r.get("solo_pc"):   # nombra clientes: no pasa por los recordatorios, que pueden llegar al celular
            self.root.after(minutos * 60_000, lambda: self.cola.put(("recordatorio", r)))
            if not self.avisos:
                self._mostrar(f"Dale, te lo muestro de nuevo en {'una hora' if minutos == 60 else f'{minutos} minutos'}.", segundos=4)
        elif r:
            s = self.nucleo.ejecutar("recordar", {"cuando": time.time() + minutos * 60, "texto": r.get("texto", ""), "tipo": r.get("tipo", "recordatorio")})
            if not self.avisos:
                self._mostrar(s["texto"], hablar_tambien=self.por_voz, segundos=4)

    def _repasar(self, ahora):
        """Una vez por segundo: qué viene ahora, y si prendieron o apagaron el oído desde Ajustes."""
        self.proximo_repaso = ahora + 1
        self.con_impresora = self.nucleo.hay_impresora()
        r = self.nucleo.asistente.proximo()
        self.lo_proximo = f"{self.nucleo.asistente._cuando(r['cuando']).removeprefix('hoy a las ')} · {r['texto'] or r['tipo']}" if r else ""
        quiere = bool(self.nucleo.config.get("voz").get("llamar"))
        if quiere != getattr(self, "_llamar_antes", False):
            self._llamar_antes = quiere
            self.oido.prender() if quiere else self.oido.apagar()
        if self.vuelve and ahora > self.vuelve:
            self._volver()

    # ------------------------------------------------------------------ que lo llamen
    def _ofrecer(self):
        self.nucleo.config.actualizar({"flotante": {"ofrecio_llamar": True}})
        self._mostrar("¿Querés que aparezca cuando decís «Timai»? Espero la palabra acá en tu PC, sin mandar nada a internet hasta que me "
                      "nombres. Se apaga cuando quieras con clic derecho.",
                      [("Sí, dale", lambda: self._llamar(True), True), ("No", lambda: self._llamar(False), False)])

    def _llamar(self, si):
        self.nucleo.config.actualizar({"voz": {"llamar": bool(si)}})
        self._mostrar("Listo. Decí «Timai» y aparezco. Probá: «Timai, recordame en diez minutos tomar agua»." if si else "Dale. Si cambiás de idea, está en el clic derecho.",
                      segundos=10)

    def _llamado(self, wav, solo, seguridad):
        if self.escuchando or self.pensando or acceso_rapido.hablando():
            return   # está ocupada, o se escuchó a sí misma
        self.vel_salto = 260
        if solo:
            self._microfono(seguido=True)
            return
        self._calentar()
        self.pensando, self.por_voz = True, True
        if not (self.respuesta and self.respuesta.get("aviso")):
            self.respuesta = None
        self.abrir(fijar=True)

        def hacer():
            try:
                texto, nombro = oido.sin_nombre(self.nucleo.transcribir(wav, "audio/wav"))
                self.cola.put(("orden", (texto, nombro, seguridad)))
            except Exception as e:
                self.cola.put(("voz_error", f"No pude entender el audio: {e}"))
        threading.Thread(target=hacer, daemon=True).start()

    def _calentar(self):
        """Mientras la persona habla, la voz se va despertando: así contesta enseguida."""
        voz = self.nucleo.config.get("voz")
        if voz.get("responder_hablando", True):
            threading.Thread(target=vocero.calentar, args=(voz,), daemon=True).start()

    def _mostrar(self, texto, botones=None, hablar_tambien=False, segundos=None, inicio=None):
        self.pensando = self.escuchando = False
        self.pendiente = botones or []
        self.respuesta = {"texto": texto, "botones": botones or [], "inicio": inicio or time.time(),
                          "hasta": time.time() + segundos if segundos else None}
        self.abrir(fijar=bool(botones))
        if hablar_tambien and self.nucleo.config.get("voz").get("responder_hablando", True):
            hablar(texto, self.nucleo.config.get("voz"))

    def _mostrar_pregunta(self, p):
        self._mostrar(p.get("texto") or "Terminó la pieza. ¿La saco?", [
            ("Sí, sacala", lambda: self._retiro("si"), True), ("No", lambda: self._retiro("no"), False),
            ("En 10 min", lambda: self._retiro("luego"), False)], hablar_tambien=True)
        self.salto_pendiente = True

    def _retiro(self, respuesta):
        self.respuesta = None
        self._hilo(lambda: self.nucleo.ejecutar("retiro", {"respuesta": respuesta, "minutos": 10}))

    def _al_responder(self, r, por_voz, ya_habla=False, vuelta=None):
        if vuelta not in (None, self.vuelta):
            return
        texto = r.get("texto") or "Listo."
        botones = []
        largo = len(texto) > 420 or "```" in texto
        if largo:
            botones = [("Ver en la app", self._ver_en_app, True)]
        texto = re.sub(r"```[\s\S]*?(?:```|$)", "\n", texto)
        texto = re.sub(r"\*\*|__|^#+ |`", "", re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", texto), flags=re.M).strip() or "Te lo dejé en la app."
        antes = self.respuesta["inicio"] if ya_habla and self.respuesta else None
        if r.get("confirmar"):
            conf = r["confirmar"]
            botones = [("Sí", lambda: self._confirmar(conf["accion"], conf["args"]), True),
                       ("No", lambda: self._mostrar("Ok, no hago nada.", segundos=6), False)]
        mw = (r.get("datos") or {}).get("makerworld")
        if mw:
            titulos = [m["titulo"] for m in mw["modelos"][:3]]
            texto = texto.split("\n")[-1] + ("\n• " + "\n• ".join(titulos) if titulos else "")
            botones = [("Ver en MakerWorld", lambda: webbrowser.open(mw["enlace"]), True),
                       ("Abrir la app", self.abrir_app, False)]
        for a in (r.get("datos") or {}).get("archivos_pc", [])[:2]:
            corto = a["nombre"] if len(a["nombre"]) <= 22 else a["nombre"][:20] + "…"
            botones.append((corto, lambda ruta=a["ruta"]: self._hilo(
                lambda: self.nucleo.ejecutar("abrir_archivo", {"ruta": ruta})), not botones))
        self._mostrar(texto, botones, hablar_tambien=por_voz and not ya_habla, segundos=None if botones and not largo else 20 + len(texto) / 14, inicio=antes)
        if r.get("confirmar") and por_voz:
            self.escuchar_despues = True
        if (r.get("datos") or {}).get("pregunta"):   # «¿para cuándo?»: que pueda contestar enseguida
            if por_voz:
                self.escuchar_despues = True
            else:
                self._enfocar_pronto = True

    def _confirmar(self, accion, args, extra=None):
        self.pensando, self.respuesta = True, None

        def hacer():
            self.cola.put(("confirmado", (accion, args, self.nucleo.ejecutar(accion, {**args, **(extra or {})}))))
        threading.Thread(target=hacer, daemon=True).start()

    def _al_confirmar(self, accion, args, r):
        t = r.get("texto", "")
        if not r.get("ok") and t.startswith("PIEZA_EN_CAMA"):
            self._mostrar("Parece que la pieza anterior sigue en la cama. ¿Ya la sacaste?", [
                ("Sí, imprimí", lambda: self._confirmar(accion, args, {"forzar": True}), True),
                ("No", lambda: self._mostrar("Ok, no imprimo.", segundos=6), False)])
        elif not r.get("ok") and t.startswith("FILAMENTO"):
            self._mostrar(t.replace("FILAMENTO: ", "") + " ¿Imprimo igual?", [
                ("Imprimir igual", lambda: self._confirmar(accion, args, {"forzar_filamento": True}), True),
                ("No", lambda: self._mostrar("Ok, no imprimo.", segundos=6), False)])
        else:
            self._mostrar(t, hablar_tambien=self.por_voz, segundos=12)

    def _microfono(self, seguido=False):
        """`seguido`: se prendió sola (la llamaron o hizo una pregunta); si nadie habla, se calla sin quejarse."""
        if self.escuchando:
            return
        callar()
        self._calentar()
        self.escuchar_despues = False
        self.escuchando, self.respuesta = True, None
        self.abrir(fijar=True)

        def hacer():
            try:
                wav = grabar_frase()
                if not wav:
                    self.cola.put(("nadie", None) if seguido else ("voz_error", "No escuché nada. Tocá el micrófono y hablá."))
                    return
                self.cola.put(("voz_procesando", None))
                self.cola.put(("voz_texto", self.nucleo.transcribir(wav, "audio/wav")))
            except SinMicrofono as e:
                self.cola.put(("voz_error", str(e)))
            except Exception as e:
                self.cola.put(("voz_error", f"No pude entender el audio: {e}"))
        threading.Thread(target=hacer, daemon=True).start()

    def _hilo(self, fn):
        def hacer():
            r = fn()
            if isinstance(r, dict) and r.get("texto"):
                self.cola.put(("aviso", {"texto": r["texto"], "nivel": "ok" if r.get("ok") else "alerta"}))
        threading.Thread(target=hacer, daemon=True).start()

    def _luz(self):
        self._hilo(lambda: self.nucleo.ejecutar("luz", {"prender": self.estado.get("luz") != "on"}))

    # ------------------------------------------------------------------ sacarla de la pantalla
    def _sacar(self, segundos=None, guardar=False):
        self.oculta, self.de_paso = True, False
        self.vuelve = time.time() + segundos if segundos else None
        self.quiere_abierta = self.fijada = False
        self.apertura = 0.0
        self.root.withdraw()
        self.ven_campo.withdraw()
        self.campo_visible = False
        if guardar:
            self.nucleo.config.actualizar({"flotante": {"oculta": True}})

    def _volver(self, de_paso=False):
        self.oculta, self.de_paso, self.vuelve = False, de_paso, None
        self.fondo = None
        self.root.deiconify()
        self.root.attributes("-topmost", True)

    def _quedarse(self):
        self._volver()
        self.nucleo.config.actualizar({"flotante": {"oculta": False}})

    def _armar_menu(self):
        m = self.menu
        m.delete(0, "end")
        m.add_command(label="Abrir Timai Desktop completo", command=lambda: self._a_la_app({}))
        if self.charla and time.time() - self.charla_ultima < SEGUIDO:
            m.add_command(label="Seguir esta charla en la app", command=self._ver_en_app)
        m.add_command(label="Que maneje la computadora…", command=lambda: self._controlar(""))
        m.add_command(label="Elegir la voz…", command=lambda: self._a_la_app({"ir": "#/ajustes/voz"}))
        m.add_command(label="Mis recordatorios", command=lambda: self._preguntar("mis recordatorios"))
        if self.con_impresora:
            m.add_command(label="¿Cómo va la impresora?", command=lambda: self._preguntar("¿cómo va?"))
            m.add_command(label="Prender / apagar luz", command=self._luz)
        m.add_separator()
        llamar = bool(self.nucleo.config.get("voz").get("llamar"))
        m.add_command(label=("✓ " if llamar else "") + "Aparecer cuando digo «Timai»", command=lambda: self._llamar(not llamar))
        if self.de_paso:
            m.add_command(label="Dejarla en la pantalla", command=self._quedarse)
        m.add_command(label="Esconder 1 hora", command=lambda: self._sacar(3600))
        m.add_command(label="Sacar de la pantalla (vuelve si la llamás)", command=lambda: self._sacar(guardar=True))
        m.add_command(label="Cerrar Timai Desktop", command=self.salir)

    def _arriba(self):
        if not self.oculta:
            self.root.attributes("-topmost", True)
        if self.campo_visible:
            self.ven_campo.attributes("-topmost", True)
            self.ven_campo.lift()
        self.root.after(3000, self._arriba)

    # ------------------------------------------------------------------ eventos
    def _evento(self, tipo, d):
        if tipo == "atajo":
            if self.quiere_abierta and self.fijada:
                self.cerrar(forzar=True)
            else:
                self.abrir(enfocar=True, fijar=True)
        elif tipo == "atajo_fallo":
            self.atajo_ok = False
        elif tipo == "respuesta":
            self._al_responder(*d)
        elif tipo == "charla":
            self.charla, self.charla_ultima = d, time.time()
        elif tipo == "parte":
            texto, vuelta = d
            if vuelta == self.vuelta:
                texto = re.sub(r"\*\*|`", "", texto.split("```")[0])
                self.pensando = False
                if self.respuesta:
                    self.respuesta["texto"] = texto
                else:
                    self.respuesta = {"texto": texto, "botones": [], "inicio": time.time(), "hasta": None}
        elif tipo == "hecho_pc":
            r, por_voz = d
            self._mostrar(r["texto"], hablar_tambien=por_voz and not r["ok"], segundos=5)   # si salió bien, ya se ve
        elif tipo == "controlar":
            self.por_voz = False
            self._controlar(d["texto"])
        elif tipo == "control_paso":
            if d[1] is self.control and not self.contestar:
                self._paso(d[0])
        elif tipo == "control_pregunta":
            texto, escribir, r, por_voz = d
            self.contestar = (r, escribir, texto.removeprefix("Decime sí o no. "))
            self._mostrar(texto, [("Frenar", self._soltar_control, False)] if escribir else
                          [("Sí", lambda: self._contestar(r, True), True), ("No", lambda: self._contestar(r, False), False), ("Frenar", self._soltar_control, False)], hablar_tambien=por_voz)
            self.vel_salto, self.escuchar_despues, self._enfocar_pronto = 260, por_voz, escribir and not por_voz
        elif tipo == "control_fin":
            texto, por_voz, c = d
            if c is self.control:
                self.control, self.contestar = None, None
                self._mostrar(texto, hablar_tambien=por_voz, segundos=15)
        elif tipo == "confirmado":
            self._al_confirmar(*d)
        elif tipo == "voz_procesando":
            self.escuchando, self.pensando = False, True
        elif tipo == "voz_texto":
            self.escuchando = False
            if d:
                self.por_voz = True
                self._preguntar(d)
            else:
                self._mostrar("No te entendí. Probá de nuevo.", segundos=6)
        elif tipo == "recordatorio":
            self.avisos.append(dict(d))
        elif tipo == "llamado":
            self._llamado(*d)
        elif tipo == "orden":
            texto, nombro, seguridad = d
            self.pensando = False
            if nombro and texto:
                self._preguntar(texto)
            elif nombro or seguridad > 0.6:
                self._microfono(seguido=True)
            else:   # no la llamaron: se escuchó parecido
                self.cerrar(forzar=not self.avisos)
        elif tipo == "nadie":
            self.escuchando = False
            self.cerrar(forzar=not self.avisos)
        elif tipo == "ofrecer":
            if self._ocupada() or self.avisos or self.oculta:
                self.root.after(60_000, lambda: self.cola.put(("ofrecer", None)))
            else:
                self._ofrecer()
        elif tipo == "oido_fallo":
            if d != "SIN_MICROFONO":
                self.nucleo.config.actualizar({"voz": {"llamar": False}})
            self._mostrar("No encuentro un micrófono. Cuando lo conectes, empiezo a escuchar." if d == "SIN_MICROFONO" else
                          "Este Windows no trae el reconocimiento de voz en español. Llamame con Ctrl+Alt+T.", segundos=10)
        elif tipo == "voz_error":
            self._mostrar(d, segundos=10)
        elif tipo == "pregunta_retiro":
            self.pregunta = d
            if d and not d.get("programado_para"):
                self._mostrar_pregunta(d)
                self.vel_salto = 260
            elif self.respuesta and any(b[0] == "Sí, sacala" for b in self.respuesta["botones"]):
                self.respuesta = None
        elif tipo == "impresion_inicio":
            self.vel_salto = 200
        elif tipo == "aviso":
            if d["texto"].startswith("⏰") or self.oculta and d.get("nivel") == "ok":
                return   # los recordatorios llegan aparte, con sus botones
            if self.respuesta and self.respuesta.get("botones") and d.get("nivel") in ("info", "ok"):
                return
            if d.get("nivel") in ("ok", "alerta", "error"):
                self._mostrar(d["texto"], hablar_tambien=True, segundos=12)

    # ------------------------------------------------------------------ mouse
    def _en(self, zona, x, y):
        z = self.zonas.get(zona)
        return bool(z) and z[0] <= x <= z[2] and z[1] <= y <= z[3]

    def _apretar(self, ev):
        for nombre, rect in list(self.zonas.items()):
            if nombre.startswith("btn_") and self._en(nombre, ev.x, ev.y):
                self.zonas.pop(nombre, None)
                rect_fn = self._botones_fn.get(nombre)
                if rect_fn:
                    rect_fn()
                return
        if self._en("mic", ev.x, ev.y):
            self._microfono()
            return
        if self._en("enviar", ev.x, ev.y):
            self._enviar()
            return
        if self._en("campo", ev.x, ev.y):
            self._enfocar()
            return
        if self._en("cara", ev.x, ev.y) or (self.apertura < 0.5 and self._en("panel", ev.x, ev.y)):
            self.arrastre = (ev.x_root, ev.y_root, self.x, self.y, False)

    def _mover(self, ev):
        if not self.arrastre:
            return
        x0, y0, wx, wy, movido = self.arrastre
        dx, dy = ev.x_root - x0, ev.y_root - y0
        if movido or abs(dx) + abs(dy) > 4:
            self.arrastre = (x0, y0, wx, wy, True)
            self.x, self.y = wx + dx, wy + dy
            self.fondo = None

    def _soltar(self, ev):
        if self.arrastre and not self.arrastre[4]:
            self.vel_salto = 220
            self.abrir(enfocar=True, fijar=True)
        elif self.arrastre:
            self.nucleo.config.actualizar({"flotante": {"x_paleta": int(self.x), "y_paleta": int(self.y)}})
        self.arrastre = None

    def _menu(self, ev):
        if self._en("panel", ev.x, ev.y):
            self._armar_menu()
            self.menu.tk_popup(ev.x_root, ev.y_root)

    def _enfocar(self):
        self.fijada = True
        if self.campo_visible:
            try:
                hwnd = ctypes.windll.user32.GetParent(self.ven_campo.winfo_id())
                ctypes.windll.user32.SetForegroundWindow(hwnd)
            except Exception:
                pass
            self.ven_campo.focus_force()
            self.campo.focus_set()
        else:
            self._enfocar_pronto = True

    # ------------------------------------------------------------------ ciclo
    def _tic(self):
        ahora = time.time()
        while True:
            try:
                tipo, d = self.cola.get_nowait()
            except queue.Empty:
                break
            try:
                self._evento(tipo, d)
            except Exception:
                log.exception("Error en la paleta")
        manos_pc.mirar_adelante()
        if self.control and ctypes.windll.user32.GetAsyncKeyState(0x1B) & 0x8000 and ahora - manos_pc.esc_propio > 0.6:
            self._soltar_control()
        self.estado = self.nucleo.impresora.estado()
        if ahora > self.proximo_repaso:
            self._repasar(ahora)
        if self.avisos and not self.respuesta and not self.pensando and not self.escuchando:
            self._avisar()
        if self.escuchar_despues and not acceso_rapido.hablando():
            self._microfono(seguido=True)
        if self.oculta:   # fuera de la pantalla no dibuja nada ni mira el mouse
            self._ultimo_tic = ahora
            self.root.after(150, self._tic)
            return

        # ¿el mouse está encima?
        px, py = self.root.winfo_pointerxy()
        lx, ly = px - self.lienzo[0], py - self.lienzo[1]
        dentro = self._en("panel", lx, ly)
        if dentro and not self.hover:
            self.vel_salto = max(self.vel_salto, 140)
        self.hover = dentro
        if dentro:
            self.ultimo_dentro = ahora
            if not self.arrastre:
                self.quiere_abierta = True
        foco = self.root.focus_get() is not None
        r = self.respuesta
        if r and r.get("hasta") and ahora > r["hasta"] and not dentro:
            self.respuesta = None
            if self.pregunta and not self.pregunta.get("programado_para"):
                self._mostrar_pregunta(self.pregunta)
        if self.quiere_abierta and not dentro and not foco and not self._ocupada() and not self.respuesta \
                and (not self.fijada or ahora - self.ultimo_dentro > 6) and ahora - self.ultimo_dentro > 0.7:
            self.quiere_abierta = False
            self.fijada = False
        if self.de_paso and not self.quiere_abierta and self.apertura == 0 and not dentro:
            self._sacar()   # ya avisó o contestó: se va de nuevo

        # animación de apertura
        objetivo = 1.0 if self.quiere_abierta else 0.0
        paso = (ahora - getattr(self, "_ultimo_tic", ahora)) / 0.22
        self._ultimo_tic = ahora
        if self.apertura < objetivo:
            self.apertura = min(objetivo, self.apertura + paso)
        elif self.apertura > objetivo:
            self.apertura = max(objetivo, self.apertura - paso)

        # salto de la carita
        dt = 1 / 30
        self.vel_salto -= 1400 * dt
        self.salto = max(0.0, self.salto + self.vel_salto * dt)
        if self.salto == 0:
            self.vel_salto = max(0.0, self.vel_salto)

        # mirada y parpadeo
        cx = self.lienzo[0] + self._px(16 + 33)
        cy = self.lienzo[1] + self._px(16 + 31)
        dx, dy = px - cx, py - cy
        dist = math.hypot(dx, dy)
        if dist < self._px(700):
            f = min(1, dist / self._px(140))
            self.mirada_obj = [dx / max(dist, 1) * f, dy / max(dist, 1) * f]
        elif ahora > self.prox_mirada:
            self.mirada_obj = [random.uniform(-1, 1), random.uniform(-0.6, 0.7)] if random.random() > 0.35 else [0, 0]
            self.prox_mirada = ahora + random.uniform(1.4, 3.8)
        for i in (0, 1):
            self.mirada[i] += (self.mirada_obj[i] - self.mirada[i]) * 0.3
        if ahora > self.prox_parpadeo:
            self.parpadeo = ahora
            self.prox_parpadeo = ahora + random.uniform(2.4, 6)

        animando = (0 < self.apertura < 1) or self.salto > 0 or dentro or self.pensando or self.escuchando or \
            (self.respuesta and time.time() - self.respuesta["inicio"] < 4) or self.arrastre
        # la carita se mueve (parpadeo, mirada que todavía no llegó, cambio de ánimo): dibujar fluido
        moviendose = animando or 0 <= ahora - self.parpadeo < 0.4 or \
            abs(self.mirada[0] - self.mirada_obj[0]) + abs(self.mirada[1] - self.mirada_obj[1]) > 0.03 or \
            ahora < getattr(self, "_animo_hasta", 0)

        # vidrio: foto borrosa de lo que hay detrás (cada medio segundo; quieta, cada segundo y medio)
        if self.fondo is None or ahora - self.ultimo_fondo > (0.5 if animando else 1.5):
            self._capturar_fondo()

        # quieta solo late suave el borde de neón: 6 cuadros por segundo alcanzan y gasta mucho menos procesador
        intervalo = 1 / 30 if moviendose else 1 / 6
        if ahora - self.ultimo_dibujo >= intervalo * 0.9:
            imagen = self._dibujar(ahora - self.t0)
            self.capa.pintar(imagen, *self.lienzo)
            self.ultimo_dibujo = ahora
        self._ubicar_campo()
        self.root.after(33 if moviendose else 80, self._tic)

    def _ancho_actual(self):
        return CERRADA[0] + (ABIERTA_ANCHO - CERRADA[0]) * _suave(self.apertura)

    def _capturar_fondo(self):
        self.ultimo_fondo = time.time()
        try:
            img = ImageGrab.grab(bbox=(int(self.x), int(self.y), int(self.x + self.W), int(self.y + self.H)),
                                 all_screens=True).convert("RGB")
        except Exception:
            img = Image.new("RGB", (self.W, self.H), (30, 36, 40))
        chico = img.resize((max(1, self.W // 6), max(1, self.H // 6)), Image.BILINEAR).convert("L").convert("RGB")
        chico = chico.filter(ImageFilter.GaussianBlur(4))
        lum = ImageStat.Stat(chico.convert("L")).mean[0]
        self.oscuro = lum < 150
        self.fondo = chico.resize((self.W // 2, self.H // 2), Image.BILINEAR)

    # ------------------------------------------------------------------ campo de texto real
    def _ubicar_campo(self):
        z = self.zonas.get("campo")
        mostrar = z is not None and self.apertura > 0.95
        if mostrar:
            x0, y0, x1, y1 = z
            pad = self._px(8)
            lx, ly = self.lienzo
            geo = f"{int(x1 - x0 - pad * 2)}x{int(y1 - y0 - pad)}+{int(lx + x0 + pad)}+{int(ly + y0 + pad / 2)}"
            fondo, texto = ("#282c30", "#f4f3ef") if self.oscuro else ("#eae9e4", "#1c1f22")
            self.campo.configure(bg=fondo, fg=texto, insertbackground=texto, disabledbackground=fondo)
            self.ven_campo.configure(bg=fondo)
            if not self.campo_visible or self.ven_campo.geometry() != geo:
                self.ven_campo.geometry(geo)
            if not self.campo_visible:
                self.ven_campo.deiconify()
                self.ven_campo.lift()
                self.campo_visible = True
            if getattr(self, "_enfocar_pronto", False):
                self._enfocar_pronto = False
                self.root.after(30, self._enfocar)
        elif self.campo_visible:
            self.ven_campo.withdraw()
            self.campo_visible = False

    # ------------------------------------------------------------------ dibujo
    def _dibujar(self, t):
        k = 2.0                     # resolución interna (bordes suaves) · conv lleva a píxeles de pantalla
        conv = self.esc / k
        a = _suave(self.apertura)
        oscuro = self.oscuro
        txt = CREMA if oscuro else CARBON
        tenue = (150, 155, 158) if oscuro else (108, 112, 116)
        tinte = (*CARBON, 222) if oscuro else (*CREMA, 228)   # vidrio ahumado con nuestra paleta

        # contenido de la paleta abierta (para saber el alto)
        f_txt, f_bold, f_chico = _fuente(int(14 * k)), _fuente(int(14 * k), True), _fuente(int(11 * k))
        ancho = self._ancho_actual()
        lineas, botones = [], []
        if self.escuchando:
            lineas = ["Te escucho… hablá y hacé una pausa."]
        elif self.pensando:
            lineas = ["Pensando" + "." * (1 + int(t * 3) % 3)]
        elif self.respuesta:
            visible = int((time.time() - self.respuesta["inicio"]) * 55)
            lineas = _envolver(self.respuesta["texto"][:max(1, visible)], f_txt, (ABIERTA_ANCHO - 44) * k)[:8]
            if visible >= len(self.respuesta["texto"]):
                botones = self.respuesta["botones"]
        alto_abierta = 62 + 24 + len(lineas) * 21 + (46 if botones else 0) + 30
        alto = CERRADA[1] + (alto_abierta - CERRADA[1]) * a
        # el lienzo es solo la paleta + un margen para el resplandor (mucho más rápido que la ventana entera)
        M = 16
        lienzo_w, lienzo_h = ancho + 2 * M, alto + 2 * M
        W, H = int(lienzo_w * k), int(lienzo_h * k)
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        # dónde cae el lienzo en la pantalla: centrado horizontalmente respecto de la paleta
        self.lienzo = (self.x + (self.W - self._px(lienzo_w)) / 2, self.y)
        x0 = M
        y0 = M - min(6, self.salto * 0.05) * (1 - a)
        caja = [x0 * k, y0 * k, (x0 + ancho) * k, (y0 + alto) * k]
        radio = 22 * k

        # resplandor de neón alrededor (pulsa suave)
        pulso = 0.55 + 0.45 * math.sin(t * 2.2)
        resplandor = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        dr = ImageDraw.Draw(resplandor)
        for i, alfa in enumerate((28, 18, 10)):
            g = (i + 1) * 3.5 * k
            dr.rounded_rectangle([caja[0] - g, caja[1] - g, caja[2] + g, caja[3] + g], radius=radio + g,
                                 outline=(*ACENTO, int(alfa * pulso)), width=int(3 * k))
        img = Image.alpha_composite(img, resplandor)

        # vidrio: fondo borroso + tinte, recortado con esquinas redondeadas
        mascara = Image.new("L", (W, H), 0)
        ImageDraw.Draw(mascara).rounded_rectangle(caja, radius=radio, fill=255)
        if self.fondo is not None:
            fx = (self.lienzo[0] - self.x) / self.W * self.fondo.width
            fw = self._px(lienzo_w) / self.W * self.fondo.width
            fh = self._px(lienzo_h) / self.H * self.fondo.height
            vidrio = self.fondo.crop((int(fx), 0, int(fx + fw), int(fh))).resize((W, H), Image.BILINEAR).convert("RGBA")
        else:
            vidrio = Image.new("RGBA", (W, H), (30, 36, 40, 255))
        vidrio = Image.alpha_composite(vidrio, Image.new("RGBA", (W, H), tinte))
        # brillo de vidrio arriba
        brillo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(brillo).rounded_rectangle([caja[0], caja[1], caja[2], caja[1] + 24 * k], radius=radio,
                                                 fill=(255, 255, 255, 18 if oscuro else 50))
        vidrio = Image.alpha_composite(vidrio, brillo)
        img.paste(vidrio, (0, 0), mascara)

        # borde de neón animado (gradiente que recorre el contorno)
        anillo = Image.new("L", (W, H), 0)
        da = ImageDraw.Draw(anillo)
        da.rounded_rectangle(caja, radius=radio, fill=255)
        g = 1.6 * k
        da.rounded_rectangle([caja[0] + g, caja[1] + g, caja[2] - g, caja[3] - g], radius=radio - g, fill=0)
        img.paste(Image.new("RGBA", (W, H), (*ACENTO, 255)), (0, 0), anillo)   # borde de un solo color

        d = ImageDraw.Draw(img)
        zonas = {"panel": [v * conv for v in caja]}

        # carita de Timai
        tam = 46
        cx0, cy0 = (x0 + 10) * k, (y0 + 8 - self.salto * 0.04) * k
        self._carita(d, cx0, cy0, tam * k, t)
        zonas["cara"] = [cx0 * conv, cy0 * conv, (cx0 + tam * k) * conv, (cy0 + tam * k) * conv]

        e = self.estado
        imprimiendo = e["estado"] in ("RUNNING", "PREPARE", "PAUSE")
        # textos de la pastilla (se desvanecen al abrir)
        if a < 0.6:
            alfa = int(255 * (1 - a / 0.6))
            titulo, sub = self._textos(e)
            sub = _recortar(sub, _fuente(int(12 * k)), (CERRADA[0] - 84) * k)
            capa_t = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            dt_ = ImageDraw.Draw(capa_t)
            tx = (x0 + 66) * k
            dt_.text((tx, (y0 + 11) * k), titulo, font=_fuente(int(15 * k), True), fill=(*txt, alfa))
            dt_.text((tx, (y0 + 33) * k), sub, font=_fuente(int(12 * k)), fill=(*tenue, alfa))
            img = Image.alpha_composite(img, capa_t)
            d = ImageDraw.Draw(img)
            if imprimiendo:  # línea de progreso con brillo
                py = (y0 + CERRADA[1] - 7) * k
                largo = (ancho - 84) * k
                pista = (54, 58, 62, 255) if oscuro else (216, 215, 210, 255)
                d.rounded_rectangle([tx, py, tx + largo, py + 3 * k], radius=2 * k, fill=pista)
                fin = tx + largo * max(0.03, e["progreso"] / 100)
                d.rounded_rectangle([tx, py - 1 * k, fin, py + 4 * k], radius=2 * k, fill=(*ACENTO, 255))
                d.ellipse([fin - 4 * k, py - 3 * k, fin + 4 * k, py + 6 * k], fill=(153, 246, 228, 255))

        # contenido de la paleta abierta
        if a > 0.55:
            alfa = int(255 * min(1, (a - 0.55) / 0.45))
            capa = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            dc = ImageDraw.Draw(capa)
            # campo
            fx0, fy0, fx1, fy1 = (x0 + 66) * k, (y0 + 10) * k, (x0 + ancho - 104) * k, (y0 + 52) * k
            campo_color = (40, 44, 48) if oscuro else (234, 233, 228)
            dc.rounded_rectangle([fx0, fy0, fx1, fy1], radius=12 * k, fill=(*campo_color, alfa),
                                 outline=(*NEON[0], int(alfa * 0.5)), width=int(1 * k))
            zonas["campo"] = [fx0 * conv, fy0 * conv, fx1 * conv, fy1 * conv]
            if not self.campo.get() and not self.campo_visible:
                dc.text((fx0 + 14 * k, (fy0 + fy1) / 2), "Preguntale a Timai…", font=f_txt,
                        fill=(*tenue, alfa), anchor="lm")
            # botón micrófono y enviar (círculos)
            for nombre, cx, principal in (("mic", x0 + ancho - 78, False), ("enviar", x0 + ancho - 34, True)):
                r_ = 19 * k
                ccx, ccy = cx * k, (y0 + 31) * k
                color = (240, 68, 56) if (nombre == "mic" and self.escuchando) else (
                    ACENTO if principal else ((48, 52, 56) if oscuro else (224, 223, 218)))
                dc.ellipse([ccx - r_, ccy - r_, ccx + r_, ccy + r_], fill=(*color, alfa))
                icono = CARBON if principal else txt
                if nombre == "mic":
                    dc.rounded_rectangle([ccx - 4 * k, ccy - 9 * k, ccx + 4 * k, ccy + 3 * k], radius=4 * k,
                                         fill=(*((255, 255, 255) if self.escuchando else icono), alfa))
                    dc.arc([ccx - 8 * k, ccy - 6 * k, ccx + 8 * k, ccy + 8 * k], 20, 160,
                           fill=(*((255, 255, 255) if self.escuchando else icono), alfa), width=int(2 * k))
                    dc.line([ccx, ccy + 8 * k, ccx, ccy + 11 * k], fill=(*icono, alfa), width=int(2 * k))
                else:
                    dc.polygon([(ccx - 6 * k, ccy - 8 * k), (ccx + 9 * k, ccy), (ccx - 6 * k, ccy + 8 * k),
                                (ccx - 3 * k, ccy)], fill=(*icono, alfa))
                zonas[nombre] = [(ccx - r_) * conv, (ccy - r_) * conv, (ccx + r_) * conv, (ccy + r_) * conv]
            # estado
            ty = (y0 + 62) * k
            dc.text(((x0 + 20) * k, ty), _recortar(self._linea_estado(e), f_chico, (ABIERTA_ANCHO - 44) * k), font=f_chico, fill=(*tenue, alfa))
            ty += 24 * k
            for linea in lineas:
                dc.text(((x0 + 20) * k, ty), linea, font=f_txt, fill=(*txt, alfa))
                ty += 21 * k
            self._botones_fn = {}
            if botones:
                bx = (x0 + 20) * k
                by = ty + 8 * k
                for i, (etiqueta, fn, principal) in enumerate(botones):
                    w = f_bold.getlength(etiqueta) + 28 * k
                    fondo = ACENTO if principal else ((48, 52, 56) if oscuro else (224, 223, 218))
                    dc.rounded_rectangle([bx, by, bx + w, by + 32 * k], radius=10 * k, fill=(*fondo, alfa))
                    dc.text((bx + w / 2, by + 16 * k), etiqueta, font=f_bold,
                            fill=(*(CARBON if principal else txt), alfa), anchor="mm")
                    zonas[f"btn_{i}"] = [bx * conv, by * conv, (bx + w) * conv, (by + 32 * k) * conv]
                    self._botones_fn[f"btn_{i}"] = fn
                    bx += w + 8 * k
            pie = "Ctrl+Alt+T abre · Enter envía · Esc cierra" + (" · Te escucho si decís «Timai»" if self.oido.escuchando else "") if self.atajo_ok else "Enter envía · Esc cierra"
            dc.text(((x0 + 20) * k, (y0 + alto - 22) * k), pie, font=_fuente(int(10 * k)), fill=(*tenue, int(alfa * 0.8)))
            img = Image.alpha_composite(img, capa)
        else:
            self._botones_fn = {}

        final = img.resize((max(1, self._px(lienzo_w)), max(1, self._px(lienzo_h))), Image.BOX)
        self.zonas = zonas  # ya están en píxeles finales (k/2 = escala de pantalla)
        return final

    # personalidades de la carita (misma lógica que ojos.js de la web): ancho, alto, desplazamiento vertical
    ANIMOS = {
        "normal": ((60, 124, 0), (60, 124, 0), 1.0),
        "feliz": ((72, 38, -12), (72, 38, -12), 0.6),
        "sorpresa": ((80, 142, -4), (80, 142, -4), 0.4),
        "guino": ((60, 124, 0), (74, 14, 18), 0.8),
        "curioso": ((52, 98, 8), (68, 136, -6), 1.0),
        "picaro": ((68, 56, 14), (68, 56, 14), 1.2),
        "dormido": ((72, 12, 34), (72, 12, 34), 0.0),
    }
    SORTEO = ("feliz", "sorpresa", "guino", "curioso", "picaro", "dormido", "feliz", "curioso")

    def _carita(self, d, x, y, tam, t):
        """El logo de Timai (cuadrado turquesa, ojos cápsula) con vida: mira, parpadea y cambia de ánimo."""
        import random
        e = self.estado
        ahora = time.time()
        if not hasattr(self, "_ojos"):
            self._ojos = [[60.0, 124.0, 0.0, 0.0, 0.0], [60.0, 124.0, 0.0, 0.0, 0.0]]  # w, h, dy, gx, gy
            self._animo, self._animo_hasta, self._prox_animo = "normal", 0.0, ahora + 6
        # ánimo según lo que pasa, o uno al azar cada tanto
        if self.con_impresora and not e["conectada"] and not self.lo_proximo:
            animo = "dormido"
        elif self.escuchando:
            animo = "sorpresa"
        elif self.pregunta and not self.pregunta.get("programado_para"):
            animo = "feliz"
        else:
            if ahora > self._prox_animo:
                self._animo = random.choice(self.SORTEO)
                self._animo_hasta = ahora + random.uniform(2.5, 5)
                self._prox_animo = ahora + random.uniform(8, 16)
            if self.hover and self._animo == "normal":
                self._animo, self._animo_hasta = "sorpresa", ahora + 1.2
            animo = self._animo if ahora < self._animo_hasta else "normal"
        izq, der, mira = self.ANIMOS[animo]
        fase = ahora - self.parpadeo
        cierre = max(0.08, abs(math.cos(fase / 0.15 * math.pi))) if 0 <= fase < 0.15 and animo != "dormido" else 1.0
        u = tam / 512
        d.rounded_rectangle([x + 10 * u, y + 10 * u, x + 502 * u, y + 502 * u], radius=150 * u, fill=(15, 118, 110, 255))
        d.rounded_rectangle([x + 61 * u, y + 92 * u, x + 451 * u, y + 380 * u], radius=82 * u, fill=(5, 26, 24, 255))
        gx, gy = self.mirada
        for i, (forma, base_x) in enumerate(((izq, 190), (der, 322))):
            o = self._ojos[i]
            o[0] += (forma[0] - o[0]) * 0.25
            o[1] += (forma[1] * cierre - o[1]) * (0.6 if cierre < 1 else 0.25)
            o[2] += (forma[2] - o[2]) * 0.25
            o[3] += (gx * 42 * mira - o[3]) * 0.3
            o[4] += (gy * 30 * mira - o[4]) * 0.3
            w, h = o[0], max(8.0, o[1])
            cx, cy = base_x + o[3], 236 + o[2] + o[4]
            color = (240, 68, 56, 255) if self.escuchando else (94, 234, 212, 255)
            d.rounded_rectangle([x + (cx - w / 2) * u, y + (cy - h / 2) * u, x + (cx + w / 2) * u, y + (cy + h / 2) * u],
                                radius=min(w, h) / 2 * u, fill=color)

    def _textos(self, e):
        invita = self.lo_proximo or ("Decime «Timai»" if self.oido.escuchando else "Pasá el mouse para hablarme")
        if not e["conectada"]:
            return "Timai", invita
        if e["estado"] in ("RUNNING", "PREPARE", "PAUSE"):
            h, m = divmod(e["minutos_restantes"], 60)
            falta = (f"Faltan {h} h {m:02d} min" if h else f"Faltan {m} min") if e["minutos_restantes"] else ""
            return ("En pausa" if e["estado"] == "PAUSE" else "Imprimiendo") + f" · {e['progreso']}%", falta
        return f"Timai · {e['estado_texto']}", invita

    def _linea_estado(self, e):
        if not self.con_impresora or not e["conectada"] and self.lo_proximo:
            return f"Lo próximo: {self.lo_proximo}" if self.lo_proximo else "Probá: «recordame todos los días a las 10 tomar agua»"
        if not e["conectada"]:
            return f"Sin impresora · {e['detalle_conexion']}"
        if e["estado"] in ("RUNNING", "PREPARE", "PAUSE"):
            h, m = divmod(e["minutos_restantes"], 60)
            falta = (f"{h} h {m:02d} min" if h else f"{m} min") if e["minutos_restantes"] else ""
            return f"A1 · {e['estado_texto']} {e['progreso']}%" + (f" · faltan {falta}" if falta else "")
        return f"A1 · {e['estado_texto']} · boquilla {e['boquilla'] or 0:.0f}° · cama {e['cama'] or 0:.0f}°"
