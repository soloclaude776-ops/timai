"""Dibuja las historias (1080×1920) y las tapas para las destacadas de Instagram.

    ..\\escritorio\\.venv\\Scripts\\python.exe armar_historias.py

Salen en marketing/historias/<destacada>/. Usa el mismo dibujo que armar_redes.py. Instagram solo deja subirlas desde el celular.
"""

import sys

from PIL import Image, ImageDraw

from armar_redes import ACENTO, CREMA, FONDO, LOGO, RAIZ, W, _titulo, dibujar

ALTO = 1920
DESTACADAS = {
    "1-Que es": ("carita", [
        ("charla", "Hecho en Uruguay", "Un agente de IA", "que habla como vos.", [("yo", "Che, ¿qué sos?"), ("timai", "Soy Timai. Charlo, programo, diseño y te recuerdo las cosas.")]),
        ("puntos", "Qué hace", "No solo contesta:", "también hace.", ["Te avisa a la hora que le digas.", "Arma páginas y programas.", "Diseña afiches.", "Busca en internet a la vista."])]),
    "2-Descargar": ("flecha", [
        ("puntos", "Para Windows", "Bajarlo es", "fácil y gratis.", ["Entrá a timaitec.com/desktop", "Tocá Descargar.", "Abrí el archivo e instalalo.", "Saludalo."])]),
    "3-Programar": ("codigo", [
        ("foto", "Código", "Pedís una página", "y la ves andando.", ("app-pagina.webp", "Hecha con un pedido, en Timai Desktop")),
        ("codigo", "Para arrancar", "Tu primer", "programa.", ["let nombre = \"Ana\";", "", "console.log(\"Hola, \" + nombre);", "", "// Hola, Ana"])]),
    "4-Diseno": ("formas", [
        ("foto", "Diseño", "Nueve afiches", "para elegir.", ("app-diseno.webp", "Diseño, en Timai Desktop")),
        ("foto", "Diseño", "Y lo terminás", "a tu gusto.", ("app-editor.webp", "El editor de Diseño"))]),
}


def tapa(icono):
    """La destacada muestra un círculo del medio: el dibujo va chico y centrado."""
    im = Image.new("RGB", (W, ALTO), FONDO)
    d, x, y = ImageDraw.Draw(im), W // 2, ALTO // 2
    if icono == "carita":
        logo = Image.open(LOGO).convert("RGBA").resize((460, 460), Image.LANCZOS)
        im.paste(logo, (x - 230, y - 230), logo)
    elif icono == "flecha":
        d.line((x, y - 170, x, y + 70), fill=ACENTO, width=52)
        d.polygon([(x - 130, y + 10), (x + 130, y + 10), (x, y + 140)], fill=ACENTO)
        d.rounded_rectangle((x - 180, y + 170, x + 180, y + 218), 24, fill=CREMA)
    elif icono == "codigo":
        d.text((x, y), "</>", font=_titulo(300), fill=ACENTO, anchor="mm")
    else:
        d.rounded_rectangle((x - 200, y - 190, x + 60, y + 70), 40, fill=ACENTO)
        d.ellipse((x - 60, y - 50, x + 200, y + 210), fill=CREMA, outline=FONDO, width=18)
    return im


def main():
    for nombre, (icono, historias) in DESTACADAS.items():
        carpeta = RAIZ / "marketing" / "historias" / nombre
        carpeta.mkdir(parents=True, exist_ok=True)
        for n, h in enumerate(historias, 1):
            im = Image.new("RGB", (W, ALTO), FONDO)
            im.paste(dibujar(*h), (0, 285))   # arriba y abajo quedan libres: Instagram pone sus botones ahí
            im.save(carpeta / f"historia-{n}.jpg", quality=92)
        tapa(icono).save(carpeta / "tapa.jpg", quality=92)
    print("listo")


if __name__ == "__main__":
    sys.exit(main())
