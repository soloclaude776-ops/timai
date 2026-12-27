"""Los cumpleaños de los clientes: se anotan hablando, Timai avisa ese día y deja el saludo listo. Sin IA: los nombres no salen de la PC."""

import re
from datetime import date, timedelta

from . import negocio as N

_C = r"cumple(?:anos| anos)?"
_MESES = {**{m: i + 1 for i, m in enumerate(N._MESES)}, "septiembre": 9}
_M = "|".join(_MESES)
_D = rf"(?:(?:el |para el )?(?:dia )?(?P<d>\d{{1,2}}|primero)(?: de |/|-)(?P<m>{_M}|\d{{1,2}})(?:(?: de |/|-)\d{{2,4}})?|(?P<ya>hoy|manana|pasado manana)|(?:el |este )?(?P<sem>{'|'.join(N._DIAS)})(?: que viene)?)"
_Q = r"(?P<c>[^\d$,:?]{2,40}?)"
_ANTES = r"(?:(?:agend|anot|record|acord)\w* (?:de )?(?:que )?)?"
_DICE = [re.compile(x) for x in (
    rf"{_ANTES}(?:el )?{_C} (?:de |del ){_Q}(?: es| cae)?:? {_D}", rf"{_ANTES}{_Q} {_C}(?: \d+)?:? {_D}",
    rf"{_ANTES}{_D} (?:es el )?{_C} (?:de |del )?{_Q}", rf"{_ANTES}{_D} {_Q} {_C}")]
_CUANDO = re.compile(rf"(?:cuando|que dia) (?:{_C} {_Q}|(?:es |cae )(?:el )?{_C} (?:de |del )(?P<c2>[^\d$,:?]{{2,40}}))")
_RATO = rf"(?: (?:de |en |para )?(?:(?P<rato>hoy|manana|(?:est[ae] |la |el )?(?:semana|mes)|pronto)|(?P<mes>{_M})))?"
_QUIEN = re.compile(rf"(?:(?:de )?quien(?:es)? (?:cumplen?(?: anos)?|(?:es|son) (?:el |los )?{_C})|(?:que clientes |alguien )cumplen?(?: anos)?|(?:cuales son |ver |mostrame )?(?:los )?(?:proximos )?(?:cumples|cumpleanos)(?: de (?:mis |los )?clientes)?){_RATO}")
_BORRA = re.compile(rf"(?:borra|saca|quita|elimina)(?:me|r)? (?:el )?{_C} (?:de |del )(?P<c>[^\d$,:?]{{2,40}})")
_NO = re.compile(r"(?:mi|mis|el|la|los|las|un|una|nuestr[oa]|yo|que|torta|pedido|turno|encargo|regalo|fiesta|evento|local|negocio|empresa|le|me|se|cuando|quien|no|dia|feliz|es|hoy|manana|mama|papa|madre|padre|abuel[oa]|herman[oa]|hij[oa]|ti[oa]|prim[oa]|novi[oa]|espos[oa]|marido)\b|.*\b(?:torta|pedido|para|encarg\w*|regalo|fiesta)\b")


def leer(texto):
    """«5/3», «5 de marzo» o «05-03» → «03-05» (mes y día, así se ordena). Vacío, se saca."""
    p = N.llano(str(texto or "")).strip()
    if not p:
        return ""
    m = re.fullmatch(_D, p)
    if m and m["d"]:
        mes, d = _MESES.get(m["m"]) or int(m["m"]), 1 if m["d"] == "primero" else int(m["d"])
        try:
            return date(2000, mes, d).strftime("%m-%d")
        except ValueError:
            pass
    raise N.ErrorNegocio("Ese cumpleaños no lo entendí. Ponelo así: 5/3.")


def vale(guardado):
    try:
        return bool(re.fullmatch(r"\d\d-\d\d", guardado) and date.fromisoformat(f"2000-{guardado}"))
    except ValueError:
        return False


def proximo(guardado, hoy=None):
    """La próxima vez que cae, hoy incluido. El 29 de febrero se festeja el 28 si ese año no tiene 29."""
    hoy, (mes, d) = hoy or date.today(), map(int, guardado.split("-"))
    for a in (hoy.year, hoy.year + 1):
        try:
            f = date(a, mes, d)
        except ValueError:
            f = date(a, 2, 28)
        if f >= hoy:
            return f


def dicho(guardado):
    mes, d = map(int, guardado.split("-"))
    return f"el {d} de {N._MESES[mes - 1]}"


def _lista(neg, hoy=None):
    return sorted(((proximo(c["cumple"], hoy), c) for c in neg.contactos() if c["cumple"]), key=lambda x: (x[0], x[1]["nombre"]))


def de_hoy(neg, hoy=None):
    hoy = hoy or date.today()
    return [c for f, c in _lista(neg, hoy) if f == hoy]


def _quien(neg, texto):
    """(la persona o None, los que se llaman parecido)."""
    b = N.llano(N._nombre(texto))
    c = neg.contacto(texto)
    return c, [] if c else [x["nombre"] for x in neg.contactos() if N.llano(x["nombre"]).startswith(b + " ")]


def entender(p, o, neg, pregunta=False):
    if "cumple" not in p:
        return None
    dice = lambda t: {"que": "dice", "texto": t}
    if m := _QUIEN.fullmatch(p):
        hoy, l = date.today(), _lista(neg)
        if not l:
            return dice("Todavía no anotaste ningún cumpleaños. Decime, por ejemplo: «Ana cumple el 5 de marzo».")
        rato, linea = m["rato"] or "", lambda x: f"{x[1]['nombre']}: {N.dia_dicho(x[0].isoformat()) if (x[0] - hoy).days < 7 else dicho(x[1]['cumple'])}"
        if m["mes"]:
            va, cuando = [x for x in l if x[0].month == _MESES[m["mes"]]], f"en {m['mes']}"
        elif rato in ("hoy", "manana"):
            va, cuando = [x for x in l if (x[0] - hoy).days == (rato != "hoy")], rato.replace("manana", "mañana")
        elif "semana" in rato:
            va, cuando = [x for x in l if (x[0] - hoy).days < 7], "en estos siete días"
        elif "mes" in rato:   # los que ya pasaron también son de este mes
            va, cuando = sorted((x for x in l if int(x[1]["cumple"][:2]) == hoy.month), key=lambda x: x[1]["cumple"]), "este mes"
            linea = lambda x: f"{x[1]['nombre']}: {'hoy' if x[0] == hoy else dicho(x[1]['cumple'])}"
        else:
            va, cuando = l[:8], ""
        if va:
            return dice("\n".join(map(linea, va[:20])))
        return dice(f"Nadie que yo sepa cumple {cuando}. El próximo es {l[0][1]['nombre']}, {dicho(l[0][1]['cumple'])}.")
    if m := _CUANDO.fullmatch(p):
        k = "c" if m["c"] else "c2"
        dicho_asi = o[m.start(k):m.end(k)]
        c, parecidos = _quien(neg, dicho_asi)
        if not c and _NO.match(N.llano(dicho_asi)):
            return None
        if not c:
            return {"que": "falta", "texto": f"¿Cuál? Tenés a {', '.join(parecidos[:4])}."} if parecidos else N._no_esta(dicho_asi)
        return dice(f"{c['nombre']} cumple {dicho(c['cumple'])}." if c["cumple"] else f"No sé cuándo cumple {c['nombre']}. Decime, por ejemplo: «{c['nombre']} cumple el 5 de marzo».")
    if pregunta:
        return None
    if m := _BORRA.fullmatch(p):
        c = neg.contacto(o[m.start("c"):m.end("c")])
        return {"que": "cumple", "contacto": c["id"], "dia": ""} if c and c["cumple"] else dice("No tengo anotado ese cumpleaños.")
    m = next((x for r in _DICE if (x := r.fullmatch(p))), None)
    if not m or _NO.match(m["c"]):
        return None
    if m["ya"]:
        dia = (date.today() + timedelta(days=("hoy", "manana", "pasado manana").index(m["ya"]))).strftime("%m-%d")
    elif m["sem"]:
        dia = (date.today() + timedelta(days=(N._DIAS.index(m["sem"]) - date.today().weekday()) % 7 or 7)).strftime("%m-%d")
    else:
        try:
            dia = leer(f"{m['d']}/{m['m']}")
        except N.ErrorNegocio:
            return {"que": "falta", "texto": "Esa fecha no existe. Decime, por ejemplo: «Ana cumple el 5 de marzo»."}
    quien = o[m.start("c"):m.end("c")]
    c, parecidos = _quien(neg, quien)
    if parecidos:
        return {"que": "falta", "texto": f"¿De quién es? Tenés a {', '.join(parecidos[:4])}. Decimelo con el nombre completo."}
    return {"que": "cumple", "contacto": c and c["id"], "nombre": N._nombre(quien), "dia": dia}


def anotar(neg, pedido):
    id = pedido["contacto"] or neg._persona(pedido["nombre"])
    neg.a._hacer("UPDATE neg_contactos SET cumple=? WHERE id=?", pedido["dia"], id)
    neg._cambio()
    c = next(c for c in neg.contactos() if c["id"] == id)
    if not pedido["dia"]:
        return {"texto": f"Saqué el cumpleaños de {c['nombre']}."}
    nuevo = "" if pedido["contacto"] else " Agregué su nombre a Clientes."
    if proximo(c["cumple"]) == date.today():
        return {"texto": f"Anotado: {c['nombre']} cumple hoy. En Inicio tenés el saludo listo para mandarle.{nuevo}"}
    avisa = " Ese día te aviso y te dejo el saludo listo." if neg.config.get("negocio").get("avisar", "9") else ""
    return {"texto": f"Anotado: {c['nombre']} cumple {dicho(c['cumple'])}.{avisa}{nuevo}"}
