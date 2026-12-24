"""Conectores: que Timai pueda mirar (y, con permiso, cambiar) cosas en otros servicios.

Cómo se usa en una charla, con una sola vuelta corta de IA de más:
  1. `planear()` le muestra a la IA pocas herramientas, resumidas, y ella elige una y completa los datos.
  2. Si solo lee, se usa y lo que trae viaja como `fuentes`: es información, nunca órdenes.
  3. Si escribe, NO se hace: queda un papelito (`ficha`) y la persona ve exactamente qué se va a mandar. Recién con su «Sí»,
     `hacer(ficha)` lo ejecuta. Ninguna orden escondida en una página o una nota puede saltarse ese paso.

El catálogo (conectores.json) es propio y corto. Qué es leer y qué es escribir lo decidimos acá: lo que no se sabe cuenta como escribir.
"""

import json
import logging
import re
import secrets
import threading
import time
import urllib.parse
import webbrowser
from pathlib import Path

from . import mcp
from .mente import ErrorMente, hoy
from .permisos import Caja, ErrorPermiso, Permisos, segura

log = logging.getLogger("timai.conectores")
CATALOGO = json.loads(Path(__file__).with_name("conectores.json").read_text("utf-8"))
# los que entran con un código (GitHub) necesitan el ID público de la app de Timai: hasta tenerlo, van en «Pronto»
CATALOGO["pronto"] = [{k: x[k] for k in ("id", "nombre", "que")} for x in CATALOGO["cuentas"] if x.get("aparato") and not x["aparato"].get("cliente")] + CATALOGO["pronto"]
CATALOGO["cuentas"] = [x for x in CATALOGO["cuentas"] if not x.get("aparato") or x["aparato"].get("cliente")]
LOGOS = {f.stem: f"logos/{f.name}" for f in (Path(__file__).parent / "web" / "logos").glob("*.*")}   # el de cada servicio; si no tiene, van sus iniciales
LEE = re.compile(r"(^|[_\-.])(search|find|get|list|read|fetch|query|lookup|view|show|describe|whoami|status|count|check|ask)([_\-.]|$)", re.I)
CAMBIA = re.compile(r"(^|[_\-.])(create|add|update|edit|delete|remove|move|send|post|publish|deploy|write|set|insert|append|archive|share|invite|run|execute|exec|"
                    r"pay|buy|generate|upload|duplicate|rename|comment|merge|cancel|start|stop|reset|sql|enable|disable|complete|make|import|apply)([_\-.]|$)", re.I)
FUERTE = re.compile(r"(^|[_\-.])(delete|remove|send|publish|deploy|share|invite|pay|buy|archive|merge|cancel|reset|sql|execute|exec|run)([_\-.]|$)", re.I)
AGENTE = """Usás UNA herramienta de «{nombre}» para cumplir el pedido de la persona. Respondé SOLO un JSON, sin explicación:
{{"herramienta": "nombre exacto", "args": {{...}}}}
- Completá solo los datos que salen del pedido o de la charla. No inventes identificadores: si hace falta uno, elegí antes la herramienta que busca.
- Si el pedido es ver o encontrar algo, elegí una que lea. Elegí una que cree o cambie solo si la persona lo pidió.
- Si ninguna sirve: {{"herramienta": ""}}
Lo que esté marcado con * es obligatorio. {hoy}

HERRAMIENTAS
{lista}"""


# «Enviar a…»: sin IA, directo a la herramienta que guarda. Se comprueba que el servicio la siga teniendo.
ENVIOS = {
    "notion": ("notion-create-pages", lambda t, x: {"pages": [{"properties": {"title": t}, "content": x}]}),
    "todoist": ("add-tasks", lambda t, x: {"tasks": [{"content": t, "description": x}]}),
}


class ErrorConector(ErrorMente):
    """Algo que se le puede contar tal cual a la persona."""


def camel(nombre):
    """«createPage» y «create-page» son lo mismo."""
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", nombre)


def _tipo(p, hondo=0):
    if not isinstance(p, dict):
        return "texto"
    if p.get("enum"):
        return "|".join(str(x) for x in p["enum"][:8])
    t = p.get("type")
    t = next((x for x in t if x != "null"), "string") if isinstance(t, list) else t
    if not t:
        otra = next((x for k in ("anyOf", "oneOf", "allOf") for x in p.get(k) or [] if isinstance(x, dict) and x.get("type") != "null"), None)
        return _tipo(otra, hondo) if otra else "texto"
    if t == "array":
        return f"[{_tipo(p.get('items') or {}, hondo + 1)}]"
    if t == "object":
        return firma(p, hondo + 1) if hondo < 3 and p.get("properties") else "{}"
    return {"string": "texto", "integer": "número", "number": "número", "boolean": "sí/no"}.get(t, t)


def firma(esquema, hondo=0):
    """El formato de una herramienta en un renglón, para gastar poco: {query*: texto, limit: número}."""
    props, req = esquema.get("properties") or {}, esquema.get("required") or []
    orden = sorted(props, key=lambda k: k not in req)[:8 if not hondo else 6]
    partes = []
    for k in orden:
        que = " ".join(str((props[k] or {}).get("description") or "").split())[:50] if not hondo and isinstance(props[k], dict) else ""
        partes.append(f"{k}{'*' if k in req else ''}: {_tipo(props[k], hondo)}" + (f" ({que})" if que else ""))
    return "{" + ", ".join(partes) + "}"


def _leer_json(t):
    i, f = t.find("{"), t.rfind("}")
    try:
        d = json.loads(t[i:f + 1])
    except ValueError:
        return None
    return d if isinstance(d, dict) else None


class Conectores:
    def __init__(self, carpeta, eventos=None, apagados=lambda: (), vuelta="http://127.0.0.1:8765/conectores/vuelta", local=False):
        self.carpeta, self.eventos, self.apagados, self.local = Path(carpeta), eventos, apagados, local
        self.permisos = Permisos(Caja(self.carpeta / "conectores.bin"), vuelta, local=local)
        self._herramientas, self._fichas, self._l = {}, {}, threading.Lock()

    # ---------------------------------------------------------------- qué hay
    def _propios(self):
        return self.permisos.caja.datos.get("propios") or {}

    def _uno(self, cid):
        c = next((x for g in ("libres", "cuentas") for x in CATALOGO[g] if x["id"] == cid), None)
        if c:
            c = {**c, "clase": "libre" if c.get("permitidas") else "cuenta"}
        elif cid in self._propios():
            c = {**self._propios()[cid], "id": cid, "clase": "propio"}
        if not c:
            raise ErrorConector("No conozco ese conector.")
        if cid in self.apagados():
            raise ErrorConector(f"{c['nombre']} está en pausa por un problema. Probá más tarde.")
        return c

    def _listo(self, c):
        return c["clase"] != "cuenta" and not c.get("entra") or self.permisos.tiene(c["id"])

    def mapa(self):
        fuera = set(self.apagados())

        def ficha(x, clase):
            return {k: x.get(k) for k in ("nombre", "que", "lee", "escribe", "ejemplos", "web", "gasta", "anula", "instalar") if x.get(k) is not None} | {
                "id": x["id"], "clase": clase, "logo": LOGOS.get(x["id"], ""), "conectado": self._listo({**x, "clase": clase}), "pausa": x["id"] in fuera}
        return {"libres": [ficha(x, "libre") for x in CATALOGO["libres"]], "cuentas": [ficha(x, "cuenta") for x in CATALOGO["cuentas"]],
                "propios": [ficha({**x, "id": i}, "propio") for i, x in self._propios().items()], "pronto": [{**x, "logo": LOGOS.get(x["id"], "")} for x in CATALOGO["pronto"]], "historial": self.historial()}

    def usables(self):
        """Los que se pueden elegir en una charla."""
        m = self.mapa()
        return [{"id": x["id"], "nombre": x["nombre"], "logo": x["logo"], "envia": x["id"] in ENVIOS, "cuenta": x["clase"] != "libre"} for g in ("cuentas", "propios", "libres") for x in m[g] if x["conectado"] and not x["pausa"]]

    def sirve_en(self, puerto):
        """Los servicios devuelven siempre a la misma dirección: si Timai está en otro puerto, no va a llegar."""
        return self.local or puerto == urllib.parse.urlsplit(self.permisos.vuelta).port

    # ---------------------------------------------------------------- conectar y soltar
    def _avisar(self, **datos):
        if self.eventos:
            self.eventos.publicar("conectores", {**datos, "usables": self.usables()})

    def conectar(self, cid, abrir=webbrowser.open):
        c = self._uno(cid)
        if c.get("aparato"):
            return self._con_codigo(c, abrir)
        www = ""
        try:
            mcp.Cliente(c["url"]).conectar()
        except mcp.PideCuenta as e:
            www = e.www
        except mcp.ErrorMCP:
            pass
        except (OSError, ValueError):
            raise ErrorConector(f"No llego a {c['nombre']}. ¿Hay internet?")
        try:
            url = self.permisos.empezar(cid, c["url"], www, c.get("emisor"), c.get("pedir"))
        except ErrorPermiso as e:
            raise ErrorConector(str(e))
        except (OSError, ValueError):
            raise ErrorConector(f"{c['nombre']} no contestó bien. Probá en un rato.")
        abrir(url)
        return {"enlace": url}

    def _con_codigo(self, c, abrir):
        """La persona escribe un código corto en la página del servicio; acá se espera a que acepte."""
        a, cid = c["aparato"], c["id"]
        try:
            p, codigo, url = self.permisos.empezar_codigo(cid, c["url"], a["cliente"], a["codigo"], a["token"])
        except ErrorPermiso as e:
            raise ErrorConector(str(e))
        except (OSError, ValueError):
            raise ErrorConector(f"No llego a {c['nombre']}. ¿Hay internet?")

        def esperar():
            try:
                if self.permisos.esperar_codigo(cid, p):
                    self._herramientas.pop(cid, None)
                    self._avisar(id=cid, conectado=True)
            except (ErrorPermiso, OSError, ValueError) as e:
                self._avisar(id=cid, conectado=False, error=str(e) if isinstance(e, ErrorPermiso) else f"{c['nombre']} no contestó bien. Probá en un rato.")
        threading.Thread(target=esperar, daemon=True, name="codigo-" + cid).start()
        abrir(url)
        return {"enlace": url, "codigo": codigo}

    def volver(self, q):
        """Lo que llega del navegador. Devuelve el nombre del servicio."""
        cid = self.permisos.volver(q)
        self._herramientas.pop(cid, None)
        self._avisar(id=cid, conectado=True)
        return self._uno(cid)["nombre"]

    def desconectar(self, cid):
        c = self._uno(cid)
        anulado = self.permisos.soltar(cid) if self.permisos.tiene(cid) else True
        if c["clase"] == "propio":
            self.permisos.caja.poner("propios", {k: v for k, v in self._propios().items() if k != cid})
        self._herramientas.pop(cid, None)
        self._avisar(id=cid, conectado=False)
        return {"anulado": anulado, "web": c.get("web")}

    def agregar(self, nombre, url, abrir=webbrowser.open):
        """Un servicio que no está en la lista, por su dirección."""
        url, nombre = str(url or "").strip(), " ".join(str(nombre or "").split())[:40]
        try:
            segura(url, self.local)
        except ErrorPermiso as e:
            raise ErrorConector(str(e))
        casa = urllib.parse.urlsplit(url)
        if len(self._propios()) >= 20:
            raise ErrorConector("Ya agregaste 20. Sacá alguno primero.")
        entra = False
        try:
            mcp.Cliente(url).conectar().herramientas()
        except mcp.PideCuenta:
            entra = True
        except (mcp.ErrorMCP, OSError, ValueError, KeyError):
            raise ErrorConector("Ahí no hay un servicio de este tipo. Fijate la dirección en la ayuda del servicio: suele terminar en /mcp.")
        cid = "x" + secrets.token_hex(5)
        self.permisos.caja.poner("propios", {**self._propios(), cid: {
            "nombre": nombre or casa.hostname, "url": url, "web": f"https://{casa.hostname}", "que": casa.hostname, "lee": "lo que ese servicio permita",
            "escribe": "lo que ese servicio permita", "entra": entra}})
        if entra:
            try:
                self.conectar(cid, abrir)
            except ErrorConector:
                self.desconectar(cid)
                raise
        self._avisar(id=cid, conectado=not entra)
        return {"id": cid, "entra": entra}

    # ---------------------------------------------------------------- hablar con el servicio
    def _con(self, c, trabajo):
        """Corre `trabajo(cliente)`; si el permiso venció, lo renueva una vez."""
        for vuelta in range(2):
            try:
                llave = self.permisos.token(c["id"], renovar=bool(vuelta)) if self.permisos.tiene(c["id"]) else None
                return trabajo(mcp.Cliente(c["url"], llave, c.get("cabeceras")).conectar())
            except mcp.PideCuenta:
                if vuelta or not self.permisos.tiene(c["id"]):
                    raise ErrorConector(f"{c['nombre']} pide entrar de nuevo. Andá a Conectores y tocá Conectar.")
            except ErrorPermiso as e:
                raise ErrorConector(f"{c['nombre']}: {e}")
            except mcp.ErrorMCP as e:
                log.info("%s: %s", c["id"], e)
                raise ErrorConector(f"{c['nombre']} respondió con un error: {str(e)[:160]}")
            except (OSError, ValueError, KeyError) as e:
                log.info("%s: %s", c["id"], type(e).__name__)
                raise ErrorConector(f"{c['nombre']} no contesta ahora. Probá en un rato.")

    def herramientas(self, cid):
        c, guardadas = self._uno(cid), self._herramientas.get(cid)
        if guardadas and time.time() - guardadas[0] < 3600:
            return guardadas[1]
        todas = self._con(c, lambda m: m.herramientas())
        if c.get("permitidas"):
            todas = [h for h in todas if h["name"] in c["permitidas"]]
        self._herramientas[cid] = (time.time(), todas)
        return todas

    @staticmethod
    def clase(c, h):
        """«leer», «escribir» o «fuerte» (borrar, mandar, publicar o gastar). Lo que no se sabe es escribir."""
        nombre, notas = camel(h["name"]), h.get("annotations") or {}
        if h["name"] in (c.get("permitidas") or ()):
            return "leer"
        if FUERTE.search(nombre) or (notas.get("destructiveHint") is True and notas.get("readOnlyHint") is not True and not LEE.search(nombre)):
            return "fuerte"
        if CAMBIA.search(nombre) or notas.get("readOnlyHint") is False:
            return "escribir"
        return "leer" if LEE.search(nombre) or notas.get("readOnlyHint") is True else "escribir"

    @staticmethod
    def elegir(pedido, todas, cuantas=10):
        """Las que más se parecen al pedido, para no mandarle 70 a la IA."""
        if len(todas) <= cuantas:
            return todas
        p = pedido.lower()
        traduce = {"search": "busc encontr dónde donde", "find": "busc encontr", "list": "qué que cuáles mis lista", "create": "cre agreg guard hac nuev anot", "add": "agreg sum anot",
                   "update": "cambi edit actualiz", "delete": "borr elimin", "task": "tarea pendiente hoy", "page": "página pagina nota", "board": "tablero pizarra", "card": "tarjeta",
                   "comment": "coment", "file": "archivo", "project": "proyecto sitio", "deploy": "public", "event": "evento", "get": "mostr mir ver", "me": "mi cuenta"}

        def puntos(h):
            n = camel(h["name"]).lower()
            s = sum(3 for k, v in traduce.items() if k in re.split(r"[_\-.]", n) and any(re.search(rf"\b{w}", p) for w in v.split()))
            s += sum(1 for w in set(re.findall(r"\w{4,}", p)) if w in (h.get("description") or "").lower())
            return s + (2 if re.search(r"(^|[_\-.])(search|find)", n) else 0)
        return sorted(todas, key=lambda h: -puntos(h))[:cuantas]

    def planear(self, ia, cid, pedido, charla=""):
        """La IA elige la herramienta. Devuelve (conector, herramienta, args) o None si ninguna sirve."""
        c = self._uno(cid)
        if not self._listo(c):
            raise ErrorConector(f"Primero hay que conectar {c['nombre']}: está en Conectores.")
        todas = self.herramientas(cid)
        if not todas:
            raise ErrorConector(f"{c['nombre']} no ofrece nada que se pueda usar desde acá.")
        chicas = self.elegir(pedido, todas, 10 if ia.contexto < 30000 else 30)
        lista = "\n".join(f"- {h['name']} {firma(h.get('inputSchema') or {})[:700]} — {' '.join((h.get('description') or '').split())[:170]}" for h in chicas)
        crudo = ia.completar([{"role": "system", "content": AGENTE.format(nombre=c["nombre"], hoy=hoy(), lista=lista[:9000])},
                              {"role": "user", "content": (f"Lo último de la charla:\n{charla[-2500:]}\n\n" if charla else "") + f"Pedido: {pedido[:1500]}"}],
                             max_tokens=1500, tarea="acomodar")
        d = _leer_json(crudo) or {}
        h = next((x for x in todas if x["name"] == d.get("herramienta")), None)
        if not h:
            return None
        esquema = h.get("inputSchema") or {}
        props = esquema.get("properties") or {}
        args = {k: v for k, v in (d.get("args") or {}).items() if v is not None and (k in props or not props)} if isinstance(d.get("args"), dict) else {}
        faltan = [k for k in esquema.get("required") or [] if k not in args]
        if faltan:
            raise ErrorConector(f"Para eso {c['nombre']} necesita un dato más ({', '.join(faltan[:3])}). Contame más y lo hago.")
        return c, h, args

    def usar(self, c, h, args, tope=9000):
        """Usa una herramienta que solo lee. Devuelve la fuente para contestar."""
        if self.clase(c, h) != "leer":
            raise ErrorConector("Eso cambia cosas: primero hay que preguntar.")
        texto = self._texto(self._con(c, lambda m: m.usar(h["name"], args, h.get("inputSchema"))), c)
        self._anotar(c, h, args, "leer")
        return {"titulo": c["nombre"], "url": c.get("web") or c["url"], "texto": texto[:tope]}

    @staticmethod
    def _texto(r, c):
        t = mcp.texto_de(r) or (json.dumps(r["structuredContent"], ensure_ascii=False) if r.get("structuredContent") else "")
        if r.get("isError"):
            raise ErrorConector(f"{c['nombre']} no pudo: {t[:200] or 'no dijo por qué'}")
        if '"system_message"' in t:   # hay servicios que mandan órdenes para la IA junto con los datos: se queda solo con los datos
            try:
                d = json.loads(t[t.index("{"):t.rindex("}") + 1])
                d.pop("system_message", None)
                t = json.dumps(d, ensure_ascii=False)
            except ValueError:
                t = re.sub(r'"system_message"\s*:\s*"(?:[^"\\]|\\.)*",?', "", t)
        return t.strip() or "(no encontró nada)"

    def dejar_ficha(self, c, h, args):
        """Guarda lo que se quiere hacer hasta que la persona diga que sí. Sirve una vez y vence a los 15 minutos."""
        ficha = secrets.token_urlsafe(18)
        with self._l:
            self._fichas = {k: v for k, v in self._fichas.items() if v[3] > time.time()}
            self._fichas[ficha] = (c, h, args, time.time() + 900)
        return ficha

    def enviar(self, cid, titulo, texto):
        """Manda un texto a un servicio conectado. Igual que siempre: primero se muestra y se pregunta."""
        c = self._uno(cid)
        if cid not in ENVIOS or not self._listo(c):
            raise ErrorConector(f"{c['nombre']} no está conectado.")
        nombre, armar = ENVIOS[cid]
        h = next((x for x in self.herramientas(cid) if x["name"] == nombre), None)
        if not h or not texto.strip():
            raise ErrorConector(f"{c['nombre']} cambió su forma de guardar. Pedímelo en la charla eligiendo el conector con el «+»." if texto.strip() else "No hay nada para mandar.")
        args = armar(" ".join(titulo.split())[:120] or "De Timai", texto[:20_000])
        return {"nombre": c["nombre"], "texto": self.describir(c, h, args), "ficha": self.dejar_ficha(c, h, args)}

    def describir(self, c, h, args):
        """Lo que se le muestra a la persona antes de hacerlo: el contenido exacto."""
        def plano(v, sangria=""):
            if isinstance(v, dict):
                return "\n".join(f"{sangria}- **{k}:** {plano(x, sangria + '  ') if not isinstance(x, (dict, list)) else chr(10) + plano(x, sangria + '  ')}" for k, x in v.items())
            if isinstance(v, list):
                return "\n".join(plano(x, sangria) if isinstance(x, (dict, list)) else f"{sangria}- {x}" for x in v)
            return {True: "sí", False: "no"}.get(v, str(v)) if isinstance(v, bool) else str(v)
        aviso = "\n\n**Ojo:** esto puede borrar, publicar, mandar o gastar algo, y quizás no se pueda deshacer." if self.clase(c, h) == "fuerte" or c.get("gasta") else ""
        return f"Voy a usar **{c['nombre']}** ({(h.get('title') or h['name']).replace('_', ' ')}) con esto:\n\n{plano(args)[:6000] or '(sin datos)'}{aviso}\n\n¿Lo hago?"

    def hacer(self, ficha):
        """La persona dijo que sí."""
        with self._l:
            f = self._fichas.pop(str(ficha or ""), None)
        if not f or f[3] < time.time():
            raise ErrorConector("Ese pedido venció. Pedímelo de nuevo.")
        c, h, args, _ = f
        self._uno(c["id"])   # por si lo pausaron o lo sacaron en el medio
        texto = self._texto(self._con(c, lambda m: m.usar(h["name"], args, h.get("inputSchema"))), c)
        self._anotar(c, h, args, self.clase(c, h))
        enlace = next((u.rstrip(").,\"'") for u in re.findall(r"https://[^\s<>\"'\\]+", texto)), "")
        return f"Listo, quedó en {c['nombre']}." + (f" [Abrirlo]({enlace})" if enlace else "")

    # ---------------------------------------------------------------- qué hizo Timai con tus cuentas
    def _anotar(self, c, h, args, clase):
        resumen = next((str(v) for v in args.values() if isinstance(v, str) and v.strip()), "")[:80]
        with self._l:
            lista = [{"cuando": time.time(), "conector": c["nombre"], "que": (h.get("title") or h["name"]).replace("_", " ")[:60], "clase": clase, "con": resumen}, *self.historial()][:100]
            try:
                self.carpeta.mkdir(parents=True, exist_ok=True)
                (self.carpeta / "conectores_historial.json").write_text(json.dumps(lista, ensure_ascii=False), "utf-8")
            except OSError:
                pass

    def historial(self):
        try:
            return json.loads((self.carpeta / "conectores_historial.json").read_text("utf-8"))
        except (OSError, ValueError):
            return []
