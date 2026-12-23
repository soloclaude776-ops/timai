"""Notificaciones push (Web Push con claves VAPID).

Las claves VAPID se generan la primera vez y se guardan en la base (tabla ajustes), así no cambian
con cada despliegue. Funciona en Android (Chrome) y en iPhone (iOS 16.4+ con la app agregada a
la pantalla de inicio).
"""

import base64
import json
import logging
import os
from urllib.parse import urlsplit

import requests
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from py_vapid import Vapid01
from pywebpush import WebPushException, webpush

from . import db
from .db import delete, insert, select

log = logging.getLogger("relay.push")
_vapid = None
# Los servicios de avisos de los navegadores. A cualquier otra dirección el servidor no le manda nada.
AVISOS = ("fcm.googleapis.com", "updates.push.services.mozilla.com", "web.push.apple.com")
AVISOS_FIN = (".push.services.mozilla.com", ".push.apple.com", ".notify.windows.com")


def valida(sub):
    try:
        u = urlsplit(sub["endpoint"])
        casa, bien = u.hostname or "", u.scheme == "https" and u.port in (None, 443) and not u.username
        return bien and (casa in AVISOS or casa.endswith(AVISOS_FIN)) and len(json.dumps(sub)) < 3000
    except (TypeError, ValueError, KeyError, AttributeError):
        return False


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
    if not valida(sub):
        return
    endpoint, t = sub["endpoint"], db.suscripciones
    with db.motor.begin() as c:
        viejas = [f[0] for f in c.execute(select(t.c.id).where(t.c.usuario_id == uid).order_by(t.c.id.desc()).offset(9).limit(500))]
        if viejas:   # hasta 10 aparatos por cuenta
            c.execute(delete(t).where(t.c.id.in_(viejas)))
        c.execute(delete(db.suscripciones).where(db.suscripciones.c.endpoint == endpoint))
        c.execute(insert(db.suscripciones).values(usuario_id=uid, endpoint=endpoint, datos=json.dumps(sub),
                                                  creado_en=db.ahora()))


def desuscribir(endpoint: str, uid: int | None = None):
    donde = db.suscripciones.c.endpoint == endpoint
    if uid is not None:
        donde &= db.suscripciones.c.usuario_id == uid
    with db.motor.begin() as c:
        c.execute(delete(db.suscripciones).where(donde))


def enviar(uid: int, titulo: str, cuerpo: str, url: str = "/", etiqueta: str | None = None, acciones=None):
    """Manda la notificación a todos los celulares del usuario. Borra las suscripciones vencidas."""
    with db.motor.connect() as c:
        subs = [r[0] for r in c.execute(select(db.suscripciones.c.datos).where(db.suscripciones.c.usuario_id == uid))]
    if not subs:
        return 0
    datos = json.dumps({"titulo": titulo, "cuerpo": cuerpo, "url": url, "etiqueta": etiqueta,
                        "acciones": acciones or []}, ensure_ascii=False)
    contacto = os.environ.get("VAPID_CONTACTO") or os.environ.get("RENDER_EXTERNAL_URL") or "https://timaitec.com"
    enviados, sesion = 0, requests.Session()
    sesion.max_redirects = 0
    for s in subs[-10:]:
        info = json.loads(s)
        if not valida(info):
            continue
        try:
            webpush(info, datos, vapid_private_key=_claves(), vapid_claims={"sub": contacto}, ttl=86400, timeout=10, requests_session=sesion)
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
