"""Arranca Timai Desktop: servidor local + Timai flotante (siempre arriba) + ventana de la app.

  python iniciar.py                abre todo (si ya estaba abierta, solo muestra la ventana)
  python iniciar.py --sin-ventana  servidor + flotante, sin abrir la ventana grande
  python iniciar.py --sin-flotante sin la mascota flotante
  python iniciar.py --navegador [dirección]  solo la ventana del navegador (la abre la app)
"""

import argparse
import json
import logging
import os
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
from logging.handlers import RotatingFileHandler

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from timai_print import VERSION  # noqa: E402
from timai_print.config import ARCHIVO, CARPETA, Config  # noqa: E402
from timai_print.ventana import abrir_ventana  # noqa: E402

CARPETA.mkdir(parents=True, exist_ok=True)

# Con pythonw.exe no hay consola: todo va al log.
if sys.stdout is None or sys.stderr is None:
    _f = open(CARPETA / "salida.log", "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stdout or _f
    sys.stderr = sys.stderr or _f

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    handlers=[RotatingFileHandler(CARPETA / "timai_print.log", maxBytes=2_000_000, backupCount=2,
                                  encoding="utf-8"), logging.StreamHandler(sys.stdout)],
)


def _en_uso(puerto):
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", puerto)) == 0


def _quien(puerto):
    """La versión de Timai que ya está en ese puerto; «» si es otro programa."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{puerto}/api/quien", timeout=3) as r:
            d = json.loads(r.read(500))
        return d["version"] if d.get("app") == "timai" else ""
    except urllib.error.HTTPError as e:   # las versiones hasta la 0.4 no conocen /api/quien, pero se las reconoce por el estado
        if e.code != 404:
            return ""
    except (OSError, ValueError, KeyError, TypeError):
        return ""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{puerto}/api/estado", timeout=5) as r:
            d = json.loads(r.read(5_000_000))
        return str(d["version"]) if "pregunta_retiro" in d and "cerebro" in d else ""
    except (OSError, ValueError, KeyError, TypeError):
        return ""


def _apagar_vieja(puerto):
    """Se actualizó la app y quedó prendida la versión anterior: se cierra como si tocaran «Salir»."""
    try:
        urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{puerto}/api/salir", data=b"{}", method="POST"), timeout=5).close()
    except OSError:
        pass
    for _ in range(40):
        if not _en_uso(puerto):
            return True
        time.sleep(0.25)
    return False


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--sin-ventana", action="store_true")
    p.add_argument("--sin-flotante", action="store_true")
    p.add_argument("--puerto", type=int, default=None, help="puerto local (por defecto el de la configuración)")
    p.add_argument("--navegador", nargs="?", const="", default=None, help="abre solo la ventana del navegador")
    p.add_argument("--tema", default="", help=argparse.SUPPRESS)
    p.add_argument("--duenia", type=int, default=0, help=argparse.SUPPRESS)
    a = p.parse_args()

    if a.navegador is not None:   # otro proceso, sin servidor ni flotante
        from timai_print import navegador
        navegador.abrir(a.puerto or 8765, a.navegador, a.tema, duenia=a.duenia)
        return

    config = Config()
    puerto = a.puerto or int(config.datos.get("puerto_local", 8765))
    url = f"http://127.0.0.1:{puerto}"

    if _en_uso(puerto):
        version = _quien(puerto)
        if version and (version == VERSION or not _apagar_vieja(puerto)):   # ya está corriendo: solo mostramos la ventana
            if not a.sin_ventana:
                abrir_ventana(url)
            return
        if not version:   # el lugar lo tiene otro programa
            libre = next((p for p in range(puerto + 1, puerto + 11) if not _en_uso(p) or _quien(p) == VERSION), None)
            if not libre:
                logging.error("No hay un puerto libre desde el %s", puerto)
                return
            puerto, url = libre, f"http://127.0.0.1:{libre}"
            if _en_uso(puerto):
                if not a.sin_ventana:
                    abrir_ventana(url)
                return

    import uvicorn

    from timai_print.nucleo import Nucleo
    from timai_print.servidor import crear_app
    from timai_print.vocero import vocero

    vocero.url = url
    nucleo = Nucleo(config)
    nucleo.arrancar()
    servidor = uvicorn.Server(uvicorn.Config(crear_app(nucleo), host="127.0.0.1", port=puerto,
                                             log_level="warning"))

    # La primera vez se abre la ventana grande para que se vea qué puede hacer Timai.
    primera_vez = not ARCHIVO.exists()
    flotante = not a.sin_flotante and config.get("flotante").get("visible", True)

    if not a.sin_ventana and (primera_vez or not flotante):
        def abrir_cuando_este():
            for _ in range(50):
                if _en_uso(puerto):
                    break
                time.sleep(0.2)
            abrir_ventana(url)
        threading.Thread(target=abrir_cuando_este, daemon=True).start()

    if not flotante:
        servidor.run()
        return

    threading.Thread(target=servidor.run, daemon=True, name="servidor").start()

    # «paleta» (por defecto): vidrio futurista que se abre al pasar el mouse
    # «barra»: acceso rápido simple · «mascota»: el robotito animado
    estilo = config.get("flotante").get("estilo", "paleta")
    if estilo == "mascota":
        from timai_print.flotante import Flotante as Ventana
    elif estilo == "barra":
        from timai_print.acceso_rapido import AccesoRapido as Ventana
    else:
        from timai_print.paleta import Paleta as Ventana

    def salir():
        nucleo.detener()
        os._exit(0)

    Ventana(nucleo, abrir_app=lambda: abrir_ventana(url), salir=salir,
            abrir_voz=lambda: abrir_ventana(url + "/#voz")).correr()
    salir()


if __name__ == "__main__":
    main()
