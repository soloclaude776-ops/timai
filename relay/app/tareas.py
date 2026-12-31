"""Tareas programadas: corren en este servidor aunque la PC del usuario esté apagada.

Tipos: recordatorio, clima, web (se cayó / cambió / apareció un texto), noticias (RSS) e ia (la hace la PC del usuario
con su propia IA; si está apagada queda esperando, o la hace el servidor si tiene una IA conectada).

Las páginas que se vigilan las elige el usuario: `bajar()` solo sale a direcciones públicas de internet, para que nadie
pueda usar una tarea para mirar adentro del servidor.
"""

import asyncio
import hashlib
import html
import http.client
import ipaddress
import json
import logging
import re
import socket
import ssl
import threading
import time
import urllib.parse
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from . import agenda, db

log = logging.getLogger("relay.tareas")
MAX_TAREAS = 20
MAX_RECORDATORIOS = 60   # aparte: se piden charlando y son livianos
TIPOS = {"recordatorio", "clima", "web", "noticias", "ia"}
CLIMA = {0: "despejado", 1: "casi despejado", 2: "algo nublado", 3: "nublado", 45: "con niebla", 48: "con niebla",
         51: "con llovizna", 53: "con llovizna", 55: "con llovizna", 61: "con lluvia suave", 63: "con lluvia",
         65: "con lluvia fuerte", 80: "con chaparrones", 81: "con chaparrones", 82: "con chaparrones fuertes",
         95: "con tormenta", 96: "con tormenta y granizo", 99: "con tormenta y granizo"}


class ErrorTarea(Exception):
    pass


# ====================================================================== cuándo
def zona(nombre):
    try:
        return ZoneInfo(str(nombre or ""))
    except Exception:
        return ZoneInfo("America/Montevideo")


def _es_hora(h):
    return isinstance(h, str) and bool(re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", h))


def _leer_repite(r):
    """Una repetición de agenda.py, revisada campo por campo: viene de afuera."""
    s = _leer_repite_sola(r)
    if r.get("fin"):
        try:
            fin = datetime.fromisoformat(str(r["fin"]))
        except ValueError:
            raise ErrorTarea("No entendí hasta cuándo se repite.")
        if fin.tzinfo or not 2020 <= fin.year <= 2100:
            raise ErrorTarea("No entendí hasta cuándo se repite.")
        s["fin"] = fin.isoformat(timespec="minutes")
    return s


def _leer_repite_sola(r):
    r, mal = r if isinstance(r, dict) else {}, ErrorTarea("No entendí cada cuánto se repite.")

    def entero(clave, a, b):
        v = r.get(clave)
        if not isinstance(v, int) or isinstance(v, bool) or not a <= v <= b:
            raise mal
        return v
    if "cada" in r:
        s = {"cada": entero("cada", 15, 1440)}
        if r.get("desde") or r.get("hasta"):
            if not (_es_hora(r.get("desde")) and _es_hora(r.get("hasta")) and r["desde"] < r["hasta"]):
                raise mal
            s.update(desde=r["desde"], hasta=r["hasta"])
        return s
    if "horas" in r:
        horas, dias = r["horas"], r.get("dias")
        if not (isinstance(horas, list) and 1 <= len(horas) <= 12 and all(map(_es_hora, horas)) and isinstance(dias, list) and dias
                and all(isinstance(d, int) and 0 <= d <= 6 for d in dias)):
            raise mal
        return {"dias": sorted(set(dias)), "horas": sorted(set(horas))}
    if not _es_hora(r.get("hora")):
        raise mal
    if "ano" in r:
        try:
            d, m = r["ano"]
            datetime(2024, m, d)
        except (TypeError, ValueError):
            raise mal
        return {"ano": [d, m], "hora": r["hora"]}
    if "mes_dia" in r:
        try:
            cual, dia = r["mes_dia"]
        except (TypeError, ValueError):
            raise mal
        if type(cual) is not int or type(dia) is not int or cual not in (1, 2, 3, 4, -1) or not 0 <= dia <= 6:
            raise mal
        return {"mes_dia": [cual, dia], "hora": r["hora"]}
    if "mes" in r:
        return {"mes": entero("mes", 1, 31), **({"mes2": entero("mes2", 1, 31)} if r.get("mes2") else {}), "hora": r["hora"]}
    try:
        ancla = datetime.strptime(str(r.get("ancla")), "%Y-%m-%d")
    except ValueError:
        raise mal
    if not 2020 <= ancla.year <= 2100:
        raise mal
    return {"cada_dias": entero("cada_dias", 1, 366), "hora": r["hora"], "ancla": f"{ancla:%Y-%m-%d}"}


def leer_cuando(c):
    """Valida el horario que manda la app. Formas:
    {"tipo":"una","fecha":"2026-12-24","hora":"08:00"} · {"tipo":"dias","dias":[0..6],"hora":"08:00"} (0 = lunes)
    {"tipo":"cada","horas":6} · {"tipo":"agenda","repite":{…}}: las repeticiones de agenda.py (cada 15 días, el 1 de cada mes, varias horas…)"""
    c = c if isinstance(c, dict) else {}
    if c.get("tipo") == "cada":
        try:
            horas = int(c.get("horas"))
        except (TypeError, ValueError):
            horas = 0
        if not 1 <= horas <= 168:
            raise ErrorTarea("Elegí cada cuántas horas (de 1 a 168).")
        return {"tipo": "cada", "horas": horas}
    if c.get("tipo") == "agenda":
        r = _leer_repite(c.get("repite"))
        # `dias` y `hora` son para las versiones de la PC que todavía no conocen esta forma: así la muestran igual
        return {"tipo": "agenda", "repite": r, "texto": agenda.decir(r), "dias": r.get("dias") or list(range(7)),
                "hora": r.get("hora") or r.get("desde") or (r.get("horas") or ["00:00"])[0]}
    if not _es_hora(c.get("hora")):
        raise ErrorTarea("Falta la hora.")
    if c.get("tipo") == "una":
        try:
            datetime.strptime(str(c.get("fecha")), "%Y-%m-%d")
        except ValueError:
            raise ErrorTarea("Falta la fecha.")
        return {"tipo": "una", "fecha": c["fecha"], "hora": c["hora"]}
    dias = sorted({int(d) for d in c.get("dias") or [] if str(d).isdigit() and 0 <= int(d) <= 6})
    if not dias:
        raise ErrorTarea("Elegí al menos un día.")
    return {"tipo": "dias", "dias": dias, "hora": c["hora"]}


def proxima(cuando, tz, desde=None):
    """Próximo momento (epoch) después de `desde`, o None si ya no hay más."""
    desde = desde or time.time()
    if cuando["tipo"] == "cada":
        return desde + cuando["horas"] * 3600
    z = zona(tz)
    if cuando["tipo"] == "agenda":
        base = datetime.fromtimestamp(desde, z).replace(tzinfo=None)
        for _ in range(3):   # donde hay cambio de hora, la hora que se repite podría caer en el pasado
            d = agenda.proxima(cuando["repite"], base)
            if d is None or d.replace(tzinfo=z).timestamp() > desde:
                return d and d.replace(tzinfo=z).timestamp()
            base = d
        return None
    h, m = map(int, cuando["hora"].split(":"))
    if cuando["tipo"] == "una":
        t = datetime.strptime(cuando["fecha"], "%Y-%m-%d").replace(hour=h, minute=m, tzinfo=z).timestamp()
        return t if t > desde else None
    base = datetime.fromtimestamp(desde, z)
    for n in range(8):
        d = (base + timedelta(days=n)).date()
        t = datetime(d.year, d.month, d.day, h, m, tzinfo=z).timestamp()
        if d.weekday() in cuando["dias"] and t > desde:
            return t
    return None


# ====================================================================== bajar páginas públicas
def _ip_publica(host, puerto):
    try:
        opciones = socket.getaddrinfo(host, puerto, type=socket.SOCK_STREAM)
    except OSError:
        raise ErrorTarea(f"No encontré la página {host}.")
    ips = [x[4][0] for x in opciones]
    for ip in ips:
        if not ipaddress.ip_address(ip.split("%")[0]).is_global or ipaddress.ip_address(ip.split("%")[0]).is_multicast:
            raise ErrorTarea("Esa dirección no es una página pública de internet.")
    return next((ip for ip in ips if ":" not in ip), ips[0])


def _conectar(host, puerto, seguro, timeout):
    """Se conecta a la IP que ya se revisó (no vuelve a preguntar el nombre, que podría cambiar en el medio)."""
    s = socket.create_connection((_ip_publica(host, puerto), puerto), timeout)
    if seguro:
        s = ssl.create_default_context().wrap_socket(s, server_hostname=host)
    con = http.client.HTTPConnection(host, puerto, timeout=timeout)
    con.sock = s
    return con


def _cortar(s):
    try:
        s.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass


def bajar(url, tope=800_000, timeout=12):
    """Devuelve (código, texto). Solo http(s) en puertos normales y direcciones públicas; sigue hasta 4 redirecciones."""
    for _ in range(5):
        u = urllib.parse.urlsplit(url)
        if u.scheme not in ("http", "https") or not u.hostname or u.username or u.password:
            raise ErrorTarea("La dirección tiene que empezar con https://")
        try:
            puerto = u.port or (443 if u.scheme == "https" else 80)
            host = u.hostname.encode("idna").decode()
        except (ValueError, UnicodeError):
            raise ErrorTarea("Esa dirección no es válida.")
        if puerto not in (80, 443):
            raise ErrorTarea("Solo puedo mirar páginas en los puertos normales.")
        con, limite = _conectar(host, puerto, u.scheme == "https", timeout), time.time() + 25
        reloj_ = threading.Timer(25, _cortar, (con.sock,))   # una página que gotea tampoco puede ocupar el lugar
        reloj_.daemon = True
        reloj_.start()
        try:
            camino = urllib.parse.quote(u.path or "/", safe="/%:@!$&'()*+,;=~-._") + (
                "?" + urllib.parse.quote(u.query, safe="/%:@!$&'()*+,;=~-._?[]") if u.query else "")
            con.request("GET", camino, headers={"User-Agent": "TimaiTareas/1.0 (+https://timaitec.com)", "Accept": "*/*",
                                                "Accept-Encoding": "identity"})
            r = con.getresponse()
            if r.status in (301, 302, 303, 307, 308) and r.getheader("location"):
                url = urllib.parse.urljoin(url, r.getheader("location"))
                continue
            datos = b""
            while len(datos) < tope and time.time() < limite:
                trozo = r.read1(65536)
                if not trozo:
                    break
                datos += trozo
            juego = re.search(r"charset=([\w-]+)", r.getheader("content-type") or "")
            try:
                return r.status, datos.decode(juego.group(1) if juego else "utf-8", "replace")
            except LookupError:
                return r.status, datos.decode("utf-8", "replace")
        finally:
            reloj_.cancel()
            con.close()
    raise ErrorTarea("La página da demasiadas vueltas (redirecciones).")


_MINUS = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")
_OCULTO = re.compile(r"<(script|style|noscript|svg|template)\b|<!--", re.A)


def solo_texto(h):
    """El texto que se ve. De una sola pasada: una página tramposa no puede dejar al servidor pensando."""
    bajo, partes, i, sin_fin = h.translate(_MINUS), [], 0, set()
    while (a := bajo.find("<", i)) >= 0:
        partes += [h[i:a], " "]
        m = _OCULTO.match(bajo, a)
        cierre = ("-->" if m[0] == "<!--" else "</" + m[1]) if m else ""
        b = bajo.find(cierre, a) if cierre and cierre not in sin_fin else -1
        if cierre and b < 0:
            sin_fin.add(cierre)
        fin = b + 3 if b >= 0 and cierre == "-->" else bajo.find(">", b if b >= 0 else a) + 1
        if fin <= 0:
            i = len(h) if b >= 0 else a + 1
            break
        i = fin
    return re.sub(r"\s+", " ", html.unescape("".join(partes) + h[i:])).strip()


# ====================================================================== qué hace cada tipo
def leer_datos(tipo, d):
    """Valida los datos de cada tipo antes de guardarlos."""
    d = d if isinstance(d, dict) else {}

    def t(clave, n=300):
        return re.sub(r"\s+", " ", str(d.get(clave) or "")).strip()[:n]
    if tipo == "recordatorio":
        if not t("texto"):
            raise ErrorTarea("Escribí qué te tengo que recordar.")
        return {"texto": t("texto")}
    if tipo == "clima":
        return {"ciudad": t("ciudad", 80) or "Montevideo", **({"manana": True} if d.get("manana") is True else {})}
    if tipo in ("web", "noticias"):
        url = t("url", 500)
        if url and "://" not in url:
            url = "https://" + url
        if not re.match(r"https?://[^\s/]+\.[^\s/]+", url):
            raise ErrorTarea("Falta la dirección de la página.")
        if tipo == "noticias":
            return {"url": url}
        modo = d.get("modo") if d.get("modo") in ("caida", "cambia", "contiene") else "caida"
        if modo == "contiene" and not t("texto"):
            raise ErrorTarea("Escribí qué texto tengo que buscar en la página.")
        return {"url": url, "modo": modo, "texto": t("texto")}
    pedido = str(d.get("pedido") or "").strip()[:3000]
    if not pedido:
        raise ErrorTarea("Escribí qué querés que haga.")
    return {"pedido": pedido}


def correr(tipo, d, memoria):
    """Hace la tarea. Devuelve {"ok", "texto", "avisar"} y puede guardar cosas en `memoria` para la próxima vez."""
    if tipo == "recordatorio":
        return {"ok": True, "texto": d["texto"], "avisar": True}
    if tipo == "clima":
        return {"ok": True, "texto": clima(d["ciudad"], bool(d.get("manana"))), "avisar": True}
    if tipo == "noticias":
        return _noticias(d["url"])
    return _web(d, memoria)


def clima(ciudad, manana=False):
    _, g = bajar("https://geocoding-api.open-meteo.com/v1/search?count=10&language=es&name=" + urllib.parse.quote(ciudad))
    lugares = json.loads(g).get("results") or []
    if not lugares:
        raise ErrorTarea(f"No encontré la ciudad «{ciudad}».")
    l = next((x for x in lugares if x.get("country_code") == "UY"), lugares[0])
    _, p = bajar("https://api.open-meteo.com/v1/forecast?timezone=auto&forecast_days=2"
                 f"&latitude={l['latitude']}&longitude={l['longitude']}&current=temperature_2m,weather_code"
                 "&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max")
    p = json.loads(p)
    if manana:
        h = p["daily"]
        return (f"Mañana en {l['name']}: entre {h['temperature_2m_min'][1]:.0f} y {h['temperature_2m_max'][1]:.0f} °C, "
                f"{h['precipitation_probability_max'][1] or 0:.0f}% de lluvia.")
    hoy, lluvia = p["daily"], p["daily"]["precipitation_probability_max"][0] or 0
    return (f"{l['name']}: {p['current']['temperature_2m']:.0f} °C, {CLIMA.get(p['current']['weather_code'], 'variable')}. "
            f"Hoy entre {hoy['temperature_2m_min'][0]:.0f} y {hoy['temperature_2m_max'][0]:.0f} °C, {lluvia:.0f}% de lluvia."
            + (" Llevá paraguas." if lluvia >= 60 else ""))


def _noticias(url):
    codigo, x = bajar(url)
    if codigo >= 400:
        raise ErrorTarea(f"Las noticias respondieron {codigo}.")
    titulos, bajo, i = [], x.translate(_MINUS), 0
    nota = "item" if "<item" in bajo else "entry"
    while len(titulos) < 6 and (a := bajo.find("<" + nota, i)) >= 0:
        i = bajo.find(f"</{nota}>", a)
        if i < 0:
            break
        item = x[a:min(i, a + 20_000)]
        m = re.search(r"(?is)<title[^>]{0,200}>(.{0,2000}?)</title>", item)
        t = solo_texto(m.group(1).replace("<![CDATA[", "").replace("]]>", "")) if m else ""
        if t:
            titulos.append("• " + t[:160])
    if not titulos:
        raise ErrorTarea("Esa dirección no tiene noticias en formato RSS.")
    return {"ok": True, "texto": "\n".join(titulos), "avisar": True}


def _web(d, memoria):
    host = urllib.parse.urlsplit(d["url"]).hostname
    try:
        codigo, cuerpo = bajar(d["url"])
        error = f"respondió con error {codigo}" if codigo >= 400 else ""
    except (OSError, http.client.HTTPException, ErrorTarea) as e:
        if isinstance(e, ErrorTarea) and "No encontré" not in str(e):   # la dirección está mal: no es que se cayó
            raise
        codigo, cuerpo, error = 0, "", "no responde"
    if d["modo"] == "caida":
        antes, memoria["caida"] = memoria.get("caida", False), bool(error)
        if error:
            return {"ok": False, "texto": f"{host} {error}.", "avisar": not antes}
        return {"ok": True, "texto": f"{host} volvió a andar." if antes else f"{host} anda bien.", "avisar": antes}
    if error:
        return {"ok": False, "texto": f"No pude mirar {host}: {error}.", "avisar": False}
    texto = solo_texto(cuerpo)
    if d["modo"] == "contiene":
        esta = d["texto"].lower() in texto.lower()
        antes, memoria["esta"] = memoria.get("esta", False), esta
        return {"ok": True, "texto": f"«{d['texto']}» {'apareció' if esta else 'todavía no está'} en {host}.",
                "avisar": esta and not antes}
    huella = hashlib.sha256(texto.encode()).hexdigest()
    antes, memoria["huella"] = memoria.get("huella"), huella
    if not antes:
        return {"ok": True, "texto": f"Empecé a mirar {host}. Te aviso cuando cambie.", "avisar": False}
    return {"ok": True, "texto": f"{host} cambió." if antes != huella else f"{host} sigue igual.", "avisar": antes != huella}


# ====================================================================== guardar y listar
def publica(f):
    return {"id": f["id"], "nombre": f["nombre"], "tipo": f["tipo"], "datos": json.loads(f["datos"]),
            "cuando": json.loads(f["cuando"]), "zona": f["zona"], "activa": bool(f["activa"]), "proxima": f["proxima"],
            "ultima": f["ultima"]}


def listar(uid):
    t, r = db.tareas, db.resultados
    with db.motor.connect() as c:
        filas = c.execute(db.select(t).where(t.c.usuario_id == uid).order_by(t.c.creado_en.desc())).mappings().all()
        res = c.execute(db.select(r).where(r.c.usuario_id == uid).order_by(r.c.id.desc()).limit(60)).mappings().all()
    return {"tareas": [publica(f) for f in filas], "resultados": [dict(x) for x in res], "maximo": MAX_TAREAS}


def _limpiar_cumplidos(c, uid):
    """Los recordatorios de una sola vez que ya sonaron hace más de dos días no se guardan para siempre."""
    t, r = db.tareas, db.resultados
    viejos = [f.id for f in c.execute(db.select(t.c.id, t.c.cuando).where(
        t.c.usuario_id == uid, t.c.tipo == "recordatorio", t.c.activa.is_(False), t.c.ultima < time.time() - 2 * 86400)) if json.loads(f.cuando)["tipo"] == "una"]
    if viejos:
        c.execute(db.delete(r).where(r.c.tarea_id.in_(viejos), r.c.usuario_id == uid))
        c.execute(db.delete(t).where(t.c.id.in_(viejos), t.c.usuario_id == uid))


def guardar(uid, d):
    tipo = d.get("tipo")
    if tipo not in TIPOS:
        raise ErrorTarea("No conozco ese tipo de tarea.")
    datos, cuando = leer_datos(tipo, d.get("datos")), leer_cuando(d.get("cuando"))
    rep = cuando.get("repite") or {}
    if tipo == "ia" and (cuando["tipo"] == "cada" and cuando["horas"] < 24 or rep.get("cada") or len(rep.get("horas") or []) > 1):
        raise ErrorTarea("Las tareas con IA pueden ir una vez por día. Elegí un horario o cada 24 horas.")
    tz = str(d.get("zona") or "")[:60]
    prox = proxima(cuando, tz)
    if prox is None:
        raise ErrorTarea("Esa fecha ya pasó.")
    if cuando["tipo"] == "cada" and tipo == "web":
        prox = time.time() + 5     # la primera mirada es enseguida
    fila = {"nombre": re.sub(r"\s+", " ", str(d.get("nombre") or "")).strip()[:80] or "Tarea", "tipo": tipo,
            "datos": json.dumps(datos, ensure_ascii=False), "cuando": json.dumps(cuando), "zona": tz, "activa": True,
            "proxima": prox, "memoria": "{}"}
    t = db.tareas
    with db.motor.begin() as c:
        if d.get("id"):
            if not c.execute(db.update(t).where(t.c.id == int(d["id"]), t.c.usuario_id == uid).values(**fila)).rowcount:
                raise ErrorTarea("Esa tarea ya no está.")
        else:
            propias = db.select(db.func.count()).select_from(t).where(t.c.usuario_id == uid)
            if tipo == "recordatorio":
                _limpiar_cumplidos(c, uid)
                if c.execute(propias.where(t.c.tipo == tipo)).scalar() >= MAX_RECORDATORIOS:
                    raise ErrorTarea(f"Llegaste al máximo de {MAX_RECORDATORIOS} recordatorios. Borrá alguno para agregar otro.")
            elif c.execute(propias.where(t.c.tipo != "recordatorio")).scalar() >= MAX_TAREAS:
                raise ErrorTarea(f"Llegaste al máximo de {MAX_TAREAS} tareas. Borrá alguna para agregar otra.")
            if tipo == "ia" and c.execute(db.select(db.func.count()).select_from(t).where(t.c.usuario_id == uid, t.c.tipo == "ia", t.c.activa)).scalar() >= 3:
                raise ErrorTarea("Podés tener hasta 3 tareas con IA andando. Pausá o borrá una.")
            c.execute(db.insert(t).values(usuario_id=uid, creado_en=time.time(), **fila))


def cambiar(uid, tid, que):
    t, r = db.tareas, db.resultados
    with db.motor.begin() as c:
        f = c.execute(db.select(t).where(t.c.id == tid, t.c.usuario_id == uid)).mappings().first()
        if not f:
            raise ErrorTarea("Esa tarea ya no está.")
        if que == "borrar":
            c.execute(db.delete(r).where(r.c.tarea_id == tid))
            c.execute(db.delete(t).where(t.c.id == tid))
        elif que == "pausar":
            c.execute(db.update(t).where(t.c.id == tid).values(activa=False, proxima=None))
        elif que == "seguir":
            prox = proxima(json.loads(f["cuando"]), f["zona"])
            if prox is None:
                raise ErrorTarea("Esa fecha ya pasó: editá la tarea y poné otra.")
            c.execute(db.update(t).where(t.c.id == tid).values(activa=True, proxima=prox))
        elif que == "leer":
            c.execute(db.update(r).where(r.c.tarea_id == tid).values(leido=True))
        elif que != "correr":
            raise ErrorTarea("No conozco esa acción.")
    return dict(f)


def vencidas(ahora):
    """Tareas a las que les llegó la hora. Primero se les pone la próxima fecha, así nunca corren dos veces."""
    t = db.tareas
    with db.motor.begin() as c:
        filas = [dict(f) for f in c.execute(db.select(t).where(t.c.activa, t.c.proxima <= ahora).limit(50)).mappings()]
        for f in filas:
            prox = proxima(json.loads(f["cuando"]), f["zona"], ahora)
            c.execute(db.update(t).where(t.c.id == f["id"]).values(proxima=prox, activa=prox is not None))
    return filas


def la_proxima():
    with db.motor.connect() as c:
        return c.execute(db.select(db.func.min(db.tareas.c.proxima)).where(db.tareas.c.activa)).scalar()


def anotar(f, res, memoria=None, pendiente=False):
    t, r = db.tareas, db.resultados
    fila = {"tarea_id": f["id"], "usuario_id": f["usuario_id"], "nombre": f["nombre"], "ok": bool(res.get("ok")),
            "texto": str(res.get("texto") or "")[:4000], "creado_en": time.time(), "leido": not res.get("avisar", True),
            "pendiente": pendiente}
    with db.motor.begin() as c:
        rid = c.execute(db.insert(r).values(**fila)).inserted_primary_key[0]
        valores = {"ultima": fila["creado_en"]}
        if memoria is not None:
            valores["memoria"] = json.dumps(memoria)
        c.execute(db.update(t).where(t.c.id == f["id"]).values(**valores))
        viejos = db.select(r.c.id).where(r.c.tarea_id == f["id"]).order_by(r.c.id.desc()).offset(30)
        sobran = [x[0] for x in c.execute(viejos.limit(500))]
        if sobran:
            c.execute(db.delete(r).where(r.c.id.in_(sobran)))
    return {"id": rid, **fila, "avisar": res.get("avisar", True)}


def pendientes(uid):
    t, r = db.tareas, db.resultados
    with db.motor.connect() as c:
        filas = c.execute(db.select(t, r.c.id.label("resultado_id")).join_from(r, t, r.c.tarea_id == t.c.id).where(
            r.c.usuario_id == uid, r.c.pendiente).order_by(r.c.id)).mappings().all()
    return [dict(f) for f in filas]


def completar(rid, res):
    r = db.resultados
    with db.motor.begin() as c:
        c.execute(db.update(r).where(r.c.id == rid).values(ok=bool(res.get("ok")), texto=str(res.get("texto") or "")[:4000],
                                                          creado_en=time.time(), leido=False, pendiente=False))
        return dict(c.execute(db.select(r).where(r.c.id == rid)).mappings().first())


# ====================================================================== el reloj
class Reloj:
    """Duerme hasta que toque la próxima tarea. `hacer_ia(tarea)` y `avisar(tarea, resultado)` los da principal.py.

    No pregunta a cada rato a propósito: la base (Neon) se apaga sola cuando nadie la usa y así alcanza el plan gratis.
    Cuando alguien crea o cambia una tarea hay que llamar a `despertar()`."""

    def __init__(self, hacer_ia, avisar):
        self.hacer_ia, self.avisar = hacer_ia, avisar
        self.turno = asyncio.Semaphore(4)
        self.de = {}   # cuenta -> su turno: las páginas lentas de una persona no atrasan a las demás
        self.vivas = set()
        self._cambio = asyncio.Event()

    def despertar(self):
        self._cambio.set()

    async def girar(self):
        while True:
            self._cambio.clear()
            try:
                for f in await asyncio.to_thread(vencidas, time.time()):
                    self.lanzar(f)
                prox = await asyncio.to_thread(la_proxima)
                espera = max(0.5, prox - time.time()) if prox else 6 * 3600
            except Exception:
                log.exception("Falló el reloj de tareas")
                espera = 60
            try:
                await asyncio.wait_for(self._cambio.wait(), min(espera, 6 * 3600))
            except asyncio.TimeoutError:
                pass

    def lanzar(self, f):
        x = asyncio.create_task(self.una(f))
        self.vivas.add(x)
        x.add_done_callback(self.vivas.discard)

    async def una(self, f):
        if f["tipo"] == "recordatorio":   # un recordatorio nunca espera
            return await self._una(f)
        async with self.de.setdefault(f["usuario_id"], asyncio.Semaphore(1)), self.turno:
            await self._una(f)

    async def _una(self, f):
        memoria, pendiente = json.loads(f.get("memoria") or "{}"), False
        try:
            if f["tipo"] == "ia":
                res = await self.hacer_ia(f)
                pendiente = bool(res.pop("pendiente", False))
            else:
                res = await asyncio.to_thread(correr, f["tipo"], json.loads(f["datos"]), memoria)
        except ErrorTarea as e:
            res = {"ok": False, "texto": str(e), "avisar": True}
        except Exception as e:
            log.warning("La tarea %s falló: %s", f["id"], e)
            res = {"ok": False, "texto": "No pude hacerla esta vez. Vuelvo a probar en la próxima.", "avisar": True}
        try:
            r = await asyncio.to_thread(anotar, f, res, memoria, pendiente)
            await self.avisar(f, r)
        except Exception:
            log.exception("No pude guardar el resultado de la tarea %s", f["id"])
