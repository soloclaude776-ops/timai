"""Cerebros con IA. Comparten la misma lógica (CerebroLLM) y cambian solo a quién le preguntan:

- CerebroTimai: tu modelo propio (modelo\\servidor.py, que habla como Ollama: /api/chat).
- CerebroGroq:  IA en la nube de Groq (rápida, plan gratis con límite).

Funcionan en dos pasos para ser confiables:
1) Si el texto es una orden clara («pausá», «¿cómo va?»…), la resuelven los comandos fijos.
2) Si no, se le pregunta a la IA con el estado de la impresora como contexto. Si responde con una
   etiqueta [accion:nombre] (o [accion:buscar_modelos texto]), esa acción se ejecuta.

Si la IA no responde, se cae a los comandos fijos sin romper nada.
"""

import json
import re
import urllib.request

from .. import groq
from ..mente import CON_TEXTO, hoy, resumen_impresora
from .base import Cerebro, Respuesta
from .comandos import CerebroComandos

ACCIONES_PERMITIDAS = {"estado", "pausar", "reanudar", "cancelar", "ams", "buscar_modelos",
                       "listar_archivos", "firmware", "ayuda", "abrir", "buscar_web", "clima"}

VOZ = (
    "Sos Timai. Te escuchan, no te leen: contestá en una o dos oraciones, en rioplatense, como lo diría una persona, sin listas, "
    "emojis ni símbolos. Primero la respuesta, después el porqué si hace falta. Si no sabés algo, decilo. Si te piden crear algo que se "
    "ve, contá tu idea en una frase y decí que lo hagan en el chat, donde se ve. Te usan chicos: nada sexual ni peligroso.\n"
    "Si piden abrir un programa o una página, buscar en internet o el clima, terminá con UNA etiqueta: [accion:abrir nombre], "
    "[accion:buscar_web lo que hay que buscar] o [accion:clima ciudad]. Si no hace falta, ninguna."
)
VOZ_IMPRESORA = (
    " También manejás su impresora 3D: [accion:estado], [accion:pausar], [accion:reanudar], [accion:cancelar], [accion:ams], "
    "[accion:listar_archivos], [accion:firmware] o [accion:buscar_modelos lo que hay que buscar]. No inventes datos de la impresora."
)


class CerebroLLM(Cerebro):
    nombre = "llm"

    def __init__(self):
        self.comandos = CerebroComandos()

    def _completar(self, mensajes) -> str:
        raise NotImplementedError

    def interpretar(self, texto, contexto):
        directa = self.comandos.interpretar(texto, contexto)
        if directa.accion and directa.accion != "ayuda":
            return directa

        impresora = VOZ_IMPRESORA + resumen_impresora(contexto) if contexto.get("hay_impresora", True) else ""
        mensajes = [{"role": "system", "content": VOZ + " " + hoy() + impresora},
                    *contexto.get("historial", [])[-6:],
                    {"role": "user", "content": texto}]
        try:
            salida = self._completar(mensajes)
        except Exception as e:
            nota = f"(La IA no respondió: {e} Usé los comandos fijos.)"
            if directa.accion == "ayuda":  # la ayuda la agrega el núcleo: no repetirla
                directa.texto = nota
            else:
                directa.texto = f"{directa.texto}\n\n{nota}".strip()
            return directa

        accion, args = None, {}
        m = re.search(r"\[accion:([a-z_]+)\s*([^\]]*)\]", salida)
        if m and m.group(1) in ACCIONES_PERMITIDAS:
            accion = m.group(1)
            if accion in CON_TEXTO:
                args = {CON_TEXTO[accion]: m.group(2).strip() or ("" if accion == "clima" else texto)}
        limpio = re.sub(r"\[accion:[^\]]*\]", "", salida).strip()
        return Respuesta(limpio, accion=accion, args=args, confirmar=(accion == "cancelar"))


class CerebroIA(CerebroLLM):
    """Cualquier proveedor de ia.py (Gemini, servidor propio, IA de Timai) para la voz, la paleta y el celular."""

    def __init__(self, proveedor):
        super().__init__()
        self.proveedor = proveedor
        self.nombre = proveedor.tipo

    def disponible(self):
        return self.proveedor.probar()

    def interpretar(self, texto, contexto):
        return self.comandos.interpretar(texto, contexto) if self.proveedor.falta() else super().interpretar(texto, contexto)

    def _completar(self, mensajes):
        return self.proveedor.completar(mensajes, max_tokens=1200)


class CerebroTimai(CerebroLLM):
    nombre = "timai"

    def __init__(self, url="http://127.0.0.1:11435", modelo="timai", tiempo_max_seg=60):
        super().__init__()
        self.url = url.rstrip("/")
        self.modelo = modelo
        self.tiempo_max = tiempo_max_seg

    def disponible(self):
        try:
            urllib.request.urlopen(f"{self.url}/api/tags", timeout=3).read()
            return True, f"Timai responde en {self.url}"
        except Exception as e:
            return False, f"No responde el servidor de Timai en {self.url} ({e})"

    def _completar(self, mensajes):
        pedido = {"model": self.modelo, "stream": False, "messages": mensajes,
                  "options": {"num_predict": 200, "temperature": 0.6}}
        req = urllib.request.Request(f"{self.url}/api/chat", data=json.dumps(pedido).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=self.tiempo_max) as r:
            return json.loads(r.read())["message"]["content"]


class CerebroGroq(CerebroLLM):
    nombre = "groq"

    def __init__(self, clave, modelo="openai/gpt-oss-120b", al_cambiar_modelo=None):
        super().__init__()
        self.clave, self.modelo = clave, modelo
        self.al_cambiar_modelo = al_cambiar_modelo

    def _con_reintento(self, fn):
        """Si Groq retiró el modelo configurado, elige otro disponible, lo guarda y reintenta."""
        try:
            return fn()
        except groq.ModeloNoDisponible:
            nuevo = groq.elegir_modelo(self.clave)
            self.modelo = nuevo
            if self.al_cambiar_modelo:
                self.al_cambiar_modelo(nuevo)
            return fn()

    def disponible(self):
        if not self.clave:
            return False, "Falta cargar la clave de Groq."
        try:
            self._con_reintento(lambda: groq.probar(self.clave, self.modelo))
            return True, f"Groq responde (modelo {self.modelo})"
        except groq.ErrorGroq as e:
            return False, str(e)

    def _completar(self, mensajes):
        return self._con_reintento(lambda: groq.chat(mensajes, self.clave, self.modelo))
