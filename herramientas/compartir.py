"""El celular usa el mismo chat que la PC: este programa copia al servidor los archivos que comparten.

El original es siempre el de la app de escritorio. Hay que correrlo después de tocar cualquiera de estos archivos:

    escritorio\\.venv\\Scripts\\python.exe herramientas\\compartir.py             copia
    escritorio\\.venv\\Scripts\\python.exe herramientas\\compartir.py --revisar   solo avisa si quedó algo distinto

También pone un sello en los «?v=» de las dos páginas, para que nadie se quede con un archivo viejo en la memoria.
"""

import hashlib
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PC, SERVIDOR = RAIZ / "escritorio" / "timai_print", RAIZ / "relay"
WEB = ["mate.js", "base.js", "entrada.js", "visual.js", "visual.css", "exportar.js", "correr.js", "hablada.js", "revisar.js", "botones.js", "panel.js", "partes.js", "charla.js", "inicio.js", "tareas.js", "fotos.js", "curriculum.js", "curriculum.css", "ayuda.js", "ojos.js", "tema.js",
       "vigia.js", "voz.js", "estilo.css"]
PYTHON = ["agenda.py", "encargos.py", "alinstante.py", "feriados.py", "repartir.py", "cocina.py", "crisis.py", "chistes.py", "voseo.py", "paginas.py", "creativo.py", "mente.py", "lectura.py", "direcciones.json", "buscador.py", "mcp.py", "vestidor.py"]


def pares():
    for n in WEB:
        yield PC / "web" / n, SERVIDOR / "static" / n
    for p in sorted((PC / "web" / "ejemplos").iterdir()):
        yield p, SERVIDOR / "static" / "ejemplos" / p.name
    for n in PYTHON:
        if (PC / n).exists():
            yield PC / n, SERVIDOR / "app" / n


def sello(carpeta, archivos):
    """Cambia solo cuando cambia algo de lo que carga la página."""
    h = hashlib.sha256()
    for a in sorted(archivos):
        h.update((carpeta / a).read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()[:8]


def sellar(pagina, revisar, *otros):
    """Pone el sello en los .js y .css de la página (los íconos llevan su propio número)."""
    patron = re.compile(r"([\w-]+\.(?:js|css))\?v=[\w]+")
    texto = pagina.read_text("utf-8")
    marca = sello(pagina.parent, {m.group(1) for m in patron.finditer(texto)})
    mal = []
    for archivo in (pagina, *otros):
        viejo = archivo.read_text("utf-8")
        nuevo = re.sub(r'(const VERSION = ")[^"]*(")', rf"\g<1>{marca}\g<2>", patron.sub(rf"\1?v={marca}", viejo))
        if nuevo != viejo:
            mal.append(archivo)
            if not revisar:
                archivo.write_text(nuevo, "utf-8", newline="\n")
    return mal


def main():
    revisar = "--revisar" in sys.argv
    distintos = [(a, b) for a, b in pares() if not b.exists() or a.read_bytes() != b.read_bytes()]
    if not revisar:
        for a, b in distintos:
            b.parent.mkdir(parents=True, exist_ok=True)
            b.write_bytes(a.read_bytes())
    sin_sello = sellar(PC / "web" / "index.html", revisar) + sellar(PC / "web" / "navegador.html", revisar) + sellar(SERVIDOR / "static" / "index.html", revisar, SERVIDOR / "static" / "sw.js")
    for x in [b for _, b in distintos] + sin_sello:
        print(("Distinto: " if revisar else "Al día: ") + str(x.relative_to(RAIZ)))
    if revisar and (distintos or sin_sello):
        print("Falta correr herramientas\\compartir.py")
        return 1
    print("Todo igual." if not distintos and not sin_sello else f"{len(distintos) + len(sin_sello)} archivos.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
