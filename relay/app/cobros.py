"""Cobrar la suscripción con Mercado Pago (Checkout Pro). Está preparado y apagado: solo cuenta cuando el panel pasa a «Modo pago».

- Las claves las escribe el administrador en /admin y se guardan cifradas. Timai nunca ve tarjetas: se paga en la página de Mercado Pago.
- Cada pago suma 30 días. No es débito automático: nadie queda atado.
- Un aviso de pago no se cree: con su número se le pregunta a Mercado Pago, y se comparan cuenta, precio y moneda. Cada pago cuenta una sola vez.
"""
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request

from sqlalchemy.exc import IntegrityError

from . import cuentas, db

log = logging.getLogger("timai.cobros")
AJUSTE = "_cobros"
API = "https://api.mercadopago.com"
DIAS = 30
_guardado = (0.0, {})


class ErrorCobro(Exception):
    pass


def _api():
    return os.environ.get("TIMAI_COBROS_API", API).rstrip("/")   # las pruebas ponen uno de mentira


def _datos(refrescar=False):
    global _guardado
    if refrescar or time.time() - _guardado[0] > 30:
        from .ia import _caja
        try:
            d = json.loads(db.ajuste(AJUSTE) or "{}")
        except ValueError:
            d = {}
        for k in ("clave", "firma"):
            try:
                d["abierta_" + k] = _caja().decrypt(d[k].encode()).decode() if d.get(k) and _caja() else ""
            except Exception:
                d["abierta_" + k] = ""
                log.warning("Las claves de Mercado Pago no se pueden abrir con el TIMAI_SECRETO de este servidor.")
        _guardado = (time.time(), d)
    return _guardado[1]


def listo():
    d = _datos()
    return bool(d.get("abierta_clave") and d.get("abierta_firma"))


def prueba():
    return bool(_datos().get("prueba"))


def estado():
    d = _datos(True)
    return {"conectado": listo(), "final": d.get("final", ""), "pais": d.get("pais", ""), "moneda": d.get("moneda", ""), "prueba": prueba(),
            "ilegible": bool(d.get("clave") and not d.get("abierta_clave"))}


def _pedir(camino, cuerpo=None, clave=None, **cab):
    req = urllib.request.Request(_api() + camino, data=json.dumps(cuerpo).encode() if cuerpo is not None else None, headers={
        "Authorization": "Bearer " + (clave or _datos()["abierta_clave"]), "Content-Type": "application/json", "User-Agent": "Timai", **cab})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read())


MONEDAS = {"MLU": "UYU", "MLA": "ARS", "MLB": "BRL", "MLC": "CLP", "MCO": "COP", "MLM": "MXN", "MPE": "PEN"}


def conectar(clave, firma):
    from .ia import _caja
    clave, firma = "".join(str(clave or "").split()), "".join(str(firma or "").split())
    if not re.fullmatch(r"(APP_USR|TEST)-[A-Za-z0-9-]{20,200}", clave):
        raise ErrorCobro("Eso no parece un «Access Token»: empieza con APP_USR- o TEST-. Copialo entero.")
    if not re.fullmatch(r"[A-Za-z0-9]{20,200}", firma):
        raise ErrorCobro("Falta la «clave secreta» de Webhooks. Copiala entera.")
    if not _caja():
        raise ErrorCobro("Falta TIMAI_SECRETO en el servidor: sin eso no guardo las claves.")
    try:
        yo = _pedir("/users/me", clave=clave)
    except urllib.error.HTTPError as e:
        raise ErrorCobro("Mercado Pago no acepta ese «Access Token»." if e.code in (400, 401, 403) else f"Mercado Pago respondió {e.code}. Probá en un rato.")
    except (OSError, ValueError):
        raise ErrorCobro("No llego a Mercado Pago ahora. Probá en un rato.")
    cifrar = lambda t: _caja().encrypt(t.encode()).decode()   # noqa: E731
    db.guardar_ajuste(AJUSTE, json.dumps({"clave": cifrar(clave), "firma": cifrar(firma), "final": clave[-4:], "pais": yo.get("country_id") or "", "yo": str(yo.get("id") or ""),
                                          "moneda": MONEDAS.get(yo.get("site_id"), ""), "prueba": clave.startswith("TEST-") or "test_user" in (yo.get("tags") or [])}))
    _datos(True)


def quitar():
    db.guardar_ajuste(AJUSTE, "{}")
    _datos(True)


def _precio(a):
    try:
        p = round(float(str(a["precio"]).replace(",", ".")), 2)
    except ValueError:
        p = 0
    moneda = str(a["moneda"]).strip().upper()
    if p <= 0 or not re.fullmatch(r"[A-Z]{3}", moneda):
        raise ErrorCobro("Falta poner bien el precio y la moneda en el panel.")
    return p, moneda


def enlace(u, base):
    """La página de Mercado Pago para pagar un mes. A Mercado Pago no se le manda el email de la cuenta: solo un número."""
    if not listo():
        raise ErrorCobro("El pago con Mercado Pago todavía no está conectado.")
    precio, moneda = _precio(db.todos_los_ajustes())
    cobra = _datos().get("moneda")
    if cobra and moneda != cobra:
        raise ErrorCobro(f"La cuenta de Mercado Pago cobra en {cobra} y el precio está en {moneda}. Hay que cambiarlo en el panel.")
    try:
        r = _pedir("/checkout/preferences", {
            "items": [{"id": "timai-mes", "title": "Timai · 1 mes", "quantity": 1, "unit_price": precio, "currency_id": moneda}],
            "external_reference": f"timai:{u['id']}", "notification_url": f"{base}/api/cobros/aviso", "statement_descriptor": "TIMAI",
            "back_urls": {k: f"{base}/?pago={v}" for k, v in (("success", "listo"), ("pending", "espera"), ("failure", "no"))}, "auto_return": "approved",
        }, **{"X-Idempotency-Key": secrets.token_hex(16)})
        url = r["init_point"]
        if urllib.parse.urlsplit(url).scheme != "https":
            raise ValueError
        return url
    except (OSError, ValueError, KeyError) as e:
        log.warning("Mercado Pago no dio el enlace: %s", getattr(e, "code", type(e).__name__))
        raise ErrorCobro("Mercado Pago no contesta ahora. Probá en un rato.")


def firmado(firma, pedido, dato):
    """El aviso trae «ts=…,v1=…»: es un HMAC que solo puede hacer quien tiene la clave secreta."""
    clave = _datos().get("abierta_firma")
    partes = dict(p.strip().split("=", 1) for p in str(firma or "").split(",") if "=" in p)
    if not (clave and partes.get("ts") and partes.get("v1") and dato):
        return False
    texto = f"id:{str(dato).lower()};" + (f"request-id:{pedido};" if pedido else "") + f"ts:{partes['ts']};"
    return hmac.compare_digest(hmac.new(clave.encode(), texto.encode(), hashlib.sha256).hexdigest(), partes["v1"].lower())


def confirmar(numero):
    """Le pregunta a Mercado Pago por ese pago y, si está bien, suma los días. Devuelve el id de la cuenta o None."""
    if not re.fullmatch(r"\d{4,25}", str(numero)):
        return None
    p = _pedir(f"/v1/payments/{numero}")
    m = re.fullmatch(r"timai:(\d+)", str(p.get("external_reference") or ""))
    if p.get("status") != "approved" or not m or str(p.get("collector_id") or "") != _datos().get("yo"):
        return None
    if p.get("live_mode") is False and not prueba():
        return None
    uid, (precio, moneda) = int(m[1]), _precio(db.todos_los_ajustes())
    if p.get("currency_id") != moneda or float(p.get("transaction_amount") or 0) + 0.01 < precio:
        log.warning("Pago %s con otro monto o moneda: queda para revisar a mano", numero)
        return None
    if not cuentas.usuario(uid):
        return None
    try:
        with db.motor.begin() as c:   # la fila es única: si el aviso llega dos veces, cuenta una
            c.execute(db.insert(db.pagos).values(id=str(numero), usuario_id=uid, monto=str(p["transaction_amount"]), moneda=moneda, creado_en=db.ahora()))
    except IntegrityError:
        return None
    try:
        cuentas.marcar_pagado(uid, dias=DIAS)
    except BaseException:
        with db.motor.begin() as c:
            c.execute(db.delete(db.pagos).where(db.pagos.c.id == str(numero)))
        raise
    return uid
