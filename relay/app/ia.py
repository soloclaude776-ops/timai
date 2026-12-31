"""IA de Timai: la que viene incluida con la cuenta. La clave la pone el administrador en /admin y vive cifrada en la base.

- Motor: Groq, plan gratis. El cupo gratis es de la clave (no de cada persona): por modelo, unos 100 pedidos por día y
  8.000 tokens por minuto. Por eso hay un tope diario por cuenta, y si un modelo se queda sin cupo se usa el siguiente.
- El cifrado usa TIMAI_SECRETO (variable del servidor, no está en la base): con la base sola no se puede leer la clave.
- También se puede conectar a mano otro motor compatible con OpenAI con TIMAI_IA_URL, TIMAI_IA_CLAVE y TIMAI_IA_MODELO.
- Imágenes, y chat de respaldo cuando Groq llega a su tope: estudio.py. TIMAI_IMG_DIARIO cambia cuántas imágenes por cuenta y por día.
"""

import base64
import hashlib
import json
import logging
import os
import re
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, insert, select, update
from sqlalchemy.exc import IntegrityError

from . import db, estudio
from .creativo import PARAMETROS

log = logging.getLogger("relay.ia")
GROQ = "https://api.groq.com/openai/v1"
PREFERIDOS = ["openai/gpt-oss-120b", "openai/gpt-oss-20b"]   # de mejor a peor; nunca Qwen (pedido del dueño)
TOPE_TOKENS = 7600        # entrada + salida de un pedido: el plan gratis no acepta más de 8.000 por minuto
DIARIO = 20
AJUSTE = "_ia"            # los ajustes que empiezan con «_» nunca salen del servidor
_lock = threading.Lock()
_guardado = (0.0, None)   # (cuándo se leyó, datos)
_cupo = {}                # modelo -> lo que dijo Groq la última vez
_uso_img = {}


class ErrorIA(Exception):
    pass


class _Ocupado(Exception):
    def __init__(self, segundos):
        self.segundos = segundos


# ---------------------------------------------------------------- la clave
def _caja():
    from cryptography.fernet import Fernet
    s = os.environ.get("TIMAI_SECRETO", "")
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(s.encode()).digest())) if len(s) >= 24 else None


def _datos(refrescar=False):
    global _guardado
    if refrescar or time.time() - _guardado[0] > 30:
        try:
            d = json.loads(db.ajuste(AJUSTE) or "{}")
        except ValueError:
            d = {}
        d["abierta"] = ""
        if d.get("clave") and _caja():
            try:
                d["abierta"] = _caja().decrypt(d["clave"].encode()).decode()
            except Exception:
                log.warning("La clave de IA guardada no se puede abrir con el TIMAI_SECRETO de este servidor.")
        _guardado = (time.time(), d)
    return _guardado[1]


def _guardar(**cambios):
    d = {k: v for k, v in _datos(True).items() if k != "abierta"} | cambios
    db.guardar_ajuste(AJUSTE, json.dumps(d))
    _datos(True)


def _env(clase, x):
    return os.environ.get(f"TIMAI_{clase}_{x}", "").strip()


def _motor():
    """(url, clave, modelos, es_groq) o None si no hay IA conectada."""
    if _env("IA", "URL") and _env("IA", "CLAVE") and _env("IA", "MODELO"):
        return _env("IA", "URL").rstrip("/"), _env("IA", "CLAVE"), [_env("IA", "MODELO")], "groq.com" in _env("IA", "URL")
    d = _datos()
    if d.get("abierta") and d.get("activa", True):
        return os.environ.get("TIMAI_GROQ_URL", GROQ), d["abierta"], d.get("modelos") or PREFERIDOS, True
    return None


def lista(clase):
    if clase == "IA":
        return _motor() is not None
    if clase == "VOZ":
        motor = _motor()
        return bool(motor and motor[3]) or estudio.listo()
    return estudio.listo()


def funciones(u=None):
    return {"tareas": True, "ia_nube": lista("IA"), "imagenes": lista("IMG"), "mira_fotos": lista("IMG"), "voz": lista("VOZ"), "admin": bool(u and u.get("es_admin")), "buscar": True,
            "conectores_apagados": [x for x in (db.ajuste("conectores_apagados") or "").split(",") if x]}   # para frenar uno sin sacar una versión nueva


def conectar(clave):
    """Prueba la clave con Groq y, si anda, la guarda."""
    clave = "".join(str(clave or "").split())
    if clave.startswith("xai-"):
        raise ErrorIA("Esa clave es de Grok, el de X. La que va es de Groq, con Q: empieza con gsk_ y se saca en console.groq.com/keys.")
    if not re.fullmatch(r"gsk_[A-Za-z0-9_-]{20,200}", clave):
        raise ErrorIA("Eso no parece una clave de Groq: empiezan con gsk_. Copiala entera desde console.groq.com/keys.")
    if not _caja():
        raise ErrorIA("Falta TIMAI_SECRETO en el servidor: sin eso no guardo la clave.")
    req = urllib.request.Request(os.environ.get("TIMAI_GROQ_URL", GROQ) + "/models",
                                 headers={"Authorization": f"Bearer {clave}", "User-Agent": "Timai"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            hay = {m["id"] for m in json.loads(r.read()).get("data", [])}
    except urllib.error.HTTPError as e:
        raise ErrorIA("Groq dice que esa clave no es válida. Fijate que esté copiada entera." if e.code in (401, 403) else f"Groq respondió {e.code}. Probá en un rato.")
    except OSError:
        raise ErrorIA("No llego a Groq ahora. Probá en un rato.")
    modelos = [m for m in PREFERIDOS if m in hay] or sorted(
        m for m in hay if not re.search(r"qwen|whisper|guard|orpheus|tts|compound|safeguard|embed", m, re.I))[:2]
    if not modelos:
        raise ErrorIA("Esa cuenta de Groq no tiene modelos para charlar.")
    _cupo.clear()
    _guardar(clave=_caja().encrypt(clave.encode()).decode(), final=clave[-4:], modelos=modelos, activa=True, guardada=time.time())


def configurar(d):
    cambios = {}
    if "activa" in d:
        cambios["activa"] = bool(d["activa"])
    if "diario" in d:
        try:
            cambios["diario"] = min(max(int(d["diario"]), 1), 1000)
        except (TypeError, ValueError):
            raise ErrorIA("El tope por día tiene que ser un número.")
    if d.get("borrar"):
        cambios.update(clave="", final="", modelos=[], guardada=None)
        _cupo.clear()
    if cambios:
        _guardar(**cambios)


def probar():
    antes = time.time()
    texto = completar([{"role": "user", "content": "Contestá solo: ¡Hola, soy Timai y ya funciono!"}], 200)
    return {"texto": texto, "segundos": round(time.time() - antes, 1)}


# ---------------------------------------------------------------- cuánto se usó (queda en la base)
def _hoy(menos=0):
    return (datetime.now(ZoneInfo("America/Montevideo")) - timedelta(days=menos)).strftime("%Y-%m-%d")


def _anotar(uid, pedidos=0, tokens=0):
    t, dia = db.ia_uso, _hoy()
    donde = (t.c.dia == dia) & (t.c.usuario_id == uid)
    suma = update(t).where(donde).values(pedidos=t.c.pedidos + pedidos, tokens=t.c.tokens + tokens)
    try:
        with db.motor.begin() as c:
            if not c.execute(suma).rowcount:
                c.execute(insert(t).values(dia=dia, usuario_id=uid, pedidos=pedidos, tokens=tokens))
    except IntegrityError:          # dos pedidos crearon la fila a la vez
        with db.motor.begin() as c:
            c.execute(suma)


def usados(uid):
    t = db.ia_uso
    with db.motor.connect() as c:
        return c.execute(select(t.c.pedidos).where((t.c.dia == _hoy()) & (t.c.usuario_id == uid))).scalar() or 0


def diario():
    return int(_env("IA", "DIARIO") or _datos().get("diario") or DIARIO)


def restan(u):
    """Cuántos mensajes le quedan hoy a esta cuenta (None = sin tope: el administrador)."""
    return None if u["es_admin"] else max(0, diario() - usados(u["id"]))


def estado():
    """Lo que ve el administrador. Nunca incluye la clave."""
    d, t, u = _datos(True), db.ia_uso, db.usuarios
    with db.motor.connect() as c:
        dias = {f.dia: f for f in c.execute(select(t.c.dia, func.sum(t.c.pedidos).label("pedidos"), func.sum(t.c.tokens).label("tokens"),
                                                   func.count().label("personas")).where(t.c.dia >= _hoy(13)).group_by(t.c.dia))}
        quienes = [[f.email, f.pedidos] for f in c.execute(select(u.c.email, t.c.pedidos).join(u, u.c.id == t.c.usuario_id)
                                                           .where(t.c.dia == _hoy()).order_by(t.c.pedidos.desc()).limit(10))]
    ahora, hoy = time.time(), dias.get(_hoy())
    return {"conectada": bool(d.get("abierta")), "ilegible": bool(d.get("clave") and not d.get("abierta")), "activa": d.get("activa", True),
            "final": d.get("final", ""), "guardada": d.get("guardada"), "diario": diario(), "a_mano": bool(_env("IA", "CLAVE")),
            "modelos": [{"nombre": m.split("/")[-1], "restan": _cupo.get(m, {}).get("pedidos"), "tope": _cupo.get(m, {}).get("tope"),
                         "espera": max(0, round(_cupo.get(m, {}).get("frio", 0) - ahora))} for m in d.get("modelos") or []],
            "hoy": {"pedidos": int(hoy.pedidos) if hoy else 0, "tokens": int(hoy.tokens) if hoy else 0, "personas": hoy.personas if hoy else 0},
            "dias": [[_hoy(i), int(dias[_hoy(i)].pedidos) if _hoy(i) in dias else 0] for i in range(13, -1, -1)], "quienes": quienes}


# ---------------------------------------------------------------- pedirle a la IA
def _con_fotos(mensajes):
    return any(isinstance(m["content"], list) for m in mensajes)


def _tokens(texto):
    if isinstance(texto, list):   # con fotos: cada una pesa unos 1.500
        return sum(1500 if p.get("type") == "image_url" else _tokens(p.get("text") or "") for p in texto)
    return int(len(texto) / 3.1) + 8


def _segundos(v, defecto=60.0):
    """«7.66s», «2m59.56s», «120» → segundos."""
    if not v:
        return defecto
    m = re.fullmatch(r"(?:(\d+)h)?(?:(\d+)m(?!s))?(?:([\d.]+)(ms|s)?)?", str(v).strip())
    if not m or not m.group(0):
        return defecto
    s = float(m.group(3) or 0) / (1000 if m.group(4) == "ms" else 1)
    return int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + s


def _aprender(modelo, cab, frio=0.0):
    """Groq cuenta en cada respuesta cuánto cupo queda."""
    def num(k):
        try:
            return int(float(cab.get(k)))
        except (TypeError, ValueError):
            return None
    c = _cupo.setdefault(modelo, {})
    if num("x-ratelimit-remaining-requests") is not None:
        c.update(pedidos=num("x-ratelimit-remaining-requests"), tope=num("x-ratelimit-limit-requests"))
    if num("x-ratelimit-remaining-tokens") is not None:
        c.update(tokens=num("x-ratelimit-remaining-tokens"), vuelve=time.time() + _segundos(cab.get("x-ratelimit-reset-tokens")))
    c["frio"] = time.time() + frio if frio else 0


def _falta(modelo, necesita):
    """Segundos hasta que este modelo pueda con el pedido."""
    c, ahora = _cupo.get(modelo, {}), time.time()
    espera = max(0.0, c.get("frio", 0) - ahora)
    if c.get("tokens") is not None and c["tokens"] < necesita:
        espera = max(espera, min(60.0, c.get("vuelve", 0) - ahora))
    return espera


# A veces el modelo se confunde y «llama una herramienta» en vez de escribir el bloque ```visual: se le pide otra vez, más claro.
CONFUNDIDO = re.compile(r"tool_use_failed|model called a tool")
_SIN_HERRAMIENTAS = {"role": "system", "content": "No tenés herramientas ni funciones para llamar. Escribí todo en tu respuesta, como texto; los bloques ```visual también."}


def _abrir(mensajes, max_tokens, pensar, transmitir, tarea="", formato=None):
    _, calor, normal, fuerte, chico = PARAMETROS.get(tarea) or PARAMETROS["charla"]
    if _con_fotos(mensajes):
        try:
            return estudio.mirar(mensajes, min(int(max_tokens or 1800), 3000), min(calor, 0.5), transmitir)
        except estudio.ErrorEstudio as e:
            raise ErrorIA(str(e))
    motor = _motor()
    if not motor:
        raise ErrorIA("La IA de Timai todavía no está conectada.")
    url, clave, modelos, groq = motor
    if chico:   # saludos, tareas programadas y arreglos: primero el modelo chico, así el grande queda para crear
        modelos = sorted(modelos, key=lambda m: "gpt-oss-20b" not in m)
    entrada = sum(_tokens(m["content"]) for m in mensajes)
    salida = min(int(max_tokens or 1800), 6000, TOPE_TOKENS - entrada)
    if salida < min(350, int(max_tokens or 1800)):
        raise ErrorIA("Es muy largo para la IA de Timai. Probá con un texto más corto o empezá una charla nueva.")

    def _respaldo():
        return estudio.chat(mensajes, salida, calor, fuerte if pensar else normal, transmitir, chico, formato) if groq else None
    for vuelta in range(2):
        orden = sorted(modelos, key=lambda m: (_falta(m, entrada + salida) > 0, modelos.index(m)))
        for modelo in orden:
            if _falta(modelo, entrada + min(salida, 1200)) > 0 and groq:
                continue
            cuerpo = {"model": modelo, "messages": mensajes, "stream": transmitir, "temperature": calor}
            cuerpo["max_completion_tokens" if groq else "max_tokens"] = salida
            if groq and transmitir:
                cuerpo["stream_options"] = {"include_usage": True}
            if "gpt-oss" in modelo:
                cuerpo.update(reasoning_effort=fuerte if pensar else normal, include_reasoning=False)
            if formato and not transmitir:
                cuerpo["response_format"] = formato
            req = urllib.request.Request(url + "/chat/completions", data=json.dumps(cuerpo).encode(), headers={
                "Authorization": f"Bearer {clave}", "Content-Type": "application/json", "User-Agent": "Timai"})
            try:
                r = urllib.request.urlopen(req, timeout=90 if not groq else 25 if transmitir else 50)   # si no arranca, que siga el respaldo: nadie espera un minuto y medio
                try:
                    r.fp.raw._sock.settimeout(90)   # ya arrancó: entre una parte y otra puede pensar tranquilo
                except AttributeError:
                    pass
                _aprender(modelo, r.headers)
                return r, modelo
            except urllib.error.HTTPError as e:
                detalle = e.read(2000).decode("utf-8", "replace")
                if e.code == 429:
                    _aprender(modelo, e.headers, max(1.0, _segundos(e.headers.get("retry-after"), 30)))
                elif e.code in (404, 500, 502, 503) or "decommissioned" in detalle or "does not exist" in detalle:
                    _cupo.setdefault(modelo, {})["frio"] = time.time() + (600 if e.code == 404 else 20)
                    log.warning("Groq %s con %s: %s", e.code, modelo, detalle[:200])
                elif e.code == 400 and CONFUNDIDO.search(detalle):
                    log.warning("Groq con %s quiso llamar una herramienta: pruebo otra vez", modelo)
                    if _SIN_HERRAMIENTAS not in mensajes:
                        mensajes = [*mensajes, _SIN_HERRAMIENTAS]
                elif e.code in (401, 403):
                    log.warning("Groq no acepta la clave: %s", detalle[:200])
                    raise ErrorIA("La IA de Timai está desconectada: hay que renovar su clave.")
                elif e.code == 413:
                    raise ErrorIA("Es muy largo para la IA de Timai. Probá con un texto más corto o empezá una charla nueva.")
                else:
                    log.warning("Groq %s con %s: %s", e.code, modelo, detalle[:300])
                    raise ErrorIA(f"La IA respondió con un error ({e.code}). Probá de nuevo.")
            except OSError:
                otra = _respaldo()
                if otra:
                    return otra
                raise ErrorIA("La IA de Timai no responde ahora. Probá en un rato.")
        espera = min(_falta(m, entrada + min(salida, 1200)) for m in modelos)
        if vuelta or espera > 15:
            break
        time.sleep(espera + 0.3)
    otra = _respaldo()
    if otra:
        return otra
    minutos = max(1, round(espera / 60))
    raise ErrorIA("La IA de Timai llegó a su tope gratis por ahora. " + (
        "Probá en un minuto." if minutos <= 1 else f"Vuelve en unos {minutos} minutos." if minutos < 90 else "Se va renovando durante el día."))


FOTO = re.compile(r"data:image/(png|jpeg|webp|gif);base64,")


def leer_mensajes(lista_, tope=22000):
    """Texto y hasta 3 fotos, roles conocidos y un largo máximo."""
    salida, usado, fotos = [], 0, 0
    for m in (lista_ if isinstance(lista_, list) else [])[-40:]:
        if isinstance(m, dict) and m.get("role") in ("system", "user", "assistant") and isinstance(m.get("content"), str):
            salida.append({"role": m["role"], "content": m["content"]})
            usado += len(m["content"])
        elif isinstance(m, dict) and m.get("role") == "user" and isinstance(m.get("content"), list):   # con fotos (Timai Desktop 0.5.2)
            partes = []
            for p in m["content"][:12]:
                p = p if isinstance(p, dict) else {}
                url = (p.get("image_url") if isinstance(p.get("image_url"), dict) else {}).get("url")
                if p.get("type") == "text" and isinstance(p.get("text"), str):
                    partes.append({"type": "text", "text": p["text"]})
                    usado += len(p["text"])
                elif p.get("type") == "image_url" and isinstance(url, str) and FOTO.match(url[:40]) and len(url) <= 4_000_000 and fotos < 3:
                    partes.append({"type": "image_url", "image_url": {"url": url}})
                    fotos += 1
            if partes:
                salida.append({"role": "user", "content": partes})
    if not salida or usado > tope:
        raise ErrorIA("El mensaje es muy largo para la IA de Timai." if salida else "Falta el mensaje.")
    return salida


PASOS_POR_CUENTA = 70     # pasos por día de «Timai navega por vos»: son cortos y no gastan los mensajes de la charla
_uso_pasos = {}   # (cuenta, día) -> pasos


def _contar_paso(u):
    clave = (u["id"], _hoy())
    for k in [k for k in _uso_pasos if k[1] != clave[1]]:
        _uso_pasos.pop(k, None)
    if _uso_pasos.get(clave, 0) >= PASOS_POR_CUENTA and not u["es_admin"]:
        raise ErrorIA("Por hoy ya navegué mucho por vos. Mañana seguimos.")
    _uso_pasos[clave] = _uso_pasos.get(clave, 0) + 1


def reservar(u):
    """Cuenta el pedido antes de hacerlo: muchos a la vez no pueden pasarse del tope. Si no sale, `devolver`."""
    _anotar(u["id"])   # asegura la fila de hoy
    t = db.ia_uso
    donde = (t.c.dia == _hoy()) & (t.c.usuario_id == u["id"])
    if not u["es_admin"]:
        donde &= t.c.pedidos < diario()
    with db.motor.begin() as c:
        bien = c.execute(update(t).where(donde).values(pedidos=t.c.pedidos + 1)).rowcount
    if not bien:
        raise ErrorIA(f"Llegaste a tus {diario()} mensajes de hoy con la IA de Timai. Mañana se renuevan. Si querés seguir ya, podés poner tu propia clave gratis en Ajustes → IA.")


def charlar(u, mensajes, max_tokens=None, pensar=False, tarea=""):
    """Abre el pedido (los errores saltan acá) y devuelve un generador de {"v"}, y al final {"fin","restan"} o {"error"}."""
    fotos, paso = _con_fotos(mensajes), tarea == "navegar"
    if fotos:
        _contar_foto(u, 1)
    try:
        if paso:
            _contar_paso(u)
            max_tokens = min(int(max_tokens or 700), 700)
            _anotar(u["id"])
        else:
            reservar(u)
        try:
            r, modelo = _abrir(mensajes, max_tokens, pensar, True, tarea)
        except BaseException:
            if not paso:
                _anotar(u["id"], pedidos=-1)
            raise
    except BaseException:
        if fotos:
            _contar_foto(u, -1)
        raise

    def trozos(r=r, modelo=modelo, otra_vez=True):
        fin, gasto, letras = "corte", 0, 0
        try:
            with r:
                for linea in r:
                    linea = linea.decode("utf-8", "replace").strip()
                    if not linea.startswith("data:") or linea.endswith("[DONE]"):
                        continue
                    try:
                        d = json.loads(linea[5:])
                    except ValueError:
                        continue
                    if d.get("error") and otra_vez and not letras and CONFUNDIDO.search(json.dumps(d["error"])):
                        log.warning("Groq con %s quiso llamar una herramienta: pruebo otra vez", modelo)
                        try:
                            nuevo = _abrir([*mensajes, _SIN_HERRAMIENTAS], max_tokens, pensar, True, tarea)
                        except ErrorIA as e:
                            yield {"error": str(e)}
                            return
                        yield from trozos(*nuevo, otra_vez=False)
                        return
                    if d.get("error"):
                        yield {"error": "La IA se cortó a mitad de camino. Probá de nuevo."}
                        return
                    gasto = ((d.get("usage") or (d.get("x_groq") or {}).get("usage") or {}).get("total_tokens")) or gasto
                    o = (d.get("choices") or [{}])[0]
                    fin = o.get("finish_reason") or fin
                    v = (o.get("delta") or {}).get("content")
                    if v is not None and not isinstance(v, str):   # la segunda IA manda los números sueltos como número, no como texto
                        v = json.dumps(v)
                    if v:
                        letras += len(v)
                        yield {"v": v}
            if not letras and otra_vez:   # pensó y no escribió nada: una vez más, pensando poco
                log.warning("%s no escribió nada: pruebo otra vez", modelo)
                try:
                    nuevo = _abrir(mensajes, max_tokens, False, True, "cambiar")
                except ErrorIA as e:
                    yield {"error": str(e)}
                    return
                yield from trozos(*nuevo, otra_vez=False)
                return
            yield {"fin": fin, "restan": restan(u)} | ({"modelo": modelo.split("/")[-1]} if u["es_admin"] else {})   # qué IA es, solo lo ve el administrador
        except OSError:
            yield {"error": "Se cortó la conexión con la IA. Probá de nuevo."}
        finally:
            _anotar(u["id"], tokens=gasto or sum(_tokens(m["content"]) for m in mensajes) + letras // 3)
    return trozos()


def completar(mensajes, max_tokens=1200, u=None, tarea="programada", formato=None):
    if u:
        reservar(u)
    try:
        r, _ = _abrir(mensajes, max_tokens, False, False, tarea, formato)
        with r:
            d = json.loads(r.read())
    except BaseException:
        if u:
            _anotar(u["id"], pedidos=-1)
        raise
    if u:
        _anotar(u["id"], 0, (d.get("usage") or {}).get("total_tokens") or 0)
    v = d["choices"][0]["message"].get("content")
    return ("" if v is None else v if isinstance(v, str) else json.dumps(v)).strip()


# ---------------------------------------------------------------- imágenes
FOTOS_POR_CUENTA = 6   # charlas con fotos por día
VOCES_POR_CUENTA = 200    # audios por día
_uso_voz = {}     # (cuenta, día) -> audios
# Lo que el reconocedor inventa cuando el audio no dice nada.
FANTASMAS = re.compile(r"^\W*(subt[ií]tulos? (realizados? )?por.*|gracias por ver.*|suscr[ií]bete.*|amara\.org.*|¡?gracias!?|m[uú]sica)?\W*$", re.I)
PISTA = "Timai, agendame, recordame mañana a las 3. Haceme una página, un juego, un logo. Cambiale el color. Abrí, buscá, contame. Bo, dale, ta. Impresora 3D, pausá, seguí, ¿cómo va?"


def oir(u, audio, mime):
    """Voz → texto. Primero con el servicio de siempre; si llegó a su tope, con el segundo."""
    clave_uso = (u["id"], _hoy())
    for k in [k for k in _uso_voz if k[1] != clave_uso[1]]:
        _uso_voz.pop(k, None)
    if _uso_voz.get(clave_uso, 0) >= VOCES_POR_CUENTA and not u["es_admin"]:
        raise ErrorIA("Por hoy ya escuché mucho. Escribime, o mañana seguimos hablando.")
    _uso_voz[clave_uso] = _uso_voz.get(clave_uso, 0) + 1
    motor, texto = _motor(), None
    if motor and motor[3]:
        ext = {"audio/ogg": "ogg", "audio/wav": "wav", "audio/mp4": "m4a", "audio/mpeg": "mp3"}.get((mime or "").split(";")[0].strip(), "webm")
        b = "timai" + os.urandom(12).hex()
        campos = {"model": "whisper-large-v3-turbo", "language": "es", "response_format": "json", "temperature": "0", "prompt": PISTA}
        cuerpo = "".join(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n' for k, v in campos.items()).encode()
        cuerpo += f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="voz.{ext}"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode() + audio + f"\r\n--{b}--\r\n".encode()
        try:
            with urllib.request.urlopen(urllib.request.Request(motor[0] + "/audio/transcriptions", data=cuerpo, headers={
                    "Authorization": f"Bearer {motor[1]}", "User-Agent": "Timai", "Content-Type": f"multipart/form-data; boundary={b}"}), timeout=20) as r:
                texto = str(json.loads(r.read()).get("text") or "").strip()
        except (OSError, ValueError) as e:
            log.warning("La voz no salió con la primera: %s", getattr(e, "code", type(e).__name__))
    if texto is None:
        try:
            texto = estudio.oir(audio)
        except estudio.ErrorEstudio as e:
            raise ErrorIA(str(e))
    return "" if FANTASMAS.match(texto) else texto


_uso_fotos = {}   # (cuenta, día) -> charlas con fotos


def _contar_foto(u, n):
    clave = (u["id"], _hoy())
    for k in [k for k in _uso_fotos if k[1] != clave[1]]:
        _uso_fotos.pop(k, None)
    if n > 0 and _uso_fotos.get(clave, 0) >= FOTOS_POR_CUENTA and not u["es_admin"]:
        raise ErrorIA(f"Ya miré {FOTOS_POR_CUENTA} fotos tuyas hoy. Mañana puedo mirar más. En una charla nueva podemos seguir sin fotos.")
    _uso_fotos[clave] = max(0, _uso_fotos.get(clave, 0) + n)


def contar_imagen(uid):
    tope, clave = int(_env("IMG", "DIARIO") or 5), (uid, _hoy())
    if _uso_img.get(clave, 0) >= tope:
        raise ErrorIA(f"Llegaste a tus {tope} dibujos de hoy. Mañana se renuevan.")
    for k in [k for k in _uso_img if k[1] != clave[1]]:
        _uso_img.pop(k)
    _uso_img[clave] = _uso_img.get(clave, 0) + 1


def imagen(uid, pedido, forma):
    """Cuenta el dibujo antes de hacerlo; si no sale, lo devuelve."""
    contar_imagen(uid)
    try:
        return estudio.dibujar(pedido, forma)
    except estudio.ErrorEstudio as e:
        clave = (uid, _hoy())
        _uso_img[clave] = max(0, _uso_img.get(clave, 1) - 1)
        raise ErrorIA(str(e))
