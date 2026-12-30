"""Servidor de Timai.

- La app de escritorio se conecta SALIENDO hacia acá por WebSocket (/ws/equipo): el cliente no toca el router.
- Los celulares (PWA) se conectan a /ws/app con su sesión y ven sus PC (y la impresora, si hay) en tiempo real.
- Acá viven las cuentas, el cobro manual, el panel de administrador y las notificaciones push.
"""

import asyncio
import json
import logging
import os
import re
import secrets
import tempfile
import time
from datetime import date, datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

from . import acceso, buscador, charlas, cobros, creativo, cuentas, db, estudio, google_id, ia, leer_aparte, lectura, mente, push, redes, respaldo, tareas, vestidor

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("relay")


class _SinLlaves(logging.Filter):
    """Los canales llevan la llave en la dirección: que no quede escrita en el registro."""
    def filter(self, r):
        if r.args and "token=" in r.getMessage():
            r.msg, r.args = re.sub(r"token=[^\s&\"']+", "token=…", r.getMessage()), ()
        return True


for _n in ("uvicorn.error", "uvicorn.access"):
    logging.getLogger(_n).addFilter(_SinLlaves())
ESTATICOS = Path(__file__).resolve().parent.parent / "static"
VERSION = "0.9.59"
SERVIDOR_NUEVO = "https://timai.187-4-210-106.sslip.io"
MAX_ARCHIVO = 60 * 1024 * 1024


# ====================================================================== hub en memoria
class Hub:
    def __init__(self):
        self.equipos = {}       # equipo_id -> {"ws", "usuario_id", "nombre", "estado", "camara": set(ws_app)}
        self.apps = {}          # usuario_id -> set(ws)
        self.pendientes = {}    # id -> Future
        self.archivos = {}      # token -> (bytes, vence, equipo_id)

    async def a_apps(self, uid, msg):
        for ws in list(self.apps.get(uid, ())):
            try:
                await ws.send_json(msg)
            except Exception:
                self.apps.get(uid, set()).discard(ws)

    def resumen_equipos(self, uid):
        lista = []
        for e in cuentas.equipos_de(uid):
            vivo = self.equipos.get(e["id"])
            lista.append({"id": e["id"], "nombre": e["nombre"], "conectado": bool(vivo),
                          "ultimo_contacto": e["ultimo_contacto"], "estado": vivo["estado"] if vivo else None})
        return lista

    async def mandar_y_esperar(self, equipo_id, msg, timeout=60):
        vivo = self.equipos.get(equipo_id)
        if not vivo:
            return {"ok": False, "texto": "Tu PC no está conectada. Prendela y abrí Timai Desktop."}
        mid = secrets.token_hex(8)
        fut = asyncio.get_running_loop().create_future()
        self.pendientes[mid] = fut
        try:
            await vivo["ws"].send_json({**msg, "id": mid})
            return await asyncio.wait_for(fut, timeout)
        except asyncio.TimeoutError:
            return {"ok": False, "texto": "La PC no respondió a tiempo."}
        except (WebSocketDisconnect, RuntimeError):   # se cortó justo al mandarle
            return {"ok": False, "texto": "Se cortó la conexión con tu PC. Probá de nuevo en unos segundos."}
        finally:
            self.pendientes.pop(mid, None)

    async def camara(self, equipo_id, ws_app, activa):
        vivo = self.equipos.get(equipo_id)
        if not vivo:
            return
        antes = bool(vivo["camara"])
        (vivo["camara"].add if activa else vivo["camara"].discard)(ws_app)
        if antes != bool(vivo["camara"]):
            try:
                await vivo["ws"].send_json({"tipo": "camara", "activa": bool(vivo["camara"])})
            except (WebSocketDisconnect, RuntimeError):   # la PC se fue: su propia conexión ordena lo demás
                pass


hub = Hub()
app = FastAPI(title="Timai", version=VERSION, docs_url=None, redoc_url=None)
# timaitec.com (la web de la marca) usa /api para «Mi cuenta» y el buzón de ideas
WEB_ORIGENES = ["https://timaitec.com", "https://www.timaitec.com", "http://127.0.0.1:8790", "http://localhost:8790"]
app.add_middleware(CORSMiddleware, allow_origins=WEB_ORIGENES, allow_methods=["GET", "POST"],
                   allow_headers=["Authorization", "Content-Type"], max_age=86400)


CABECERAS = {
    "Strict-Transport-Security": "max-age=31536000", "X-Content-Type-Options": "nosniff", "X-Frame-Options": "SAMEORIGIN", "Referrer-Policy": "no-referrer",
    # Sin script-src: la vista previa hereda esta regla y sus páginas dejarían de andar. frame-src: una página hecha por la IA no puede irse a otro sitio.
    "Content-Security-Policy": "frame-src 'self'; frame-ancestors 'self'; base-uri 'self'; object-src 'none'"}
CERRADA = ("default-src 'self'; img-src 'self' data: https://timaitec.com/redes/; style-src 'self' 'unsafe-inline'; connect-src 'self'; "
           "frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'")   # /admin no muestra páginas ajenas


@app.middleware("http")
async def _mudanza(req: Request, call_next):
    """El servidor viejo (Render) manda a los navegadores a la dirección nueva; la API sigue respondiendo."""
    if os.environ.get("RENDER") and req.method == "GET" and req.url.path in ("/", "/admin"):
        return RedirectResponse(SERVIDOR_NUEVO + req.url.path, status_code=307, headers={"Cache-Control": "no-store"})
    r = await call_next(req)
    if req.url.path == "/admin":
        r.headers["Content-Security-Policy"] = CERRADA
    for k, v in CABECERAS.items():
        r.headers.setdefault(k, v)
    return r


# ====================================================================== utilidades
def _token(req: Request):
    auth = req.headers.get("authorization", "")
    return auth[7:] if auth.lower().startswith("bearer ") else ""


def _usuario(req: Request):
    u = cuentas.usuario_por_sesion(_token(req))
    if not u:
        raise HTTPException(401, "Iniciá sesión.")
    return u


def _dueno(req: Request):
    """El usuario de una sesión (web, celular) o el dueño de una PC vinculada (Timai Desktop)."""
    u = cuentas.usuario_por_sesion(_token(req))
    if not u:
        eq = cuentas.equipo_por_token(_token(req))
        u = cuentas.usuario(eq["usuario_id"]) if eq else None
    if not u:
        raise HTTPException(401, "Iniciá sesión.")
    return u


def _admin(req: Request):
    u = _usuario(req)
    if not u["es_admin"]:
        raise HTTPException(403, "Solo para el administrador.")
    return u


def _equipo_propio(u, equipo_id):
    if not any(e["id"] == equipo_id for e in cuentas.equipos_de(u["id"])):
        raise HTTPException(404, "Esa PC no es tuya.")


def _exigir_pago(u):
    info = cuentas.estado_cuenta(u)
    if not info["puede_usar"]:
        raise HTTPException(402, "Tu suscripción venció. Renovala para seguir usando Timai.")
    return info


@app.exception_handler(cuentas.ErrorCuenta)
async def _error_cuenta(req, e):
    return JSONResponse({"detail": str(e)}, 400)


@app.exception_handler(OverflowError)
async def _error_numero(req, e):
    return JSONResponse({"detail": "Ese número no existe."}, 404)   # un id imposible en la dirección


@app.on_event("startup")
async def _inicio():
    db.crear_tablas()
    push.clave_publica()  # genera las claves VAPID si no existen
    asyncio.create_task(_tareas_diarias())
    if not os.environ.get("RENDER"):   # las tareas programadas las corre un solo servidor: el del VPS
        app.state.girando = asyncio.create_task(reloj.girar())
        app.state.respaldo = asyncio.create_task(reloj_respaldo.girar())
        app.state.redes = asyncio.create_task(reloj_redes.girar())
    log.info("Relay listo (base: %s)", db.URL.split("@")[-1])


async def _tareas_diarias():
    """Cada hora: avisa por push a quien le vence el pago en 3 días."""
    while True:
        try:
            if db.ajuste("modo") == "pago":
                for u in await run_in_threadpool(cuentas.por_vencer_en, 3):
                    await run_in_threadpool(
                        push.enviar, u["id"], "Tu suscripción vence en 3 días",
                        f"Tu Timai vence el {u['pagado_hasta']}. Renovalo para seguir usándolo.",
                        "/?pago=1", "vencimiento")
                    cuentas.marcar_avisado(u["id"], u["pagado_hasta"])
                    for ws_eq in [v["ws"] for v in hub.equipos.values() if v["usuario_id"] == u["id"]]:
                        await ws_eq.send_json({"tipo": "cuenta", "cuenta": cuentas.estado_cuenta(u)})
            ahora = time.time()
            for t, (_, vence, _) in list(hub.archivos.items()):
                if vence < ahora:
                    hub.archivos.pop(t, None)
        except Exception:
            log.exception("Falló la tarea periódica")
        await asyncio.sleep(3600)


# ====================================================================== cuentas
@app.get("/api/salud")
def salud():
    return {"ok": True, "version": VERSION, "equipos_conectados": len(hub.equipos)}


_fallos = {}   # (ip, email) o ip -> [cuándo falló]


def _entrar_con_freno(req, email, clave):
    """cuentas.login, pero frena a quien prueba contraseñas: 8 por email o 40 en total cada 10 minutos por conexión."""
    ip = req.client.host if req.client else "?"   # uvicorn ya toma la dirección real que le pasa nginx
    llaves, ahora = [((ip, email.lower()[:200]), 8), (ip, 40)], time.time()
    for k in [k for k, v in _fallos.items() if ahora - v[-1] > 600]:
        _fallos.pop(k, None)
    for k, tope in llaves:
        if len([t for t in _fallos.get(k, []) if ahora - t < 600]) >= tope:
            raise HTTPException(429, "Muchos intentos seguidos. Esperá 10 minutos y probá de nuevo.")
    try:
        uid = cuentas.login(email, clave)
    except cuentas.ErrorCuenta:
        for k, _ in llaves:
            _fallos.setdefault(k, []).append(ahora)
        raise
    _fallos.pop(llaves[0][0], None)
    return uid


@app.post("/api/registro")
async def registro(req: Request):
    d = await _json(req, 2000)
    acceso.cuenta_nueva(req)
    uid = await run_in_threadpool(cuentas.registrar, d.get("email"), d.get("clave"))
    token = cuentas.crear_sesion(uid)
    return {"token": token, "cuenta": cuentas.estado_cuenta(cuentas.usuario(uid))}


@app.post("/api/login")
async def login(req: Request):
    d = await _json(req, 2000)
    uid = await run_in_threadpool(_entrar_con_freno, req, str(d.get("email") or "").strip(), str(d.get("clave") or ""))
    return {"token": cuentas.crear_sesion(uid), "cuenta": cuentas.estado_cuenta(cuentas.usuario(uid))}


@app.post("/api/entrar")
async def entrar(req: Request):
    """Un solo paso: si la cuenta existe entra, si no existe la crea."""
    d = await _json(req, 2000)
    email, clave = str(d.get("email") or "").strip(), str(d.get("clave") or "")
    if await run_in_threadpool(cuentas.existe_email, email):
        try:
            uid = await run_in_threadpool(_entrar_con_freno, req, email, clave)
        except cuentas.ErrorCuenta:
            raise cuentas.ErrorCuenta("La contraseña no es correcta para ese email.")
    else:
        if d.get("preguntar"):      # un email mal escrito no crea una cuenta vacía sin querer
            raise HTTPException(409, "NUEVA")
        acceso.cuenta_nueva(req)
        uid = await run_in_threadpool(cuentas.registrar, email, clave)
    return {"token": cuentas.crear_sesion(uid), "cuenta": cuentas.estado_cuenta(cuentas.usuario(uid))}


@app.post("/api/logout")
async def logout(req: Request):
    llave = _token(req)
    u = await run_in_threadpool(cuentas.usuario_por_sesion, llave)
    await run_in_threadpool(cuentas.cerrar_sesion, llave)
    for ws in list(hub.apps.get(u["id"], ()) if u else ()):
        if getattr(ws.state, "llave", "") == llave:   # el canal abierto de ese teléfono también se cierra
            try:
                await ws.close(4001)
            except Exception:
                pass
    return {"ok": True}


@app.get("/api/cuenta")
def cuenta(req: Request):
    u = _usuario(req)
    return {"cuenta": cuentas.estado_cuenta(u), "equipos": hub.resumen_equipos(u["id"]),
            "vapid": push.clave_publica(), "entra_con": acceso.entra_con(u)}


# ====================================================================== equipos
@app.post("/api/equipos/vincular")
async def vincular(req: Request):
    """La app de escritorio manda email + contraseña una sola vez y recibe su token de equipo."""
    d = await _json(req, 2000)
    email, clave = str(d.get("email") or "").strip(), str(d.get("clave") or "")
    if d.get("crear") == "preguntar":
        if not await run_in_threadpool(cuentas.existe_email, email):
            raise HTTPException(409, "NUEVA")
        d["crear"] = False
    if d.get("crear") == "auto":  # un solo botón «Entrar»: si la cuenta no existe, se crea
        d["crear"] = not await run_in_threadpool(cuentas.existe_email, email)
    try:
        if d.get("crear"):
            acceso.cuenta_nueva(req)
            uid = await run_in_threadpool(cuentas.registrar, email, clave)
        else:
            uid = await run_in_threadpool(_entrar_con_freno, req, email, clave)
    except cuentas.ErrorCuenta as e:
        # «Crear cuenta» con un email que ya existe: si la contraseña coincide, se vincula igual.
        if d.get("crear") and "Ya hay una cuenta" in str(e):
            try:
                uid = await run_in_threadpool(_entrar_con_freno, req, email, clave)
            except cuentas.ErrorCuenta:
                raise cuentas.ErrorCuenta("Ese email ya tiene cuenta, pero la contraseña no coincide. "
                                          "Tocá «Entrar» con la contraseña de esa cuenta.")
        elif not d.get("crear") and "incorrectos" in str(e):
            existe = await run_in_threadpool(cuentas.existe_email, email)
            raise cuentas.ErrorCuenta("La contraseña no es correcta para ese email." if existe else
                                      "No hay ninguna cuenta con ese email. Tocá «Crear cuenta».")
        else:
            raise
    eid, token = await run_in_threadpool(cuentas.vincular_equipo, uid, d.get("nombre") or "Mi PC", set(hub.equipos))
    return {"equipo_id": eid, "token": token, "cuenta": cuentas.estado_cuenta(cuentas.usuario(uid))}


@app.delete("/api/equipos/{eid}")
async def desvincular(eid: int, req: Request):
    u = await run_in_threadpool(_usuario, req)
    await run_in_threadpool(cuentas.borrar_equipo, u["id"], eid)
    vivo = hub.equipos.get(eid)
    if vivo and vivo["usuario_id"] == u["id"]:
        try:
            await vivo["ws"].close(4001)
        except Exception:
            pass
    return {"ok": True}


@app.post("/api/equipos/{eid}/archivo")
async def subir_archivo(eid: int, req: Request, nombre: str, placa: int = 1, usar_ams: bool = True,
                        forzar: bool = False):
    """El celular sube un .3mf; la PC lo baja de acá y lo manda a la impresora."""
    u = _usuario(req)
    _equipo_propio(u, eid)
    _exigir_pago(u)
    if eid not in hub.equipos:
        return {"ok": False, "texto": "Tu PC no está conectada. Prendela y abrí Timai Desktop."}
    datos = await _cuerpo(req, MAX_ARCHIVO, "El archivo es muy grande (máximo 60 MB).")
    token = secrets.token_urlsafe(24)
    hub.archivos[token] = (datos, time.time() + 900, eid)
    try:
        return await hub.mandar_y_esperar(eid, {"tipo": "archivo", "url": f"/api/archivos/{token}", "nombre": nombre,
                                                "placa": placa, "usar_ams": usar_ams, "forzar": forzar}, timeout=300)
    finally:
        hub.archivos.pop(token, None)


@app.get("/api/archivos/{token}")
def bajar_archivo(token: str, req: Request):
    eq = cuentas.equipo_por_token(_token(req))
    item = hub.archivos.get(token)
    if not eq or not item or item[2] != eq["id"]:
        raise HTTPException(404, "No existe")
    hub.archivos.pop(token, None)
    return Response(item[0], media_type="application/octet-stream")


# ====================================================================== push
@app.post("/api/push/suscribir")
async def push_suscribir(req: Request):
    u = await run_in_threadpool(_usuario, req)
    await run_in_threadpool(push.suscribir, u["id"], await _json(req, 5000))
    return {"ok": True}


@app.post("/api/push/probar")
def push_probar(req: Request):
    u = _usuario(req)
    acceso.freno(("probar", u["id"]), 5, 600)
    n = push.enviar(u["id"], "Timai", "Los avisos funcionan.", "/", "prueba")
    return {"ok": n > 0, "enviados": n}


@app.post("/api/push/desuscribir")
async def push_desuscribir(req: Request):
    """Al cerrar sesión, este teléfono deja de recibir los avisos de la cuenta."""
    u = await run_in_threadpool(_usuario, req)
    await run_in_threadpool(push.desuscribir, str((await _json(req, 5000)).get("endpoint") or ""), u["id"])
    return {"ok": True}


# ====================================================================== administrador
@app.get("/api/admin")
def admin_datos(req: Request):
    _admin(req)
    a = db.todos_los_ajustes()
    return {"usuarios": cuentas.listar_usuarios(),
            "ajustes": {k: v for k, v in a.items() if not k.startswith("_")},
            "conectados": [{"equipo": k, "usuario_id": v["usuario_id"], "nombre": v["nombre"]}
                           for k, v in hub.equipos.items()]}


@app.post("/api/admin/ajustes")
async def admin_ajustes(req: Request):
    _admin(req)
    d = await _json(req)
    for clave in db.AJUSTES_POR_DEFECTO:
        if clave in d:
            valor = str(d[clave]).strip()
            if clave == "modo" and valor not in ("beta", "pago"):
                raise HTTPException(400, "Modo inválido")
            db.guardar_ajuste(clave, valor)
    await _avisar_cuentas_a_todos()
    return {"ok": True, "ajustes": {k: v for k, v in db.todos_los_ajustes().items() if not k.startswith("_")}}


@app.get("/api/admin/ia")
def admin_ia(req: Request):
    _admin(req)
    return ia.estado()


@app.post("/api/admin/ia")
async def admin_ia_cambiar(req: Request):
    """Conecta la clave de Groq, la prende o la apaga, y cambia el tope por cuenta."""
    await run_in_threadpool(_admin, req)
    d = await _json(req)
    if d.get("clave"):
        await run_in_threadpool(ia.conectar, d["clave"])
    await run_in_threadpool(ia.configurar, d)
    return await run_in_threadpool(ia.estado)


@app.get("/api/admin/estudio")
def admin_estudio(req: Request):
    _admin(req)
    return estudio.estado()


@app.post("/api/admin/estudio")
async def admin_estudio_cambiar(req: Request):
    """La segunda IA gratis: imágenes y respaldo del chat."""
    await run_in_threadpool(_admin, req)
    d = await _json(req, 2000)
    try:
        await run_in_threadpool(lambda: estudio.quitar() if d.get("borrar") else estudio.conectar(d.get("cuenta"), d.get("clave")))
    except estudio.ErrorEstudio as e:
        raise HTTPException(400, str(e))
    return await run_in_threadpool(estudio.estado)


@app.post("/api/admin/estudio/probar")
def admin_estudio_probar(req: Request):
    _admin(req)
    try:
        return {"imagen": estudio.dibujar("Un robot chiquito turquesa que saluda, con una pantalla oscura de cara y dos ojos redondeados", "cuadrada")}
    except estudio.ErrorEstudio as e:
        raise HTTPException(503, str(e))


@app.get("/api/admin/cobros")
def admin_cobros(req: Request):
    _admin(req)
    return cobros.estado()


@app.post("/api/admin/cobros")
async def admin_cobros_cambiar(req: Request):
    """Mercado Pago. Conectarlo no prende el cobro: eso lo hace «Modo pago»."""
    await run_in_threadpool(_admin, req)
    d = await _json(req, 2000)
    try:
        await run_in_threadpool(lambda: cobros.quitar() if d.get("borrar") else cobros.conectar(d.get("clave"), d.get("firma")))
    except cobros.ErrorCobro as e:
        raise HTTPException(400, str(e))
    return await run_in_threadpool(cobros.estado)


def _avisar_redes(motivo):
    for uid in cuentas.administradores():
        push.enviar(uid, "No salió la publicación de Instagram", motivo)


reloj_redes = redes.Reloj(_avisar_redes)


@app.get("/api/admin/redes")
def admin_redes(req: Request):
    _admin(req)
    return redes.estado()


@app.post("/api/admin/redes")
async def admin_redes_cambiar(req: Request):
    """Instagram de Timai: conectar, prender, días y hora, o publicar una ya. Nada sale si el administrador no lo prendió."""
    await run_in_threadpool(_admin, req)
    d = await _json(req, 3000)
    try:
        if d.get("ya"):
            await reloj_redes.ahora()
        elif d.get("clave"):
            await run_in_threadpool(redes.conectar, d["clave"])
        else:
            await run_in_threadpool(redes.cambiar, d)
    except redes.ErrorRedes as e:
        raise HTTPException(400, str(e))
    reloj_redes.despertar()
    return await run_in_threadpool(redes.estado)


@app.post("/api/cobros/pagar")
def cobros_pagar(req: Request):
    u = _dueno(req)
    if db.ajuste("modo") != "pago":
        raise HTTPException(400, "Timai es gratis por ahora: no hay nada que pagar.")
    try:
        return {"url": cobros.enlace(u, f"https://{req.url.netloc}")}
    except cobros.ErrorCobro as e:
        raise HTTPException(503, str(e))


@app.post("/api/cobros/aviso")
async def cobros_aviso(req: Request):
    """Mercado Pago avisa que algo pasó con un pago. Se comprueba la firma y después se le pregunta a Mercado Pago."""
    q = req.query_params
    dato = q.get("data.id") or ""
    if q.get("type") != "payment" or not dato:
        return {"ok": True}   # otros avisos no interesan
    if not await run_in_threadpool(cobros.firmado, req.headers.get("x-signature"), req.headers.get("x-request-id"), dato):
        raise HTTPException(401, "Aviso sin firma válida.")
    try:
        uid = await run_in_threadpool(cobros.confirmar, dato)
    except (OSError, ValueError, KeyError, cobros.ErrorCobro):
        raise HTTPException(503, "Ahora no puedo confirmarlo.")   # Mercado Pago vuelve a avisar
    if uid:
        await _avisar_cuentas_a_todos()
    return {"ok": True}


@app.get("/api/admin/google")
def admin_google(req: Request):
    _admin(req)
    return {"cliente": google_id.cliente(), "vuelta": acceso.WEB + "/cuenta"}


@app.post("/api/admin/google")
async def admin_google_cambiar(req: Request):
    await run_in_threadpool(_admin, req)
    d = await _json(req, 2000)
    try:
        await run_in_threadpool(google_id.guardar_cliente, d.get("cliente"))
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"cliente": google_id.cliente(), "vuelta": acceso.WEB + "/cuenta"}


@app.post("/api/admin/ia/probar")
def admin_ia_probar(req: Request):
    _admin(req)
    return ia.probar()


@app.post("/api/admin/usuarios/{uid}/pagado")
async def admin_pagado(uid: int, req: Request):
    _admin(req)
    d = await _json(req)
    hasta = cuentas.marcar_pagado(uid, d.get("hasta"), int(d.get("dias") or 30))
    await _avisar_cuenta(uid)
    return {"ok": True, "pagado_hasta": hasta}


async def _avisar_cuenta(uid):
    u = cuentas.usuario(uid)
    if not u:
        return
    info = cuentas.estado_cuenta(u)
    await hub.a_apps(uid, {"tipo": "cuenta", "cuenta": info})
    for v in list(hub.equipos.values()):
        if v["usuario_id"] == uid:
            try:
                await v["ws"].send_json({"tipo": "cuenta", "cuenta": info})
            except Exception:
                pass


async def _avisar_cuentas_a_todos():
    uids = {v["usuario_id"] for v in hub.equipos.values()} | set(hub.apps)
    for uid in uids:
        await _avisar_cuenta(uid)


# ====================================================================== WebSocket: app de escritorio
NOTIFICAR = {
    "impresion_fin": lambda d: {
        "ok": ("¡Tu pieza terminó!", f"«{d.get('nombre')}» está lista."),
        "fallo": ("La impresión falló", f"«{d.get('nombre')}» falló. Revisá la impresora."),
        "cancelada": ("Impresión cancelada", f"«{d.get('nombre')}» se canceló."),
    }.get(d.get("resultado"), ("Impresión terminada", d.get("nombre", ""))),
    "firmware_nuevo": lambda d: ("Firmware nuevo", f"Hay firmware {d.get('nueva')} para tu impresora."),
}


@app.websocket("/ws/equipo")
async def ws_equipo(ws: WebSocket):
    await ws.accept()
    eq = await run_in_threadpool(cuentas.equipo_por_token, ws.query_params.get("token", ""))
    if not eq:
        await ws.send_json({"tipo": "error", "texto": "Token de equipo inválido. Volvé a vincular la cuenta."})
        await ws.close(4001)
        return
    eid, uid = eq["id"], eq["usuario_id"]
    anterior = hub.equipos.get(eid)
    if anterior:
        try:
            await anterior["ws"].close(4002)
        except Exception:
            pass
    yo = hub.equipos[eid] = {"ws": ws, "usuario_id": uid, "nombre": eq["nombre"], "estado": None, "camara": set()}
    try:   # el saludo va adentro: si la PC se corta acá, no puede quedar como conectada
        cuenta = await run_in_threadpool(lambda: cuentas.estado_cuenta(cuentas.usuario(uid)))
        await ws.send_json({"tipo": "hola", "equipo_id": eid, "cuenta": cuenta})
        await hub.a_apps(uid, {"tipo": "equipos", "equipos": await run_in_threadpool(hub.resumen_equipos, uid)})
        log.info("Equipo %s conectado (usuario %s)", eid, uid)
        asyncio.create_task(_ponerse_al_dia(uid))
        while True:
            m = await ws.receive_json()
            if not isinstance(m, dict):
                continue
            t = m.get("tipo")
            if t == "estado":
                yo["estado"] = m.get("datos")
                await hub.a_apps(uid, {"tipo": "estado", "equipo": eid, "datos": m.get("datos")})
            elif t == "respuesta":
                fut = hub.pendientes.get(m.get("id"))
                if fut and not fut.done():
                    fut.set_result(m.get("resultado"))
            elif t == "cuadro":
                for w in list(yo["camara"]):
                    try:
                        await w.send_json({"tipo": "cuadro", "equipo": eid, "jpeg": m.get("jpeg")})
                    except Exception:
                        yo["camara"].discard(w)
            elif t == "evento":
                await _evento_equipo(eid, uid, m.get("evento"), m.get("datos"))
            elif t == "ping":
                await ws.send_json({"tipo": "pong"})
    except (WebSocketDisconnect, RuntimeError, json.JSONDecodeError):
        pass
    finally:
        if hub.equipos.get(eid, {}).get("ws") is ws:
            hub.equipos.pop(eid, None)
            await hub.a_apps(uid, {"tipo": "equipos", "equipos": await run_in_threadpool(hub.resumen_equipos, uid)})
        log.info("Equipo %s desconectado", eid)


async def _evento_equipo(eid, uid, evento, datos):
    await hub.a_apps(uid, {"tipo": "evento", "equipo": eid, "evento": evento, "datos": datos})
    if evento in NOTIFICAR and datos:
        titulo, cuerpo = NOTIFICAR[evento](datos)
        await run_in_threadpool(push.enviar, uid, titulo, cuerpo, f"/?equipo={eid}", f"{evento}-{eid}")
    elif evento == "pregunta_retiro" and datos and not datos.get("programado_para"):
        await run_in_threadpool(
            push.enviar, uid, "¿La saco?", datos.get("texto") or "Terminó la pieza. ¿La saco?",
            f"/?equipo={eid}&retiro=1", f"retiro-{eid}",
            [{"action": "si", "title": "Sí, sacala"}, {"action": "no", "title": "No"},
             {"action": "luego", "title": "En 10 min"}])


# ====================================================================== WebSocket: celulares
@app.websocket("/ws/app")
async def ws_app(ws: WebSocket):
    await ws.accept()
    u = await run_in_threadpool(cuentas.usuario_por_sesion, ws.query_params.get("token", ""))
    if not u:
        await ws.send_json({"tipo": "error", "texto": "Sesión vencida. Iniciá sesión de nuevo."})
        await ws.close(4001)
        return
    uid, ws.state.llave = u["id"], ws.query_params.get("token", "")
    hub.apps.setdefault(uid, set()).add(ws)
    en_curso = set()

    async def comando(m, eid):
        """Cada orden va por su lado: «Cancelar» no espera a que termine un chat largo."""
        info = await run_in_threadpool(lambda: cuentas.estado_cuenta(cuentas.usuario(uid)))
        if not info["puede_usar"]:
            res = {"ok": False, "texto": "Tu suscripción venció. Renovala para seguir usando Timai.", "pago": True}
        else:
            res = await hub.mandar_y_esperar(eid, {"tipo": "comando", "accion": m.get("accion"), "args": m.get("args") or {}}, timeout=120)
        try:
            await ws.send_json({"tipo": "respuesta", "id": m.get("id"), "resultado": res})
        except Exception:   # ya cerró
            pass
    hola = await run_in_threadpool(lambda: {"tipo": "hola", "cuenta": cuentas.estado_cuenta(u),
                                             "equipos": hub.resumen_equipos(uid)})
    try:
        await ws.send_json(hola)
        while True:
            m = await ws.receive_json()
            if not isinstance(m, dict):
                continue
            t = m.get("tipo")
            eid = m.get("equipo")
            if t == "ping":
                await ws.send_json({"tipo": "pong"})
                continue
            if eid not in hub.equipos or hub.equipos[eid]["usuario_id"] != uid:
                if t == "comando":
                    await ws.send_json({"tipo": "respuesta", "id": m.get("id"),
                                        "resultado": {"ok": False, "texto": "Tu PC no está conectada. Prendela y abrí Timai Desktop."}})
                continue
            if t == "comando":
                if len(en_curso) >= 8:
                    await ws.send_json({"tipo": "respuesta", "id": m.get("id"), "resultado": {"ok": False, "texto": "Esperá a que termine lo anterior."}})
                    continue
                x = asyncio.create_task(comando(m, eid))
                en_curso.add(x)
                x.add_done_callback(en_curso.discard)
            elif t == "camara":
                info = await run_in_threadpool(lambda: cuentas.estado_cuenta(cuentas.usuario(uid)))
                if info["puede_usar"]:
                    await hub.camara(eid, ws, bool(m.get("activa")))
    except (WebSocketDisconnect, RuntimeError, json.JSONDecodeError):
        pass
    finally:
        hub.apps.get(uid, set()).discard(ws)
        for eid in [k for k, v in hub.equipos.items() if ws in v["camara"]]:   # copia: mientras espera se puede ir otra PC
            await hub.camara(eid, ws, False)


# ====================================================================== visitas de timaitec.com
def _limpio(v, n):
    return str(v or "")[:n]


def _navegador(ua):
    ua = ua or ""
    disp = "celular" if ("Mobi" in ua or "iPhone" in ua) else "tablet" if ("iPad" in ua or "Tablet" in ua) else "compu"
    for clave, nombre in (("Edg/", "Edge"), ("OPR/", "Opera"), ("SamsungBrowser", "Samsung"), ("Firefox/", "Firefox"),
                          ("CriOS", "Chrome"), ("Chrome/", "Chrome"), ("Safari/", "Safari")):
        if clave in ua:
            break
    else:
        nombre = "otro"
    so = ("Windows" if "Windows" in ua else "Android" if "Android" in ua else "iOS" if ("iPhone" in ua or "iPad" in ua)
          else "Mac" if "Mac OS" in ua else "Linux" if "Linux" in ua else "")
    return disp, f"{nombre} {so}".strip()


@app.post("/api/visita")
async def registrar_visita(req: Request):
    """La manda la web (sendBeacon) SOLO si el visitante aceptó las cookies de analítica."""
    acceso.freno(("visita", acceso.ip(req)), 120, 600)
    try:
        d = json.loads(await _cuerpo(req, 4000) or b"{}")
    except (HTTPException, ValueError):
        return Response(status_code=204)
    if not isinstance(d, dict):
        return Response(status_code=204)
    vid = _limpio(d.get("v"), 40)
    if not vid or not vid.replace("-", "").isalnum():
        return Response(status_code=204)
    disp, nav = _navegador(req.headers.get("user-agent"))
    fila = {"creado_en": time.time(), "visitante": vid, "pagina": _limpio(d.get("p"), 200),
            "referencia": _limpio(d.get("r"), 300), "zona": _limpio(d.get("z"), 60), "idioma": _limpio(d.get("i"), 20),
            "dispositivo": disp, "navegador": nav, "pantalla": _limpio(d.get("s"), 20), "campania": _limpio(d.get("c"), 120)}

    def guardar():
        with db.motor.begin() as c:
            c.execute(db.insert(db.visitas).values(**fila))
    await run_in_threadpool(guardar)
    return Response(status_code=204)


@app.get("/api/admin/visitas")
def admin_visitas(req: Request, dias: int = 30):
    _admin(req)
    desde = time.time() - max(1, min(dias, 365)) * 86400
    with db.motor.connect() as c:
        filas = [dict(f._mapping) for f in c.execute(
            db.select(db.visitas).where(db.visitas.c.creado_en >= desde).order_by(db.visitas.c.creado_en.desc()).limit(5000))]

    def contar(clave, n=10):
        cuenta = {}
        for f in filas:
            k = f[clave] or "—"
            cuenta[k] = cuenta.get(k, 0) + 1
        return sorted(cuenta.items(), key=lambda x: -x[1])[:n]

    por_dia = {}
    for f in filas:
        dia = time.strftime("%Y-%m-%d", time.gmtime(f["creado_en"] - 3 * 3600))  # hora de Uruguay
        por_dia[dia] = por_dia.get(dia, 0) + 1
    return {"total": len(filas), "visitantes": len({f["visitante"] for f in filas}),
            "por_dia": sorted(por_dia.items()), "paginas": contar("pagina"), "zonas": contar("zona"),
            "referencias": contar("referencia"), "dispositivos": contar("dispositivo"), "navegadores": contar("navegador"),
            "campanias": contar("campania"), "ultimas": filas[:100]}


# ====================================================================== buzón de ideas de timaitec.com
_ideas_recientes = {}  # ip -> [tiempos]; solo en memoria, para frenar spam (la IP no se guarda)


def _cors_web(req: Request, resp: Response):
    return resp  # el CORS lo pone CORSMiddleware


@app.post("/api/idea")
async def recibir_idea(req: Request):
    """Formulario «Estaría bueno que…» de la web. Body text/plain con JSON (sin preflight)."""
    try:
        d = json.loads(await _cuerpo(req, 20_000) or b"{}")
        d["web"] = d.get("web")
    except (HTTPException, ValueError, TypeError, AttributeError):
        return _cors_web(req, JSONResponse({"detail": "Datos inválidos."}, status_code=400))
    if d.get("web"):  # campo trampa: lo completan solo los robots
        return _cors_web(req, Response(status_code=204))
    idea = str(d.get("idea") or "").strip()[:2000]
    if len(idea) < 5:
        return _cors_web(req, JSONResponse({"detail": "Escribí tu idea."}, status_code=400))
    ip = acceso.ip(req)
    ahora = time.time()
    lista = [t for t in _ideas_recientes.get(ip, []) if ahora - t < 600]
    if len(lista) >= 5:
        return _cors_web(req, JSONResponse({"detail": "Demasiadas ideas seguidas."}, status_code=429))
    lista.append(ahora)
    _ideas_recientes[ip] = lista
    if len(_ideas_recientes) > 5000:
        _ideas_recientes.clear()
    email = _limpio(d.get("email"), 120).strip()
    if email and ("@" not in email or " " in email):
        email = ""
    fila = {"creado_en": ahora, "tema": _limpio(d.get("tema"), 80), "idea": idea, "nombre": _limpio(d.get("nombre"), 80).strip(),
            "email": email, "pagina": _limpio(d.get("pagina"), 200), "leida": 0}

    def guardar():
        with db.motor.begin() as c:
            c.execute(db.insert(db.ideas).values(**fila))
    await run_in_threadpool(guardar)
    return _cors_web(req, Response(status_code=204))


@app.get("/api/admin/ideas")
def admin_ideas(req: Request):
    _admin(req)
    with db.motor.connect() as c:
        filas = [dict(f._mapping) for f in c.execute(db.select(db.ideas).order_by(db.ideas.c.creado_en.desc()).limit(500))]
    return {"ideas": filas, "nuevas": sum(1 for f in filas if not f["leida"])}


@app.post("/api/admin/ideas/{id_}")
async def admin_marcar_idea(id_: int, req: Request):
    _admin(req)
    d = await _json(req)
    with db.motor.begin() as c:
        if d.get("borrar"):
            c.execute(db.delete(db.ideas).where(db.ideas.c.id == id_))
        else:
            c.execute(db.update(db.ideas).where(db.ideas.c.id == id_).values(leida=1 if d.get("leida") else 0))
    return {"ok": True}


# ====================================================================== «avisame cuando salga» (Mi cuenta en timaitec.com)
PRODUCTOS_AVISO = {"tech", "glasses", "module", "cam", "plug", "sense", "dry", "button",
                   # funciones del laboratorio de Timai Desktop
                   "imagenes", "ia_nube", "modelo_propio", "busqueda", "conectores", "terminal", "navegador",
                   "memoria_compartida", "robot", "mac"}


def _avisos_de(uid):
    with db.motor.connect() as c:
        return sorted({f[0] for f in c.execute(db.select(db.avisos.c.producto).where(db.avisos.c.usuario_id == uid))})


@app.get("/api/cuenta/avisos")
def ver_avisos(req: Request):
    u = _dueno(req)
    return {"productos": _avisos_de(u["id"])}


@app.post("/api/cuenta/avisos")
async def cambiar_aviso(req: Request):
    u = _dueno(req)
    d = await _json(req)
    prod = str(d.get("producto") or "")
    if prod not in PRODUCTOS_AVISO:
        raise HTTPException(400, "Producto desconocido.")

    def guardar():
        with db.motor.begin() as c:
            c.execute(db.delete(db.avisos).where(db.avisos.c.usuario_id == u["id"], db.avisos.c.producto == prod))
            if d.get("activo"):
                c.execute(db.insert(db.avisos).values(usuario_id=u["id"], producto=prod, creado_en=time.time()))
    await run_in_threadpool(guardar)
    return {"productos": _avisos_de(u["id"])}


@app.get("/api/admin/avisos")
def admin_avisos(req: Request):
    _admin(req)
    with db.motor.connect() as c:
        filas = c.execute(db.select(db.avisos.c.producto, db.usuarios.c.email)
                          .join_from(db.avisos, db.usuarios, db.avisos.c.usuario_id == db.usuarios.c.id)).all()
    por = {}
    for prod, email in filas:
        por.setdefault(prod, []).append(email)
    return {"productos": sorted(([k, sorted(v)] for k, v in por.items()), key=lambda x: -len(x[1]))}


# ====================================================================== tareas programadas y funciones del laboratorio
async def _tarea_con_ia(f):
    """La hace la PC del usuario (con su IA). Si está apagada: el servidor, si tiene IA; si no, queda esperando."""
    pedido, ultimo = json.loads(f["datos"])["pedido"], None
    ahora = datetime.now(tareas.zona(f.get("zona")))
    for eid in [k for k, v in hub.equipos.items() if v["usuario_id"] == f["usuario_id"]]:
        r = await hub.mandar_y_esperar(eid, {"tipo": "comando", "accion": "ia_tarea", "args": {"pedido": pedido}}, 150)
        if r and r.get("ok"):
            return {"ok": True, "texto": r.get("texto"), "avisar": True}
        ultimo = (r or {}).get("texto")
    if ia.lista("IA"):
        try:
            motor = charlas.IaServidor(await run_in_threadpool(cuentas.usuario, f["usuario_id"]))
            fuentes = await run_in_threadpool(buscador.para_tarea, pedido, f.get("zona") or "UTC", ahora)
            return {"ok": True, "avisar": True, "texto": await run_in_threadpool(mente.programada, motor, pedido, fuentes, ahora)}
        except ia.ErrorIA as e:
            return {"ok": False, "texto": str(e), "avisar": True}
    if any(v["usuario_id"] == f["usuario_id"] for v in hub.equipos.values()):
        return {"ok": False, "texto": ultimo or "La PC no pudo hacerla.", "avisar": True}
    return {"ok": True, "texto": "Esperando a que prendas la PC para hacerla.", "avisar": False, "pendiente": True}


async def _avisar_tarea(f, r):
    uid = f["usuario_id"]
    msg = {"tipo": "tarea", "resultado": r}
    await hub.a_apps(uid, msg)
    for v in list(hub.equipos.values()):
        if v["usuario_id"] == uid:
            try:
                await v["ws"].send_json(msg)
            except Exception:
                pass
    if r.get("avisar"):
        await run_in_threadpool(push.enviar, uid, f["nombre"], (r["texto"] or "")[:300], f"/#/tareas/{f['id']}", f"tarea-{f['id']}")


reloj = tareas.Reloj(_tarea_con_ia, _avisar_tarea)


async def _avisar_respaldo(f):
    await run_in_threadpool(push.enviar, f["usuario_id"], f["texto"] or ("Alarma" if f["alarma"] else "Recordatorio"),
                            "Tu PC está apagada o sin internet, así que te aviso acá.", "/", f"recordatorio-{f['id']}")


reloj_respaldo = respaldo.Reloj(lambda eid: eid in hub.equipos, _avisar_respaldo)
_al_dia = set()


async def _ponerse_al_dia(uid):
    """La PC se prendió: hace las tareas de IA que la estaban esperando."""
    if uid in _al_dia:
        return
    _al_dia.add(uid)
    try:
        await asyncio.sleep(5)
        for f in (await run_in_threadpool(tareas.pendientes, uid))[:10]:
            res = await _tarea_con_ia(f)
            if res.pop("pendiente", False):
                return
            r = await run_in_threadpool(tareas.completar, f["resultado_id"], res)
            await _avisar_tarea(f, {**r, "avisar": True})
    except Exception:
        log.exception("No pude completar las tareas pendientes")
    finally:
        _al_dia.discard(uid)


@app.exception_handler(tareas.ErrorTarea)
async def _error_tarea(req, e):
    return JSONResponse({"detail": str(e)}, 400)


@app.exception_handler(ia.ErrorIA)
async def _error_ia(req, e):
    return JSONResponse({"detail": str(e)}, 400)


async def _cuerpo(req, tope, texto="Es demasiado largo."):
    """Lee el pedido de a poco y corta apenas se pasa: nadie puede llenar la memoria del servidor."""
    crudo = bytearray()
    async for t in req.stream():
        crudo += t
        if len(crudo) > tope:
            raise HTTPException(413, texto)
    return bytes(crudo)


async def _json(req, tope=80_000):
    crudo = await _cuerpo(req, tope)
    try:
        d = json.loads(crudo or b"{}")
    except ValueError:
        d = None
    if not isinstance(d, dict):
        raise HTTPException(400, "Datos inválidos.")
    return d


@app.get("/api/funciones")
def ver_funciones(req: Request):
    return ia.funciones(_dueno(req))


@app.get("/api/tareas")
def ver_tareas(req: Request):
    return tareas.listar(_dueno(req)["id"])


@app.post("/api/tareas")
async def guardar_tarea(req: Request):
    u = await run_in_threadpool(_dueno, req)
    _exigir_pago(u)
    await run_in_threadpool(tareas.guardar, u["id"], await _json(req))
    reloj.despertar()
    return await run_in_threadpool(tareas.listar, u["id"])


@app.post("/api/recordatorios/respaldo")
async def respaldar_recordatorios(req: Request):
    """Una PC manda sus próximos recordatorios, para que lleguen al celular si se apaga. Con la lista vacía, se borran."""
    eq = await run_in_threadpool(cuentas.equipo_por_token, _token(req))
    if not eq:
        raise HTTPException(401, "Iniciá sesión con tu cuenta de Timai para usar esto.")
    acceso.freno(("respaldo", eq["id"]), 120, 600)
    n = await run_in_threadpool(respaldo.guardar, eq, (await _json(req, 200_000)).get("lista"))
    reloj_respaldo.despertar()
    return {"guardados": n, "celulares": await run_in_threadpool(respaldo.celulares, eq["usuario_id"])}


_corridas = {}   # usuario -> [tiempos] de «Probar ahora»


@app.post("/api/tareas/{tid}/{que}")
async def accion_tarea(tid: int, que: str, req: Request):
    u = await run_in_threadpool(_dueno, req)
    f = await run_in_threadpool(tareas.cambiar, u["id"], tid, que)
    reloj.despertar()
    if que == "correr":
        _exigir_pago(u)
        hace_poco = [t for t in _corridas.get(u["id"], []) if time.time() - t < 600]
        if len(hace_poco) >= 15:
            raise HTTPException(429, "Probaste muchas seguidas. Esperá unos minutos.")
        _corridas[u["id"]] = hace_poco + [time.time()]
        reloj.lanzar(f)
    return await run_in_threadpool(tareas.listar, u["id"])


@app.post("/api/ia/chat")
async def ia_chat(req: Request):
    u = await run_in_threadpool(_dueno, req)
    _exigir_pago(u)
    if not await run_in_threadpool(ia.lista, "IA"):
        raise HTTPException(503, "La IA de Timai todavía no está conectada.")
    d = await _json(req, 12_500_000)   # con lugar para fotos
    trozos = await run_in_threadpool(ia.charlar, u, ia.leer_mensajes(d.get("mensajes")), d.get("max_tokens"), bool(d.get("pensar")), str(d.get("tarea") or "")[:20])
    if d.get("formato") == 2:
        return StreamingResponse((json.dumps(t, ensure_ascii=False) + "\n" for t in trozos), media_type="application/x-ndjson",
                                 headers={"X-Accel-Buffering": "no"})
    return StreamingResponse((t["v"].encode() for t in trozos if t.get("v")), media_type="text/plain; charset=utf-8",   # Timai Desktop 0.3
                             headers={"X-Accel-Buffering": "no"})


def _impresora_de(uid):
    """El estado de la impresora, si alguna PC prendida de esta cuenta tiene una."""
    for v in hub.equipos.values():
        if v["usuario_id"] == uid and (v["estado"] or {}).get("hay_impresora", (v["estado"] or {}).get("conectada")):
            return v["estado"]
    return None


@app.post("/api/ia/charla")
async def ia_charla(req: Request):
    """El chat del celular (ver charlas.py). Responde de a renglones."""
    u = await run_in_threadpool(_dueno, req)
    await run_in_threadpool(_exigir_pago, u)
    if not await run_in_threadpool(ia.lista, "IA"):
        raise HTTPException(503, "La IA de Timai todavía no está conectada.")
    d = await _json(req, 12_000_000)
    bucle = asyncio.get_running_loop()
    return StreamingResponse((json.dumps(x, ensure_ascii=False) + "\n" for x in charlas.responder(u, d, _impresora_de(u["id"]), lambda: bucle.call_soon_threadsafe(reloj.despertar))),
                             media_type="application/x-ndjson", headers={"X-Accel-Buffering": "no", "Cache-Control": "no-store"})


_oyendo = asyncio.Semaphore(6)


@app.post("/api/voz/transcribir")
async def voz_transcribir(req: Request):
    """Lo que dijiste → texto. El audio no se guarda."""
    u = await run_in_threadpool(_dueno, req)
    await run_in_threadpool(_exigir_pago, u)
    audio = bytearray()
    async for trozo in req.stream():
        audio += trozo
        if len(audio) > 3_000_000:
            raise HTTPException(413, "Es un audio muy largo. Probá con una frase más corta.")
    if len(audio) < 800:
        return {"ok": True, "texto": ""}
    async with _oyendo:
        return {"ok": True, "texto": await run_in_threadpool(ia.oir, u, bytes(audio), req.headers.get("content-type") or "")}


_leyendo = asyncio.Semaphore(2)
_leidos = {}   # usuario -> [cuándo], para que nadie tenga ocupado al servidor


@app.post("/api/leer")
async def leer_documento(req: Request, nombre: str = "archivo"):
    """Saca el texto de un PDF, Word, Excel… que se adjunta desde el celular. El archivo no se guarda."""
    u = await run_in_threadpool(_dueno, req)
    await run_in_threadpool(_exigir_pago, u)
    hace_poco = [t for t in _leidos.get(u["id"], []) if time.time() - t < 600]
    if len(hace_poco) >= 30:
        raise HTTPException(429, "Leí muchos archivos seguidos. Esperá unos minutos.")
    _leidos[u["id"]] = hace_poco + [time.time()]
    datos = bytearray()
    async for trozo in req.stream():
        datos += trozo
        if len(datos) > lectura.TOPE_BYTES:
            raise HTTPException(413, "Es muy grande. Puedo leer archivos de hasta 15 MB.")
    async with _leyendo:
        texto, nota = await run_in_threadpool(leer_aparte.leer, nombre[:200], bytes(datos))
    return {"texto": texto, "nota": nota}


_vestidor = vestidor.Vestidor(Path(tempfile.gettempdir()) / "timai-piezas", 50)
_vistiendo = asyncio.Semaphore(3)


@app.get("/api/looks")
def looks():
    return {"looks": creativo.looks()}


@app.post("/api/vestir")
async def vestir(req: Request):
    """Fotos, íconos y letras libres para las páginas que se ven en el celular (ver vestidor.py). La página no se guarda."""
    u = await run_in_threadpool(_dueno, req)
    acceso.freno(("vestir", u["id"]), 60, 600, "Muchas páginas seguidas. Esperá unos minutos.")
    codigo = str((await _json(req, 600_000)).get("codigo") or "")
    async with _vistiendo:
        return {"codigo": await run_in_threadpool(_vestidor.vestir, codigo)}


@app.post("/api/reparar")
async def reparar(req: Request):
    """Arregla una página que salió con un error. La app lo pide sola; no le gasta mensajes a la persona, por eso tiene su propio tope."""
    u = await run_in_threadpool(_dueno, req)
    acceso.freno(("reparar", u["id"]), 20, 86400, "Hoy ya arreglé muchas páginas solo. Pedime el arreglo en la charla.")
    d = await _json(req, 200_000)
    motor = charlas.IaServidor(u)
    motor.completar = lambda mensajes, max_tokens=1200, parar=None, tarea="": ia.completar(mensajes, max_tokens, None, tarea)
    return {"codigo": await run_in_threadpool(mente.reparar, motor, str(d.get("codigo") or "")[:60_000], d.get("fallas") or "")}


@app.exception_handler(lectura.ErrorLectura)
async def _error_lectura(req, e):
    return JSONResponse({"detail": str(e)}, 400)


@app.post("/api/ia/imagen")
async def ia_imagen(req: Request):
    u = await run_in_threadpool(_dueno, req)
    _exigir_pago(u)
    if not ia.lista("IMG"):
        raise HTTPException(503, "Las imágenes todavía no están prendidas.")
    d = await _json(req)
    pedido = str(d.get("pedido") or "").strip()[:1000]
    if not pedido:
        raise HTTPException(400, "Contame qué dibujo.")
    return {"imagen": await run_in_threadpool(ia.imagen, u["id"], pedido, str(d.get("forma") or ""))}


# ====================================================================== PWA
@app.get("/sw.js")
def service_worker():
    return FileResponse(ESTATICOS / "sw.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/admin")
def panel_admin():
    return FileResponse(ESTATICOS / "admin.html")


app.include_router(acceso.rutas(hub, _usuario, _json))
app.mount("/", StaticFiles(directory=ESTATICOS, html=True), name="pwa")
