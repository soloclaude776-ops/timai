"""Conexión saliente de la app de escritorio con el relay (WebSocket).

La PC se conecta HACIA el relay, así que el cliente no tiene que abrir puertos en el router ni
configurar túneles. Por esa conexión:
  PC → relay: estado de la impresora, eventos (terminó, ¿la saco?, avisos), fotos de la cámara.
  relay → PC: órdenes del celular, archivos para imprimir, prender/apagar la cámara, estado de la cuenta.
"""

import asyncio
import base64
import json
import logging
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime

import websockets

from . import VERSION, agenda
from .config import RELAY_OFICIAL

log = logging.getLogger("timai.relay")


DIRECCION = "https://timaitec.com/servidor.json"
_vigente = {"url": RELAY_OFICIAL, "hasta": 0.0, "desktop": ""}


def servidor_vigente():
    """Dirección actual del servidor de Timai (se guarda 10 minutos). Así se puede mudar sin actualizar la app."""
    if time.time() > _vigente["hasta"]:
        _vigente["hasta"] = time.time() + 600
        try:
            req = urllib.request.Request(DIRECCION, headers={"User-Agent": "TimaiPrint"})
            with urllib.request.urlopen(req, timeout=8) as r:
                d = json.loads(r.read(5000))
            url, version = str(d.get("relay", "")).rstrip("/"), str(d.get("desktop", ""))
            _vigente["desktop"] = version if re.fullmatch(r"\d{1,3}(\.\d{1,3}){2}", version) else ""
            if url.startswith("https://"):
                _vigente["url"] = url
        except Exception as e:
            log.info("Sin servidor.json (%s); uso %s", e, _vigente["url"])
    return _vigente["url"]


def version_nueva():
    """El número de la versión que hay en la web si es más nueva que esta; si no, vacío. La de Microsoft Store se actualiza sola."""
    if "\\windowsapps\\" in sys.executable.lower():
        return ""
    numeros = lambda v: tuple(int(x) for x in v.split("."))
    return _vigente["desktop"] if _vigente["desktop"] and numeros(_vigente["desktop"]) > numeros(VERSION) else ""


class ErrorRelay(Exception):
    pass


class ClienteRelay:
    def __init__(self, nucleo):
        self.nucleo = nucleo
        self.url = self.token = ""
        self.conectado = False
        self.detalle = "Sin cuenta vinculada"
        self.cuenta = None           # estado de la cuenta que manda el relay (beta/activo/vencido…)
        self.camara_activa = False
        self._hilo = None
        self._loop = None
        self._ws = None
        self._activo = False
        self._ultimo_estado = 0
        self._estado_pendiente = False
        self._funciones = ({"buscar": True}, 0.0)   # buscar en internet lo hace la PC
        nucleo.eventos.suscribir(self._al_evento, ["estado", "impresion_fin", "pregunta_retiro", "aviso",
                                                   "firmware_nuevo", "impresion_inicio"])
        self._respaldo, self._respaldo_lock = None, threading.Lock()
        nucleo.eventos.suscribir(lambda *_: self.respaldar_luego(), ["recordatorios"])

    # ------------------------------------------------------------------ versión nueva
    def vigilar_version(self):
        """Mira en la web, al abrir y cada 6 horas, si salió otra versión. No baja ni instala nada: solo avisa en el menú."""
        def girar():
            while True:
                servidor_vigente()
                nueva = version_nueva()
                if nueva:
                    self.nucleo.eventos.publicar("version_nueva", nueva)
                time.sleep(6 * 3600)
        threading.Thread(target=girar, daemon=True, name="version").start()

    # ------------------------------------------------------------------ control
    def aplicar_config(self):
        cfg = self.nucleo.config.get("relay")
        self.detener()
        self.url = (cfg.get("url") or "").rstrip("/")
        self.token = cfg.get("token") or ""
        if self.url and self.token:
            self._activo = True
            self._hilo = threading.Thread(target=lambda: asyncio.run(self._bucle()), daemon=True, name="relay")
            self._hilo.start()
        else:
            self.detalle = "Sin cuenta vinculada" if self.url else "Sin servidor configurado"
            self._publicar()

    def detener(self):
        self._activo = False
        if self._loop and self._ws:
            asyncio.run_coroutine_threadsafe(self._ws.close(), self._loop)
        self.conectado = False

    def resumen(self):
        cfg = self.nucleo.config.get("relay")
        return {"url": self.url or cfg.get("url", ""), "email": cfg.get("email", ""), "vinculado": bool(cfg.get("token")),
                "conectado": self.conectado, "detalle": self.detalle, "cuenta": self.cuenta}

    # ------------------------------------------------------------------ pedidos al servidor con la cuenta de esta PC
    def abrir(self, ruta, cuerpo=None, metodo=None, timeout=90, tipo="application/json"):
        base = servidor_vigente() if self.url in ("", RELAY_OFICIAL) else self.url
        datos = cuerpo if isinstance(cuerpo, bytes) else json.dumps(cuerpo).encode() if cuerpo is not None else None
        req = urllib.request.Request(base + ruta, data=datos, method=metodo or ("POST" if datos is not None else "GET"),
                                     headers={"Authorization": f"Bearer {self.token}", "User-Agent": "TimaiPrint",
                                              "Content-Type": tipo})
        return urllib.request.urlopen(req, timeout=timeout)

    def pedir(self, ruta, cuerpo=None, metodo=None, tipo="application/json"):
        """Como abrir(), pero devuelve el JSON y convierte los errores en ErrorRelay."""
        if not self.token:
            raise ErrorRelay("Iniciá sesión con tu cuenta de Timai para usar esto.")
        try:
            with self.abrir(ruta, cuerpo, metodo, 45, tipo) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            try:
                detalle = json.loads(e.read()).get("detail")
            except Exception:
                detalle = None
            raise ErrorRelay(detalle if isinstance(detalle, str) else f"El servidor respondió {e.code}.")
        except (OSError, ValueError) as e:
            raise ErrorRelay(f"No llego al servidor de Timai ({getattr(e, 'reason', e)}). ¿Hay internet?")

    # ------------------------------------------------------------------ recordatorios en el celular, con la PC apagada
    def respaldar(self):
        """Le deja al servidor los próximos recordatorios. Con la opción apagada manda la lista vacía: no queda nada allá."""
        prendido = bool(self.nucleo.config.get("asistente").get("al_celular"))
        with self._respaldo_lock:
            lista = agenda.proximas_veces(self.nucleo.asistente.publica(), datetime.now()) if prendido else []
            return self.pedir("/api/recordatorios/respaldo", {"lista": lista})

    def respaldar_luego(self, espera=3.0):
        """Junta los cambios seguidos en un solo envío. Sin conexión no pasa nada: se manda al volver a conectarse."""
        if not (self.token and self.nucleo.config.get("asistente").get("al_celular")):
            return
        if self._respaldo:
            self._respaldo.cancel()
        self._respaldo = threading.Timer(espera, self._respaldar_callado)
        self._respaldo.daemon = True
        self._respaldo.start()

    def _respaldar_callado(self):
        try:
            self.respaldar()
        except ErrorRelay as e:
            log.info("No pude dejar los recordatorios en el servidor: %s", e)

    def transcribir(self, audio, mime):
        return str(self.pedir("/api/voz/transcribir", bytes(audio), tipo=(mime or "audio/webm")[:80]).get("texto") or "")

    def funciones(self, refrescar=False):
        """Qué partes del laboratorio ya están conectadas en el servidor. Se guarda 5 minutos y, salvo que se pida
        `refrescar`, se actualiza de fondo: nunca frena a la ventana esperando internet."""
        if self.token and (refrescar or time.time() > self._funciones[1]):
            self._funciones = (self._funciones[0], time.time() + 300)
            if refrescar:
                self._leer_funciones()
            else:
                threading.Thread(target=self._leer_funciones, daemon=True, name="funciones").start()
        return self._funciones[0]

    def _leer_funciones(self):
        try:
            nuevas = {**self.pedir("/api/funciones"), "buscar": True}
        except ErrorRelay as e:
            log.info("Sin lista de funciones: %s", e)
            return
        cambio = nuevas != self._funciones[0]
        self._funciones = (nuevas, time.time() + 300)
        if cambio:
            self.nucleo.eventos.publicar("funciones", nuevas)

    def _publicar(self):
        self.nucleo.eventos.publicar("cuenta", self.resumen())

    # ------------------------------------------------------------------ vincular (login)
    def vincular_codigo(self, secreto, codigo):
        """Entra con el código que trajo el navegador (ver entrar_pc.py)."""
        base = servidor_vigente() if self.url in ("", RELAY_OFICIAL) else self.url
        datos = self._entrar(base + "/api/pc/canje", {"secreto": secreto, "codigo": str(codigo or ""), "nombre": os.environ.get("COMPUTERNAME") or "Mi PC"})
        return self._guardar_cuenta(self.url or self.nucleo.config.get("relay").get("url") or RELAY_OFICIAL, datos["email"], datos)

    def vincular(self, url, email, clave, crear=False, nombre=""):
        url = (url or "").strip().rstrip("/")
        if not url.startswith("http"):
            raise ErrorRelay("Poné la dirección del servidor (https://…).")
        guardar = url
        if url in (RELAY_OFICIAL, _vigente["url"]):
            guardar, url = RELAY_OFICIAL, servidor_vigente()
        datos = self._entrar(f"{url}/api/equipos/vincular", {"email": email, "clave": clave, "crear": crear,
                                                             "nombre": nombre or os.environ.get("COMPUTERNAME") or "Mi PC"})
        return self._guardar_cuenta(guardar, email, datos)

    def _entrar(self, url, cuerpo):
        req = urllib.request.Request(url, data=json.dumps(cuerpo).encode(),
                                     headers={"Content-Type": "application/json", "User-Agent": "TimaiPrint"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            try:
                detalle = json.loads(e.read()).get("detail")
            except Exception:
                detalle = None
            raise ErrorRelay(detalle or f"El servidor respondió {e.code}.")
        except urllib.error.URLError as e:
            raise ErrorRelay(f"No llego al servidor ({e.reason}).")

    def _guardar_cuenta(self, url, email, datos):
        self.nucleo.config.actualizar({"relay": {"url": url, "token": datos["token"], "email": email.strip().lower(),
                                                 "equipo_id": datos["equipo_id"]}})
        self.cuenta = datos.get("cuenta")
        self.aplicar_config()
        return self.resumen()

    def desvincular(self):
        if self.token:      # que la llave de esta PC deje de servir también en el servidor
            token, base = self.token, servidor_vigente() if self.url in ("", RELAY_OFICIAL) else self.url
            threading.Thread(target=self._soltar_llave, args=(base, token), daemon=True, name="salir").start()
        self.nucleo.config.actualizar({"relay": {"token": "", "email": "", "equipo_id": None}})
        self.cuenta = None
        self.aplicar_config()

    @staticmethod
    def _soltar_llave(base, token):
        try:
            urllib.request.urlopen(urllib.request.Request(base + "/api/equipos/salir", data=b"{}", headers={
                "Authorization": f"Bearer {token}", "Content-Type": "application/json", "User-Agent": "TimaiPrint"}), timeout=15).close()
        except OSError as e:
            log.info("No pude avisar que se cerró la sesión: %s", e)

    # ------------------------------------------------------------------ eventos locales → relay
    def _al_evento(self, tipo, datos):
        if not (self.conectado and self._loop):
            return
        if tipo == "estado":
            self._loop.call_soon_threadsafe(self._programar_estado)
            return
        if isinstance(datos, dict) and datos.get("solo_pc"):
            return   # lo del negocio nombra clientes: no sale de la PC
        if tipo in ("impresion_fin", "pregunta_retiro", "aviso", "firmware_nuevo", "impresion_inicio"):
            self._enviar_seguro({"tipo": "evento", "evento": tipo, "datos": datos})
            if tipo == "pregunta_retiro":
                self._loop.call_soon_threadsafe(self._programar_estado)

    def _programar_estado(self):
        # Como mucho un estado por segundo (las temperaturas cambian todo el tiempo).
        if self._estado_pendiente:
            return
        self._estado_pendiente = True
        espera = max(0, 1 - (time.time() - self._ultimo_estado))
        self._loop.call_later(espera, lambda: asyncio.ensure_future(self._mandar_estado()))

    async def _mandar_estado(self):
        self._estado_pendiente = False
        self._ultimo_estado = time.time()
        await self._enviar({"tipo": "estado", "datos": self._estado()})

    def _estado(self):
        e = self.nucleo.impresora.estado()
        e.pop("hms", None)
        e["pregunta_retiro"], e["hay_impresora"] = self.nucleo.retiro.pregunta, self.nucleo.hay_impresora()
        return e

    def _enviar_seguro(self, msg):
        if self._loop:
            asyncio.run_coroutine_threadsafe(self._enviar(msg), self._loop)

    async def _enviar(self, msg):
        if self._ws:
            try:
                await self._ws.send(json.dumps(msg, ensure_ascii=False, default=str))
            except Exception:
                pass

    # ------------------------------------------------------------------ bucle de conexión
    async def _bucle(self):
        self._loop = asyncio.get_running_loop()
        espera, yo = 2, threading.current_thread()
        oficial = self.url == RELAY_OFICIAL
        while self._activo and self._hilo is yo:   # al salir y volver a entrar queda uno solo
            try:
                self.detalle = "Conectando con el servidor…"
                self._publicar()
                if oficial:
                    self.url = await asyncio.to_thread(servidor_vigente)
                ws_url = self.url.replace("https://", "wss://").replace("http://", "ws://") + "/ws/equipo?token=" + self.token
                async with websockets.connect(ws_url, ping_interval=20, ping_timeout=20, max_size=20_000_000,
                                              open_timeout=60) as ws:
                    if self._hilo is not yo:
                        return
                    self._ws = ws
                    self.conectado = True
                    self.detalle = "Conectado con tu celular"
                    espera = 2
                    self._publicar()
                    await self._mandar_estado()
                    self.respaldar_luego(1)
                    camara = asyncio.ensure_future(self._enviar_camara())
                    try:
                        async for crudo in ws:
                            await self._recibir(json.loads(crudo))
                    finally:
                        camara.cancel()
            except websockets.exceptions.InvalidStatus as e:
                self.detalle = f"El servidor rechazó la conexión ({e.response.status_code})."
            except Exception as e:
                cerrado = getattr(e, "rcvd", None)
                if cerrado is not None and cerrado.code == 4001:
                    self.detalle = "Esta PC ya no está vinculada a tu cuenta. Volvé a iniciar sesión."
                    self._activo = False
                elif cerrado is not None and cerrado.code == 4002:
                    self.detalle = "Esta cuenta se abrió en otra PC con el mismo vínculo."
                else:
                    self.detalle = f"Sin conexión con el servidor; reintento en {espera} s."
            if self._hilo is not yo:
                return
            self._ws = None
            self.conectado = False
            self.camara_activa = False
            self._publicar()
            if self._activo:
                await asyncio.sleep(espera)
                espera = min(espera * 2, 60)

    async def _recibir(self, m):
        t = m.get("tipo")
        if t in ("hola", "cuenta"):
            self.cuenta = m.get("cuenta")
            self._publicar()
        elif t == "comando":
            asyncio.ensure_future(self._comando(m))
        elif t == "archivo":
            asyncio.ensure_future(self._archivo(m))
        elif t == "tarea":           # una tarea programada terminó en el servidor
            r = m.get("resultado") or {}
            self.nucleo.eventos.publicar("tarea", r)
            if r.get("avisar", True):
                self.nucleo.eventos.aviso(f"{r.get('nombre', 'Tarea')}: {r.get('texto', '')}"[:400],
                                          "ok" if r.get("ok", True) else "alerta")
        elif t == "camara":
            self.camara_activa = bool(m.get("activa"))
        elif t == "error":
            self.detalle = m.get("texto", "Error del servidor")
            self._publicar()

    async def _comando(self, m):
        accion, args = m.get("accion"), m.get("args") or {}
        if accion == "chat":
            res = await asyncio.to_thread(self.nucleo.chat, args.get("texto", ""), True)
            res.setdefault("ok", True)
        else:
            res = await asyncio.to_thread(self.nucleo.ejecutar, accion, args, True)
        await self._enviar({"tipo": "respuesta", "id": m.get("id"), "resultado": res})

    async def _archivo(self, m):
        def bajar():
            req = urllib.request.Request(self.url + m["url"], headers={"Authorization": f"Bearer {self.token}",
                                                                       "User-Agent": "TimaiPrint"})
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        try:
            datos = await asyncio.to_thread(bajar)
            res = await asyncio.to_thread(self.nucleo.subir_e_imprimir, m.get("nombre") or "pieza.3mf", datos,
                                          int(m.get("placa") or 1), bool(m.get("usar_ams", True)),
                                          bool(m.get("forzar")))
        except Exception as e:
            res = {"ok": False, "texto": f"La PC no pudo bajar el archivo: {e}"}
        await self._enviar({"tipo": "respuesta", "id": m.get("id"), "resultado": res})

    async def _enviar_camara(self):
        while True:
            if self.camara_activa:
                jpeg = await asyncio.to_thread(self.nucleo.camara.cuadro, 5)
                if jpeg:
                    await self._enviar({"tipo": "cuadro", "jpeg": base64.b64encode(jpeg).decode()})
                await asyncio.sleep(1.5)
            else:
                await asyncio.sleep(0.5)
