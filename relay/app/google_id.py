"""«Continuar con Google»: lee y comprueba el id_token. Solo usa cryptography (ya instalada por pywebpush)."""
import base64
import hashlib
import hmac
import json
import os
import re
import threading
import time
import urllib.request

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from . import db

CLAVES = os.environ.get("TIMAI_GOOGLE_CLAVES", "https://www.googleapis.com/oauth2/v3/certs")
_c = {"claves": {}, "hasta": 0.0, "pedir_desde": 0.0}
_candado = threading.Lock()


class NoVale(Exception):
    pass


def cliente():
    """El ID público que pega el administrador en su panel. No es secreto."""
    return db.ajuste("_google_cliente") or ""


def guardar_cliente(v):
    v = "".join(str(v or "").split())
    if v.startswith("GOCSPX-"):
        raise ValueError("Eso es el secreto, y no hace falta. Va el «ID de cliente», que termina en .apps.googleusercontent.com.")
    if v and not re.fullmatch(r"[\w-]+\.apps\.googleusercontent\.com", v):
        raise ValueError("Eso no parece un ID de cliente de Google: termina en .apps.googleusercontent.com.")
    db.guardar_ajuste("_google_cliente", v)


def _b64(t):
    return base64.urlsafe_b64decode(t + "=" * (-len(t) % 4))


def huella(t):
    return base64.urlsafe_b64encode(hashlib.sha256(t.encode()).digest()).rstrip(b"=").decode()


def _bajar():
    with urllib.request.urlopen(CLAVES, timeout=8) as r:
        edad = re.search(r"max-age=(\d+)", r.headers.get("Cache-Control", ""))
        return json.loads(r.read(100_000))["keys"], int(edad.group(1)) if edad else 3600


def _clave(kid):
    with _candado:
        ahora = time.time()
        if ahora > _c["hasta"] or (kid not in _c["claves"] and ahora > _c["pedir_desde"]):
            lista, edad = _bajar()
            _c["claves"] = {k["kid"]: rsa.RSAPublicNumbers(int.from_bytes(_b64(k["e"]), "big"), int.from_bytes(_b64(k["n"]), "big")).public_key()
                            for k in lista if k.get("kty") == "RSA"}
            _c["hasta"], _c["pedir_desde"] = ahora + edad, ahora + 60   # un kid inventado no nos hace pedir sin parar
        return _c["claves"].get(kid)


def leer(id_token, secreto):
    """secreto: el que guardó la pestaña; en el nonce fue solo su huella. Devuelve sub, email, si Google manda en ese email y nombre."""
    try:
        cab, cuerpo, firma = id_token.split(".")
        h, d = json.loads(_b64(cab)), json.loads(_b64(cuerpo))
        clave = _clave(h["kid"]) if h["alg"] == "RS256" else None
        if clave is None:
            raise NoVale
        clave.verify(_b64(firma), f"{cab}.{cuerpo}".encode(), padding.PKCS1v15(), hashes.SHA256())
        ahora, nuestro = time.time(), cliente()
        bien = (nuestro and d["aud"] == nuestro and d["iss"] in ("https://accounts.google.com", "accounts.google.com")
                and ahora < d["exp"] and ahora - 600 < d["iat"] < ahora + 60
                and hmac.compare_digest(str(d["nonce"]), huella(secreto)) and d["sub"])
    except (ValueError, KeyError, TypeError, AttributeError, InvalidSignature):
        raise NoVale from None
    if not bien:
        raise NoVale
    email = str(d.get("email") or "").strip().lower()
    manda = d.get("email_verified") is True and (email.endswith("@gmail.com") or bool(d.get("hd")))
    return {"sub": d["sub"], "email": email, "verificado": d.get("email_verified") is True, "manda": manda, "nombre": str(d.get("name") or "")[:80]}
