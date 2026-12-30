"""Un solo lugar para hablar con cualquier IA. Todas usan el mismo formato (compatible con OpenAI):

- groq:    IA en la nube de Groq (clave gratis del usuario).
- gemini:  Google Gemini (clave gratis del usuario; acepta fotos).
- otra:    cualquier servidor compatible: Ollama, LM Studio, OpenRouter, etc.
- nube:    «IA de Timai», incluida con la cuenta (pasa por el servidor de Timai; ver relay/app/ia.py).
- auto:    la de Timai y, si no está o llegó a su tope, la clave propia que haya cargada. Es la opción normal.
- timai:   el modelo propio (modelo\\servidor.py, formato Ollama). Aprende todavía: vive en el Laboratorio.

`Proveedor.transmitir()` va entregando el texto a medida que llega; `completar()` lo devuelve entero.
"""

import json
import logging
import re
import threading
import time
import urllib.error
import urllib.request

from . import groq
from .creativo import PARAMETROS

log = logging.getLogger("timai.ia")
AGENTE = "TimaiDesktop"
GEMINI = "https://generativelanguage.googleapis.com/v1beta/openai"


class ErrorIA(Exception):
    pass


class _Cambiar(Exception):
    """El modelo configurado ya no existe: hay que elegir otro."""


def _abrir(url, cuerpo=None, clave="", timeout=60):
    cab = {"User-Agent": AGENTE, "Content-Type": "application/json"}
    if clave:
        cab["Authorization"] = f"Bearer {clave}"
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    return urllib.request.urlopen(urllib.request.Request(url, data=datos, headers=cab), timeout=timeout)


def _detalle(e):
    try:
        d = json.loads(e.read())
        d = d[0] if isinstance(d, list) else d
        x = d.get("error") or d.get("detail") or ""
        return x.get("message", "") if isinstance(x, dict) else str(x)
    except Exception:
        return ""


class Proveedor:
    """Servidor con formato OpenAI."""

    def __init__(self, tipo, etiqueta, url, clave, modelo, contexto=60000, max_tokens=6000, imagenes=False,
                 al_cambiar=None, exige_clave=True):
        self.tipo, self.etiqueta, self.url, self.clave = tipo, etiqueta, (url or "").rstrip("/"), clave
        self.modelo, self.contexto, self.max_tokens, self.imagenes = modelo, contexto, max_tokens, imagenes
        self.al_cambiar, self.exige_clave = al_cambiar, exige_clave
        self.fin = None      # por qué terminó la última respuesta ("length" = quedó cortada)
        self.restan = None   # mensajes que quedan hoy, si hay tope

    # ---------------------------------------------------------------- estado
    def falta(self):
        """Qué falta para poder usarla, o None."""
        if not self.url:
            return "Falta la dirección del servidor de IA."
        if self.exige_clave and not self.clave:
            return f"Falta cargar la clave de {self.etiqueta}."
        return None

    def probar(self):
        if self.falta():
            return False, self.falta()
        try:
            self.completar([{"role": "user", "content": "Decí solo: listo"}], max_tokens=300)
            return True, f"{self.etiqueta} responde" + (f" (modelo {self.modelo})" if self.modelo else "") + "."
        except ErrorIA as e:
            return False, str(e)

    # ---------------------------------------------------------------- modelos
    def modelos(self):
        with _abrir(self.url + "/models", clave=self.clave, timeout=20) as r:
            return [m["id"].removeprefix("models/") for m in json.loads(r.read()).get("data", [])]

    def _elegir(self):
        lista = [m for m in self.modelos() if "qwen" not in m.lower()]
        if self.tipo == "groq":
            nuevo = next((p for p in groq.PREFERIDOS if p in lista), None)
        elif self.tipo == "gemini":
            flash = [(tuple(int(x) for x in m.group(1).split(".")), n) for n in lista
                     if (m := re.fullmatch(r"gemini-(\d+(?:\.\d+)?)-flash", n))]
            nuevo = max(flash)[1] if flash else None
        else:
            nuevo = None
        nuevo = nuevo or next((m for m in lista if not any(x in m.lower() for x in groq.EXCLUIR + ("embed", "image", "audio"))), None)
        if not nuevo:
            raise ErrorIA(f"{self.etiqueta} no tiene modelos de chat disponibles.")
        self.modelo = nuevo
        if self.al_cambiar:
            self.al_cambiar(nuevo)

    # ---------------------------------------------------------------- pedir
    no_acepta = frozenset()   # parámetros que este modelo rechazó

    def _cuerpo(self, mensajes, max_tokens, pensar, tarea=""):
        _, calor, normal, fuerte, _ = PARAMETROS.get(tarea) or PARAMETROS["charla"]
        c = {"model": self.modelo, "messages": mensajes, "stream": True, "temperature": calor}
        tope = min(max_tokens or self.max_tokens, self.max_tokens)
        if self.tipo == "groq":
            entrada = sum(len(m["content"]) // 3 + 8 for m in mensajes if isinstance(m["content"], str))
            c["max_completion_tokens"] = max(400, min(tope, 7600 - entrada))   # el plan gratis cuenta entrada + salida
            if "gpt-oss" in self.modelo:
                c["reasoning_effort"] = fuerte if pensar else normal
        else:
            c["max_tokens"] = tope
            if self.tipo == "gemini":
                c["reasoning_effort"] = fuerte if pensar else normal
                c.pop("temperature")   # Google pide dejarla como viene
        return {k: v for k, v in c.items() if k not in self.no_acepta}

    def transmitir(self, mensajes, max_tokens=None, pensar=False, parar: threading.Event | None = None, tarea=""):
        if self.falta():
            raise ErrorIA(self.falta())
        self.fin = None
        try:
            if not self.modelo:
                self._elegir()
            for intento in range(3):
                try:
                    yield from self._transmitir(mensajes, max_tokens, pensar, parar, tarea)
                    return
                except _Cambiar:
                    if intento:
                        raise ErrorIA(f"El modelo «{self.modelo}» no está disponible en {self.etiqueta}.")
                    self._elegir()
                except _Esperar as e:
                    if intento < 2 and (parar or threading.Event()).wait(e.segundos):
                        return
                    if intento == 2:
                        raise ErrorIA(f"Llegaste al límite gratis de {self.etiqueta} por ahora. Probá en un rato.")
        except urllib.error.HTTPError as e:
            raise self._error(e)
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            raise ErrorIA(f"No pude llegar a {self.etiqueta} ({getattr(e, 'reason', e)}). ¿Hay internet?")

    def _error(self, e):
        detalle = _detalle(e)
        if e.code in (401, 403) or "API key not valid" in detalle:
            return ErrorIA(f"La clave de {self.etiqueta} no es válida.")
        if e.code == 413 or "too large" in detalle.lower():
            return ErrorIA(f"El pedido es muy largo para el plan gratis de {self.etiqueta}. Probá con algo más corto "
                           "o usá Gemini, que acepta textos más largos.")
        return ErrorIA(f"{self.etiqueta} respondió {e.code}. {detalle}".strip()[:300])

    def _transmitir(self, mensajes, max_tokens, pensar, parar, tarea=""):
        try:
            r = _abrir(self.url + "/chat/completions", self._cuerpo(mensajes, max_tokens, pensar, tarea), self.clave, 120)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                try:
                    seg = float(e.headers.get("retry-after") or 99)
                except ValueError:
                    seg = 99
                if seg <= 25:
                    raise _Esperar(seg + 0.5)
                raise ErrorIA(f"Llegaste al límite gratis de {self.etiqueta} por ahora. Probá en un rato.")
            if e.code == 404:
                raise _Cambiar()
            if e.code == 400:
                detalle = _detalle(e)
                if re.search(r"decommissioned|does not exist|not found", detalle):
                    raise _Cambiar()
                malo = next((k for k in ("temperature", "reasoning_effort") if k in detalle and k not in self.no_acepta), None)
                if malo:
                    self.no_acepta = self.no_acepta | {malo}
                    yield from self._transmitir(mensajes, max_tokens, pensar, parar, tarea)
                    return
                raise ErrorIA(self._error_400(detalle))
            raise
        with r:
            if "text/event-stream" not in (r.headers.get("content-type") or ""):  # servidores que no transmiten
                d = json.loads(r.read())
                yield (d.get("choices") or [{}])[0].get("message", {}).get("content") or ""
                return
            for linea in r:
                if parar and parar.is_set():
                    return
                linea = linea.decode("utf-8", "replace").strip()
                if not linea.startswith("data:"):
                    continue
                linea = linea[5:].strip()
                if linea == "[DONE]":
                    return
                try:
                    d = json.loads(linea)
                except ValueError:
                    continue
                if d.get("error"):
                    raise ErrorIA(f"{self.etiqueta}: {d['error'].get('message', 'error')}"[:300])
                opcion = (d.get("choices") or [{}])[0]
                self.fin = opcion.get("finish_reason") or self.fin
                trozo = (opcion.get("delta") or {}).get("content")
                if trozo:
                    yield trozo

    def _error_400(self, detalle):
        if "API key" in detalle:
            return f"La clave de {self.etiqueta} no es válida."
        return f"{self.etiqueta} no aceptó el pedido. {detalle}"[:300]

    def completar(self, mensajes, max_tokens=None, pensar=False, parar=None, tarea=""):
        return "".join(self.transmitir(mensajes, max_tokens, pensar, parar, tarea)).strip()


class _Esperar(Exception):
    def __init__(self, segundos):
        self.segundos = segundos


class ProveedorNube(Proveedor):
    """IA de Timai: el servidor de Timai pone la clave. Se activa sola cuando el administrador la conecta."""

    def __init__(self, relay):
        super().__init__("nube", "IA de Timai", "https://-", "", "", contexto=18000, max_tokens=6000, exige_clave=False)
        self.relay = relay

    imagenes = property(lambda self: bool(self.relay.funciones().get("mira_fotos")), lambda self, v: None)

    def falta(self):
        if not self.relay.token:
            return "Para usar la IA de Timai iniciá sesión con tu cuenta."
        if not self.relay.funciones().get("ia_nube"):
            return "La IA de Timai todavía no está conectada."
        return None

    def transmitir(self, mensajes, max_tokens=None, pensar=False, parar=None, tarea=""):
        if self.falta():
            raise ErrorIA(self.falta())
        self.fin = None
        try:
            with self.relay.abrir("/api/ia/chat", {"mensajes": mensajes, "max_tokens": max_tokens, "pensar": pensar, "formato": 2, "tarea": tarea}, timeout=120) as r:
                for linea in r:
                    if parar and parar.is_set():
                        return
                    d = json.loads(linea)
                    if d.get("error"):
                        raise ErrorIA(d["error"])
                    if d.get("v"):
                        yield d["v"]
                    elif "fin" in d:
                        self.fin, self.restan = d["fin"], d.get("restan")
        except urllib.error.HTTPError as e:
            raise ErrorIA(_detalle(e) or f"El servidor de Timai respondió {e.code}.")
        except ValueError:
            raise ErrorIA("El servidor de Timai contestó algo raro. Probá de nuevo.")
        except OSError as e:
            raise ErrorIA(f"No llego al servidor de Timai ({getattr(e, 'reason', e)}).")


class ProveedorAuto(Proveedor):
    """Usa la IA de Timai y, si no está o falla antes de empezar a contestar, la clave propia que haya cargada."""

    def __init__(self, opciones):
        super().__init__("auto", "", "https://-", "", "", exige_clave=False)
        self.opciones, self._usada = opciones, None

    def _listas(self, con_fotos=False):
        return [p for p in self.opciones if not p.falta() and (p.imagenes or not con_fotos)]

    def falta(self):
        return None if self._listas() else next(p for p in self.opciones if p.tipo == "nube").falta()   # lo más fácil es entrar con la cuenta, no una clave

    def _actual(self):
        return self._usada or next(iter(self._listas()), self.opciones[0])

    etiqueta = property(lambda self: self._actual().etiqueta, lambda self, v: None)
    contexto = property(lambda self: self._actual().contexto, lambda self, v: None)
    max_tokens = property(lambda self: self._actual().max_tokens, lambda self, v: None)
    imagenes = property(lambda self: any(p.imagenes for p in self._listas()), lambda self, v: None)
    fin = property(lambda self: self._actual().fin, lambda self, v: None)
    restan = property(lambda self: self._actual().restan, lambda self, v: None)

    def transmitir(self, mensajes, max_tokens=None, pensar=False, parar=None, tarea=""):
        con_fotos, error = any(isinstance(m["content"], list) for m in mensajes), None
        for p in self._listas(con_fotos):
            self._usada, empezo = p, False
            try:
                for trozo in p.transmitir(mensajes, max_tokens, pensar, parar, tarea):
                    empezo = True
                    yield trozo
                return
            except ErrorIA as e:
                if empezo:
                    raise
                error = error or e
                log.info("%s no pudo (%s): pruebo la siguiente", p.etiqueta, e)
        raise error or ErrorIA(self.falta() or "Para mirar fotos hace falta Gemini, con una clave gratis, en Ajustes → IA.")


class ProveedorOllama(Proveedor):
    """El modelo propio de Timai (formato Ollama, sin transmitir)."""

    def transmitir(self, mensajes, max_tokens=None, pensar=False, parar=None, tarea=""):
        try:
            with _abrir(f"{self.url}/api/chat", {"model": self.modelo, "stream": False, "messages": mensajes,
                                                 "options": {"num_predict": min(max_tokens or 400, 400), "temperature": 0.6}},
                        timeout=self.espera) as r:
                yield json.loads(r.read())["message"]["content"]
        except (OSError, KeyError, ValueError) as e:
            raise ErrorIA(f"Tu modelo Timai no responde en {self.url} ({getattr(e, 'reason', e)}).")

    espera = 60


def desde_config(config, relay=None, tipo=None):
    """El proveedor elegido en Ajustes, o None si se usan solo los comandos fijos."""
    cerebro, ia, g = config.get("cerebro"), config.get("ia"), config.get("groq")
    if not tipo:
        tipo = cerebro.get("tipo", "auto")
        if relay is not None and tipo in ("auto", "nube", "groq", "gemini"):   # «otra» puede ser un modelo en su PC: eso no se manda afuera sin avisar
            # La elegida va primero. Si no puede (clave vencida, se llenó, sin internet) siguen las otras: nunca se queda sin contestar teniendo una.
            primera = "nube" if tipo == "auto" else tipo
            return ProveedorAuto([desde_config(config, relay, t) for t in (primera, *(x for x in ("nube", "groq", "gemini") if x != primera))])
    if tipo == "groq":
        return Proveedor("groq", "Groq", groq.BASE, g.get("clave"), g.get("modelo_chat") or groq.PREFERIDOS[0],
                         contexto=18000, max_tokens=6000,
                         al_cambiar=lambda m: config.actualizar({"groq": {"modelo_chat": m}}))
    if tipo == "gemini":
        return Proveedor("gemini", "Gemini", GEMINI, ia.get("gemini_clave"), ia.get("gemini_modelo") or "",
                         contexto=200000, max_tokens=16000, imagenes=True,
                         al_cambiar=lambda m: config.actualizar({"ia": {"gemini_modelo": m}}))
    if tipo == "otra":
        return Proveedor("otra", "Tu servidor de IA", ia.get("otra_url"), ia.get("otra_clave"), ia.get("otra_modelo") or "",
                         contexto=40000, max_tokens=6000, imagenes=True, exige_clave=False,
                         al_cambiar=lambda m: config.actualizar({"ia": {"otra_modelo": m}}))
    if tipo == "nube" and relay is not None:
        return ProveedorNube(relay)
    if tipo == "timai":
        p = ProveedorOllama("timai", "Mi modelo Timai", cerebro.get("url") or "http://127.0.0.1:11435", "",
                            cerebro.get("modelo", "timai"), contexto=4000, max_tokens=400, exige_clave=False)
        p.espera = int(cerebro.get("tiempo_max_seg", 60))
        return p
    return None
