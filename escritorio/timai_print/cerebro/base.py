"""Interfaz común de los "cerebros" de Timai Print.

Un cerebro recibe lo que escribe (o dice) el usuario y devuelve una `Respuesta`: un texto para
mostrar y, opcionalmente, una acción para que el núcleo la ejecute. El cerebro NUNCA toca la
impresora directamente: así cualquier cerebro (comandos fijos, Timai, otro modelo) es intercambiable.

Acciones que entiende el núcleo (ver nucleo.py → ACCIONES):
  estado, pausar, reanudar, cancelar, luz {prender}, ams, buscar_modelos {texto},
  imprimir_archivo {nombre}, listar_archivos, firmware, retiro {respuesta, minutos}, ayuda
"""

from dataclasses import dataclass, field


@dataclass
class Respuesta:
    texto: str = ""
    accion: str | None = None
    args: dict = field(default_factory=dict)
    confirmar: bool = False  # la interfaz pide confirmación antes de ejecutar (ej. cancelar)


class Cerebro:
    nombre = "base"

    def interpretar(self, texto: str, contexto: dict) -> Respuesta:
        """`contexto`: estado actual de la impresora, archivos conocidos, pregunta de retiro pendiente…"""
        raise NotImplementedError

    def disponible(self) -> tuple[bool, str]:
        return True, "listo"
