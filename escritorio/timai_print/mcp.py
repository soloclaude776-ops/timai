"""Hablar con otros servicios por MCP, con la biblioteca estándar. Sirve para la versión nueva (2026-07-28, sin sesión) y las anteriores.

Lo usan el buscador (acá y en el servidor) y los conectores (solo en la PC). El original es el de la app de escritorio.
"""

import json
import re
import urllib.error
import urllib.parse
import urllib.request

MODERNA, VIEJA = "2026-07-28", "2025-11-25"
QUIEN = {"name": "Timai", "version": "1.0"}
AGENTE = "Timai/1.0 (+https://timaitec.com)"
TOPE = 3_000_000


class PideCuenta(Exception):
    def __init__(self, codigo, www):
        super().__init__(f"HTTP {codigo}")
        self.codigo, self.www = codigo, www


class ErrorMCP(Exception):
    def __init__(self, texto, codigo=None, http=None):
        super().__init__(texto)
        self.codigo, self.http = codigo, http


class _SinRedir(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a):
        return None


_abridor = urllib.request.build_opener(_SinRedir)


def _http(url, cuerpo=None, cab=None, timeout=25):
    """(codigo, cabeceras, bytes). No tira por códigos de error ni sigue redirecciones de POST."""
    h = {"User-Agent": AGENTE, "Accept": "application/json", **(cab or {})}
    req = urllib.request.Request(url, data=cuerpo, headers=h, method="POST" if cuerpo is not None else "GET")
    ab = _abridor.open if cuerpo is not None else urllib.request.urlopen
    try:
        r = ab(req, timeout=timeout)
    except urllib.error.HTTPError as e:
        r = e
    return r


def _leer(r, rid):
    """Respuesta JSON o SSE → el mensaje JSON-RPC con nuestro id."""
    tipo = (r.headers.get("content-type") or "").lower()
    if "text/event-stream" not in tipo:
        crudo = r.read(TOPE)
        try:
            return json.loads(crudo)
        except ValueError:
            return {"_crudo": crudo[:300].decode("utf-8", "replace")}
    datos, leido = [], 0
    for linea in r:
        leido += len(linea)
        if leido > TOPE:
            break
        linea = linea.decode("utf-8", "replace").rstrip("\r\n")
        if linea.startswith("data:"):
            datos.append(linea[5:].lstrip())
        elif not linea and datos:
            try:
                m = json.loads("\n".join(datos))
            except ValueError:
                m = {}
            datos = []
            if m.get("id") == rid and ("result" in m or "error" in m):
                return m
    return {}


class Cliente:
    def __init__(self, url, token=None, extra=None):
        self.url, self.token, self.extra = url, token, extra or {}
        self.era = self.version = self.sesion = None
        self.info, self.instrucciones, self.capacidades = {}, "", {}
        self._n = 0

    def _mandar(self, metodo, params=None, aviso=False, version=None):
        self._n += 1
        params, cab = dict(params or {}), {"Content-Type": "application/json", "Accept": "application/json, text/event-stream", **self.extra}
        v = version or self.version
        if v:
            cab["MCP-Protocol-Version"] = v
        if v == MODERNA:
            params["_meta"] = {"io.modelcontextprotocol/protocolVersion": v, "io.modelcontextprotocol/clientInfo": QUIEN,
                               "io.modelcontextprotocol/clientCapabilities": {}}
            cab["Mcp-Method"] = metodo
            if metodo == "tools/call":
                cab["Mcp-Name"] = params["name"]
        if self.sesion:
            cab["Mcp-Session-Id"] = self.sesion
        if self.token:
            cab["Authorization"] = "Bearer " + self.token
        m = {"jsonrpc": "2.0", "method": metodo, "params": params}
        if not aviso:
            m["id"] = self._n
        r = _http(self.url, json.dumps(m).encode(), cab)
        with r:
            cod = r.status if hasattr(r, "status") else r.code
            if cod in (401, 403) and (cod == 401 or r.headers.get("www-authenticate")):
                raise PideCuenta(cod, r.headers.get("www-authenticate") or "")
            if cod in (301, 302, 307, 308):
                raise ErrorMCP("redirige a " + str(r.headers.get("location")), http=cod)
            self.sesion = r.headers.get("mcp-session-id") or self.sesion
            if aviso:
                return None
            d = _leer(r, self._n)
        if "error" in d:
            e = d["error"] if isinstance(d["error"], dict) else {"message": str(d["error"])}
            raise ErrorMCP(str(e.get("message"))[:200], e.get("code"), cod)
        if "result" not in d:
            raise ErrorMCP((d.get("_crudo") or json.dumps(d))[:160], http=cod)
        return d["result"]

    def conectar(self):
        """Prueba primero la versión nueva; si el servidor no la entiende, saluda como antes."""
        try:
            r = self._mandar("server/discover", version=MODERNA)
            if r.get("supportedVersions"):
                self.era, self.version = "nueva", MODERNA if MODERNA in r["supportedVersions"] else r["supportedVersions"][0]
                self.capacidades, self.instrucciones = r.get("capabilities") or {}, r.get("instructions") or ""
                self.info = (r.get("_meta") or {}).get("io.modelcontextprotocol/serverInfo") or r.get("serverInfo") or {}
                return self
        except ErrorMCP as e:
            self.detalle_nueva = f"{e.http} {e.codigo} {e}"[:120]
        self.sesion = None
        r = self._mandar("initialize", {"protocolVersion": VIEJA, "capabilities": {}, "clientInfo": QUIEN})
        self.era, self.version = "vieja", r.get("protocolVersion") or VIEJA
        self.info, self.capacidades, self.instrucciones = r.get("serverInfo") or {}, r.get("capabilities") or {}, r.get("instructions") or ""
        try:
            self._mandar("notifications/initialized", aviso=True)
        except (ErrorMCP, OSError):
            pass
        return self

    def herramientas(self):
        lista, cursor = [], None
        for _ in range(10):
            r = self._mandar("tools/list", {"cursor": cursor} if cursor else {})
            lista += r.get("tools") or []
            cursor = r.get("nextCursor")
            if not cursor:
                break
        return lista

    def usar(self, nombre, args):
        return self._mandar("tools/call", {"name": nombre, "arguments": args})


# ---------------------------------------------------------------- descubrir cómo se entra (sin entrar)
def _json(url):
    try:
        with _http(url, timeout=20) as r:
            cod = r.status if hasattr(r, "status") else r.code
            d = json.loads(r.read(400_000)) if cod == 200 else None
            return d if isinstance(d, dict) else None
    except (ValueError, OSError):
        return None


def descubrir(url, www=""):
    """Recorre lo que manda la especificación: recurso protegido → servidor de autorización."""
    u = urllib.parse.urlsplit(url)
    raiz, camino = f"{u.scheme}://{u.netloc}", u.path.rstrip("/")
    m = re.search(r'resource_metadata="?([^",\s]+)', www)
    scope = re.search(r'scope="([^"]+)"', www)
    sal = {"www": www[:240], "scope_pedido": scope.group(1) if scope else None, "prm": None, "as": None}
    for c in ([m.group(1)] if m else []) + ([f"{raiz}/.well-known/oauth-protected-resource{camino}"] if camino else []) + [f"{raiz}/.well-known/oauth-protected-resource"]:
        d = _json(c)
        if d and (d.get("authorization_servers") or d.get("resource")):
            sal["prm_url"], sal["prm"] = c, {k: d.get(k) for k in ("resource", "authorization_servers", "scopes_supported", "resource_name")}
            break
    emisores = (sal["prm"] or {}).get("authorization_servers") or [raiz]
    for em in emisores[:2]:
        e = urllib.parse.urlsplit(em)
        r2, p2 = f"{e.scheme}://{e.netloc}", e.path.rstrip("/")
        cands = [f"{r2}/.well-known/oauth-authorization-server{p2}", f"{r2}/.well-known/openid-configuration{p2}"] + ([f"{r2}{p2}/.well-known/openid-configuration", f"{r2}{p2}/.well-known/oauth-authorization-server"] if p2 else [])
        for c in cands:
            d = _json(c)
            if d and d.get("authorization_endpoint"):
                sal["as_url"] = c
                sal["as"] = {k: d.get(k) for k in ("issuer", "authorization_endpoint", "token_endpoint", "registration_endpoint", "revocation_endpoint",
                                                   "device_authorization_endpoint", "client_id_metadata_document_supported", "code_challenge_methods_supported",
                                                   "token_endpoint_auth_methods_supported", "grant_types_supported", "scopes_supported",
                                                   "authorization_response_iss_parameter_supported")}
                return sal
    return sal


def texto_de(resultado):
    """El texto de lo que contestó una herramienta."""
    return "\n".join(p.get("text", "") for p in (resultado or {}).get("content") or [] if p.get("type") == "text")
