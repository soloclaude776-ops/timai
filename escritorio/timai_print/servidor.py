"""Servidor local (solo 127.0.0.1) que sirve la interfaz y la API de la app de escritorio."""

import asyncio
import html
import json
import logging
import os
import threading
import time
from pathlib import Path

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

from . import VERSION, entrar_pc, groq
from .config import sanear
from .impresora import descubrir
from .impresora.bambu import serie_desde_certificado
from .mente import ErrorMente
from .permisos import ErrorPermiso
from .relay_cliente import ErrorRelay, version_nueva
from .rutas import crear_rutas
from .vocero import vocero

log = logging.getLogger("timai.servidor")
WEB = Path(__file__).parent / "web"


async def _cuerpo(req):
    """Lo que manda la ventana. Si llega vacío o mal armado, un diccionario vacío: nunca un error interno."""
    try:
        d = await req.json()
    except ValueError:
        d = None
    return d if isinstance(d, dict) else {}


def crear_app(nucleo):
    app = FastAPI(title="Timai Desktop", version=VERSION, docs_url=None, redoc_url=None)
    clientes: set[asyncio.Queue] = set()

    def _es_local(cab):
        """Solo la propia ventana: cualquier web abierta en el navegador también puede llegar a 127.0.0.1."""
        propios = ("127.0.0.1", "localhost")
        host, origen = cab.get("host", ""), cab.get("origin")
        return host.split(":")[0] in propios and (origen is None or origen in [f"http://{host}"])

    @app.middleware("http")
    async def _solo_local(req: Request, seguir):
        ruta = req.url.path
        if ruta.startswith("/vista/"):   # vista previa aislada: sus pedidos llegan con origen «null» (ver rutas.py)
            if req.headers.get("host", "").split(":")[0] not in ("127.0.0.1", "localhost") or req.method != "GET":
                return JSONResponse({"error": "Pedido no permitido."}, 403)
            return await seguir(req)
        ajeno = req.headers.get("sec-fetch-site", "same-origin") not in ("same-origin", "none")
        abre_ventana = ruta in ("/", "/entrar/vuelta", "/conectores/vuelta") and req.method == "GET" and req.headers.get("sec-fetch-mode") == "navigate"
        if not _es_local(req.headers) or (ajeno and not abre_ventana):
            return JSONResponse({"error": "Pedido no permitido."}, 403)
        resp = await seguir(req)
        resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        # Una página hecha por la IA no puede irse (ni mandar un formulario) a otro sitio. Sin script-src: la vista previa la hereda.
        resp.headers.setdefault("Content-Security-Policy", "frame-src 'self' data: blob:; base-uri 'self'; object-src 'none'")
        if not ruta.startswith("/api/"):
            resp.headers.setdefault("Cache-Control", "no-cache")   # al actualizar la app no queda la ventana vieja
        return resp
    @app.exception_handler(Exception)
    async def _falla(req: Request, e: Exception):
        """Una falla nuestra: queda en el registro con el detalle, y la ventana dice algo que se entienda."""
        log.error("Falló %s %s", req.method, req.url.path, exc_info=e)
        return JSONResponse({"error": "Algo no anduvo. Probá de nuevo."}, 500)

    estado_loop = {"loop": None}

    # ------------------------------------------------------------- eventos → websockets
    def difundir(msg):
        for q in list(clientes):
            try:
                q.put_nowait(msg)
            except asyncio.QueueFull:
                pass

    def puente(tipo, datos):
        loop = estado_loop["loop"]
        if loop and clientes:
            loop.call_soon_threadsafe(difundir, {"tipo": tipo, "datos": datos})

    nucleo.eventos.suscribir(puente)
    ventanas_app = []

    def a_la_app(datos):
        """La paleta le pasa un pedido a la última ventana que se abrió. False si no hay ninguna."""
        if not ventanas_app or not estado_loop["loop"]:
            return False
        estado_loop["loop"].call_soon_threadsafe(ventanas_app[-1].put_nowait, {"tipo": "pedir_app", "datos": datos})
        return True

    nucleo.a_la_app = a_la_app

    @app.on_event("startup")
    async def _inicio():
        estado_loop["loop"] = asyncio.get_running_loop()

    def foto_inicial():
        return {
            "version": VERSION,
            "version_nueva": version_nueva(),
            "estado": nucleo.impresora.estado(),
            "pregunta_retiro": nucleo.retiro.pregunta,
            "config": nucleo.config.publica(),
            "plugins": nucleo.plugins.listado(),
            "camaras_extra": list(nucleo.camaras_extra),
            "cerebro": nucleo.cerebro.nombre,
            "cuenta": nucleo.relay.resumen(),
            "bloqueo": nucleo.bloqueo(),
            "recordatorios": nucleo.asistente.publica(),
            "hay_impresora": nucleo.hay_impresora(),
            "ia": estado_ia(),
            "costado": nucleo.navegador.costado,
            "funciones": nucleo.relay.funciones(),
            "conectores": nucleo.conectores.usables(),
            "roto": nucleo.config.roto or nucleo.almacen.roto,
        }

    def estado_ia():
        p, elegida = nucleo.proveedor(), nucleo.config.get("cerebro").get("tipo", "auto")
        return {"lista": bool(p), "nombre": p.etiqueta if p else "Sin IA", "tipo": elegida, "imagenes": bool(p and p.imagenes),
                "nube": bool(nucleo.relay.funciones().get("ia_nube")), "admin": bool(nucleo.relay.funciones().get("admin"))}

    @app.websocket("/ws")
    async def ws(w: WebSocket):
        if not _es_local(w.headers):
            await w.close(1008)
            return
        await w.accept()
        q = asyncio.Queue(maxsize=300)
        clientes.add(q)
        es_app = w.query_params.get("app") == "1"
        if es_app:
            ventanas_app.append(q)

        async def emisor():
            while True:
                await w.send_json(await q.get())

        tarea = asyncio.create_task(emisor())
        try:
            await w.send_json({"tipo": "hola", "datos": foto_inicial()})
            if es_app and nucleo.para_la_app:
                pendiente, nucleo.para_la_app = nucleo.para_la_app, None
                await w.send_json({"tipo": "pedir_app", "datos": pendiente})
            while True:
                await w.receive_text()
        except WebSocketDisconnect:
            pass
        finally:
            clientes.discard(q)
            if es_app:
                ventanas_app.remove(q)
            tarea.cancel()

    @app.websocket("/vocero")
    async def voz_natural(w: WebSocket):
        """La página sin ventana que habla por la paleta (vocero.py)."""
        if not _es_local(w.headers):
            await w.close(1008)
            return
        await w.accept()
        loop, q = asyncio.get_running_loop(), asyncio.Queue()
        mandar = lambda d: loop.call_soon_threadsafe(q.put_nowait, d)   # noqa: E731

        async def emisor():
            while True:
                await w.send_json(await q.get())

        tarea = asyncio.create_task(emisor())
        try:
            while True:
                d = json.loads(await w.receive_text())
                if d.get("que") == "lista":
                    vocero.mandar = mandar
                    vocero.lista.set()
                else:
                    vocero.llega(d)
        except (WebSocketDisconnect, ValueError):
            pass
        finally:
            if vocero.mandar is mandar:
                vocero.mandar = None
                vocero.lista.clear()
            tarea.cancel()

    @app.get("/api/quien")
    def quien():
        """Para que otra Timai que se abra sepa que esta ya está prendida (ver iniciar.py)."""
        return {"app": "timai", "version": VERSION}

    # ------------------------------------------------------------- estado y config
    @app.get("/api/estado")
    def estado():
        return foto_inicial()

    @app.post("/api/config")
    async def guardar_config(req: Request):
        cambios = sanear(await _cuerpo(req))
        imp = cambios.get("impresora")
        if imp is not None:
            if not imp.get("codigo_acceso"):
                imp.pop("codigo_acceso", None)  # vacío = no cambiar
            if "ip" in imp and imp["ip"] != nucleo.config.get("impresora")["ip"] and not imp.get("serie"):
                imp["serie"] = ""  # otra impresora: volver a leer la serie
        g = cambios.get("groq")
        if g is not None and not g.get("clave"):
            g.pop("clave", None)  # vacío = no cambiar
        otra = cambios.get("ia")
        for clave in ("gemini_clave", "otra_clave"):
            if otra is not None and not otra.get(clave):
                otra.pop(clave, None)
        if otra is not None and "otra_url" in otra and "otra_clave" not in otra and otra["otra_url"] != nucleo.config.get("ia").get("otra_url"):
            otra["otra_clave"] = ""   # otra dirección: la clave vieja no se le manda a un servidor nuevo
        nucleo.config.actualizar(cambios)
        if imp is not None:
            nucleo.aplicar_impresora()
        if "cerebro" in cambios or g or otra:
            nucleo.aplicar_cerebro()
        if "plugins" in cambios:
            await run_in_threadpool(nucleo.aplicar_plugins)
        return foto_inicial()

    @app.get("/api/descubrir")
    def buscar_impresoras():
        return {"impresoras": descubrir.buscar()}

    @app.get("/api/probar")
    def probar(ip: str):
        """Prueba rápida: ¿responde la IP y qué número de serie tiene?"""
        try:
            return {"ok": True, "serie": serie_desde_certificado(ip, timeout=4)}
        except OSError as e:
            return {"ok": False, "texto": f"No responde {ip}: {e}"}

    @app.post("/api/cuenta/vincular")
    async def cuenta_vincular(req: Request):
        d = await _cuerpo(req)
        try:
            res = await run_in_threadpool(nucleo.relay.vincular, d.get("url"), d.get("email", ""), d.get("clave", ""),
                                          d.get("crear") or "auto", d.get("nombre") or "")
        except ErrorRelay as e:
            return JSONResponse({"error": str(e)}, 400)
        return {"cuenta": res, "bloqueo": nucleo.bloqueo()}

    # ---- entrar con el navegador (Google o email): se abre timaitec.com/cuenta y vuelve acá con un código
    @app.get("/api/cuenta/opciones")
    def cuenta_opciones():
        try:
            with nucleo.relay.abrir("/api/entrar/opciones", timeout=8) as r:
                return {"google": bool(json.loads(r.read(5000)).get("google"))}
        except (OSError, ValueError):
            return {"google": False}

    @app.post("/api/cuenta/navegador")
    def cuenta_navegador(req: Request):
        return {"enlace": entrar_pc.empezar(req.url.port, True)}

    @app.post("/api/cuenta/codigo")
    async def cuenta_codigo(req: Request):
        secreto = entrar_pc.secreto()
        if not secreto:
            return JSONResponse({"error": "Pasó mucho tiempo. Tocá «Continuar con Google» de nuevo."}, 400)
        try:
            res = await run_in_threadpool(nucleo.relay.vincular_codigo, secreto, (await _cuerpo(req)).get("codigo"))
        except ErrorRelay as e:
            return JSONResponse({"error": str(e)}, 400)
        entrar_pc.terminar()
        return {"cuenta": res, "bloqueo": nucleo.bloqueo()}

    @app.get("/entrar/vuelta")
    def cuenta_vuelta(codigo: str = "", estado: str = ""):
        cab = {"Referrer-Policy": "no-referrer", "Cache-Control": "no-store"}
        secreto = entrar_pc.secreto(estado)
        if not secreto:
            return HTMLResponse(entrar_pc.LISTO % ("Ya venció", "Volvé a Timai Desktop y tocá «Continuar con Google» de nuevo."), 400, cab)
        try:
            nucleo.relay.vincular_codigo(secreto, codigo)
        except ErrorRelay as e:
            return HTMLResponse(entrar_pc.LISTO % ("No se pudo entrar", html.escape(str(e))), 400, cab)
        entrar_pc.terminar()
        return HTMLResponse(entrar_pc.LISTO % ("Listo, ya entraste", "Volvé a la ventana de Timai Desktop. Esta pestaña la podés cerrar."), 200, cab)

    @app.get("/conectores/vuelta")
    def conector_vuelta(req: Request):
        """El navegador vuelve de dar permiso en Notion, Trello…"""
        cab = {"Referrer-Policy": "no-referrer", "Cache-Control": "no-store"}
        try:
            nombre = nucleo.conectores.volver(dict(req.query_params))
        except (ErrorPermiso, ErrorMente) as e:
            return HTMLResponse(entrar_pc.LISTO % ("No se pudo conectar", html.escape(str(e))), 400, cab)
        except (OSError, ValueError, KeyError):
            return HTMLResponse(entrar_pc.LISTO % ("No se pudo conectar", "El servicio no contestó bien. Volvé a Timai y probá de nuevo."), 400, cab)
        return HTMLResponse(entrar_pc.LISTO % (html.escape(nombre) + " ya está conectado", "Volvé a la ventana de Timai Desktop. Esta pestaña la podés cerrar."), 200, cab)

    @app.post("/api/cuenta/desvincular")
    def cuenta_desvincular():
        nucleo.relay.desvincular()
        return {"cuenta": nucleo.relay.resumen(), "bloqueo": nucleo.bloqueo()}

    @app.get("/api/diagnostico")
    def diagnostico():
        """Último reporte crudo de la impresora (para depurar; no incluye el código de acceso)."""
        with nucleo.impresora._lock:
            return {"print": nucleo.impresora._crudo, "info": nucleo.impresora._info}

    @app.get("/api/cerebro")
    def cerebro_estado():
        ok, texto = nucleo.cerebro.disponible()
        return {"nombre": nucleo.cerebro.nombre, "ok": ok, "texto": texto}

    # ------------------------------------------------------------- acciones y chat
    @app.post("/api/accion/{accion}")
    async def accion(accion: str, req: Request):
        args = await _cuerpo(req) if (await req.body()) else {}
        return await run_in_threadpool(nucleo.ejecutar, accion, args)

    @app.post("/api/chat")
    async def chat(req: Request):
        texto = str((await _cuerpo(req)).get("texto") or "")[:20_000]
        return await run_in_threadpool(nucleo.chat, texto)

    @app.post("/api/voz/transcribir")
    async def transcribir(req: Request):
        """Audio grabado en la ventana → texto con Whisper de Groq."""
        audio = await req.body()
        try:
            texto = await run_in_threadpool(nucleo.transcribir, audio, req.headers.get("content-type", "audio/webm"))
            return {"ok": True, "texto": texto}
        except groq.ErrorGroq as e:
            return {"ok": False, "texto": "", "error": str(e)}

    @app.post("/api/analizar")
    async def analizar(req: Request):
        datos = await req.body()
        try:
            return await run_in_threadpool(nucleo.analizar, datos)
        except ValueError as e:
            return JSONResponse({"error": str(e)}, 400)

    @app.post("/api/subir")
    async def subir(req: Request, nombre: str, placa: int = 1, usar_ams: bool = True,
                    forzar: bool = False, solo_subir: bool = False):
        datos = await req.body()
        return await run_in_threadpool(nucleo.subir_e_imprimir, nombre, datos, placa, usar_ams, forzar, solo_subir)

    # ------------------------------------------------------------- cámara
    @app.get("/api/camara.jpg")
    def camara_foto():
        cuadro = nucleo.camara.cuadro()
        if not cuadro:
            return JSONResponse({"error": nucleo.camara.error or "Sin imagen todavía"}, 503)
        return Response(cuadro, media_type="image/jpeg", headers={"Cache-Control": "no-store"})

    @app.get("/api/camara.mjpg")
    def camara_video():
        def generar():
            for jpeg in nucleo.camara.flujo():
                yield (b"--cuadro\r\nContent-Type: image/jpeg\r\nContent-Length: "
                       + str(len(jpeg)).encode() + b"\r\n\r\n" + jpeg + b"\r\n")
        return StreamingResponse(generar(), media_type="multipart/x-mixed-replace; boundary=cuadro",
                                 headers={"Cache-Control": "no-store"})

    @app.get("/api/camara/error")
    def camara_error():
        return {"error": nucleo.camara.error}

    @app.get("/api/camara_extra/{nombre}.jpg")
    def camara_extra(nombre: str):
        if nombre not in nucleo.camaras_extra:
            return JSONResponse({"error": "no existe"}, 404)
        try:
            jpeg = nucleo.camaras_extra[nombre][1]()
        except Exception as e:
            return JSONResponse({"error": str(e)}, 503)
        return Response(jpeg or b"", media_type="image/jpeg", headers={"Cache-Control": "no-store"})

    # ------------------------------------------------------------- salir
    @app.post("/api/salir")
    def salir():
        def cerrar():
            time.sleep(0.5)
            nucleo.detener()
            os._exit(0)
        threading.Thread(target=cerrar, daemon=True).start()
        return {"ok": True}

    app.include_router(crear_rutas(nucleo))
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
    return app
