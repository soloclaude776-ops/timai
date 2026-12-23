"""Entrar a un servicio ajeno con la cuenta de la persona (OAuth 2.1 con PKCE), guardar el permiso cifrado, renovarlo y soltarlo.

La contraseña del servicio nunca pasa por Timai: se escribe en la página del servicio, en el navegador de siempre. Lo que vuelve
a http://127.0.0.1:8765/conectores/vuelta es un código de un solo uso, que acá se cambia por el permiso.
"""

import base64
import hashlib
import ipaddress
import json
import secrets
import socket
import threading
import time
import urllib.parse
from pathlib import Path

from .config import _dpapi
from .mcp import _http, descubrir

IDENTIDAD = "https://timaitec.com/conector.json"   # la tarjeta pública de Timai (herramientas/armar_web.py)


class ErrorPermiso(Exception):
    """Algo que se le puede contar tal cual a la persona."""


class Caja:
    """Un archivo cifrado entero con la cuenta de Windows. Si Windows no puede cifrar, NO se guarda nada."""

    def __init__(self, archivo):
        self.archivo, self._l = Path(archivo), threading.RLock()
        self.datos = self._leer()

    def _leer(self):
        try:
            return json.loads(_dpapi(self.archivo.read_bytes(), False))
        except (OSError, ValueError):
            return {}

    def poner(self, clave, valor):
        with self._l:
            nuevo = {k: v for k, v in self.datos.items() if k != clave}
            if valor is not None:
                nuevo[clave] = valor
            try:
                cifrado = _dpapi(json.dumps(nuevo).encode(), True)
                self.archivo.parent.mkdir(parents=True, exist_ok=True)
                temporal = self.archivo.with_suffix(".tmp")
                temporal.write_bytes(cifrado)
                temporal.replace(self.archivo)
            except OSError:
                raise ErrorPermiso("Windows no me dejó guardar el permiso de forma segura, así que no lo guardé.")
            self.datos = nuevo


def segura(url, local=False):
    """https y a internet de verdad: ni file:, ni javascript:, ni la red de la casa. `local` es solo para las pruebas."""
    try:
        u = urllib.parse.urlsplit(url or "")
        puerto = u.port or 443
    except ValueError:
        raise ErrorPermiso("Esa dirección no es válida.")
    if local and u.scheme == "http" and u.hostname == "127.0.0.1":
        return url
    if u.scheme != "https" or not u.hostname or u.username:
        raise ErrorPermiso("Esa dirección no es segura: tiene que empezar con https://.")
    try:
        destinos = socket.getaddrinfo(u.hostname, puerto, proto=socket.IPPROTO_TCP)
    except OSError:
        raise ErrorPermiso(f"No encuentro {u.hostname}. ¿Hay internet?")
    if any(not ipaddress.ip_address(i[4][0].split("%")[0]).is_global for i in destinos):
        raise ErrorPermiso("Esa dirección es de una red privada, no de internet.")
    return url


class Permisos:
    def __init__(self, caja, vuelta, identidad=IDENTIDAD, nombre="Timai", local=False):
        self.caja, self.vuelta, self.identidad, self.nombre, self.local = caja, vuelta, identidad, nombre, local
        self.pendientes, self._l = {}, threading.Lock()

    # ---- 1. armar la dirección para abrir en el navegador
    def empezar(self, cid, url, www="", emisor=None, alcance=None):
        d = descubrir(url, www)
        s, recurso = d["as"], ((d["prm"] or {}).get("resource") or url)
        if not s:
            raise ErrorPermiso("Ese servicio no contesta cómo se entra. Probá en un rato.")
        if emisor and (s["issuer"] or "").rstrip("/") != emisor.rstrip("/"):
            raise ErrorPermiso("El servicio cambió el lugar donde se entra. Por seguridad no sigo hasta revisarlo.")
        if urllib.parse.urlsplit(recurso).netloc != urllib.parse.urlsplit(url).netloc:
            raise ErrorPermiso("El permiso sería para otro sitio. No sigo.")
        if "S256" not in (s["code_challenge_methods_supported"] or []):
            raise ErrorPermiso("Ese servicio no acepta una entrada segura.")
        for k in ("authorization_endpoint", "token_endpoint"):
            segura(s[k], self.local)
        cliente = self._cliente(s)
        alcance = alcance or d["scope_pedido"] or " ".join((d["prm"] or {}).get("scopes_supported") or [])
        verif, estado = secrets.token_urlsafe(64), secrets.token_urlsafe(32)
        q = {"response_type": "code", "client_id": cliente["client_id"], "redirect_uri": self.vuelta, "state": estado, "resource": recurso,
             "code_challenge_method": "S256",
             "code_challenge": base64.urlsafe_b64encode(hashlib.sha256(verif.encode()).digest()).rstrip(b"=").decode()}
        if alcance:
            q["scope"] = alcance
        with self._l:
            self.pendientes = {k: v for k, v in self.pendientes.items() if v["vence"] > time.time()}
            self.pendientes[estado] = {"cid": cid, "as": s, "cliente": cliente, "verif": verif, "recurso": recurso, "vence": time.time() + 600}
        entrada = s["authorization_endpoint"]
        return entrada + ("&" if "?" in entrada else "?") + urllib.parse.urlencode(q)

    def _cliente(self, s):
        """Con qué nombre se presenta Timai: su tarjeta pública o, si el servicio no la usa, un registro automático que se hace una vez."""
        if s["client_id_metadata_document_supported"]:
            return {"client_id": self.identidad}
        guardado = self.caja.datos.get("registro " + s["issuer"])
        if guardado:
            return guardado
        if not s["registration_endpoint"]:
            raise ErrorPermiso("Ese servicio exige que Timai se anote antes. Todavía no se puede.")
        r = _http(segura(s["registration_endpoint"], self.local), json.dumps({
            "client_name": self.nombre, "redirect_uris": [self.vuelta], "application_type": "native", "grant_types": ["authorization_code", "refresh_token"],
            "response_types": ["code"], "token_endpoint_auth_method": "none"}).encode(), {"Content-Type": "application/json"})
        with r:
            d = json.loads(r.read(100_000)) if r.status in (200, 201) else {}
        if not d.get("client_id"):
            raise ErrorPermiso("Ese servicio no aceptó la conexión.")
        c = {k: d[k] for k in ("client_id", "client_secret", "token_endpoint_auth_method") if d.get(k)}
        self.caja.poner("registro " + s["issuer"], c)
        return c

    # ---- 2. lo que llega al volver del navegador
    def volver(self, q):
        with self._l:
            p = self.pendientes.pop(q.get("state") or "", None)   # sirve una sola vez
        if not p or p["vence"] < time.time():
            raise ErrorPermiso("Ese pedido venció. Volvé a tocar Conectar.")
        if (q.get("iss") and q["iss"] != p["as"]["issuer"]) or (p["as"]["authorization_response_iss_parameter_supported"] and not q.get("iss")):
            raise ErrorPermiso("La respuesta no vino de donde tenía que venir.")
        if q.get("error") or not q.get("code"):
            raise ErrorPermiso("No se dio el permiso. No pasa nada: podés probar de nuevo.")
        t = self._pedir(p["as"], p["cliente"], {"grant_type": "authorization_code", "code": q["code"], "redirect_uri": self.vuelta,
                                                "code_verifier": p["verif"], "resource": p["recurso"]})
        self._guardar(p["cid"], p, t)
        return p["cid"]

    # ---- entrar con un código en pantalla (GitHub): sin vuelta del navegador y sin secretos
    def empezar_codigo(self, cid, recurso, cliente, pedir_codigo, token):
        """Pide el código que la persona escribe en la página del servicio. Devuelve (código, dirección)."""
        s = {"device_authorization_endpoint": pedir_codigo, "token_endpoint": token}
        d = self._pedir(s, {"client_id": cliente}, {}, "device_authorization_endpoint")
        if not all(d.get(k) for k in ("device_code", "user_code", "verification_uri")):
            raise ErrorPermiso("El servicio no dio el código. Probá en un rato.")
        segura(d["verification_uri"], self.local)
        p = {"as": s, "cliente": {"client_id": cliente}, "recurso": recurso, "aparato": d["device_code"], "cada": max(1, float(d.get("interval") or 5)),
             "vence": time.time() + min(1800, float(d.get("expires_in") or 900))}
        with self._l:
            self.pendientes["codigo " + cid] = p   # uno por servicio: el nuevo reemplaza al anterior
        return p, d["user_code"], d["verification_uri"]

    def esperar_codigo(self, cid, p, dormir=time.sleep):
        """Pregunta cada tanto si ya aceptó. True: quedó conectado. False: se pidió otro código en el medio."""
        cada, quien = p["cada"], "codigo " + cid
        while time.time() < p["vence"]:
            dormir(cada)
            if self.pendientes.get(quien) is not p:
                return False
            try:
                t = self._pedir(p["as"], p["cliente"], {"grant_type": "urn:ietf:params:oauth:grant-type:device_code", "device_code": p["aparato"]})
            except OSError:
                continue   # se cortó internet un momento
            if t.get("error") == "slow_down":
                cada = max(cada + 5, float(t.get("interval") or 0))
            elif t.get("error") != "authorization_pending":
                break
        else:
            t = {"error": "expired_token"}
        with self._l:
            if self.pendientes.get(quien) is not p:
                return False
            del self.pendientes[quien]
        if t.get("error"):
            raise ErrorPermiso({"access_denied": "No se dio el permiso. No pasa nada: podés probar de nuevo.", "expired_token": "El código venció. Tocá Conectar otra vez."}
                               .get(t["error"], "El servicio no dio el permiso. Tocá Conectar otra vez."))
        self._guardar(cid, p, t)
        return True

    def _pedir(self, s, c, datos, donde="token_endpoint"):
        cab, datos = {"Content-Type": "application/x-www-form-urlencoded"}, {**datos, "client_id": c["client_id"]}
        if c.get("client_secret"):
            if c.get("token_endpoint_auth_method") == "client_secret_basic":
                par = f"{urllib.parse.quote(c['client_id'], '')}:{urllib.parse.quote(c['client_secret'], '')}"
                cab["Authorization"] = "Basic " + base64.b64encode(par.encode()).decode()
            else:
                datos["client_secret"] = c["client_secret"]
        with _http(segura(s[donde], self.local), urllib.parse.urlencode(datos).encode(), cab) as r:
            crudo = r.read(200_000)
            if r.status != 200:
                raise ErrorPermiso("El servicio no dio el permiso. Volvé a tocar Conectar.")
        try:
            return json.loads(crudo) if crudo.strip() else {}
        except ValueError:
            raise ErrorPermiso("El servicio contestó algo raro. Probá de nuevo.")

    def _guardar(self, cid, p, t, viejo=None):
        if not t.get("access_token") or str(t.get("token_type", "bearer")).lower() != "bearer":
            raise ErrorPermiso("El servicio contestó algo raro. Probá de nuevo.")
        self.caja.poner("cuenta " + cid, {"as": p["as"], "cliente": p["cliente"], "recurso": p["recurso"], "entrar": t["access_token"], "alcance": t.get("scope"),
                                          "renovar": t.get("refresh_token") or viejo, "vence": time.time() + float(t.get("expires_in") or 3600)})

    # ---- 3. usar, renovar y soltar
    def tiene(self, cid):
        return ("cuenta " + cid) in self.caja.datos

    def token(self, cid, renovar=False):
        with self._l:   # de a uno: muchos servicios cambian la llave de renovar en cada uso
            c = self.caja.datos.get("cuenta " + cid)
            if not c:
                raise ErrorPermiso("Primero hay que conectarlo.")
            if c["vence"] - 60 > time.time() and not renovar:
                return c["entrar"]
            if not c["renovar"]:
                raise ErrorPermiso("El permiso venció. Tocá Conectar otra vez.")
            t = self._pedir(c["as"], c["cliente"], {"grant_type": "refresh_token", "refresh_token": c["renovar"], "resource": c["recurso"]})
            if t.get("error"):   # GitHub avisa los errores con un 200
                raise ErrorPermiso("El permiso venció. Tocá Conectar otra vez.")
            self._guardar(cid, c, t, c["renovar"])
            return t["access_token"]

    def soltar(self, cid):
        """Lo borra de acá SIEMPRE; devuelve True si además el servicio confirmó que lo anuló."""
        c = self.caja.datos.get("cuenta " + cid)
        self.caja.poner("cuenta " + cid, None)
        if not c or not c["as"].get("revocation_endpoint"):
            return False
        try:
            self._pedir(c["as"], c["cliente"], {"token": c["renovar"] or c["entrar"]}, "revocation_endpoint")
            return True
        except (ErrorPermiso, OSError, ValueError):
            return False
