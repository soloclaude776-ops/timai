"""«Recordame mañana a las 3 llamar al dentista», dicho en el chat del celular.

Lo entiende agenda.py (el mismo archivo que usa la PC), sin IA, y queda como una tarea de esta cuenta: suena aunque todo esté apagado.
`atender()` devuelve el texto de la respuesta, o None si el mensaje no era para la agenda.
"""

import json
import re
import time
import unicodedata
from datetime import datetime, timedelta

from . import agenda, buscador, db, encargos, tareas
from .encargos import en_tarea as _en_tarea

ACCIONES = {"recordar", "recordatorios", "olvidar_recordatorio", "mover_recordatorio", "borrar_recordatorios"}
BORRAR_TODOS = "sí, borrá todos los recordatorios"


class _No(Exception):
    """No se puede, y el texto dice por qué."""


def plano(texto):
    """Sin tildes ni mayúsculas, con el mismo largo que el original."""
    salida = []
    for c in texto:
        base = unicodedata.normalize("NFD", c)[0].lower()
        salida.append(base if len(base) == 1 else c)
    return "".join(salida)


def _entender(texto, ahora):
    texto = re.sub(r"^\W*timai\b[\s,:]*", "", texto.strip(), flags=re.I)
    r = agenda.entender(texto, plano(texto), ahora)
    if r and r[0] == "posponer" and r[1].get("sino"):
        return "mover_recordatorio", r[1]["sino"]
    return r if r and r[0] in ACCIONES else None


def _completo(historia, ahora):
    """Si Timai preguntó «¿para cuándo?», junta lo de antes con esta respuesta."""
    texto = historia[-1]["texto"].strip()
    if len(historia) < 3 or historia[-2]["rol"] != "timai" or historia[-3]["rol"] != "yo" or len(texto) > 70:
        return texto
    antes = _entender(historia[-3]["texto"][:300], ahora)
    if not antes or not antes[1].get("falta") or historia[-2]["texto"].strip() != antes[1]["error"]:
        return texto
    texto = agenda.respuesta(texto, plano(texto))
    if not agenda.tiene_cuando(plano(texto)) or _entender(texto, ahora):
        return texto
    return f"{'alarma' if antes[1].get('tipo') == 'alarma' else 'recordame'} {antes[1]['texto']} {texto}"


# ---------------------------------------------------------------- lo guardado
def _los(uid, z):
    """Los recordatorios que todavía van a sonar, del más cercano al más lejano."""
    t = db.tareas
    with db.motor.connect() as c:
        filas = c.execute(db.select(t).where(t.c.usuario_id == uid, t.c.tipo == "recordatorio", t.c.activa).order_by(t.c.proxima)).mappings().all()
    return [{"id": f["id"], "texto": json.loads(f["datos"])["texto"], "cuando": json.loads(f["cuando"]),
             "toca": datetime.fromtimestamp(f["proxima"], z).replace(tzinfo=None)} for f in filas if f["proxima"]]


def _dia(cuando, ahora):
    dias = (cuando.date() - ahora.date()).days
    dia = {0: "hoy", 1: "mañana"}.get(dias, f"el {agenda.DIAS[cuando.weekday()]} {cuando.day}" + (f" de {agenda.MESES[cuando.month - 1]}" if dias > 6 else ""))
    return f"{dia} a las {cuando:%H:%M}"


def _momento(r, ahora):
    c = r["cuando"]
    if c["tipo"] == "una":
        return _dia(r["toca"], ahora)
    como = c["texto"] if c["tipo"] == "agenda" else agenda.decir({"dias": c["dias"], "horas": [c["hora"]]}) if c["tipo"] == "dias" else agenda.decir({"cada": c["horas"] * 60})
    return f"{como} · la próxima, {_dia(r['toca'], ahora)}"


def _guardar(uid, zona, texto, cuando, id=None):
    tareas.guardar(uid, {"id": id, "tipo": "recordatorio", "nombre": texto[:80], "datos": {"texto": texto}, "cuando": cuando, "zona": zona})


def _al_minuto(d):
    """Las tareas van por minuto. Se redondea para arriba: «en 20 minutos» nunca suena antes."""
    return d.replace(second=0, microsecond=0) + timedelta(minutes=1 if d.second or d.microsecond else 0)


def _coinciden(lista, texto="", hora=""):
    palabras = {x for x in re.findall(r"\w+", plano(texto)) if len(x) > 2}
    if not palabras and not hora:
        return []

    def a_las(r):   # «el de las 7» puede ser el de las 07:00 o el de las 19:00
        h = f"{r['toca']:%H:%M}"
        return h == hora or int(hora[:2]) < 12 and h == f"{int(hora[:2]) + 12:02d}{hora[2:]}"
    return [r for r in lista if palabras <= set(re.findall(r"\w+", plano(r["texto"]))) and (not hora or a_las(r))]


def _nombrar(lista, ahora):
    return ", ".join(f"«{r['texto']}» ({_momento(r, ahora)})" for r in lista[:5])


# ---------------------------------------------------------------- hacer
def _recordar(uid, zona, ahora, cuando=None, texto="", tipo="recordatorio", error=None, falta=False, repite=None, mas=()):
    if error or not cuando:
        raise _No(error or "¿Para cuándo?")
    if (repite or {}).get("cada", 60) < 15:
        raise _No("Al celular te puedo avisar cada 15 minutos o más. ¿Cada cuánto lo pongo?")
    texto = texto or ("Alarma" if tipo == "alarma" else "¡Es la hora!")
    toca = [_al_minuto(datetime.fromtimestamp(c)) for c in (cuando, *mas)]
    for c in toca:
        _guardar(uid, zona, texto, _en_tarea(c, repite))
        if repite:
            break
    if repite:
        salida = f"Listo, te aviso {agenda.decir(repite)}: {texto}. La próxima es {_dia(toca[0], ahora)}."
    else:
        salida = f"Listo, te aviso {_dia(toca[0], ahora)}" + "".join(f" y a las {c:%H:%M}" for c in toca[1:]) + f": {texto}."
    if not _celulares(uid):
        salida += "\n\nPara que te llegue, falta prender los avisos: tocá **Más** y después **Prender los avisos**."
    elif tipo == "alarma":
        salida += "\n\nLlega como un aviso del celular, no suena como un despertador: para levantarte, usá también el del teléfono."
    return salida


def _celulares(uid):
    with db.motor.connect() as c:
        return c.execute(db.select(db.func.count()).select_from(db.suscripciones).where(db.suscripciones.c.usuario_id == uid)).scalar()


def _ver(uid, z, ahora):
    lista = _los(uid, z)
    return "Tenés:\n" + "\n".join(f"- {_momento(r, ahora)}: {r['texto']}" for r in lista[:20]) if lista else \
        "No tenés recordatorios en tu cuenta. Los que pediste en la compu se ven en la compu."


def _olvidar(uid, z, ahora, texto="", hora="", cual=""):
    if cual:   # «cancelá la alarma»: en la cuenta no se distinguen de los recordatorios
        van = _los(uid, z)
        if not van:
            raise _No("No tenés recordatorios en tu cuenta.")
        if cual == "alarmas":
            raise _No(f"Decime cuál borro: {_nombrar(van, ahora)}. O escribime «{BORRAR_TODOS}».")
    else:
        van = _coinciden(_los(uid, z), texto, hora)
    if not van:
        raise _No(f"No encontré ninguno a las {hora}." if hora else f"No encontré ningún recordatorio de «{texto}».")
    if len(van) > 1:
        raise _No(f"Tenés más de uno así: {_nombrar(van, ahora)}. Decime cuál borro, o borralo desde Tareas.")
    tareas.cambiar(uid, van[0]["id"], "borrar")
    return f"Borré «{van[0]['texto']}»."


def _mover(uid, zona, z, ahora, texto="", hora="", cuando=None, alarma=False, dia=True, reloj=True, clara=True):
    lista = _los(uid, z)
    van = _coinciden(lista, texto, hora) if texto or hora else lista
    if not van:
        raise _No("No encontré cuál querés cambiar. Pedime «mis recordatorios» y decime el nombre.")
    if len(van) > 1:
        raise _No(f"Tenés más de uno así: {_nombrar(van, ahora)}. ¿Cuál cambio?")
    r, nueva, vieja = van[0], datetime.fromtimestamp(cuando), van[0]["toca"]
    if not reloj:      # «para mañana»: la misma hora
        nueva = nueva.replace(hour=vieja.hour, minute=vieja.minute)
    elif not clara:    # «a las 8»: de mañana o de tarde, como estaba
        nueva = min((nueva.replace(hour=nueva.hour % 12 + x) for x in (0, 12)), key=lambda n: abs(n.hour * 60 + n.minute - vieja.hour * 60 - vieja.minute))
    if not dia:        # solo cambió la hora: el mismo día
        nueva = vieja.replace(hour=nueva.hour, minute=nueva.minute)
        if nueva <= ahora:
            nueva = nueva.replace(year=ahora.year, month=ahora.month, day=ahora.day)
            nueva += timedelta(days=1 if nueva <= ahora else 0)
    if nueva <= ahora:
        raise _No("Esa hora ya pasó. Decime otra.")
    c, rep = r["cuando"], dict(r["cuando"].get("repite") or {})
    if rep.get("ano") and dia:
        raise _No(f"«{r['texto']}» es de todos los años. Borralo y pedímelo de nuevo con la fecha que quieras.")
    if c["tipo"] == "cada" or rep.get("cada") or len(rep.get("horas") or []) > 1:
        raise _No(f"«{r['texto']}» suena varias veces. Borralo y pedímelo de nuevo con el horario que quieras.")
    if c["tipo"] == "una":
        c = _en_tarea(_al_minuto(nueva), None)
    elif c["tipo"] == "dias":
        c = {**c, "hora": f"{nueva:%H:%M}"}
    else:
        c = {"tipo": "agenda", "repite": {**rep, "hora": f"{nueva:%H:%M}"}}
    _guardar(uid, zona, r["texto"], c, r["id"])
    r = next(x for x in _los(uid, z) if x["id"] == r["id"])
    return f"Listo, cambié «{r['texto']}»: {_momento(r, ahora)}."


def _encargo(uid, historia, zona, ahora):
    """Lo que Timai hace solo, a su hora: noticias, clima, mirar una página, o lo que le pidan a la IA (encargos.py)."""
    texto = historia[-1]["texto"].strip()
    if len(historia) > 2 and historia[-2]["rol"] == "timai" and historia[-2]["texto"].strip() == "¿A qué hora?" and historia[-3]["rol"] == "yo":
        texto = encargos.completar(historia[-3]["texto"].strip(), texto, ahora) or texto
    pedido = encargos.entender(texto, ahora)
    if not pedido:
        return None
    try:
        listo, dicho = encargos.hacer(*pedido, lambda: tareas.listar(uid), lambda t: tareas.guardar(uid, t), lambda i, q: tareas.cambiar(uid, i, q), zona)
    except tareas.ErrorTarea as e:
        return str(e)
    if listo and pedido[0] == "encargar" and not _celulares(uid):
        dicho += "\n\nPara que te llegue, falta prender los avisos: tocá **Más** y después **Prender los avisos**."
    return dicho


def atender(uid, historia, zona, ahora=None):
    z = tareas.zona(zona)
    ahora = ahora or datetime.fromtimestamp(time.time(), z).replace(tzinfo=None)
    if not historia or historia[-1]["rol"] != "yo" or historia[-1]["extra"].get("adjuntos"):
        return None
    if (dicho := _encargo(uid, historia, zona, ahora)) is not None:
        return dicho
    texto = historia[-1]["texto"].strip()
    if not texto or len(texto) > 160 or "\n" in texto:
        return None
    if re.fullmatch(plano(BORRAR_TODOS).replace(", ", r"\W+") + r"\W*", plano(texto)):
        lista = _los(uid, z)
        for r in lista:
            tareas.cambiar(uid, r["id"], "borrar")
        return f"Borré {len(lista)} recordatorio{'' if len(lista) == 1 else 's'}." if lista else "No había recordatorios."
    dicho = _completo(historia, ahora)
    if re.match(r"\W*(?:cambi|pasa|corre|move|pospon|atrasa|adelanta)", plano(dicho)):
        dicho = agenda.nombrando(dicho, plano(dicho), [plano(r["texto"]) for r in _los(uid, z)])
    pedido = _entender(dicho, ahora)
    if not pedido or pedido[0] == "recordar" and buscador.hace_falta(texto):
        return None
    que, args = pedido
    try:
        if que == "recordar":
            return _recordar(uid, zona, ahora, **args)
        if que == "recordatorios":
            return _ver(uid, z, ahora)
        if que == "olvidar_recordatorio":
            return _olvidar(uid, z, ahora, **args)
        if que == "mover_recordatorio":
            return _mover(uid, zona, z, ahora, **args)
        n = len(_los(uid, z))
        return f"Tenés {n}. Para borrarlos todos, escribime «{BORRAR_TODOS}». No se pueden recuperar." if n else "No había recordatorios."
    except (_No, tareas.ErrorTarea) as e:
        return str(e)
