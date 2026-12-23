"""Relay de Timai Print.

- La app de escritorio se conecta SALIENDO hacia acá por WebSocket (/ws/equipo): el cliente no toca el router.
- Los celulares (PWA) se conectan a /ws/app con su sesión y ven sus impresoras en tiempo real.
- Acá viven las cuentas, el cobro manual, el panel de administrador y las notificaciones push.
"""

import asyncio
import json
import logging
import os
import secrets
import time
from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

from . import cuentas, db, ia, push, tareas

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("relay")
ESTATICOS = Path(__file__).resolve().parent.parent / "static"
VERSION = "0.4.0"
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
            return {"ok": False, "texto": "La PC con Timai Print no está conectada. ¿Está prendida y con la app abierta?"}
        mid = secrets.token_hex(8)
        fut = asyncio.get_running_loop().create_future()
        self.pendientes[mid] = fut
        try:
            await vivo["ws"].send_json({**msg, "id": mid})
            return await asyncio.wait_for(fut, timeout)
        except asyncio.TimeoutError:
            return {"ok": False, "texto": "La PC no respondió a tiempo."}
        finally:
            self.pendientes.pop(mid, None)

    async def camara(self, equipo_id, ws_app, activa):
        vivo = self.equipos.get(equipo_id)
        if not vivo:
            return
        antes = bool(vivo["camara"])
        (vivo["camara"].add if activa else vivo["camara"].discard)(ws_app)
        if antes != bool(vivo["camara"]):
            await vivo["ws"].send_json({"tipo": "camara", "activa": bool(vivo["camara"])})


hub = Hub()
app = FastAPI(title="Timai Print relay", version=VERSION, docs_url=None, redoc_url=None)
# timaitec.com (la web de la marca) usa /api para «Mi cuenta» y el buzón de ideas
WEB_ORIGENES = ["https://timaitec.com", "https://www.timaitec.com", "http://127.0.0.1:8790", "http://localhost:8790"]
app.add_middleware(CORSMiddleware, allow_origins=WEB_ORIGENES, allow_methods=["GET", "POST"],
                   allow_headers=["Authorization", "Content-Type"], max_age=86400)


@app.middleware("http")
async def _mudanza(req: Request, call_next):
    """El servidor viejo (Render) manda a los navegadores a la dirección nueva; la API sigue respondiendo."""
    if os.environ.get("RENDER") and req.method == "GET" and req.url.path in ("/", "/admin"):
        return RedirectResponse(SERVIDOR_NUEVO + req.url.path, status_code=307, headers={"Cache-Control": "no-store"})
    return await call_next(req)


# ====================================================================== utilidades
def _token(req: Request):
    auth = req.headers.get("authorization", "")
    return auth[7:] if auth.lower().startswith("bearer ") else req.query_params.get("token", "")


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
        raise HTTPException(404, "Esa impresora no es tuya.")


def _exigir_pago(u):
    info = cuentas.estado_cuenta(u)
    if not info["puede_usar"]:
        raise HTTPException(402, "Tu suscripción venció. Renovala para seguir usando Timai Print.")
    return info


@app.exception_handler(cuentas.ErrorCuenta)
async def _error_cuenta(req, e):
    return JSONResponse({"detail": str(e)}, 400)


@app.on_event("startup")
async def _inicio():
    db.crear_tablas()
    push.clave_publica()  # genera las claves VAPID si no existen
    asyncio.create_task(_tareas_diarias())
    if not os.environ.get("RENDER"):   # las tareas programadas las corre un solo servidor: el del VPS
        app.state.girando = asyncio.create_task(reloj.girar())
    log.info("Relay listo (base: %s)", db.URL.split("@")[-1])


async def _tareas_diarias():
    """Cada hora: avisa por push a quien le vence el pago en 3 días."""
    while True:
        try:
            if db.ajuste("modo") == "pago":
                for u in await run_in_threadpool(cuentas.por_vencer_en, 3):
                    await run_in_threadpool(
                        push.enviar, u["id"], "Tu suscripción vence en 3 días",
                        f"Timai Print vence el {u['pagado_hasta']}. Renovala para no quedarte sin control remoto.",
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
    d = await req.json()
    uid = await run_in_threadpool(cuentas.registrar, d.get("email"), d.get("clave"))
    token = cuentas.crear_sesion(uid)
    return {"token": token, "cuenta": cuentas.estado_cuenta(cuentas.usuario(uid))}


@app.post("/api/login")
async def login(req: Request):
    d = await req.json()
    uid = await run_in_threadpool(_entrar_con_freno, req, str(d.get("email") or "").strip(), str(d.get("clave") or ""))
    return {"token": cuentas.crear_sesion(uid), "cuenta": cuentas.estado_cuenta(cuentas.usuario(uid))}


@app.post("/api/entrar")
async def entrar(req: Request):
    """Un solo paso: si la cuenta existe entra, si no existe la crea."""
    d = await req.json()
    email, clave = (d.get("email") or "").strip(), d.get("clave") or ""
    if await run_in_threadpool(cuentas.existe_email, email):
        try:
            uid = await run_in_threadpool(_entrar_con_freno, req, email, clave)
        except cuentas.ErrorCuenta:
            raise cuentas.ErrorCuenta("La contraseña no es correcta para ese email.")
    else:
        uid = await run_in_threadpool(cuentas.registrar, email, clave)
    return {"token": cuentas.crear_sesion(uid), "cuenta": cuentas.estado_cuenta(cuentas.usuario(uid))}


@app.post("/api/logout")
def logout(req: Request):
    cuentas.cerrar_sesion(_token(req))
    return {"ok": True}


@app.get("/api/cuenta")
def cuenta(req: Request):
    u = _usuario(req)
    return {"cuenta": cuentas.estado_cuenta(u), "equipos": hub.resumen_equipos(u["id"]),
            "vapid": push.clave_publica()}


# ====================================================================== equipos
@app.post("/api/equipos/vincular")
async def vincular(req: Request):
    """La app de escritorio manda email + contraseña una sola vez y recibe su token de equipo."""
    d = await req.json()
    email, clave = (d.get("email") or "").strip(), d.get("clave") or ""
    if d.get("crear") == "auto":  # un solo botón «Entrar»: si la cuenta no existe, se crea
        d["crear"] = not await run_in_threadpool(cuentas.existe_email, email)
    try:
        if d.get("crear"):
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
    eid, token = cuentas.vincular_equipo(uid, d.get("nombre") or "Mi impresora")
    return {"equipo_id": eid, "token": token, "cuenta": cuentas.estado_cuenta(cuentas.usuario(uid))}


@app.delete("/api/equipos/{eid}")
def desvincular(eid: int, req: Request):
    u = _usuario(req)
    cuentas.borrar_equipo(u["id"], eid)
    return {"ok": True}


@app.post("/api/equipos/{eid}/archivo")
async def subir_archivo(eid: int, req: Request, nombre: str, placa: int = 1, usar_ams: bool = True,
                        forzar: bool = False):
    """El celular sube un .3mf; la PC lo baja de acá y lo manda a la impresora."""
    u = _usuario(req)
    _equipo_propio(u, eid)
    _exigir_pago(u)
    datos = await req.body()
    if len(datos) > MAX_ARCHIVO:
        raise HTTPException(413, "El archivo es muy grande (máximo 60 MB).")
    token = secrets.token_urlsafe(24)
    hub.archivos[token] = (datos, time.time() + 900, eid)
    return await hub.mandar_y_esperar(eid, {"tipo": "archivo", "url": f"/api/archivos/{token}", "nombre": nombre,
                                            "placa": placa, "usar_ams": usar_ams, "forzar": forzar}, timeout=300)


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
    u = _usuario(req)
    push.suscribir(u["id"], await req.json())
    return {"ok": True}


@app.post("/api/push/probar")
def push_probar(req: Request):
    u = _usuario(req)
    n = push.enviar(u["id"], "Timai Print", "¡Las notificaciones funcionan! 🎉", "/", "prueba")
    return {"ok": n > 0, "enviados": n}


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
    d = await req.json()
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


@app.post("/api/admin/ia/probar")
def admin_ia_probar(req: Request):
    _admin(req)
    return ia.probar()


@app.post("/api/admin/usuarios/{uid}/pagado")
async def admin_pagado(uid: int, req: Request):
    _admin(req)
    d = await req.json() if (await req.body()) else {}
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
    hub.equipos[eid] = {"ws": ws, "usuario_id": uid, "nombre": eq["nombre"], "estado": None, "camara": set()}
    cuenta = await run_in_threadpool(lambda: cuentas.estado_cuenta(cuentas.usuario(uid)))
    await ws.send_json({"tipo": "hola", "equipo_id": eid, "cuenta": cuenta})
    await hub.a_apps(uid, {"tipo": "equipos", "equipos": await run_in_threadpool(hub.resumen_equipos, uid)})
    log.info("Equipo %s conectado (usuario %s)", eid, uid)
    asyncio.create_task(_ponerse_al_dia(uid))
    try:
        while True:
            m = await ws.receive_json()
            t = m.get("tipo")
            if t == "estado":
                hub.equipos[eid]["estado"] = m.get("datos")
                await hub.a_apps(uid, {"tipo": "estado", "equipo": eid, "datos": m.get("datos")})
            elif t == "respuesta":
                fut = hub.pendientes.get(m.get("id"))
                if fut and not fut.done():
                    fut.set_result(m.get("resultado"))
            elif t == "cuadro":
                for w in list(hub.equipos[eid]["camara"]):
                    try:
                        await w.send_json({"tipo": "cuadro", "equipo": eid, "jpeg": m.get("jpeg")})
                    except Exception:
                        hub.equipos[eid]["camara"].discard(w)
            elif t == "evento":
                await _evento_equipo(eid, uid, m.get("evento"), m.get("datos"))
            elif t == "ping":
                await ws.send_json({"tipo": "pong"})
    except (WebSocketDisconnect, RuntimeError):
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
    uid = u["id"]
    hub.apps.setdefault(uid, set()).add(ws)
    hola = await run_in_threadpool(lambda: {"tipo": "hola", "cuenta": cuentas.estado_cuenta(u),
                                             "equipos": hub.resumen_equipos(uid)})
    await ws.send_json(hola)
    try:
        while True:
            m = await ws.receive_json()
            t = m.get("tipo")
            eid = m.get("equipo")
            if t == "ping":
                await ws.send_json({"tipo": "pong"})
                continue
            if eid not in hub.equipos or hub.equipos[eid]["usuario_id"] != uid:
                if t == "comando":
                    await ws.send_json({"tipo": "respuesta", "id": m.get("id"),
                                        "resultado": {"ok": False, "texto": "Esa impresora no está conectada."}})
                continue
            if t == "comando":
                info = await run_in_threadpool(lambda: cuentas.estado_cuenta(cuentas.usuario(uid)))
                if not info["puede_usar"]:
                    res = {"ok": False, "texto": "Tu suscripción venció. Renovala para seguir usando Timai Print.",
                           "pago": True}
                else:
                    res = await hub.mandar_y_esperar(eid, {"tipo": "comando", "accion": m.get("accion"),
                                                           "args": m.get("args") or {}}, timeout=120)
                await ws.send_json({"tipo": "respuesta", "id": m.get("id"), "resultado": res})
            elif t == "camara":
                info = await run_in_threadpool(lambda: cuentas.estado_cuenta(cuentas.usuario(uid)))
                if info["puede_usar"]:
                    await hub.camara(eid, ws, bool(m.get("activa")))
    except (WebSocketDisconnect, RuntimeError, json.JSONDecodeError):
        pass
    finally:
        hub.apps.get(uid, set()).discard(ws)
        for v in hub.equipos.values():
            if ws in v["camara"]:
                await hub.camara(next(k for k, x in hub.equipos.items() if x is v), ws, False)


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
    try:
        d = json.loads((await req.body())[:4000] or b"{}")
    except Exception:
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
        d = json.loads((await req.body())[:8000] or b"{}")
    except Exception:
        return _cors_web(req, JSONResponse({"detail": "Datos inválidos."}, status_code=400))
    if d.get("web"):  # campo trampa: lo completan solo los robots
        return _cors_web(req, Response(status_code=204))
    idea = str(d.get("idea") or "").strip()[:2000]
    if len(idea) < 5:
        return _cors_web(req, JSONResponse({"detail": "Escribí tu idea."}, status_code=400))
    ip = (req.headers.get("x-forwarded-for") or (req.client.host if req.client else "")).split(",")[0].strip()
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
    d = await req.json()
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
    d = await req.json()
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
    for eid in [k for k, v in hub.equipos.items() if v["usuario_id"] == f["usuario_id"]]:
        r = await hub.mandar_y_esperar(eid, {"tipo": "comando", "accion": "ia_tarea", "args": {"pedido": pedido}}, 150)
        if r and r.get("ok"):
            return {"ok": True, "texto": r.get("texto"), "avisar": True}
        ultimo = (r or {}).get("texto")
    if ia.lista("IA"):
        try:
            return {"ok": True, "avisar": True, "texto": await run_in_threadpool(ia.completar, [
                {"role": "system", "content": "Sos Timai. Respondé en español rioplatense, corto y listo para leer."},
                {"role": "user", "content": pedido}], 1200, await run_in_threadpool(cuentas.usuario, f["usuario_id"]))}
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
        await run_in_threadpool(push.enviar, uid, f["nombre"], (r["texto"] or "")[:300], "/", f"tarea-{f['id']}")


reloj = tareas.Reloj(_tarea_con_ia, _avisar_tarea)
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


async def _json(req, tope=80_000):
    crudo = await req.body()
    if len(crudo) > tope:
        raise HTTPException(413, "Es demasiado largo.")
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
    d = await _json(req)
    trozos = await run_in_threadpool(ia.charlar, u, ia.leer_mensajes(d.get("mensajes")), d.get("max_tokens"), bool(d.get("pensar")))
    if d.get("formato") == 2:
        return StreamingResponse((json.dumps(t, ensure_ascii=False) + "\n" for t in trozos), media_type="application/x-ndjson",
                                 headers={"X-Accel-Buffering": "no"})
    return StreamingResponse((t["v"].encode() for t in trozos if t.get("v")), media_type="text/plain; charset=utf-8",   # Timai Desktop 0.3
                             headers={"X-Accel-Buffering": "no"})


@app.post("/api/ia/imagen")
async def ia_imagen(req: Request):
    u = await run_in_threadpool(_dueno, req)
    _exigir_pago(u)
    if not ia.lista("IMG"):
        raise HTTPException(503, "Imágenes con IA todavía está en el laboratorio.")
    d = await _json(req)
    pedido = str(d.get("pedido") or "").strip()[:1000]
    if not pedido:
        raise HTTPException(400, "Contame qué dibujo.")
    ia.contar_imagen(u["id"])
    return {"imagen": await run_in_threadpool(ia.imagen, pedido, d.get("forma"))}


# ====================================================================== PWA
@app.get("/sw.js")
def service_worker():
    return FileResponse(ESTATICOS / "sw.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/admin")
def panel_admin():
    return FileResponse(ESTATICOS / "admin.html")


app.mount("/", StaticFiles(directory=ESTATICOS, html=True), name="pwa")
