"""Logo de Timai Print: una «t» redondeada clara sobre fondo carbón, con un punto turquesa.

    python -m timai_print.logo   → regenera el SVG, los PNG del celular y el .ico de la PC

El mismo dibujo existe en SVG (para la web) y en Pillow (para PNG/ICO con bordes suaves).
Medidas en unidades de un lienzo de 512.
"""

from pathlib import Path

from PIL import Image, ImageDraw

CARBON = (28, 31, 34)
CREMA = (244, 243, 239)
ACENTO = (45, 212, 191)

GROSOR = 54
TALLO_X, TALLO_ARRIBA, TALLO_ABAJO = 230, 112, 312
CURVA_R = 70                       # gancho de abajo: cuarto de círculo con centro (TALLO_X + R, TALLO_ABAJO)
BARRA_Y, BARRA_X0, BARRA_X1 = 196, 158, 326
PUNTO = (372, 382, 28)             # x, y, radio

SVG = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">
  <rect width="512" height="512" rx="128" fill="#1c1f22"/>
  <g fill="none" stroke="#f4f3ef" stroke-width="{GROSOR}" stroke-linecap="round">
    <path d="M{TALLO_X} {TALLO_ARRIBA} V{TALLO_ABAJO} A{CURVA_R} {CURVA_R} 0 0 0 {TALLO_X + CURVA_R} {TALLO_ABAJO + CURVA_R}"/>
    <path d="M{BARRA_X0} {BARRA_Y} H{BARRA_X1}"/>
  </g>
  <circle cx="{PUNTO[0]}" cy="{PUNTO[1]}" r="{PUNTO[2]}" fill="#2dd4bf"/>
</svg>
"""


def dibujar(tam=512, maskable=False):
    """Logo en RGBA. `maskable`: fondo a sangre y letra más chica (zona segura de Android)."""
    k = 4
    S = tam * k
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if maskable:
        d.rectangle([0, 0, S, S], fill=CARBON)
    else:
        d.rounded_rectangle([0, 0, S, S], radius=S * 0.25, fill=CARBON)

    esc = 0.8 if maskable else 1.0
    u = S / 512 * esc
    off = S * (1 - esc) / 2

    def p(x, y):
        return (off + x * u, off + y * u)

    w = GROSOR * u
    media = w / 2

    def punta(x, y):
        cx, cy = p(x, y)
        d.ellipse([cx - media, cy - media, cx + media, cy + media], fill=CREMA)

    # tallo
    d.line([p(TALLO_X, TALLO_ARRIBA), p(TALLO_X, TALLO_ABAJO)], fill=CREMA, width=int(w))
    punta(TALLO_X, TALLO_ARRIBA)
    # gancho: anillo de un cuarto (se dibuja como corona para que quede parejo)
    cx, cy = p(TALLO_X + CURVA_R, TALLO_ABAJO)
    r_ext, r_int = CURVA_R * u + media, CURVA_R * u - media
    corona = Image.new("L", (S, S), 0)
    cd = ImageDraw.Draw(corona)
    cd.pieslice([cx - r_ext, cy - r_ext, cx + r_ext, cy + r_ext], 90, 180, fill=255)
    cd.ellipse([cx - r_int, cy - r_int, cx + r_int, cy + r_int], fill=0)
    img.paste(Image.new("RGBA", (S, S), CREMA), (0, 0), corona)
    punta(TALLO_X + CURVA_R, TALLO_ABAJO + CURVA_R)
    # barra
    d.line([p(BARRA_X0, BARRA_Y), p(BARRA_X1, BARRA_Y)], fill=CREMA, width=int(w))
    punta(BARRA_X0, BARRA_Y)
    punta(BARRA_X1, BARRA_Y)
    # punto
    px, py = p(PUNTO[0], PUNTO[1])
    r = PUNTO[2] * u
    d.ellipse([px - r, py - r, px + r, py + r], fill=ACENTO)
    return img.resize((tam, tam), Image.LANCZOS)


def generar(raiz: Path):
    web = raiz / "escritorio" / "timai_print" / "web"
    pwa = raiz / "relay" / "static"
    for carpeta in (web, pwa):
        (carpeta / "icono.svg").write_text(SVG, encoding="utf-8")
    for t in (180, 192, 512):
        dibujar(t).save(pwa / f"icono-{t}.png", optimize=True)
    dibujar(512, maskable=True).save(pwa / "icono-maskable-512.png", optimize=True)
    tams = [16, 24, 32, 48, 64, 128, 256]
    dibujar(256).save(web / "icono.ico", sizes=[(t, t) for t in tams])
    return [web / "icono.svg", web / "icono.ico", pwa / "icono-192.png", pwa / "icono-512.png",
            pwa / "icono-maskable-512.png"]


if __name__ == "__main__":
    for f in generar(Path(__file__).resolve().parents[2]):
        print("ok", f)
