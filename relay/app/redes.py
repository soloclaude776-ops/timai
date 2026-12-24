"""Publica solo en el Instagram de Timai: tres veces por semana, una de las publicaciones ya hechas (redes.json).

Apagado hasta que el administrador pone su token y toca «Prender». El token se guarda cifrado y se renueva solo. Las imágenes y los
textos salen de herramientas/armar_redes.py: acá no se inventa nada, así siempre se sabe qué se va a publicar.
"""
import asyncio
import json
import logging
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from . import db

log = logging.getLogger("timai.redes")
AJUSTE, SITIO, ZONA = "_redes", "https://timaitec.com", ZoneInfo("America/Montevideo")
POSTS = json.loads((Path(__file__).parent / "redes.json").read_text(encoding="utf-8"))
DIAS, HORA = [0, 2, 4], "19:00"   # lunes, miércoles y viernes
ESPERA = 5     # segundos entre preguntas de «¿ya está la imagen?»


class ErrorRedes(Exception):
    pass


class _Dudoso(ErrorRedes):
    """Falló al publicar y no se sabe si salió: no se prueba de nuevo, para no publicar dos veces."""


def _api():
    return os.environ.get("TIMAI_REDES_API", "https://graph.instagram.com/v27.0").rstrip("/")


def _leer():
    try:
        d = json.loads(db.ajuste(AJUSTE) or "{}")
    except ValueError:
        d = {}
    return {"dias": DIAS, "hora": HORA, "siguiente": 0, "hechas": [], "prendido": False, **d}


def _guardar(d):
    db.guardar_ajuste(AJUSTE, json.dumps(d))


def _clave(d):
    from .ia import _caja
    try:
        return _caja().decrypt(d["clave"].encode()).decode() if d.get("clave") and _caja() else ""
    except Exception:
        return ""


def _pedir(camino, clave, cuerpo=None, **q):
    base = _api() if not camino.startswith("/refresh") else _api().rsplit("/v", 1)[0]
    req = urllib.request.Request(base + camino + ("?" + urllib.parse.urlencode(q) if q else ""), data=json.dumps(cuerpo).encode() if cuerpo is not None else None,
                                 headers={"Authorization": "Bearer " + clave, "Content-Type": "application/json", "User-Agent": "Timai"})
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        try:
            motivo = str(json.loads(e.read(4000))["error"]["message"])[:200].replace(clave, "…")
        except (ValueError, KeyError, TypeError):
            motivo = f"error {e.code}"
        raise ErrorRedes("Instagram contestó: " + motivo)
    except (OSError, ValueError):
        raise ErrorRedes("No llego a Instagram ahora.")


def proxima(d, desde=None):
    """Cuándo toca publicar (datetime de Uruguay). Una sola por día."""
    desde = desde or datetime.now(ZONA)
    for n in range(9):
        x = (desde + timedelta(days=n)).replace(hour=int(d["hora"][:2]), minute=int(d["hora"][3:]), second=0, microsecond=0)
        if x.weekday() in d["dias"] and x > desde and x.date().isoformat() != d.get("ultimo_dia"):
            return x
    return None


def estado():
    d = _leer()
    p = proxima(d) if d["prendido"] else None
    i = d["siguiente"] % len(POSTS)
    return {"conectado": bool(_clave(d)), "ilegible": bool(d.get("clave") and not _clave(d)), "usuario": d.get("usuario", ""), "prendido": d["prendido"], "dias": d["dias"],
            "hora": d["hora"], "proxima": p.timestamp() if p else None, "siguiente": i, "hechas": d["hechas"][-5:], "error": d.get("error", ""), "vence": d.get("vence"),
            "posts": [{**x, "imagen": SITIO + x["imagen"]} for x in POSTS]}


def conectar(clave):
    from .ia import _caja
    clave = "".join(str(clave or "").split())
    if not re.fullmatch(r"[A-Za-z0-9_\-|.]{40,600}", clave):
        raise ErrorRedes("Eso no parece un token de Instagram. Copialo entero.")
    if not _caja():
        raise ErrorRedes("Falta TIMAI_SECRETO en el servidor: sin eso no guardo el token.")
    yo = _pedir("/me", clave, fields="user_id,username")
    yo = yo["data"][0] if isinstance(yo.get("data"), list) and yo["data"] else yo
    if not yo.get("user_id"):
        raise ErrorRedes("Instagram no me dijo de qué cuenta es. Tiene que ser una cuenta profesional (de empresa o de creador).")
    d = _leer()
    if d.get("uid") != str(yo["user_id"]):
        d.update(prendido=False)
    d.update(clave=_caja().encrypt(clave.encode()).decode(), uid=str(yo["user_id"]), usuario=str(yo.get("username") or ""), desde=time.time(),
             vence=time.time() + 60 * 86400, error="")
    _guardar(d)


def cambiar(c):
    d = _leer()
    if c.get("borrar"):
        for k in ("clave", "uid", "usuario", "vence", "desde", "error"):
            d.pop(k, None)
        d["prendido"] = False
    if "dias" in c:
        dias = sorted({x for x in c["dias"] if isinstance(x, int) and 0 <= x <= 6}) if isinstance(c["dias"], list) else []
        if not dias:
            raise ErrorRedes("Elegí al menos un día.")
        d["dias"] = dias
    if "hora" in c:
        if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", str(c["hora"])):
            raise ErrorRedes("Esa hora no existe.")
        d["hora"] = c["hora"]
    if "prendido" in c:
        if c["prendido"] and not _clave(d):
            raise ErrorRedes("Primero conectá Instagram.")
        d.update(prendido=bool(c["prendido"]), error="")
    if c.get("saltar"):
        d["siguiente"] = (d["siguiente"] + 1) % len(POSTS)
    _guardar(d)


def _renovar(d, clave):
    """El token dura 60 días y se renueva solo una vez por semana."""
    from .ia import _caja
    if time.time() - d.get("desde", 0) < 7 * 86400:
        return clave
    try:
        r = _pedir("/refresh_access_token", clave, grant_type="ig_refresh_token", access_token=clave)
        nueva = r["access_token"]
    except (ErrorRedes, KeyError):
        log.warning("No pude renovar el token de Instagram")
        return clave
    d.update(clave=_caja().encrypt(nueva.encode()).decode(), desde=time.time(), vence=time.time() + int(r.get("expires_in") or 5184000))
    _guardar(d)
    return nueva


def publicar():
    """Publica la que sigue. Devuelve su número."""
    d = _leer()
    clave = _clave(d)
    if not clave:
        raise ErrorRedes("Instagram no está conectado.")
    clave = _renovar(d, clave)
    p = POSTS[d["siguiente"] % len(POSTS)]
    caja = _pedir(f"/{d['uid']}/media", clave, {"image_url": SITIO + p["imagen"], "caption": p["texto"], "alt_text": p["alt"]})["id"]
    for _ in range(24):
        como = _pedir(f"/{caja}", clave, fields="status_code").get("status_code")
        if como == "FINISHED":
            break
        if como in ("ERROR", "EXPIRED"):
            raise ErrorRedes("Instagram no pudo leer la imagen.")
        time.sleep(ESPERA)
    else:
        raise ErrorRedes("Instagram tardó demasiado en leer la imagen.")
    hoy = datetime.now(ZONA).date().isoformat()   # se anota antes: si se corta en el medio, no sale dos veces
    d = {**_leer(), "ultimo_dia": hoy, "siguiente": (d["siguiente"] + 1) % len(POSTS)}
    _guardar(d)
    try:
        medio = _pedir(f"/{d['uid']}/media_publish", clave, {"creation_id": caja})["id"]
    except (ErrorRedes, KeyError) as e:
        raise _Dudoso(f"{e} Mirá en Instagram si salió «{p['titulo']}».")
    d.update(hechas=[*d["hechas"], {"id": p["id"], "titulo": p["titulo"], "cuando": time.time(), "medio": str(medio)}][-60:], error="")
    _guardar(d)
    return p["id"]


class Reloj:
    def __init__(self, avisar):
        self.avisar, self._cambio, self.turno = avisar, asyncio.Event(), asyncio.Lock()

    def despertar(self):
        self._cambio.set()

    async def ahora(self):
        async with self.turno:
            return await asyncio.to_thread(publicar)

    async def girar(self):
        fallas = 0
        while True:
            self._cambio.clear()
            espera = 12 * 3600
            try:
                d = await asyncio.to_thread(_leer)
                p = proxima(d) if d["prendido"] else None
                if p:
                    espera = max(1, p.timestamp() - time.time())
                elif d.get("clave"):   # apagado pero conectado: que no se venza
                    await asyncio.to_thread(lambda: _renovar(d, _clave(d)) if _clave(d) else None)
            except Exception:
                log.exception("Falló el reloj de redes")
                p, espera = None, 600
            try:
                await asyncio.wait_for(self._cambio.wait(), min(espera, 12 * 3600))
                continue
            except asyncio.TimeoutError:
                if not p or espera > 12 * 3600:
                    continue
            for intento in range(3):
                try:
                    if not (await asyncio.to_thread(_leer))["prendido"]:
                        break
                    await self.ahora()
                    fallas = 0
                    break
                except Exception as e:
                    log.warning("No salió la publicación: %s", e)
                    motivo = str(e) if isinstance(e, ErrorRedes) else "Algo falló al publicar."
                    fallas += 1
                    await asyncio.to_thread(lambda: _guardar({**_leer(), "error": motivo}))
                    if isinstance(e, _Dudoso) or intento == 2:
                        await asyncio.to_thread(self.avisar, motivo)
                        break
                    await asyncio.sleep(1200)
