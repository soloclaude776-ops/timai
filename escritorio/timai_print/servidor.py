"""Servidor local (solo 127.0.0.1) que sirve la interfaz y la API de la app de escritorio."""

import asyncio
import logging
import os
import threading
import time
from pathlib import Path

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

from . import VERSION, groq
from .impresora import descubrir
from .impresora.bambu import serie_desde_certificado
from .relay_cliente import ErrorRelay
from .rutas import crear_rutas

log = logging.getLogger("timai.servidor")
WEB = Path(__file__).parent / "web"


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
        abre_ventana = ruta == "/" and req.headers.get("sec-fetch-mode") == "navigate"
        if not _es_local(req.headers) or (ajeno and not abre_ventana):
            return JSONResponse({"error": "Pedido no permitido."}, 403)
        resp = await seguir(req)
        resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        if not ruta.startswith("/api/"):
            resp.headers.setdefault("Cache-Control", "no-cache")   # al actualizar la app no queda la ventana vieja
        return resp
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

    @app.on_event("startup")
    async def _inicio():
        estado_loop["loop"] = asyncio.get_running_loop()

    def foto_inicial():
        return {
            "version": VERSION,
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
            "funciones": nucleo.relay.funciones(),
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

        async def emisor():
            while True:
                await w.send_json(await q.get())

        tarea = asyncio.create_task(emisor())
        try:
            await w.send_json({"tipo": "hola", "datos": foto_inicial()})
            while True:
                await w.receive_text()
        except WebSocketDisconnect:
            pass
        finally:
            clientes.discard(q)
            tarea.cancel()

    # ------------------------------------------------------------- estado y config
    @app.get("/api/estado")
    def estado():
        return foto_inicial()

    @app.post("/api/config")
    async def guardar_config(req: Request):
        cambios = await req.json()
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
        d = await req.json()
        try:
            res = await run_in_threadpool(nucleo.relay.vincular, d.get("url"), d.get("email", ""), d.get("clave", ""),
                                          d.get("crear") or "auto", d.get("nombre") or "Mi impresora")
        except ErrorRelay as e:
            return JSONResponse({"error": str(e)}, 400)
        return {"cuenta": res, "bloqueo": nucleo.bloqueo()}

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
        args = await req.json() if (await req.body()) else {}
        return await run_in_threadpool(nucleo.ejecutar, accion, args)

    @app.post("/api/chat")
    async def chat(req: Request):
        texto = (await req.json()).get("texto", "")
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
