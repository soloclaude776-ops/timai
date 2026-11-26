"""Flujo «¿la saco?»: cuando una pieza termina, se le pregunta al usuario antes de retirarla.

Respuestas: «si» (ahora), «no» (la dejo) o «luego» con N minutos (se retira cuando pasan).
El retiro en sí lo hace un plugin que registre la acción «retirar_pieza» (robot). Si no hay
ninguno, se avisa que hay que sacarla a mano.
"""

import threading
import time
import uuid


class Retiro:
    def __init__(self, nucleo):
        self.nucleo = nucleo
        self.pregunta = None
        self._timer = None
        self.pieza_en_cama = False
        nucleo.eventos.suscribir(self._al_evento, ["impresion_fin", "impresion_inicio"])

    def _al_evento(self, tipo, datos):
        if tipo == "impresion_inicio":
            self.pieza_en_cama = False
            self._cancelar_timer()
            self._publicar(None)
        elif tipo == "impresion_fin" and datos.get("resultado") == "ok":
            self.pieza_en_cama = True
            if self.nucleo.config.get("retiro").get("preguntar_al_terminar", True):
                self.preguntar(datos.get("nombre", ""))

    def preguntar(self, nombre):
        self._cancelar_timer()
        self._publicar({"id": uuid.uuid4().hex[:8], "nombre": nombre, "desde": time.time(),
                        "texto": f"Terminó «{nombre}». ¿La saco?", "programado_para": None})

    def responder(self, respuesta, minutos=None):
        if not self.pregunta:
            return "No hay ninguna pieza esperando respuesta."
        if respuesta == "no":
            self._cancelar_timer()
            self._publicar(None)
            return "Perfecto, la dejo en la cama. Acordate de sacarla antes de la próxima impresión."
        if respuesta == "luego":
            minutos = max(1, min(int(minutos or 10), 24 * 60))
            self._cancelar_timer()
            self._timer = threading.Timer(minutos * 60, self._retirar)
            self._timer.daemon = True
            self._timer.start()
            self._publicar({**self.pregunta, "programado_para": time.time() + minutos * 60})
            return f"Listo, la saco en {minutos} minutos."
        self._cancelar_timer()
        return self._retirar()

    def _retirar(self):
        self._timer = None
        self._publicar(None)
        accion = self.nucleo.acciones_plugins.get("retirar_pieza")
        if not accion:
            texto = "No hay un robot conectado todavía: sacá la pieza a mano cuando la cama se enfríe."
            self.nucleo.eventos.aviso(texto, "alerta")
            return texto
        try:
            r = accion[1]()
            texto = r.get("texto", "Pieza retirada.") if isinstance(r, dict) else str(r or "Pieza retirada.")
            if not isinstance(r, dict) or r.get("ok", True):
                self.pieza_en_cama = False
        except Exception as e:
            texto = f"El robot no pudo retirar la pieza: {e}"
        self.nucleo.eventos.aviso(texto, "info")
        return texto

    def _cancelar_timer(self):
        if self._timer:
            self._timer.cancel()
            self._timer = None

    def _publicar(self, pregunta):
        self.pregunta = pregunta
        self.nucleo.eventos.publicar("pregunta_retiro", pregunta)
