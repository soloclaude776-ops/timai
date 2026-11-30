"""Logo de Timai Print: la carita de Timai en un cuadrado suave con degradado turquesa.

    python -m timai_print.logo   → regenera el SVG, los PNG del celular y el .ico de la PC

El mismo dibujo existe en SVG (para la web) y en Pillow (para PNG/ICO con bordes suaves).
"""

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

# Paleta suave
ARRIBA = (110, 231, 214)     # turquesa claro
ABAJO = (13, 128, 118)       # turquesa profundo
PANTALLA = (6, 43, 40)
OJO = (178, 245, 234)
SONRISA = (94, 234, 212)
MEJILLA = (253, 164, 175)
LUZ = (252, 211, 77)

SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">
  <defs>
    <linearGradient id="fondo" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#6ee7d6"/>
      <stop offset="1" stop-color="#0d8076"/>
    </linearGradient>
    <linearGradient id="pantalla" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#0a3a36"/>
      <stop offset="1" stop-color="#062b28"/>
    </linearGradient>
    <radialGradient id="brillo" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0" stop-color="#5eead4" stop-opacity="0.55"/>
      <stop offset="1" stop-color="#5eead4" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <rect width="512" height="512" rx="128" fill="url(#fondo)"/>
  <ellipse cx="200" cy="96" rx="170" ry="54" fill="#ffffff" opacity="0.16"/>
  <rect x="92" y="148" width="328" height="220" rx="86" fill="url(#pantalla)"/>
  <circle cx="204" cy="246" r="62" fill="url(#brillo)"/>
  <circle cx="308" cy="246" r="62" fill="url(#brillo)"/>
  <ellipse cx="204" cy="246" rx="30" ry="42" fill="#b2f5ea"/>
  <ellipse cx="308" cy="246" rx="30" ry="42" fill="#b2f5ea"/>
  <circle cx="194" cy="230" r="10" fill="#ffffff" opacity="0.9"/>
  <circle cx="298" cy="230" r="10" fill="#ffffff" opacity="0.9"/>
  <ellipse cx="150" cy="318" rx="24" ry="13" fill="#fda4af" opacity="0.55"/>
  <ellipse cx="362" cy="318" rx="24" ry="13" fill="#fda4af" opacity="0.55"/>
  <path d="M226 318 Q256 342 286 318" fill="none" stroke="#5eead4" stroke-width="14" stroke-linecap="round"/>
  <circle cx="408" cy="104" r="30" fill="#fcd34d" opacity="0.35"/>
  <circle cx="408" cy="104" r="20" fill="#fcd34d"/>
</svg>
"""


def _degradado(tam, c1, c2):
    """Degradado diagonal (arriba-izquierda → abajo-derecha)."""
    lineal = Image.linear_gradient("L").resize((tam, tam))
    diag = Image.new("L", (tam, tam))
    # mezcla de horizontal y vertical = diagonal
    diag = Image.blend(lineal, lineal.rotate(90, expand=False).transpose(Image.FLIP_LEFT_RIGHT), 0.5)
    return Image.composite(Image.new("RGB", (tam, tam), c2), Image.new("RGB", (tam, tam), c1), diag)


def dibujar(tam=512, maskable=False):
    """Logo en RGBA. `maskable`: fondo a sangre y carita más chica (zona segura de Android)."""
    k = 4
    S = tam * k
    u = S / 512  # unidades del diseño (viewBox 512)

    def r(*v):
        return [x * u for x in v]

    capa = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    fondo = _degradado(S, ARRIBA, ABAJO).convert("RGBA")
    mascara = Image.new("L", (S, S), 0)
    md = ImageDraw.Draw(mascara)
    if maskable:
        md.rectangle([0, 0, S, S], fill=255)
    else:
        md.rounded_rectangle(r(0, 0, 512, 512), radius=128 * u, fill=255)
    capa.paste(fondo, (0, 0), mascara)

    cara = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(cara)
    # brillo de arriba
    brillo = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(brillo).ellipse(r(30, 42, 370, 150), fill=(255, 255, 255, 41))
    cara = Image.alpha_composite(cara, brillo)
    d = ImageDraw.Draw(cara)
    # pantalla
    d.rounded_rectangle(r(92, 148, 420, 368), radius=86 * u, fill=(*PANTALLA, 255))
    # resplandor de ojos (difuso)
    resplandor = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    rd = ImageDraw.Draw(resplandor)
    for cx in (204, 308):
        rd.ellipse(r(cx - 50, 196, cx + 50, 296), fill=(94, 234, 212, 120))
    resplandor = resplandor.filter(ImageFilter.GaussianBlur(18 * u))
    cara = Image.alpha_composite(cara, resplandor)
    d = ImageDraw.Draw(cara)
    for cx in (204, 308):
        d.ellipse(r(cx - 30, 204, cx + 30, 288), fill=(*OJO, 255))
        d.ellipse(r(cx - 20, 220, cx, 240), fill=(255, 255, 255, 230))
    # mejillas
    mejillas = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    mj = ImageDraw.Draw(mejillas)
    for cx in (150, 362):
        mj.ellipse(r(cx - 24, 305, cx + 24, 331), fill=(*MEJILLA, 140))
    cara = Image.alpha_composite(cara, mejillas.filter(ImageFilter.GaussianBlur(2 * u)))
    d = ImageDraw.Draw(cara)
    # sonrisa (curva suave con puntas redondeadas)
    puntos = []
    for i in range(41):
        t = i / 40
        x = (1 - t) ** 2 * 226 + 2 * (1 - t) * t * 256 + t ** 2 * 286
        y = (1 - t) ** 2 * 318 + 2 * (1 - t) * t * 342 + t ** 2 * 318
        puntos.append((x * u, y * u))
    d.line(puntos, fill=(*SONRISA, 255), width=int(14 * u), joint="curve")
    for x, y in (puntos[0], puntos[-1]):
        d.ellipse([x - 7 * u, y - 7 * u, x + 7 * u, y + 7 * u], fill=(*SONRISA, 255))
    # lucecita
    luz = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(luz).ellipse(r(378, 74, 438, 134), fill=(*LUZ, 90))
    cara = Image.alpha_composite(cara, luz.filter(ImageFilter.GaussianBlur(4 * u)))
    ImageDraw.Draw(cara).ellipse(r(388, 84, 428, 124), fill=(*LUZ, 255))

    if maskable:  # achicar la carita a la zona segura (80 %) y centrarla
        escala = 0.74
        chica = cara.resize((int(S * escala), int(S * escala)), Image.LANCZOS)
        cara = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        off = int(S * (1 - escala) / 2)
        cara.paste(chica, (off, off), chica)
    else:
        recorte = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        recorte.paste(cara, (0, 0), mascara)
        cara = recorte
    capa = Image.alpha_composite(capa, cara)
    return capa.resize((tam, tam), Image.LANCZOS)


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
