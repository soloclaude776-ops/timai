"""Cuentas, sesiones, equipos y estado de pago."""

import hashlib
import hmac
import os
import re
import secrets
from datetime import date, timedelta

from . import db
from .db import delete, insert, select, update

ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "").strip().lower()


class ErrorCuenta(Exception):
    pass


# ------------------------------------------------------------------ claves
FUERZA = "scrypt$14$8$5$"


def _hash_clave(clave: str) -> str:
    sal = secrets.token_bytes(16)
    h = hashlib.scrypt(clave.encode(), salt=sal, n=2 ** 14, r=8, p=5, dklen=32)   # con 2^14, OWASP pide p=5
    return f"{FUERZA}{sal.hex()}${h.hex()}"


def _verificar_clave(clave: str, guardado: str) -> bool:
    try:
        _, *como, sal, h = guardado.split("$")
        n, r, p = map(int, como) if como else (14, 8, 1)      # sin números: las guardadas antes de este cambio
        calc = hashlib.scrypt(clave.encode(), salt=bytes.fromhex(sal), n=2 ** n, r=r, p=p, dklen=32)
        return hmac.compare_digest(calc.hex(), h)
    except (ValueError, TypeError):
        return False


_NADIE = _hash_clave(secrets.token_hex(16))


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


# ------------------------------------------------------------------ usuarios
def registrar(email: str, clave: str):
    email, clave = str(email or "").strip().lower(), str(clave or "")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ErrorCuenta("El email no parece válido.")
    if not 8 <= len(clave or "") <= 200:
        raise ErrorCuenta("La contraseña tiene que tener 8 letras o más.")
    with db.motor.begin() as c:
        if c.execute(select(db.usuarios.c.id).where(db.usuarios.c.email == email)).first():
            raise ErrorCuenta("Ya hay una cuenta con ese email. Iniciá sesión.")
        primero = c.execute(select(db.usuarios.c.id).limit(1)).first() is None
        es_admin = (email == ADMIN_EMAIL) if ADMIN_EMAIL else primero  # sin ADMIN_EMAIL: el primero es admin
        uid = c.execute(insert(db.usuarios).values(email=email, clave_hash=_hash_clave(clave), creado_en=db.ahora(),
                                                  es_admin=es_admin)).inserted_primary_key[0]
    return uid


def login(email: str, clave: str):
    email, clave = str(email or "").strip().lower(), str(clave or "")
    with db.motor.connect() as c:
        u = c.execute(select(db.usuarios).where(db.usuarios.c.email == email)).mappings().first()
    if not _verificar_clave(clave or "", u["clave_hash"] if u else _NADIE) or not u:   # sin cuenta tarda lo mismo
        raise ErrorCuenta("Email o contraseña incorrectos.")
    if not u["clave_hash"].startswith(FUERZA):                # la vieja se refuerza sola al entrar
        with db.motor.begin() as c:
            c.execute(update(db.usuarios).where(db.usuarios.c.id == u["id"]).values(clave_hash=_hash_clave(clave)))
    return u["id"]


def existe_email(email: str) -> bool:
    email = (email or "").strip().lower()
    with db.motor.connect() as c:
        return c.execute(select(db.usuarios.c.id).where(db.usuarios.c.email == email)).first() is not None


def crear_sesion(uid: int) -> str:
    token = secrets.token_urlsafe(32)
    with db.motor.begin() as c:
        c.execute(insert(db.sesiones).values(token_hash=_hash_token(token), usuario_id=uid, creado_en=db.ahora()))
    return token


def cerrar_sesion(token: str):
    with db.motor.begin() as c:
        c.execute(delete(db.sesiones).where(db.sesiones.c.token_hash == _hash_token(token)))


def usuario_por_sesion(token: str):
    if not token:
        return None
    with db.motor.begin() as c:
        fila = c.execute(select(db.usuarios).join(db.sesiones, db.sesiones.c.usuario_id == db.usuarios.c.id)
                         .where(db.sesiones.c.token_hash == _hash_token(token), db.sesiones.c.creado_en > db.ahora() - 90 * 86400)).mappings().first()
        if fila:
            c.execute(update(db.usuarios).where(db.usuarios.c.id == fila["id"]).values(ultimo_acceso=db.ahora()))
    return dict(fila) if fila else None


def usuario(uid: int):
    with db.motor.connect() as c:
        f = c.execute(select(db.usuarios).where(db.usuarios.c.id == uid)).mappings().first()
    return dict(f) if f else None


# ------------------------------------------------------------------ equipos (apps de escritorio)
def vincular_equipo(uid: int, nombre: str, conectados=frozenset()) -> tuple[int, str]:
    """Le da a una PC su token. Si esa PC ya estaba en la cuenta (mismo nombre y no está conectada), es la misma: no se repite."""
    token, nombre = "eq_" + secrets.token_urlsafe(32), " ".join(str(nombre or "").split())[:100] or "Mi PC"
    t = db.equipos
    with db.motor.begin() as c:
        iguales = [f[0] for f in c.execute(select(t.c.id).where(t.c.usuario_id == uid, t.c.nombre == nombre).order_by(t.c.id.desc()))]
        eid = next((i for i in iguales if i not in conectados and nombre != "Mi PC"), None)   # «Mi PC» es el nombre de fábrica: pueden ser dos distintas
        if eid:
            c.execute(update(t).where(t.c.id == eid).values(token_hash=_hash_token(token)))
        else:
            eid = c.execute(insert(t).values(usuario_id=uid, nombre=nombre, token_hash=_hash_token(token), creado_en=db.ahora())
                            ).inserted_primary_key[0]
    return eid, token


def equipo_por_token(token: str):
    if not token:
        return None
    with db.motor.begin() as c:
        f = c.execute(select(db.equipos).where(db.equipos.c.token_hash == _hash_token(token))).mappings().first()
        if f:
            c.execute(update(db.equipos).where(db.equipos.c.id == f["id"]).values(ultimo_contacto=db.ahora()))
    return dict(f) if f else None


def equipos_de(uid: int):
    with db.motor.connect() as c:
        return [dict(f) for f in c.execute(select(db.equipos.c.id, db.equipos.c.nombre, db.equipos.c.ultimo_contacto)
                                           .where(db.equipos.c.usuario_id == uid)).mappings()]


def borrar_equipo(uid: int, eid: int):
    with db.motor.begin() as c:
        c.execute(delete(db.respaldos).where(db.respaldos.c.equipo_id == eid, db.respaldos.c.usuario_id == uid))
        c.execute(delete(db.equipos).where(db.equipos.c.id == eid, db.equipos.c.usuario_id == uid))


# ------------------------------------------------------------------ pago
def estado_cuenta(u: dict, ajustes: dict | None = None) -> dict:
    """beta / activo / vencido, y si puede usar la app."""
    a = ajustes or db.todos_los_ajustes()
    hoy = date.today()
    hasta = date.fromisoformat(u["pagado_hasta"]) if u.get("pagado_hasta") else None
    dias = (hasta - hoy).days if hasta else None
    if a["modo"] == "beta":
        estado = "beta"
    elif hasta and hasta >= hoy:
        estado = "activo"
    else:
        estado = "vencido"
    if u.get("es_admin") and estado == "vencido":
        estado = "activo"  # el administrador nunca queda bloqueado
    puede = estado in ("beta", "activo") or bool(u.get("es_admin"))
    info = {
        "email": u["email"], "estado": estado, "puede_usar": puede, "es_admin": bool(u.get("es_admin")),
        "pagado_hasta": u.get("pagado_hasta"), "dias_restantes": dias, "modo": a["modo"],
        "por_vencer": estado == "activo" and dias is not None and dias <= 3,
    }
    if a["modo"] == "pago" and (estado == "vencido" or info["por_vencer"]):
        info["pago"] = datos_pago(u["email"], a)
    return info


def datos_pago(email, a):
    texto = (f"Hola! Te mando el comprobante de pago de Timai ({a['moneda']} {a['precio']}/mes). "
             f"Mi cuenta: {email}")
    numero = re.sub(r"\D", "", a.get("whatsapp") or "")
    from urllib.parse import quote
    from . import cobros
    return {
        "mercadopago": cobros.listo(), "precio": a["precio"], "moneda": a["moneda"], "datos_bancarios": a["datos_bancarios"],
        "whatsapp_url": f"https://wa.me/{numero}?text={quote(texto)}" if numero else None,
        "mensaje": texto,
    }


def marcar_pagado(uid: int, hasta: str | None = None, dias: int = 30):
    u = usuario(uid)
    if not u:
        raise ErrorCuenta("No existe ese usuario.")
    if hasta:
        nueva = date.fromisoformat(hasta)
    else:
        base = max(date.today(), date.fromisoformat(u["pagado_hasta"])) if u.get("pagado_hasta") else date.today()
        nueva = base + timedelta(days=dias)
    with db.motor.begin() as c:
        c.execute(update(db.usuarios).where(db.usuarios.c.id == uid).values(pagado_hasta=nueva.isoformat()))
    return nueva.isoformat()


def listar_usuarios():
    a = db.todos_los_ajustes()
    with db.motor.connect() as c:
        filas = [dict(f) for f in c.execute(select(db.usuarios).order_by(db.usuarios.c.creado_en.desc())).mappings()]
        cuenta_eq = {}
        for f in c.execute(select(db.equipos.c.usuario_id)).all():
            cuenta_eq[f[0]] = cuenta_eq.get(f[0], 0) + 1
    salida = []
    for u in filas:
        e = estado_cuenta(u, a)
        salida.append({"id": u["id"], "email": u["email"], "creado_en": u["creado_en"],
                       "ultimo_acceso": u["ultimo_acceso"], "pagado_hasta": u["pagado_hasta"],
                       "estado": e["estado"], "es_admin": e["es_admin"], "equipos": cuenta_eq.get(u["id"], 0)})
    return salida


def administradores():
    with db.motor.connect() as c:
        return list(c.execute(select(db.usuarios.c.id).where(db.usuarios.c.es_admin.is_(True))).scalars())


def por_vencer_en(dias=3):
    """Usuarios cuyo pago vence exactamente en `dias` días y todavía no fueron avisados."""
    objetivo = (date.today() + timedelta(days=dias)).isoformat()
    with db.motor.connect() as c:
        return [dict(f) for f in c.execute(select(db.usuarios).where(db.usuarios.c.pagado_hasta == objetivo)).mappings()
                if f["aviso_enviado_para"] != objetivo]


def marcar_avisado(uid, para):
    with db.motor.begin() as c:
        c.execute(update(db.usuarios).where(db.usuarios.c.id == uid).values(aviso_enviado_para=para))
