"""Entrar con Google o con un código de un solo uso (PC, celular, email), y manejar la cuenta: bajar mis datos, borrarla, cerrar sesiones."""
import hashlib
import hmac
import json
import os
import re
import secrets
import time

from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
from sqlalchemy.exc import IntegrityError

from . import cuentas, db, google_id
from .db import Column, Float, Integer, String, Table, delete, insert, select, update

SIN_CLAVE = "!"                 # clave_hash de quien entra solo con Google: ninguna contraseña coincide
WEB = os.environ.get("TIMAI_WEB", "https://timaitec.com")   # ahí está la única puerta: /cuenta
COMUNES = {"12345678", "123456789", "1234567890", "password", "contraseña", "contrasena", "qwertyui", "11111111", "abcd1234", "timai123"}
r = APIRouter()

# Tablas nuevas: create_all las crea sola; no hay que tocar las que ya existen.
identidades = Table(
    "identidades", db.meta,                       # con qué cuenta de afuera entra cada uno
    Column("proveedor", String(20), primary_key=True),
    Column("sub", String(255), primary_key=True),  # el número fijo que da Google: el email puede cambiar, esto no
    Column("usuario_id", Integer, nullable=False, index=True),
    Column("email", String(200)),
    Column("creado_en", Float, nullable=False),
)
codigos = Table(
    "codigos", db.meta,                           # 6 números de un solo uso
    Column("reto", String(43), primary_key=True),  # huella del secreto que quedó en quien lo pidió
    Column("para", String(10), nullable=False),    # pc / celular / email
    Column("codigo", String(64), nullable=False),
    Column("usuario_id", Integer),
    Column("email", String(200)),
    Column("hasta", Float, nullable=False),
    Column("intentos", Integer, nullable=False, default=0),
)

# ------------------------------------------------------------------ frenos (en memoria: hay un solo proceso)
_vistos = {}


def freno(llave, tope, segundos, texto="Muchos intentos seguidos. Probá de nuevo en un rato."):
    ahora = time.time()
    if len(_vistos) > 20_000:
        for k in [k for k, (v, s) in _vistos.items() if ahora - v[-1] > s]:
            _vistos.pop(k, None)
    lista = [t for t in _vistos.get(llave, ([], 0))[0] if ahora - t < segundos]
    if len(lista) >= tope:
        raise HTTPException(429, texto)
    _vistos[llave] = (lista + [ahora], segundos)


def ip(req):
    return req.client.host if req.client else "?"


def cuenta_nueva(req, tope=5):
    """Antes de crear una cuenta, por cualquier camino. Con Google el tope es más alto: en un liceo entran muchos por la misma conexión."""
    freno(("nueva", tope, ip(req)), tope, 3600, "Desde esta conexión ya se crearon varias cuentas. Probá en una hora.")
    freno("nueva", 200, 86400, "Hoy se crearon demasiadas cuentas. Probá mañana.")


# ------------------------------------------------------------------ Google
def _unir(c, uid, g):
    c.execute(insert(identidades).values(proveedor="google", sub=g["sub"], usuario_id=uid, email=g["email"], creado_en=db.ahora()))


def unir(uid, g):
    with db.motor.begin() as c:
        _unir(c, uid, g)


def _cerrar_todo(c, uid, menos=None):
    c.execute(delete(db.sesiones).where(db.sesiones.c.usuario_id == uid, db.sesiones.c.token_hash != (menos or "")))
    return [e for (e,) in c.execute(delete(db.equipos).where(db.equipos.c.usuario_id == uid).returning(db.equipos.c.id))]


def entrar_google(g, permiso):
    """-> (usuario_id, "entro" / "nueva" / "unida", equipos que hay que desconectar)"""
    for _ in range(3):
        with db.motor.connect() as c:
            uid = c.execute(select(identidades.c.usuario_id).where(identidades.c.proveedor == "google", identidades.c.sub == g["sub"])).scalar()
            u = None if uid else c.execute(select(db.usuarios).where(db.usuarios.c.email == g["email"])).mappings().first()
        if uid:
            return uid, "entro", []
        if not g["email"] or not g["verificado"]:
            raise cuentas.ErrorCuenta("Tu cuenta de Google no tiene un email confirmado. Entrá con tu email.")
        if u and (u["es_admin"] or not g["manda"]):   # Google no garantiza que ese email sea de esta persona (o es el administrador)
            raise HTTPException(409, "Ese email ya tiene cuenta. Entrá con tu contraseña y tocá «Unir Google» en Mi cuenta.")
        if not u:
            permiso()
        try:
            with db.motor.begin() as c:               # todo junto: o queda la cuenta con su Google, o no queda nada
                if not u:
                    uid = c.execute(insert(db.usuarios).values(email=g["email"], clave_hash=SIN_CLAVE, creado_en=db.ahora(),
                                                               es_admin=False)).inserted_primary_key[0]
                    _unir(c, uid, g)
                    return uid, "nueva", []
                # El email es de verdad de quien entra con Google; la cuenta vieja nunca lo comprobó: se anula su contraseña y se cierra todo.
                _unir(c, u["id"], g)
                c.execute(update(db.usuarios).where(db.usuarios.c.id == u["id"]).values(clave_hash=SIN_CLAVE))
                return u["id"], "unida", _cerrar_todo(c, u["id"])
        except IntegrityError:                        # doble clic: el otro pedido llegó primero; se mira de nuevo
            continue
    raise HTTPException(503, "No pudimos entrar. Probá de nuevo.")


def _abrir(uid):
    return {"token": cuentas.crear_sesion(uid), "cuenta": cuentas.estado_cuenta(cuentas.usuario(uid))}


def entra_con(u):
    with db.motor.connect() as c:
        google = c.execute(select(identidades.c.sub).where(identidades.c.usuario_id == u["id"]).limit(1)).first()
    return {"google": bool(google), "clave": u["clave_hash"] != SIN_CLAVE}


def poner_clave(uid, clave):
    with db.motor.begin() as c:
        c.execute(update(db.usuarios).where(db.usuarios.c.id == uid).values(clave_hash=cuentas._hash_clave(clave)))


def _es_su_google(uid, sub):
    with db.motor.connect() as c:
        return c.execute(select(identidades.c.usuario_id).where(identidades.c.proveedor == "google", identidades.c.sub == sub)).scalar() == uid


def _cerrar_menos(uid, sesion):
    with db.motor.begin() as c:
        return _cerrar_todo(c, uid, cuentas._hash_token(sesion))


def _sumar_pc(f, nombre, conectados):
    eid, token = cuentas.vincular_equipo(f["usuario_id"], nombre, conectados)
    cuenta = cuentas.estado_cuenta(cuentas.usuario(f["usuario_id"]))
    return {"equipo_id": eid, "token": token, "email": cuenta["email"], "cuenta": cuenta}


async def _leer_google(d):
    try:
        return await run_in_threadpool(google_id.leer, d.get("id_token"), d.get("secreto"))
    except google_id.NoVale:
        raise HTTPException(400, "No pudimos comprobar tu cuenta de Google. Probá de nuevo.")
    except OSError:
        raise HTTPException(503, "Google no responde ahora. Probá en un minuto.")


def rutas(hub, usuario_de, leer_json):
    """hub y las dos funciones vienen de principal.py (así no se importan en círculo)."""

    async def desconectar(uid, equipos):
        for e in equipos:
            vivo = hub.equipos.get(e)
            if vivo:
                await vivo["ws"].close(4001)
        for ws in list(hub.apps.get(uid, ())):
            await ws.close(4001)

    @r.post("/api/google")
    async def google(req: Request):
        freno(("google", ip(req)), 30, 600)
        g = await _leer_google(await leer_json(req, 6000))
        uid, que, cerrar = await run_in_threadpool(entrar_google, g, lambda: cuenta_nueva(req, 40))
        if que == "unida":
            await desconectar(uid, cerrar)
        return {"que": que, **await run_in_threadpool(_abrir, uid)}

    @r.post("/api/google/unir")
    async def google_unir(req: Request):
        u = await run_in_threadpool(usuario_de, req)
        g = await _leer_google(await leer_json(req, 6000))
        try:
            await run_in_threadpool(unir, u["id"], g)
        except IntegrityError:
            raise HTTPException(409, "Esa cuenta de Google ya está unida a una cuenta de Timai.")
        return {"ok": True}

    @r.get("/api/entrar/opciones")
    def opciones():
        """Lo que la pantalla de entrar necesita saber antes de que haya cuenta."""
        return {"google": google_id.cliente(), "web": WEB}

    # -------------------------------------------------------------- la PC y el celular entran por la web y vuelven con un código
    @r.post("/api/pc/codigo")
    async def pc_codigo(req: Request):
        u = await run_in_threadpool(usuario_de, req)
        freno(("codigo", u["id"]), 10, 600)
        d = await leer_json(req, 500)
        try:
            return {"codigo": await run_in_threadpool(crear_codigo, "celular" if d.get("para") == "celular" else "pc", d.get("reto"), 5, u["id"])}
        except ValueError:
            raise HTTPException(400, "Ese enlace no sirve. Volvé a Timai y tocá «Entrar» de nuevo.")

    @r.post("/api/pc/canje")
    async def pc_canje(req: Request):
        freno(("canje", ip(req)), 30, 600)
        d = await leer_json(req, 1000)
        f = await run_in_threadpool(canjear, "pc", str(d.get("secreto") or ""), str(d.get("codigo") or ""))
        if not f:
            raise HTTPException(400, "Ese código no sirve o ya venció. Tocá «Entrar» de nuevo.")
        return await run_in_threadpool(_sumar_pc, f, str(d.get("nombre") or "PC con Windows")[:60], set(hub.equipos))

    @r.post("/api/celular/canje")
    async def celular_canje(req: Request):
        freno(("canje", ip(req)), 30, 600)
        d = await leer_json(req, 1000)
        f = await run_in_threadpool(canjear, "celular", str(d.get("secreto") or ""), str(d.get("codigo") or ""))
        if not f:
            raise HTTPException(400, "Esa entrada ya venció. Probá de nuevo.")
        return await run_in_threadpool(_abrir, f["usuario_id"])

    # -------------------------------------------------------------- mi cuenta
    @r.post("/api/cuenta/clave")
    async def cambiar_clave(req: Request):
        """Cambia la contraseña (o pone una, si entraba solo con Google) y cierra las demás sesiones."""
        u, d = await run_in_threadpool(usuario_de, req), await leer_json(req, 6000)
        nueva = str(d.get("nueva") or "")
        if len(nueva) < 8 or len(nueva) > 200 or nueva.lower() in COMUNES or nueva.lower() == u["email"]:
            raise HTTPException(400, "Poné una contraseña de 8 letras o más, que no sea fácil de adivinar.")
        await comprobar(req, u, d)
        await run_in_threadpool(poner_clave, u["id"], nueva)
        await desconectar(u["id"], await run_in_threadpool(_cerrar_menos, u["id"], req.headers["authorization"][7:]))
        return {"ok": True}

    @r.get("/api/cuenta/datos")
    def mis_datos(req: Request):
        u = usuario_de(req)
        return Response(json.dumps(juntar_datos(u), ensure_ascii=False, indent=2), media_type="application/json",
                        headers={"Content-Disposition": 'attachment; filename="mis-datos-timai.json"', "Cache-Control": "no-store"})

    @r.post("/api/cuenta/borrar")
    async def borrar(req: Request):
        u, d = await run_in_threadpool(usuario_de, req), await leer_json(req, 6000)
        if u["es_admin"]:
            raise HTTPException(400, "La cuenta del administrador no se borra desde acá.")
        await comprobar(req, u, d)
        equipos = await run_in_threadpool(borrar_cuenta, u)
        await desconectar(u["id"], equipos)
        return {"ok": True}

    @r.post("/api/sesiones/cerrar")
    async def cerrar_sesiones(req: Request):
        u = await run_in_threadpool(usuario_de, req)
        await desconectar(u["id"], await run_in_threadpool(_cerrar_menos, u["id"], req.headers["authorization"][7:]))
        return {"ok": True}

    @r.post("/api/equipos/salir")
    async def equipo_salir(req: Request):
        """La PC cierra su propia sesión: su llave deja de servir también acá."""
        eq = await run_in_threadpool(cuentas.equipo_por_token, req.headers.get("authorization", "")[7:])
        if eq:
            await run_in_threadpool(cuentas.borrar_equipo, eq["usuario_id"], eq["id"])
        return {"ok": True}

    async def comprobar(req, u, d):
        """Para lo que no tiene vuelta atrás no alcanza con la sesión abierta: contraseña o Google otra vez."""
        freno(("comprobar", u["id"]), 5, 600)
        if d.get("id_token"):
            if await run_in_threadpool(_es_su_google, u["id"], (await _leer_google(d))["sub"]):
                return
        elif u["clave_hash"] != SIN_CLAVE and await run_in_threadpool(cuentas._verificar_clave, str(d.get("clave") or ""), u["clave_hash"]):
            return
        raise HTTPException(403, "La contraseña no es correcta.")

    return r


# ------------------------------------------------------------------ códigos
def _guardado(reto, codigo):
    return hashlib.sha256(f"{reto}:{codigo}".encode()).hexdigest()


def crear_codigo(para, reto, minutos, usuario_id=None, email=None):
    if not re.fullmatch(r"[A-Za-z0-9_-]{43}", str(reto or "")):
        raise ValueError("reto")
    codigo = f"{secrets.randbelow(10 ** 6):06d}"
    with db.motor.begin() as c:
        c.execute(delete(codigos).where((codigos.c.reto == reto) | (codigos.c.hasta < time.time())))
        c.execute(insert(codigos).values(reto=reto, para=para, codigo=_guardado(reto, codigo), usuario_id=usuario_id,
                                         email=email, hasta=time.time() + minutos * 60, intentos=0))
    return codigo


def canjear(para, secreto, codigo):
    """La fila si el código es de este secreto, está vigente y nadie lo usó. Al 5.º error deja de servir."""
    reto = google_id.huella(secreto)
    with db.motor.begin() as c:                     # primero suma el intento: dos pedidos a la vez no se saltean el tope
        f = c.execute(update(codigos).where(codigos.c.reto == reto, codigos.c.para == para, codigos.c.hasta > time.time(), codigos.c.intentos < 5)
                      .values(intentos=codigos.c.intentos + 1).returning(*codigos.c)).mappings().first()
        if not f or not hmac.compare_digest(f["codigo"], _guardado(reto, re.sub(r"\D", "", codigo))):
            return None
        return dict(f) if c.execute(delete(codigos).where(codigos.c.reto == reto)).rowcount else None


# ------------------------------------------------------------------ mis datos
def _suyas():
    """Todas las tablas con datos de la cuenta. Si mañana se agrega otra con usuario_id, entra sola."""
    return [t for t in db.meta.sorted_tables if "usuario_id" in t.c]


def juntar_datos(u):
    ocultar = {"clave_hash", "token_hash", "codigo", "reto"}
    limpio = lambda f: {k: v for k, v in f.items() if k not in ocultar}
    with db.motor.connect() as c:
        d = {"cuenta": limpio(u)}
        for t in _suyas():
            d[t.name] = [limpio(f) for f in c.execute(select(t).where(t.c.usuario_id == u["id"])).mappings()]
        d["ideas"] = [limpio(f) for f in c.execute(select(db.ideas).where(db.ideas.c.email == u["email"])).mappings()]
    return d


def borrar_cuenta(u):
    with db.motor.begin() as c:
        equipos = [e for (e,) in c.execute(select(db.equipos.c.id).where(db.equipos.c.usuario_id == u["id"]))]
        for t in _suyas():
            c.execute(delete(t).where(t.c.usuario_id == u["id"]))
        c.execute(delete(db.ideas).where(db.ideas.c.email == u["email"]))
        c.execute(delete(db.usuarios).where(db.usuarios.c.id == u["id"]))
    return equipos
