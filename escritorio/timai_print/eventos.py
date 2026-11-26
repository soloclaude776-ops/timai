"""Bus de eventos simple: los módulos publican y cualquiera (interfaz, relay, plugins) escucha.

Eventos que existen hoy:
  estado            datos = estado normalizado de la impresora (cada vez que cambia)
  conexion          datos = {"conectada": bool, "detalle": str}
  impresion_inicio  datos = {"nombre": str}
  impresion_fin     datos = {"nombre": str, "resultado": "ok" | "fallo" | "cancelada"}
  pregunta_retiro   datos = {"id": str, "nombre": str, ...}  (o None si ya no hay pregunta)
  aviso             datos = {"nivel": "info"|"ok"|"alerta"|"error", "texto": str}
  firmware_nuevo    datos = {"actual": str, "nueva": str}
"""

import logging
import threading

log = logging.getLogger("timai.eventos")


class Eventos:
    def __init__(self):
        self._subs = []
        self._lock = threading.Lock()

    def suscribir(self, funcion, tipos=None):
        """funcion(tipo, datos). `tipos`: lista de tipos a escuchar o None para todos."""
        with self._lock:
            self._subs.append((funcion, set(tipos) if tipos else None))
        return funcion

    def desuscribir(self, funcion):
        with self._lock:
            self._subs = [(f, t) for f, t in self._subs if f is not funcion]

    def publicar(self, tipo, datos=None):
        with self._lock:
            subs = list(self._subs)
        for funcion, tipos in subs:
            if tipos is None or tipo in tipos:
                try:
                    funcion(tipo, datos)
                except Exception:
                    log.exception("Error en un suscriptor del evento %s", tipo)

    def aviso(self, texto, nivel="info"):
        self.publicar("aviso", {"nivel": nivel, "texto": texto})
