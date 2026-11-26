"""Sistema de plugins de Timai Print.

Un plugin es un archivo .py (o una carpeta con __init__.py) dentro de:
  • timai_print/plugins/incluidos/      (los que vienen con la app)
  • %APPDATA%\\TimaiPrint\\plugins\\       (los que agregues vos, sin tocar la app)

Cada plugin define una clase `Plugin` que hereda de `PluginBase`. Se activan desde
Configuración → Plugins (config → plugins.habilitados). Ver incluidos/ejemplo_robot.py.
"""

import importlib.util
import logging
import sys
from pathlib import Path

from ..config import CARPETA

log = logging.getLogger("timai.plugins")

CARPETAS = [Path(__file__).parent / "incluidos", CARPETA / "plugins"]


class PluginBase:
    id = "sin_id"
    nombre = "Plugin sin nombre"
    descripcion = ""
    version = "0.1"
    # Opciones que se muestran en Configuración: {clave: {"etiqueta": str, "defecto": valor}}
    opciones = {}

    def iniciar(self, ctx: "Contexto"):
        """Se llama al activar el plugin. Acá se registran acciones, cámaras y suscripciones."""

    def detener(self):
        """Se llama al desactivarlo o al cerrar la app."""


class Contexto:
    """Lo que un plugin puede usar. Es la única puerta de entrada a la app."""

    def __init__(self, nucleo, plugin_id):
        self._nucleo = nucleo
        self.plugin_id = plugin_id
        self.eventos = nucleo.eventos
        self.log = logging.getLogger(f"timai.plugin.{plugin_id}")

    @property
    def opciones(self) -> dict:
        return self._nucleo.config.get("plugins").get("opciones", {}).get(self.plugin_id, {})

    def estado_impresora(self) -> dict:
        return self._nucleo.impresora.estado()

    def registrar_accion(self, nombre, funcion):
        """funcion(**args) -> str|dict. Ej.: «retirar_pieza» la usa el flujo de «¿la saco?»."""
        self._nucleo.acciones_plugins[nombre] = (self.plugin_id, funcion)

    def registrar_camara(self, nombre, obtener_jpeg):
        """Suma una cámara extra (ej. ESP32-CAM). obtener_jpeg() -> bytes | None."""
        self._nucleo.camaras_extra[nombre] = (self.plugin_id, obtener_jpeg)

    def avisar(self, texto, nivel="info"):
        self.eventos.aviso(texto, nivel)


class GestorPlugins:
    def __init__(self, nucleo):
        self.nucleo = nucleo
        self.disponibles = {}  # id -> clase
        self.activos = {}      # id -> instancia

    def descubrir(self):
        self.disponibles.clear()
        for carpeta in CARPETAS:
            if not carpeta.is_dir():
                continue
            for ruta in sorted(carpeta.iterdir()):
                if ruta.name.startswith("_"):
                    continue
                archivo = ruta / "__init__.py" if ruta.is_dir() else ruta
                if archivo.suffix != ".py" or not archivo.exists():
                    continue
                nombre_mod = f"timai_plugin_{ruta.stem}"
                try:
                    spec = importlib.util.spec_from_file_location(nombre_mod, archivo)
                    mod = importlib.util.module_from_spec(spec)
                    sys.modules[nombre_mod] = mod
                    spec.loader.exec_module(mod)
                    clase = getattr(mod, "Plugin", None)
                    if clase and issubclass(clase, PluginBase):
                        self.disponibles[clase.id] = clase
                except Exception:
                    log.exception("No pude cargar el plugin %s", ruta)
        return self.disponibles

    def aplicar(self, habilitados):
        for pid in list(self.activos):
            if pid not in habilitados:
                self._detener(pid)
        for pid in habilitados:
            if pid in self.disponibles and pid not in self.activos:
                try:
                    inst = self.disponibles[pid]()
                    inst.iniciar(Contexto(self.nucleo, pid))
                    self.activos[pid] = inst
                    log.info("Plugin activo: %s", pid)
                except Exception as e:
                    log.exception("Falló al iniciar el plugin %s", pid)
                    self.nucleo.eventos.aviso(f"El plugin «{pid}» no arrancó: {e}", "error")

    def _detener(self, pid):
        inst = self.activos.pop(pid, None)
        if inst:
            try:
                inst.detener()
            except Exception:
                log.exception("Error al detener %s", pid)
        for tabla in (self.nucleo.acciones_plugins, self.nucleo.camaras_extra):
            for clave, (dueño, _) in list(tabla.items()):
                if dueño == pid:
                    tabla.pop(clave)

    def detener_todos(self):
        for pid in list(self.activos):
            self._detener(pid)

    def listado(self):
        return [{"id": c.id, "nombre": c.nombre, "descripcion": c.descripcion, "version": c.version,
                 "opciones": c.opciones, "activo": c.id in self.activos}
                for c in self.disponibles.values()]
