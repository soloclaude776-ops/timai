"""Robot de retiro de piezas (esqueleto).

Cuando respondés «sí» a «¿la saco?», la app llama a la acción «retirar_pieza». Este plugin la
registra. Hoy solo simula; cuando tengas el robot, reemplazá `_mover_robot` por la orden real
(serie, HTTP a un ESP32, MQTT, etc.).
"""

import time

from timai_print.plugins import PluginBase


class Plugin(PluginBase):
    id = "robot"
    nombre = "Robot de retiro (simulado)"
    descripcion = "Saca la pieza de la cama cuando respondés «sí». Hoy es una simulación para probar el flujo."
    version = "0.1"
    opciones = {"url": {"etiqueta": "Dirección del robot (cuando exista)", "defecto": ""}}

    def iniciar(self, ctx):
        self.ctx = ctx
        ctx.registrar_accion("retirar_pieza", self.retirar)

    def retirar(self, **_):
        estado = self.ctx.estado_impresora()
        if estado.get("estado") in ("RUNNING", "PREPARE", "PAUSE"):
            return {"ok": False, "texto": "No saco nada: la impresora está trabajando."}
        if estado.get("cama") and estado["cama"] > 45:
            self.ctx.avisar("Espero a que la cama baje de 45 °C para retirar la pieza…")
        self._mover_robot()
        return {"ok": True, "texto": "(Simulación) El robot retiró la pieza."}

    def _mover_robot(self):
        time.sleep(1)
