"""Dibujo de Timai (la mascota flotante) con Pillow: bordes suaves, brillo en los ojos y emociones.

Este módulo solo DIBUJA una pose (no sabe nada de ventanas ni de la impresora). La lógica de
comportamiento (mirar el mouse, parpadear, saltar…) está en flotante.py.

    imagen, zonas = dibujar(Pose(...), escala)

`zonas` trae los rectángulos (en píxeles finales) de la mascota y de los botones del globito.
"""

import math
from dataclasses import dataclass, field

from PIL import Image, ImageDraw, ImageFont

ANCHO, ALTO = 360, 300
CX = 292          # centro horizontal de la mascota
PISO = 258        # donde apoyan los pies
SUPER = 2.0       # resolución interna (se achica al final: bordes suaves)

TEAL, TEAL_CLARO, TEAL_OSC = (15, 118, 110), (24, 150, 138), (9, 79, 74)
PANTALLA, OJO = (5, 26, 24), (94, 234, 212)
AMBAR, ROJO, GRIS, VERDE = (251, 191, 36), (240, 68, 56), (148, 163, 184), (71, 205, 137)
BLANCO, TEXTO, BORDE = (255, 255, 255), (20, 32, 43), (203, 213, 225)
ROSA = (251, 113, 133)


@dataclass
class Pose:
    t: float = 0.0
    animo: str = "normal"      # normal, atento, sorpresa, feliz, trabajando, pausa, error, dormido
    mirada: tuple = (0.0, 0.0)  # -1..1
    apertura: float = 1.0       # 0 = ojos cerrados (parpadeo)
    salto: float = 0.0          # px hacia arriba
    aplastar: float = 1.0       # >1 más ancho y bajo
    antena: float = 0.0         # radianes
    brazo: float = 0.0          # 0..1 brazo derecho levantado (saludo)
    boca: float = 0.0           # 0..1 hablando
    progreso: float | None = None
    led: tuple = VERDE
    etiqueta: str | None = None
    globo: dict | None = None   # {"texto", "nivel", "botones": [(etiqueta, valor, principal)], "cerrar": bool}
    chispas: bool = False
    zzz: bool = False
    signo: str | None = None    # "!" o "?" arriba de la cabeza


_fuentes = {}


def _fuente(tam, negrita=False):
    clave = (tam, negrita)
    if clave not in _fuentes:
        nombre = "segoeuib.ttf" if negrita else "segoeui.ttf"
        try:
            _fuentes[clave] = ImageFont.truetype(nombre, tam)
        except OSError:
            _fuentes[clave] = ImageFont.load_default()
    return _fuentes[clave]


def _con_alfa(color, a):
    return (*color[:3], int(a))


def _mezcla(arriba, abajo, a):
    """Color opaco que se ve como `arriba` con opacidad `a` sobre `abajo` (para brillos sobre fondo conocido)."""
    return tuple(int(x * a + y * (1 - a)) for x, y in zip(arriba[:3], abajo[:3]))


def _envolver(texto, fuente, ancho):
    lineas = []
    for parrafo in texto.split("\n"):
        actual = ""
        for palabra in parrafo.split(" "):
            prueba = (actual + " " + palabra).strip()
            if fuente.getlength(prueba) <= ancho or not actual:
                actual = prueba
            else:
                lineas.append(actual)
                actual = palabra
        lineas.append(actual)
    return lineas


def dibujar(p: Pose, escala: float = 1.0):
    k = max(SUPER, escala * 1.25)
    conv = escala / k          # de píxeles internos a píxeles finales
    W, H = int(ANCHO * k), int(ALTO * k)
    imagen = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(imagen)
    dt_ = d  # lo traslúcido se dibuja primero, sobre fondo vacío: no hace falta otra capa

    def s(v):
        return v * k

    # ---------------------------------------------------------------- cuerpo (con aplastamiento)
    a = max(0.8, min(1.25, p.aplastar))
    cuerpo_w, cuerpo_h = 96 * a, 92 / a
    abajo = PISO - 10 - p.salto
    arriba = abajo - cuerpo_h

    def P(x, y):
        """Punto relativo al centro-arriba del cuerpo (x en -48..48, y en 0..92), ya escalado."""
        return s(CX + x * a), s(arriba + y / a)

    # sombra en el piso (se achica cuando salta)
    sombra = max(0.45, 1 - p.salto / 60)
    dt_.ellipse((s(CX - 46 * sombra), s(PISO + 1), s(CX + 46 * sombra), s(PISO + 11)), fill=(0, 0, 0, int(70 * sombra)))

    # antena (se bambolea) con luz de estado en la punta
    raiz = P(0, 2)
    largo = s(22)
    punta = (raiz[0] + math.sin(p.antena) * largo, raiz[1] - math.cos(p.antena) * largo)
    r_led = s(7)
    dt_.ellipse((punta[0] - r_led * 2, punta[1] - r_led * 2, punta[0] + r_led * 2, punta[1] + r_led * 2),
                fill=_con_alfa(p.led, 70))  # resplandor (va primero: es traslúcido)
    d.line((raiz, punta), fill=GRIS, width=int(s(4)))
    d.ellipse((punta[0] - r_led, punta[1] - r_led, punta[0] + r_led, punta[1] + r_led), fill=p.led,
              outline=TEAL_OSC, width=int(s(1.5)))

    # brazos (cápsulas a los costados)
    def brazo(lado, angulo):
        hombro = P(lado * 47, 46)
        largo_b = s(20)
        mano = (hombro[0] + math.sin(angulo) * largo_b * lado, hombro[1] + math.cos(angulo) * largo_b)
        d.line((hombro, mano), fill=TEAL_OSC, width=int(s(11)))
        for c in (hombro, mano):
            d.ellipse((c[0] - s(5.5), c[1] - s(5.5), c[0] + s(5.5), c[1] + s(5.5)), fill=TEAL_OSC)
    vaiven = math.sin(p.t * 2.2) * 0.08
    brazo(-1, 0.25 + vaiven)
    saludo = p.brazo * (2.4 + math.sin(p.t * 14) * 0.35)
    brazo(1, 0.25 - vaiven + saludo)

    # pies
    for lado in (-1, 1):
        x0 = CX + lado * 24
        d.rounded_rectangle((s(x0 - 11), s(abajo - 2), s(x0 + 11), s(abajo + 10)), radius=s(5), fill=TEAL_OSC)

    # cuerpo
    cx0, cy0 = P(-48, 0)
    cx1, cy1 = P(48, 92)
    d.rounded_rectangle((cx0, cy0, cx1, cy1), radius=s(30), fill=TEAL, outline=TEAL_OSC, width=int(s(3)))
    # brillo de arriba (volumen)
    d.rounded_rectangle((cx0 + s(10), cy0 + s(5), cx1 - s(10), cy0 + s(22)), radius=s(10), fill=_mezcla(BLANCO, TEAL, 0.11))

    # pantalla (cara)
    px0, py0 = P(-36, 13)
    px1, py1 = P(36, 64)
    d.rounded_rectangle((px0, py0, px1, py1), radius=s(16), fill=PANTALLA)
    d.ellipse((px0 + s(6), py0 + s(3), px0 + s(34), py0 + s(13)), fill=_mezcla(BLANCO, PANTALLA, 0.07))

    # barra de progreso en la panza
    bx0, by0 = P(-30, 72)
    bx1, by1 = P(30, 82)
    d.rounded_rectangle((bx0, by0, bx1, by1), radius=s(5), fill=TEAL_OSC)
    if p.progreso is not None and p.progreso > 0:
        relleno = bx0 + (bx1 - bx0) * max(0.08, min(1, p.progreso / 100))
        d.rounded_rectangle((bx0, by0, relleno, by1), radius=s(5), fill=AMBAR)

    # ---------------------------------------------------------------- cara
    _cara(d, dt_, p, P, s)

    # mejillas (dibujadas encima de la pantalla)
    if p.animo in ("feliz", "atento"):
        for lado in (-1, 1):
            mx, my = P(lado * 27, 52)
            d.ellipse((mx - s(6), my - s(3.5), mx + s(6), my + s(3.5)), fill=_mezcla(ROSA, PANTALLA, 0.45))

    # zzz / chispas / signo
    if p.zzz:
        for i in range(3):
            fase = (p.t * 0.45 + i / 3) % 1
            tam = int(s(9 + 9 * fase))
            x, y = s(CX + 30 + fase * 34), s(arriba - 8 - fase * 46)
            dt_.text((x, y), "z", font=_fuente(tam, True), fill=_con_alfa((90, 110, 125), 255 * (1 - fase * 0.6)))
    if p.chispas:
        for i in range(6):
            ang = p.t * 1.6 + i * math.tau / 6
            rad = 62 + math.sin(p.t * 3 + i) * 6
            x, y = CX + math.cos(ang) * rad, arriba + 40 + math.sin(ang) * rad * 0.7
            tam = 4 + 2.5 * (1 + math.sin(p.t * 6 + i * 2))
            _estrella(d, s(x), s(y), s(tam), AMBAR if i % 2 else OJO)
    if p.signo:
        d.text((s(CX + 34), s(arriba - 34)), p.signo, font=_fuente(int(s(26)), True), fill=AMBAR)

    _brillos(d, p, P, s)

    zonas = {"mascota": (s(CX - 58) * conv, s(arriba - 40) * conv, s(CX + 58) * conv, s(PISO + 40) * conv)}
    if p.etiqueta:
        _pastilla(imagen, p.etiqueta, s(CX), s(PISO + 24), s)
    if p.globo:
        zonas.update(_globo(imagen, p.globo, s, conv, s(arriba + 44)))

    final = imagen.resize((int(ANCHO * escala), int(ALTO * escala)), Image.BOX)
    return final, zonas


def _cara(d, dt_, p, P, s):
    gx, gy = p.mirada
    grande = 1.18 if p.animo in ("atento", "sorpresa") else 1.0
    for lado in (-1, 1):
        ex, ey = P(lado * 16 + gx * 7, 36 + gy * 6)
        w, h = s(7.5 * grande), s(10.5 * grande) * max(0.12, p.apertura)
        if p.animo == "feliz":
            d.arc((ex - s(9), ey - s(5), ex + s(9), ey + s(11)), 200, 340, fill=OJO, width=int(s(4)))
            continue
        if p.animo == "dormido" or p.apertura < 0.15:
            d.arc((ex - s(8), ey - s(8), ex + s(8), ey + s(4)), 20, 160, fill=OJO, width=int(s(3)))
            continue
        # brillo alrededor del ojo
        d.ellipse((ex - w - s(4), ey - h - s(4), ex + w + s(4), ey + h + s(4)), fill=_mezcla(OJO, PANTALLA, 0.22))
        d.ellipse((ex - w, ey - h, ex + w, ey + h), fill=OJO)
        # párpados según la emoción (se pintan del color de la pantalla)
        if p.animo == "pausa":
            d.rectangle((ex - w - s(1), ey - h - s(1), ex + w + s(1), ey - h * 0.1), fill=PANTALLA)
        elif p.animo == "trabajando":
            d.rectangle((ex - w - s(1), ey - h - s(1), ex + w + s(1), ey - h * 0.55), fill=PANTALLA)
        elif p.animo == "error":
            interior = -lado  # párpado caído hacia afuera: cara triste
            d.polygon([(ex - w - s(2), ey - h - s(2) + (s(8) if interior < 0 else 0)),
                       (ex + w + s(2), ey - h - s(2) + (s(8) if interior > 0 else 0)),
                       (ex + w + s(2), ey - h - s(4)), (ex - w - s(2), ey - h - s(4))], fill=PANTALLA)
            d.polygon([(ex - w - s(2), ey - h - s(2)), (ex + w + s(2), ey - h - s(2)),
                       (ex + w + s(2), ey - h + (s(9) if lado > 0 else s(2))),
                       (ex - w - s(2), ey - h + (s(2) if lado > 0 else s(9)))], fill=PANTALLA)

    # boca
    mx, my = P(gx * 3, 55)
    if p.boca > 0.05:
        alto = s(2 + 6 * p.boca)
        d.ellipse((mx - s(6), my - alto / 2, mx + s(6), my + alto / 2), fill=OJO)
    elif p.animo == "feliz":
        d.chord((mx - s(9), my - s(7), mx + s(9), my + s(6)), 0, 180, fill=OJO)
    elif p.animo == "sorpresa":
        d.ellipse((mx - s(4), my - s(4), mx + s(4), my + s(4)), outline=OJO, width=int(s(2.5)))
    elif p.animo == "error":
        d.arc((mx - s(8), my - s(1), mx + s(8), my + s(9)), 200, 340, fill=OJO, width=int(s(2.5)))
    elif p.animo in ("pausa", "dormido"):
        d.line((mx - s(5), my, mx + s(5), my), fill=OJO, width=int(s(2.5)))
    else:
        d.arc((mx - s(8), my - s(7), mx + s(8), my + s(3)), 30, 150, fill=OJO, width=int(s(2.5)))


def _brillos(d, p, P, s):
    if p.animo not in ("feliz", "dormido") and p.apertura > 0.5:
        gx, gy = p.mirada
        for lado in (-1, 1):
            ex, ey = P(lado * 16 + gx * 7, 36 + gy * 6)
            hx, hy = ex - s(2.5) + s(gx * 1.5), ey - s(5)
            d.ellipse((hx - s(2.3), hy - s(2.3), hx + s(2.3), hy + s(2.3)), fill=_mezcla(BLANCO, OJO, 0.82))


def _estrella(d, x, y, r, color):
    pts = []
    for i in range(8):
        ang = i * math.pi / 4
        rr = r if i % 2 == 0 else r * 0.35
        pts.append((x + math.cos(ang) * rr, y + math.sin(ang) * rr))
    d.polygon(pts, fill=color)


def _pastilla(imagen, texto, cx, cy, s):
    d = ImageDraw.Draw(imagen)
    f = _fuente(int(s(12)), True)
    ancho = f.getlength(texto)
    x0, x1 = cx - ancho / 2 - s(10), cx + ancho / 2 + s(10)
    d.rounded_rectangle((x0, cy - s(11), x1, cy + s(11)), radius=s(11), fill=BLANCO, outline=BORDE, width=int(s(1)))
    d.text((cx, cy), texto, font=f, fill=TEXTO, anchor="mm")


def _globo(imagen, g, s, conv, cabeza_y):
    d = ImageDraw.Draw(imagen)
    color = {"ok": TEAL, "alerta": (181, 71, 8), "error": ROJO}.get(g.get("nivel"), BORDE)
    f = _fuente(int(s(13)))
    fb = _fuente(int(s(13)), True)
    x, ancho = s(6), s(214)
    lineas = _envolver(g.get("texto", ""), f, ancho - s(28))[:9]
    alto_linea = s(18)
    alto = s(14) + alto_linea * len(lineas) + s(10)
    botones = g.get("botones") or []
    if botones:
        alto += s(38)
    # el globito termina a la altura de la cara (si entra) y la colita apunta a la cabeza
    y = max(s(6), cabeza_y - alto)
    bx1 = x + ancho
    cola_y = y + alto - s(18)
    punta = (bx1 + s(20), cola_y + s(14))
    d.polygon([(bx1 - s(6), cola_y - s(10)), punta, (bx1 - s(6), cola_y + s(6))], fill=BLANCO, outline=color,
              width=int(s(2)))
    d.rounded_rectangle((x, y, bx1, y + alto), radius=s(16), fill=BLANCO, outline=color, width=int(s(2)))
    d.polygon([(bx1 - s(8), cola_y - s(8)), (bx1 + s(1), cola_y), (bx1 - s(8), cola_y + s(4))], fill=BLANCO)
    ty = y + s(12)
    for linea in lineas:
        d.text((x + s(14), ty), linea, font=f, fill=TEXTO)
        ty += alto_linea
    zonas = {}
    if botones:
        bx = x + s(14)
        by = ty + s(8)
        for etiqueta, valor, principal in botones:
            w = fb.getlength(etiqueta) + s(22)
            d.rounded_rectangle((bx, by, bx + w, by + s(28)), radius=s(9),
                                fill=TEAL if principal else (238, 242, 246), outline=TEAL if principal else BORDE)
            d.text((bx + w / 2, by + s(14)), etiqueta, font=fb, fill=BLANCO if principal else TEXTO, anchor="mm")
            zonas[f"btn_{valor}"] = (bx * conv, by * conv, (bx + w) * conv, (by + s(28)) * conv)
            bx += w + s(8)
    if g.get("cerrar"):
        cx, cy = bx1 - s(14), y + s(13)
        d.text((cx, cy), "×", font=_fuente(int(s(16)), True), fill=GRIS, anchor="mm")
        zonas["cerrar"] = ((cx - s(10)) * conv, (cy - s(10)) * conv, (cx + s(10)) * conv, (cy + s(10)) * conv)
    zonas["globo"] = (x * conv, y * conv, bx1 * conv, (y + alto) * conv)
    return zonas
