"""Arranca Timai Desktop: servidor local + Timai flotante (siempre arriba) + ventana de la app.

  python iniciar.py                abre todo (si ya estaba abierta, solo muestra la ventana)
  python iniciar.py --sin-ventana  servidor + flotante, sin abrir la ventana grande
  python iniciar.py --sin-flotante sin la mascota flotante
"""

import argparse
import logging
import os
import socket
import sys
import threading
import time
from logging.handlers import RotatingFileHandler

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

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


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--sin-ventana", action="store_true")
    p.add_argument("--sin-flotante", action="store_true")
    p.add_argument("--puerto", type=int, default=None, help="puerto local (por defecto el de la configuración)")
    a = p.parse_args()

    config = Config()
    puerto = a.puerto or int(config.datos.get("puerto_local", 8765))
    url = f"http://127.0.0.1:{puerto}"

    if _en_uso(puerto):  # ya está corriendo: solo mostramos la ventana
        if not a.sin_ventana:
            abrir_ventana(url)
        return

    import uvicorn

    from timai_print.nucleo import Nucleo
    from timai_print.servidor import crear_app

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
