"""Cerebro sin IA: reconoce órdenes fijas en español (con o sin tildes)."""

import re
import unicodedata

from ..asistente import entender
from .base import Cerebro, Respuesta

AYUDA = (
    "Puedo hacer esto (escribilo como te salga):\n"
    "En tu PC:\n"
    "• «abrí la calculadora» · «abrí YouTube» · «abrí descargas»\n"
    "• «recordame en 10 minutos sacar la ropa» · «todos los días a las 10, tomar agua» · «alarma a las 7:30» · «mis recordatorios»\n"
    "• «buscá en Google…» · «buscá en YouTube…» · «buscá el archivo tarea»\n"
    "• «¿qué hora es?» · «¿qué clima hace en Salto?» · «¿cuánto es 25 por 4?»\n"
    "Con tu impresora 3D:\n"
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


# Con IA conectada, a la impresora le llega solo lo que es claramente una orden para ella. «Explicame la luz» no la prende
# y «qué es una pausa en música» no frena nada.
_COSA = r"(?: (?:con )?(?:la |el |mi |esta )?(?:impresion|impresora|pieza|imprimiendo|trabajo))"
_ORDEN = re.compile(
    r"(?:(?:che|timai|por favor|dale|ahora) )*(?:"
    rf"(?:pausa(?:r|la|me)?|pone(?:la)? en pausa|frena(?:r|la)?|cancela(?:r|la|me)?|aborta(?:r|la)?|detene(?:r|la)?){_COSA}?|para(?:r)?{_COSA}|"
    rf"(?:segui(?:r)?|reanuda(?:r|la)?|continua(?:r|la)?){_COSA}|dale que siga|reanuda(?:r|la)?|"
    r"(?:prende|apaga|encende|saca)(?:r|me|le)? (?:la|las) (?:luz|luces)(?: de (?:la|mi) impresora)?|"
    r"(?:ver |mostrame |decime )?(?:que |mis |los )?(?:colores|filamentos?)(?: (?:tengo|hay|quedan|cargados|puestos|en|el|la|ams|impresora))*|(?:el )?ams|"
    r"(?:ver |mostrame )?(?:mis |los )?archivos(?: (?:de|en) la tarjeta)?|que hay en la (?:tarjeta|sd)(?: sd)?|imprimi(?:me|r)? .+|"
    rf"(?:decime )?(?:el )?(?:estado|progreso)(?: de)?{_COSA}?|(?:como|que tal) (?:va|vamos|esta){_COSA}|como va(?:mos)?|cuanto (?:le )?falta(?: para (?:terminar|que termine))?{_COSA}?|"
    rf"(?:ya )?termino{_COSA}?|que hace la impresora|(?:que )?temperaturas?(?: (?:tiene|de|esta))*(?: la)?{_COSA}|firmware.*|.*\bfirmware(?: de la impresora)?"
    r")(?: (?:por favor|ahora|ya|timai|che))*")


def es_orden(texto):
    return bool(_ORDEN.fullmatch(normalizar(texto)))


class CerebroComandos(Cerebro):
    nombre = "comandos"

    def interpretar(self, texto, contexto):
        t = normalizar(texto)
        if not t:
            return Respuesta("¿Qué necesitás?")

        pc = entender(texto)  # pedidos para la PC (recordatorios, abrir, buscar, clima…)

        # Respuesta a «¿la saco?» si hay una pregunta pendiente.
        if contexto.get("pregunta_retiro") and not (pc and pc[1].get("texto")):
            r = self._retiro(t)
            if r:
                return r

        if pc:
            if pc[0] == "borrar_recordatorios":
                return Respuesta("¿Borro todos tus recordatorios y alarmas?", accion=pc[0], confirmar=True)
            return Respuesta("", accion=pc[0], args=pc[1])

        if re.fullmatch(r"(hola|buenas|buen dia|buenas tardes|buenas noches)( timai| como (estas|andas))*", t):
            return Respuesta("¡Hola! ¿Qué necesitás? Si querés ver todo lo que hago, decime «ayuda».")
        if _tiene(t, "ayuda", "que podes", "que sabes", "comandos"):
            return Respuesta(AYUDA, accion="ayuda")

        m = re.search(r"\b(busca|buscame|buscar|busco|encontra|encontrame|quiero (un|una|imprimir un|imprimir una))\b\s*(.*)", t)
        if m and m.group(3):
            consulta = re.sub(r"^(en makerworld|un modelo de|un modelo|modelos? de|un|una|algo para)\s+", "", m.group(3))
            consulta = re.sub(r"\s+en makerworld$", "", consulta).strip()
            # Sin impresora, «buscá X» es una búsqueda común en internet.
            if not contexto.get("hay_impresora", True) and not _tiene(t, "makerworld", "modelo", "imprimir", "3d"):
                return Respuesta("", accion="buscar_web", args={"texto": consulta})
            return Respuesta(f"Busco «{consulta}» en MakerWorld…", accion="buscar_modelos", args={"texto": consulta})

        # De acá para abajo es todo de la impresora. «Cambiale el color a verde» le habla a la página que está haciendo, no al AMS.
        if not es_orden(t) and not _tiene(t, "impres", "imprim", "filamento", "ams", "bobina", "carrete", "firmware") and (
                not contexto.get("hay_impresora", True) or re.search(r"\b(cambi|pone|pinta|hace|agrega|quiero|que sea|mas |menos )", t)):
            return Respuesta("No te entendí. Escribí «ayuda» para ver lo que puedo hacer.")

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
