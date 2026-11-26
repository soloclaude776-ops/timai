"""Lentes con IA (esqueleto, opcional).

Idea: los lentes mandan lo que ve/escucha el usuario y reciben avisos de la impresora.
Este plugin solo reenvía los avisos importantes a una URL (webhook) que configures.
"""

import json
import urllib.request

from timai_print.plugins import PluginBase


class Plugin(PluginBase):
    id = "lentes_ia"
    nombre = "Lentes con IA"
    descripcion = "Reenvía avisos de la impresora (terminó, falló, ¿la saco?) a tus lentes."
    version = "0.1"
    opciones = {"webhook": {"etiqueta": "URL a la que mandar los avisos", "defecto": ""}}

    def iniciar(self, ctx):
        self.ctx = ctx
        self._fn = ctx.eventos.suscribir(self._reenviar, ["impresion_fin", "pregunta_retiro", "aviso"])

    def detener(self):
        self.ctx.eventos.desuscribir(self._fn)

    def _reenviar(self, tipo, datos):
        url = self.ctx.opciones.get("webhook")
        if not url or datos is None:
            return
        req = urllib.request.Request(url, data=json.dumps({"tipo": tipo, "datos": datos}).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            urllib.request.urlopen(req, timeout=5).read()
        except Exception as e:
            self.ctx.log.warning("No pude avisar a los lentes: %s", e)
