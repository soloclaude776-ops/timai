"""Logo de Timai Print: carita simple. Cuadrado turquesa, pantalla oscura y dos ojos tipo cápsula.

    python -m timai_print.logo   → regenera el SVG, los PNG del celular y el .ico de la PC

Medidas en un lienzo de 512.
"""

from pathlib import Path

from PIL import Image, ImageDraw

CUERPO, PANTALLA, OJO = (15, 118, 110), (5, 26, 24), (94, 234, 212)
OJOS_X, OJO_Y, OJO_MEDIO_ANCHO, OJO_MEDIO_ALTO = (190, 322), 236, 30, 62

SVG = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">
  <rect x="10" y="10" width="492" height="492" rx="150" fill="#0f766e"/>
  <rect x="61" y="92" width="390" height="288" rx="82" fill="#051a18"/>
  <rect x="{OJOS_X[0] - OJO_MEDIO_ANCHO}" y="{OJO_Y - OJO_MEDIO_ALTO}" width="{OJO_MEDIO_ANCHO * 2}" height="{OJO_MEDIO_ALTO * 2}" rx="{OJO_MEDIO_ANCHO}" fill="#5eead4"/>
  <rect x="{OJOS_X[1] - OJO_MEDIO_ANCHO}" y="{OJO_Y - OJO_MEDIO_ALTO}" width="{OJO_MEDIO_ANCHO * 2}" height="{OJO_MEDIO_ALTO * 2}" rx="{OJO_MEDIO_ANCHO}" fill="#5eead4"/>
</svg>
"""


def dibujar(tam=512, maskable=False):
    """Logo en RGBA. `maskable`: fondo a sangre y carita más chica (zona segura de Android)."""
    k = 4
    S = tam * k
    esc = 0.78 if maskable else 1.0
    u = S / 512 * esc
    off = S * (1 - esc) / 2

    def caja(x0, y0, x1, y1):
        return [off + x0 * u, off + y0 * u, off + x1 * u, off + y1 * u]

    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if maskable:
        d.rectangle([0, 0, S, S], fill=CUERPO)
    d.rounded_rectangle(caja(10, 10, 502, 502), radius=150 * u, fill=CUERPO)
    d.rounded_rectangle(caja(61, 92, 451, 380), radius=82 * u, fill=PANTALLA)
    for x in OJOS_X:
        d.rounded_rectangle(caja(x - OJO_MEDIO_ANCHO, OJO_Y - OJO_MEDIO_ALTO, x + OJO_MEDIO_ANCHO,
                                 OJO_Y + OJO_MEDIO_ALTO), radius=OJO_MEDIO_ANCHO * u, fill=OJO)
    return img.resize((tam, tam), Image.LANCZOS)


def generar(raiz: Path):
    web = raiz / "escritorio" / "timai_print" / "web"
    pwa = raiz / "relay" / "static"
    sitio = raiz / "web"
    for carpeta in (web, pwa, sitio):
        (carpeta / "icono.svg").write_text(SVG, encoding="utf-8")
    for t in (180, 192, 512):
        dibujar(t).save(pwa / f"icono-{t}.png", optimize=True)
    dibujar(512, maskable=True).save(pwa / "icono-maskable-512.png", optimize=True)
    tams = [16, 24, 32, 48, 64, 128, 256]
    dibujar(256).save(web / "icono.ico", sizes=[(t, t) for t in tams])
    return [web / "icono.svg", web / "icono.ico", pwa / "icono-192.png", sitio / "icono.svg"]


if __name__ == "__main__":
    for f in generar(Path(__file__).resolve().parents[2]):
        print("ok", f)
