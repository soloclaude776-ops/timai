"""Notificaciones push (Web Push con claves VAPID).

Las claves VAPID se generan la primera vez y se guardan en la base (tabla ajustes), así no cambian
con cada despliegue. Funciona en Android (Chrome) y en iPhone (iOS 16.4+ con la app agregada a
la pantalla de inicio).
"""

import base64
import json
import logging
import os

from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from py_vapid import Vapid01
from pywebpush import WebPushException, webpush

from . import db
from .db import delete, insert, select

log = logging.getLogger("relay.push")
_vapid = None


def _claves():
    global _vapid
    if _vapid:
        return _vapid
    pem = db.ajuste("_vapid_privada")
    if pem:
        _vapid = Vapid01.from_pem(pem.encode())
    else:
        _vapid = Vapid01()
        _vapid.generate_keys()
        db.guardar_ajuste("_vapid_privada", _vapid.private_pem().decode())
    return _vapid


def clave_publica() -> str:
    crudo = _claves().public_key.public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
    return base64.urlsafe_b64encode(crudo).decode().rstrip("=")


def suscribir(uid: int, sub: dict):
    endpoint = sub.get("endpoint")
    if not endpoint:
        return
    with db.motor.begin() as c:
        c.execute(delete(db.suscripciones).where(db.suscripciones.c.endpoint == endpoint))
        c.execute(insert(db.suscripciones).values(usuario_id=uid, endpoint=endpoint, datos=json.dumps(sub),
                                                  creado_en=db.ahora()))


def desuscribir(endpoint: str):
    with db.motor.begin() as c:
        c.execute(delete(db.suscripciones).where(db.suscripciones.c.endpoint == endpoint))


def enviar(uid: int, titulo: str, cuerpo: str, url: str = "/", etiqueta: str | None = None, acciones=None):
    """Manda la notificación a todos los celulares del usuario. Borra las suscripciones vencidas."""
    with db.motor.connect() as c:
        subs = [r[0] for r in c.execute(select(db.suscripciones.c.datos).where(db.suscripciones.c.usuario_id == uid))]
    if not subs:
        return 0
    datos = json.dumps({"titulo": titulo, "cuerpo": cuerpo, "url": url, "etiqueta": etiqueta,
                        "acciones": acciones or []}, ensure_ascii=False)
    contacto = os.environ.get("VAPID_CONTACTO") or os.environ.get("RENDER_EXTERNAL_URL") or "https://timai.print"
    enviados = 0
    for s in subs:
        info = json.loads(s)
        try:
            webpush(info, datos, vapid_private_key=_claves(), vapid_claims={"sub": contacto}, ttl=3600)
            enviados += 1
        except WebPushException as e:
            codigo = getattr(e.response, "status_code", None)
            if codigo in (404, 410):
                desuscribir(info.get("endpoint"))
            else:
                log.warning("Push falló (%s): %s", codigo, e)
        except Exception as e:
            log.warning("Push falló: %s", e)
    return enviados
