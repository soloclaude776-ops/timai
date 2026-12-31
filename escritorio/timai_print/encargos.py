"""Pedidos para que Timai haga algo solo, a su hora: «todos los días a las 8 mandame las noticias», «avisame si se cae mipagina.com».

Es el mismo archivo en la PC y en el servidor (celular). Se entiende sin IA y queda como una tarea programada, que corre en el
servidor. `entender(texto, ahora)` devuelve (acción, args) o None; `hacer()` la cumple con las funciones que le den.

Regla: ante la duda, None. Lo que diga de cuándo tiene que ser SOLO un cuándo (lo decide agenda.py), pegado al pedido.
"""

import re
import unicodedata
from datetime import datetime

from . import agenda, buscador

ACCIONES = {"encargar", "encargos", "frenar_encargo"}
_ENTREGA = r"mandame|enviame|pasame|decime|contame|traeme|buscame|leeme|avisame|informame"          # se puede pedir para una sola vez
_HACE = r"haceme|armame|escribime|preparame|recomendame|sugerime|proponeme|resumime|dame|ensename|tirame"
_VERBO = re.compile(rf"\b(?:(?P<e>{_ENTREGA})|(?P<h>{_HACE})|me (?P<s>mandes|envies|pases|digas|cuentes|traigas|busques|leas|avises|hagas|armes|escribas|prepares|recomiendes|sugieras|des|ensenes))\b")
_DE_USTED = {"mandes": "mandame", "envies": "mandame", "pases": "pasame", "digas": "decime", "cuentes": "contame", "traigas": "traeme", "busques": "buscame", "leas": "leeme",
             "avises": "avisame", "hagas": "haceme", "armes": "armame", "escribas": "escribime", "prepares": "preparame", "recomiendes": "recomendame", "sugieras": "sugerime", "des": "dame", "ensenes": "enseñame"}
_DATO = re.compile(r"\b(clima|pronostico|noticias?|titulares|novedades|dolar|euro|real|cotizacion|precio|cuanto (?:esta|sale|vale)|va a llover|llueve|como va a estar el (?:dia|tiempo)|resultados?)\b")
_MIO = re.compile(r"\b(que tengo|tengo que|mi agenda|mis (?:recordatorios|ventas|gastos|clientes|cuentas|archivos|correos|mails|notas|tarjetas|pedidos|deudas)|vendi|vendimos|gaste|gane|me deben?|quien debe|la caja|mi (?:caja|stock)|impresora|impresion)\b")
_COLGADO = re.compile(r"\b(para|de|del|en|que|por|con|a|al|y|o|si|cuando|la|el|los|las|un|una|como|sobre|desde|hasta)$")
_ENVUELTO = re.compile(r"^(?:una? )?(?:mensaje|mensajito|aviso|notificacion|mail|correo|whatsapp) (?:con|de|sobre|que diga) ")
_DIRECCION = re.compile(r"(?<![\w@.])((?:https?://)?(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}(?:/[^\s«»\"',]*)?)(?![\w@])", re.I)
_ARCHIVO = re.compile(r"\.(?:pdf|docx?|xlsx?|pptx?|txt|jpe?g|png|mp[34]|zip|csv|exe|stl|3mf|html?)$", re.I)
_VIGILA = re.compile(r"\b(?:avisa(?:me)?|me avises|vigila(?:me)?|controla(?:me)?|fijate|deci(?:me)?|decime)\b")
_CAE = re.compile(r"\b(?:se (?:cae|cayo|caiga|caen|rompe)|deja de (?:andar|funcionar)|deje de (?:andar|funcionar)|no (?:anda|ande|funciona|funcione|responde)|esta caid[ao])\b")
_CAMBIA = re.compile(r"\b(?:cambi[ae]n?|actualic?[aec]e?n?|hay (?:algo nuevo|cambios|algun cambio|novedades)|haya (?:algo nuevo|cambios|novedades))\b")
_APARECE = re.compile(r"\b(?:apare(?:ce|zca)|dice|diga|ponga|pone)\s+(?:el texto |la palabra |la frase )?[«\"“'](?P<q>[^»\"”']{2,120})[»\"”']")
_SITIO = re.compile(r"\b(?:mi|la|una|el|esta) (?:pagina|web|sitio|tienda online)\b")


def plano(texto):
    """Sin tildes ni mayúsculas, con el mismo largo que el original."""
    s = []
    for c in texto:
        b = unicodedata.normalize("NFD", c)[0].lower()
        s.append(b if len(b) == 1 else c)
    return "".join(s)


def en_tarea(cuando, repite):
    """Lo que entendió agenda.py, con la forma que guardan las tareas. Lo simple queda editable en el formulario."""
    if not repite:
        return {"tipo": "una", "fecha": f"{cuando:%Y-%m-%d}", "hora": f"{cuando:%H:%M}"}
    if len(repite.get("horas") or []) == 1 and not repite.get("fin"):
        return {"tipo": "dias", "dias": repite["dias"], "hora": repite["horas"][0]}
    return {"tipo": "agenda", "repite": repite}


def _solo_cuando(trozo, ahora):
    """Si `trozo` dice cuándo y nada más, lo que entendió agenda.py; si no, None."""
    trozo = re.sub(r"\bcada (manana|tarde|noche)\b", r"todas las \1s", re.sub(r"\bcada dia\b", "todos los dias", plano(trozo))).strip(" ,.:;")
    if not trozo or not agenda.tiene_cuando(plano(trozo)):
        return None
    dicho = f"{trozo} recordame zzz"
    r = agenda.entender(dicho, plano(dicho), ahora)
    return r[1] if r and r[0] == "recordar" and r[1].get("texto", "").lower() == "zzz" and not r[1].get("mas") and not (r[1].get("repite") or {}).get("ano") else None


def _cola(que, ahora):
    """(cuándo, dónde empieza) si lo que pide termina diciendo cuándo: «las noticias / todos los días a las 8»."""
    return next(((c, x.start()) for x in list(re.finditer(r"\S+", que))[1:] if (c := _solo_cuando(que[x.start():], ahora))), None)


def _cabeza(que, ahora):
    """Lo mismo, si empieza diciendo cuándo: «todos los días a las 9 / a cuánto está el dólar»."""
    return next(((c, x.end()) for x in reversed(list(re.finditer(r"\S+", que))[:-1][:14]) if (c := _solo_cuando(que[:x.end()], ahora))), None)


def _partir(texto, ahora):
    """(cuándo, verbo, qué) de un pedido con hora, o None."""
    t = plano(texto)
    m = _VERBO.search(t)
    if not m:
        return None
    verbo = _DE_USTED.get(m["s"]) or texto[m.start():m.end()].lower()
    antes = re.sub(r"^\W*(?:(?:hola|che|por favor|quiero que|quisiera que|me gustaria que|necesito que|podes|podrias)\b\W*)+", "", t[:m.start()])
    antes = re.sub(r"\W*\b(?:quiero que|necesito que|quisiera que|me gustaria que|por favor|que)\W*$", "", antes).strip(" ,.:;")
    que = re.sub(r"\W+(?:por favor|porfa|gracias)\W*$", "", texto[m.end():], flags=re.I).strip(" ,.:;¡!¿?")
    entrega = bool(m["e"]) or m["s"] in ("mandes", "envies", "pases", "digas", "cuentes", "traigas", "busques", "leas", "avises")
    if antes:
        c = _solo_cuando(antes, ahora)
        suelto = re.sub(r"\s+(?:(?:de|para) )?(?:hoy|mañana|manana)$", "", que, flags=re.I)   # «el clima de mañana» no dice a qué hora mandarlo
        if c and c.get("falta") and (fin := _cola(suelto, ahora)):    # «todos los días mandame un chiste a las 8»: el cuándo en dos partes
            c, que = _solo_cuando(f"{antes} {que[fin[1]:]}", ahora), que[:fin[1]].strip(" ,.:;")
            if not c or not c.get("repite") or _COLGADO.search(plano(que)):
                return None
            suelto = que
        if not c or not que or _cola(suelto, ahora) or _cabeza(suelto, ahora):
            return None
        if not c.get("repite") and not c.get("falta") and (not entrega or antes.startswith("para ") or not re.search(r"\d|mediodia|medianoche", antes)):
            return None     # «para mañana a las 9 haceme un cartel»: lo quiere hecho ahora
        return c, verbo, que
    if (r := _cabeza(que, ahora)) and entrega and (r[0].get("repite") or r[0].get("falta")):
        cosa = que[r[1]:].strip(" ,.:;")
        return (r[0], verbo, cosa) if _DATO.search(plano(cosa)) and not _cola(cosa, ahora) else None
    if not (r := _cola(que, ahora)):
        return None
    c, cosa = r[0], que[:r[1]].strip(" ,.:;")
    p = plano(cosa)
    if _COLGADO.search(p) or not (c.get("repite") or c.get("falta")):
        return None         # «una receta para todos los días», «decime qué hago mañana a las 9»
    if not _DATO.search(p) and (c.get("falta") or not entrega or verbo not in ("mandame", "enviame", "pasame", "traeme") and re.search(r"\b(?:que|si|como|por que|cuando|porque|donde)\b", p)):
        return None
    return c, verbo, cosa


def _vigilar(texto):
    t = plano(texto)
    if len(t) > 220 or not _VIGILA.search(t) or re.search(r"\b(?:todos los dias|a las \d)", t):
        return None
    dir_ = next((m for m in _DIRECCION.finditer(texto) if not _ARCHIVO.search(m[1])), None)
    aparece, sin = _APARECE.search(t), t[:dir_.start()] + " " * len(dir_[0]) + t[dir_.end():] if dir_ else t
    modo = "contiene" if aparece else "caida" if _CAE.search(sin) else "cambia" if _CAMBIA.search(sin) else "caida" if dir_ and re.match(r"\W*(?:vigila|controla)", t) else ""
    if not modo:
        return None
    if not dir_:
        return ("encargar", {"error": "¿Qué dirección tiene? Decímelo todo junto, por ejemplo: «avisame si se cae mipagina.com»."}) if _SITIO.search(t) else None
    url = dir_[1].rstrip(".,;:)")
    sitio = re.sub(r"^https?://(?:www\.)?", "", url, flags=re.I).rstrip("/")
    cada = re.search(r"\bcada (\d{1,3}|una|dos|tres|seis|doce)? ?horas?\b", sin)
    horas = {"una": 1, "dos": 2, "tres": 3, "seis": 6, "doce": 12, None: 1}.get(cada[1], None) or max(1, min(168, int(cada[1]))) if cada else 1 if modo == "caida" else 3
    datos = {"url": url, "modo": modo, **({"texto": texto[aparece.start("q"):aparece.end("q")]} if aparece else {})}
    nombre = {"caida": f"Si se cae {sitio}", "cambia": f"Si cambia {sitio}", "contiene": f"Si aparece «{datos.get('texto')}» en {sitio}"}[modo]
    return "encargar", {"tarea": {"nombre": nombre[:80], "tipo": "web", "datos": datos, "cuando": {"tipo": "cada", "horas": horas}}}


def entender(texto, ahora):
    texto = re.sub(r"^\W*timai\b[\s,:]*", "", (texto or "").strip(), flags=re.I)
    if not 8 <= len(texto) <= 400 or "\n" in texto:
        return None
    t = plano(texto)
    if re.fullmatch(r"\W*(?:(?:que|cuales|mostrame|ver|decime)\W+)*(?:son\W+)?(?:(?:las|mis)\W+)?tareas programadas(?:\W+(?:tengo|hay))?\W*", t):
        return "encargos", {}
    m = re.match(r"\W*(?:ya )?(?:(?:deja|para) de (?:mandarme|enviarme|pasarme|decirme|contarme|avisarme|traerme)|no me (?:mandes|envies|pases|digas|cuentes|avises|traigas) mas|(?P<b>borra|elimina|saca)(?:me)? la tarea (?:programada )?(?:de|del))\s+(?P<q>.{3,80}?)\W*$", t)
    if m:
        return "frenar_encargo", {"texto": texto[m.start("q"):m.end("q")], "borrar": bool(m["b"])}
    if r := _vigilar(texto):
        return r
    partes = _partir(texto, ahora)
    if not partes:
        return None
    c, verbo, que = partes
    p = plano(que)
    if verbo != "avisame" and _MIO.search(p):
        return "encargar", {"error": "Eso está guardado en tu compu y todavía no lo puedo mandar solo a una hora. Preguntámelo cuando quieras y te lo digo en el momento."}
    if verbo == "decime" and re.match(r"(?:a |que |de )", p) and not _DATO.search(p) or verbo == "avisame" and not _DATO.search(p):
        return None         # «avisame a las 9 que saque la torta» es un recordatorio común
    if c.get("error") or not c.get("cuando"):
        return "encargar", {"error": "¿A qué hora?", "falta": True, "texto": texto}
    rep = c.get("repite")
    que = que[_ENVUELTO.match(p).end():] if _ENVUELTO.match(p) else que
    lugar = re.sub(r"\b(clima|pronóstico|pronostico|tiempo) (?:de|del) (?!hoy|mañana|manana|la |día|dia\b|fin )", r"\1 en ", que, flags=re.I)
    clima = buscador.clima(lugar) if len(que) < 60 and not re.search(r"\b(?:y|noticias?|dolar)\b", plano(que)) else None
    if clima is None and rep and (rep.get("cada") or len(rep.get("horas") or []) > 1):
        return "encargar", {"error": "Eso lo puedo hacer una vez por día. Decímelo con una sola hora, por ejemplo: «todos los días a las 8»."}
    cuando = en_tarea(datetime.fromtimestamp(c["cuando"]).replace(second=0, microsecond=0), rep)
    if clima is not None:
        donde = clima["ciudad"]
        return "encargar", {"tarea": {"nombre": "El clima" + (f" en {donde}" if donde else ""), "tipo": "clima", "datos": {"ciudad": donde, "manana": clima["manana"]}, "cuando": cuando}}
    pedido = f"{verbo[:1].upper()}{verbo[1:]} {que}"
    return "encargar", {"tarea": {"nombre": (que[:1].upper() + que[1:])[:80], "tipo": "ia", "datos": {"pedido": pedido}, "cuando": cuando}}


def completar(antes, respuesta, ahora):
    """Timai preguntó «¿A qué hora?» por `antes` y contestaron `respuesta`: el pedido entero, o None si hablaba de otra cosa."""
    r = agenda.respuesta(respuesta.strip(), plano(respuesta.strip()))
    if len(r) > 40 or not re.search(r"\d|mediodia|medianoche", plano(r)):
        return None
    previo = entender(antes, ahora)
    if not previo or not previo[1].get("falta"):
        return None
    r = f"a las {r}" if re.match(r"\d", r) else r
    m = _VERBO.search(plano(antes))
    for junto in (f"{antes.rstrip(' .!')} {r}", f"{antes[:m.start()].rstrip(' ,')} {r} {antes[m.start():]}".strip()):
        hecho = entender(junto, ahora)
        if hecho and hecho[1].get("tarea"):
            return junto
    return None


# ---------------------------------------------------------------- hacer
def _cuando_dicho(c):
    if c["tipo"] == "cada":
        return "cada hora" if c["horas"] == 1 else f"cada {c['horas']} horas"
    if c["tipo"] == "agenda":
        return c.get("texto") or agenda.decir(c["repite"])
    if c["tipo"] == "dias":
        return agenda.decir({"dias": c["dias"], "horas": [c["hora"]]})
    d = datetime.strptime(f"{c['fecha']} {c['hora']}", "%Y-%m-%d %H:%M")
    return f"el {agenda.DIAS[d.weekday()]} {d.day} de {agenda.MESES[d.month - 1]} a las {c['hora']}"


def _palabras(x):
    return {w[:-1] if len(w) > 4 and w.endswith("s") else w for w in re.findall(r"\w+", plano(x)) if len(w) > 2 and w not in ("las", "los", "del", "una", "sobre", "avisos", "cada", "dias", "todos")}


def hacer(que, args, listar, guardar, cambiar, zona="", ciudad=""):
    """Cumple el pedido y devuelve (salió bien, texto). `listar()`, `guardar(tarea)` y `cambiar(id, qué)` devuelven {"tareas": […]}."""
    if args.get("error"):
        return False, args["error"]
    if que == "encargar":
        t = {**args["tarea"], "zona": zona}
        if t["tipo"] == "clima" and not t["datos"]["ciudad"]:
            t["datos"] = {**t["datos"], "ciudad": ciudad or "Montevideo"}
            t["nombre"] = f"El clima en {t['datos']['ciudad']}"
        guardar(t)
        cada = _cuando_dicho(t["cuando"])
        if t["tipo"] == "web":
            que_hago = {"caida": "te aviso si se cae y cuando vuelva", "cambia": "te aviso si cambia algo", "contiene": f"te aviso cuando aparezca «{t['datos'].get('texto')}»"}[t["datos"]["modo"]]
            return True, f"Listo. Miro {t['datos']['url']} {cada} y {que_hago}. Lo ves y lo cambiás en **Tareas**."
        dicho = f"el clima en {t['datos']['ciudad']}" if t["tipo"] == "clima" else t["nombre"][:1].lower() + t["nombre"][1:]
        return True, f"Listo, {cada}: {dicho}. Te llega como un aviso de Timai, aunque la compu esté apagada. Lo ves y lo cambiás en **Tareas**."
    lista = [x for x in listar()["tareas"] if x["tipo"] != "recordatorio"]
    if que == "encargos":
        return True, "Tenés:\n" + "\n".join(f"- {x['nombre']}: {_cuando_dicho(x['cuando'])}{'' if x['activa'] else ' (en pausa)'}" for x in lista[:20]) if lista else "No tenés tareas programadas. Pedime, por ejemplo: «todos los días a las 8 mandame las noticias»."
    buscadas = _palabras(args["texto"])
    van = [x for x in lista if buscadas and buscadas <= _palabras(x["nombre"] + (" noticias" if x["tipo"] == "noticias" else ""))]
    if not args.get("borrar"):
        van = [x for x in van if x["activa"]]
    if not van:
        return False, f"No encontré ninguna tarea de «{args['texto']}». En **Tareas** están todas."
    if len(van) > 1:
        return False, "Tenés más de una así: " + ", ".join(f"«{x['nombre']}»" for x in van[:5]) + ". Elegila en **Tareas**."
    cambiar(van[0]["id"], "borrar" if args.get("borrar") else "pausar")
    return True, f"Borré «{van[0]['nombre']}»." if args.get("borrar") else f"Listo, ya no te mando más «{van[0]['nombre']}». Quedó en pausa en **Tareas**, por si la querés de vuelta."
