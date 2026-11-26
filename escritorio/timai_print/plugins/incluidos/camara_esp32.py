"""Cámara extra con ESP32-CAM.

Funciona con el firmware de ejemplo «CameraWebServer» de Arduino, que sirve una foto en
http://<ip>/capture. Cargá la IP en las opciones del plugin.
"""

import urllib.request

from timai_print.plugins import PluginBase


class Plugin(PluginBase):
    id = "camara_esp32"
    nombre = "Cámara ESP32-CAM"
    descripcion = "Suma una segunda cámara (por ejemplo, apuntando a la cama desde otro ángulo)."
    version = "0.1"
    opciones = {"url": {"etiqueta": "URL de la foto (ej. http://192.168.1.50/capture)", "defecto": ""}}

    def iniciar(self, ctx):
        self.ctx = ctx
        ctx.registrar_camara("esp32", self.foto)

    def foto(self):
        url = self.ctx.opciones.get("url")
        if not url:
            return None
        with urllib.request.urlopen(url, timeout=5) as r:
            return r.read()
