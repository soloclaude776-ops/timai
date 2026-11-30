"""Logo de Timai Print: la carita de Timai (la misma de la paleta del escritorio), con los ojos
abiertos mirando de costado, sonrisa pícara y su lucecita turquesa.

    python -m timai_print.logo   → regenera el SVG, los PNG del celular y el .ico de la PC

Medidas en un lienzo de 512 (proporciones de la carita de paleta.py).
"""

from pathlib import Path

from PIL import Image, ImageDraw

CUERPO, BORDE, PANTALLA = (15, 118, 110), (9, 79, 74), (5, 26, 24)
OJO, ARO, BRILLO = (94, 234, 212), (20, 72, 66), (230, 255, 250)
LUZ, HALO = (45, 212, 191), (21, 101, 93)

MIRADA = (20, -12)        # ojos mirando arriba a la derecha (personalidad)
OJOS_X = (169, 343)
OJOS_Y = 220
OJO_RX, OJO_RY = 40, 60

SVG = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">
  <rect x="10" y="10" width="492" height="492" rx="150" fill="#0f766e" stroke="#094f4a" stroke-width="20"/>
  <rect x="61" y="82" width="390" height="276" rx="82" fill="#051a18"/>
  <ellipse cx="{OJOS_X[0] + MIRADA[0]}" cy="{OJOS_Y + MIRADA[1]}" rx="{OJO_RX + 15}" ry="{OJO_RY + 15}" fill="#144842"/>
  <ellipse cx="{OJOS_X[1] + MIRADA[0]}" cy="{OJOS_Y + MIRADA[1]}" rx="{OJO_RX + 15}" ry="{OJO_RY + 15}" fill="#144842"/>
  <ellipse cx="{OJOS_X[0] + MIRADA[0]}" cy="{OJOS_Y + MIRADA[1]}" rx="{OJO_RX}" ry="{OJO_RY}" fill="#5eead4"/>
  <ellipse cx="{OJOS_X[1] + MIRADA[0]}" cy="{OJOS_Y + MIRADA[1]}" rx="{OJO_RX}" ry="{OJO_RY}" fill="#5eead4"/>
  <ellipse cx="{OJOS_X[0] + MIRADA[0] - 13}" cy="{OJOS_Y + MIRADA[1] - 22}" rx="12" ry="15" fill="#e6fffa"/>
  <ellipse cx="{OJOS_X[1] + MIRADA[0] - 13}" cy="{OJOS_Y + MIRADA[1] - 22}" rx="12" ry="15" fill="#e6fffa"/>
  <path d="M214 302 Q262 336 306 296" fill="none" stroke="#5eead4" stroke-width="18" stroke-linecap="round"/>
  <circle cx="440" cy="61" r="62" fill="#15655d"/>
  <circle cx="440" cy="61" r="38" fill="#2dd4bf"/>
</svg>
"""


def dibujar(tam=512, maskable=False):
    """Logo en RGBA. `maskable`: fondo a sangre y carita más chica (zona segura de Android)."""
    k = 4
    S = tam * k
    esc = 0.78 if maskable else 1.0
    u = S / 512 * esc
    off = S * (1 - esc) / 2

    def p(x, y):
        return off + x * u, off + y * u

    def caja(x0, y0, x1, y1):
        return [*p(x0, y0), *p(x1, y1)]

    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if maskable:
        d.rectangle([0, 0, S, S], fill=CUERPO)
    # cuerpo y pantalla
    d.rounded_rectangle(caja(10, 10, 502, 502), radius=150 * u, fill=CUERPO, outline=BORDE, width=int(20 * u))
    d.rounded_rectangle(caja(61, 82, 451, 358), radius=82 * u, fill=PANTALLA)
    # ojos abiertos con aro, mirando de costado
    for ox in OJOS_X:
        cx, cy = ox + MIRADA[0], OJOS_Y + MIRADA[1]
        d.ellipse(caja(cx - OJO_RX - 15, cy - OJO_RY - 15, cx + OJO_RX + 15, cy + OJO_RY + 15), fill=ARO)
        d.ellipse(caja(cx - OJO_RX, cy - OJO_RY, cx + OJO_RX, cy + OJO_RY), fill=OJO)
        d.ellipse(caja(cx - 25, cy - 37, cx - 1, cy - 7), fill=BRILLO)
    # sonrisa pícara (un poco torcida)
    pts = []
    for i in range(41):
        t = i / 40
        x = (1 - t) ** 2 * 214 + 2 * (1 - t) * t * 262 + t ** 2 * 306
        y = (1 - t) ** 2 * 302 + 2 * (1 - t) * t * 336 + t ** 2 * 296
        pts.append(p(x, y))
    w = 18 * u
    d.line(pts, fill=OJO, width=int(w), joint="curve")
    for x, y in (pts[0], pts[-1]):
        d.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=OJO)
    # lucecita de estado
    d.ellipse(caja(378, -1, 502, 123), fill=HALO)
    d.ellipse(caja(402, 23, 478, 99), fill=LUZ)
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
