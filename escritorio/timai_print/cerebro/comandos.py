"""Cerebro sin IA: reconoce órdenes fijas en español (con o sin tildes)."""

import re
import unicodedata

from .base import Cerebro, Respuesta

AYUDA = (
    "Puedo hacer esto (escribilo como te salga):\n"
    "• «¿cómo va?» / «estado» — progreso, temperaturas y tiempo restante\n"
    "• «pausá» · «seguí» · «cancelá la impresión»\n"
    "• «prendé la luz» / «apagá la luz»\n"
    "• «colores» / «qué filamentos tengo» — lo que hay en el AMS\n"
    "• «buscá un soporte para celular» — busca modelos en MakerWorld\n"
    "• «archivos» — lo que hay en la tarjeta · «imprimí <nombre>»\n"
    "• «firmware» — versión y si hay una nueva\n"
    "• Cuando termina una pieza te pregunto «¿la saco?»: respondé «sí», «no» o «en 10 minutos»."
)


def normalizar(texto):
    t = unicodedata.normalize("NFD", texto.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[¿?¡!.,;:]", " ", t)).strip()


def _tiene(t, *palabras):
    return any(re.search(rf"\b{p}", t) for p in palabras)


class CerebroComandos(Cerebro):
    nombre = "comandos"

    def interpretar(self, texto, contexto):
        t = normalizar(texto)
        if not t:
            return Respuesta("¿Qué necesitás?")

        # Respuesta a «¿la saco?» si hay una pregunta pendiente.
        if contexto.get("pregunta_retiro"):
            r = self._retiro(t)
            if r:
                return r

        if _tiene(t, "ayuda", "que podes", "que sabes", "comandos", "hola"):
            return Respuesta(AYUDA, accion="ayuda")

        m = re.search(r"\b(busca|buscame|buscar|busco|encontra|encontrame|quiero (un|una|imprimir un|imprimir una))\b\s*(.*)", t)
        if m and m.group(3):
            consulta = re.sub(r"^(en makerworld|un modelo de|un modelo|modelos? de|un|una|algo para)\s+", "", m.group(3))
            consulta = re.sub(r"\s+en makerworld$", "", consulta).strip()
            return Respuesta(f"Busco «{consulta}» en MakerWorld…", accion="buscar_modelos", args={"texto": consulta})

        if _tiene(t, "cancel", "abort", "deten", "frena", "para la impresion", "pará"):
            return Respuesta("¿Seguro que querés cancelar la impresión? No se puede deshacer.",
                             accion="cancelar", confirmar=True)
        if _tiene(t, "pausa", "pausar", "pausá", "pone en pausa"):
            return Respuesta("Pauso la impresión.", accion="pausar")
        if _tiene(t, "segui", "seguir", "reanud", "continu", "dale que siga"):
            return Respuesta("Retomo la impresión.", accion="reanudar")

        if _tiene(t, "luz", "luces", "ilumin"):
            prender = not _tiene(t, "apag", "saca", "off")
            return Respuesta(("Prendo" if prender else "Apago") + " la luz.", accion="luz", args={"prender": prender})

        if _tiene(t, "color", "filamento", "ams", "bobina", "carrete"):
            return Respuesta("", accion="ams")
        if _tiene(t, "firmware", "actualiz", "version"):
            return Respuesta("", accion="firmware")
        if _tiene(t, "archivo", "tarjeta", "sd"):
            return Respuesta("", accion="listar_archivos")

        m = re.search(r"\bimprimi\w*\s+(.+)", t)
        if m:
            buscado = m.group(1).strip()
            for nombre in contexto.get("archivos") or []:
                if buscado in normalizar(nombre):
                    return Respuesta(f"¿Mando a imprimir «{nombre}»?", accion="imprimir_archivo",
                                     args={"nombre": nombre}, confirmar=True)
            return Respuesta(f"No encontré «{buscado}» en la tarjeta. Escribí «archivos» para ver la lista, "
                             "o subí el .3mf desde «Imprimir».")

        if _tiene(t, "estado", "como va", "como vamos", "cuanto falta", "progreso", "temperatura", "termin", "que hace"):
            return Respuesta("", accion="estado")

        return Respuesta("No te entendí. Escribí «ayuda» para ver lo que puedo hacer.")

    @staticmethod
    def _retiro(t):
        m = re.search(r"\ben (\d+)\s*(min|minutos?|m)?\b", t) or re.search(r"\b(\d+)\s*(min|minutos?)\b", t)
        if m:
            return Respuesta("", accion="retiro", args={"respuesta": "luego", "minutos": int(m.group(1))})
        if re.fullmatch(r"(si|sii+|dale|sacala|ok|de una|si sacala|si dale)( .*)?", t):
            return Respuesta("", accion="retiro", args={"respuesta": "si"})
        if re.fullmatch(r"(no|todavia no|despues|dejala|no la saques)( .*)?", t):
            return Respuesta("", accion="retiro", args={"respuesta": "no"})
        return None
