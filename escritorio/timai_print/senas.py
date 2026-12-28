"""Señas y encargos: la plata entra a la caja, queda a favor del cliente y se descuenta sola cuando se lleva el pedido. Sin IA."""

import re
from datetime import date, timedelta

from . import negocio as N

_V, _M = N._N.format("v"), rf"(?:,? {N._COMO})?"
_T = r"(?:me |nos |ya |te )*(?:dio|dejo|deja|pago|entrego|adelanto|mando|transfirio|paso|hizo)"
_ANTES = r"(?:(?:le |les )?(?:cobre|recibi|agarre)|(?:me|nos) (?:pagaron|dieron|dejaron|entro|mandaron|transfirieron)|tengo)"
_C = r"(?P<c>[^\d$,:;?]{2,40}?)"
_J = r"(?:^|(?:\s*[,;.]\s*|\s+)(?:(?:y|e|pero|con) )?)"
# La parte de la frase que dice la seña. Lo que sobra es el pedido y de quién es.
_PARTES = [re.compile(x) for x in (
    rf"{_J}(?:{_T}|{_ANTES})(?: otr[oa]s?)? (?:una |la |de )?(?:otra )?sena(?: de| con|:)? {_V}{_M}(?=$|[\s,;.])",
    rf"{_J}(?:{_T}|{_ANTES})(?: otr[oa]s?)? {_V} (?:de|como|para la|por la) sena{_M}(?=$|[\s,;.])",
    rf"{_J}(?:{_T}|{_ANTES})(?: otr[oa]s?)? {_V}{_M} (?:de|como|para la|por la) sena(?=$|[\s,;.])",
    rf"{_J}(?:me |nos |ya |lo |la |los |las )*seno (?:con )?{_V}{_M}(?=$|[\s,;.])",
    rf"{_J}(?:{_ANTES} )?(?:la |una )?sena (?:de |del |a )(?:la |el )?{_C}(?:,|:| de| por)? {_V}{_M}(?=$|[\s,;.])",
    rf"{_J}(?:una |la )?sena(?: de| con|:)? {_V}{_M}(?=$|[\s,;.])",
    rf"{_J}(?:de )?{_V} de sena{_M}(?=$|[\s,;.])")]
_QUIERE = re.compile(rf"{_C} (?:me |nos )?(?:quiere|pidio|encargo|reservo|necesita|quiere encargar|quiere reservar)(?: que le (?:haga|prepare|guarde))? (?P<q>.+)")
_PEDIDO = re.compile(rf"(?:anot\w+ )?(?:el |un |una )?(?:pedido|encargo|reserva)s? (?:de|para) {_C}(?:\s*[:,]\s*|\s+(?=(?:\d|un |una |{'|'.join(N.CANT)}\b)))(?P<q>.+)")
_SALE = r"(?:sale|salen|cuesta|cuestan|vale|valen|es de|son)"
_DE = re.compile(rf"(?P<q>.+?) (?:de|para) (?P<c>[^\W\d]+(?: [^\W\d]+)?)(?P<t>,? (?:{_SALE}|por|a) (?:a )?{_V})?(?P<d>,? para .+)?")
_TOTAL = re.compile(rf"(?:,? (?P<a>a|por|de|total|{_SALE})(?: a| de)?:?|,) {_V}(?P<cu> cada un[oa]| c/u)?(?=$|,| para | en total)(?: en total)?")
_DIA = re.compile(rf"[\s,]+(?:para|entrega|retira|lo retira|la retira|pasa)\b.*$|[\s,]+(?:hoy|manana|pasado manana|el (?:{'|'.join(N._DIAS)})).*$")
_NO = re.compile(r"(?:hola|buenas|buen|che|disculpa|deje|dejamos|di|dimos|puse|mi|mis|el|la|los|las|un|una|unos|unas|yo|que|quien|se|me|le|no|si|cuando|como|hoy|ayer|cliente|alguien|gente|señor[a]?|senor[a]?|todos?|nadie|ella|ellos|este|esta|eso|vend\w+|compr\w+|gast\w+|pag\w+|cobr\w+|deb\w+|tengo|hay)\b")
_COSA = re.compile(r"(?:novia|fiesta|cumple\w*|quince|chocolate|madera|cuero|bodas?|casamiento|navidad|reyes|egresados?|comunion|bautismo|lana|algodon|frutas?|crema|limon|manzana|hierro|dia|trabajo)\b")
_RESTO = r"(?:el resto|lo que (?:le )?(?:falta|faltaba)|lo que quedaba|el saldo|la diferencia|la otra parte)"
_PAGO_RESTO = [re.compile(x) for x in (
    rf"{_C}(?: (?:vino|paso|se llevo|retiro|levanto|busco)\b[^\d$]*?(?:,| y))? (?:me |nos |ya )*(?:pago|dio|cancelo|abono|trajo|completo|transfirio) {_RESTO}(?:(?: de|:|,)? {_V})?{_M}",
    rf"(?:le |ya )*(?:cobre|recibi) {_RESTO} (?:a|de|del pedido de) (?:la |el )?{_C}(?:(?: de|:|,)? {_V})?{_M}")]
_DEBE_RESTO = re.compile(rf"{_C}(?: (?:vino|paso|se llevo|retiro|levanto|busco)\b[^\d$]*?(?:,| y))? (?:me |nos |ya )*(?:debe|queda debiendo|quedo debiendo) {_RESTO}")
_DEVOLVI = re.compile(rf"(?:le |ya )*devolvi (?:la sena|(?:{_V}|toda la plata) de (?:la )?sena) (?:a|de) (?:la |el )?(?P<c>[^\d$,]{{2,40}})")
_QUEDO = [re.compile(x) for x in (rf"(?:{_C},? )?(?:(?:no vino|no aparecio|cancelo|se arrepintio|no lo quiere|no la quiere)[^\d$]*?(?:,| y) )?(?:me|nos) (?:quede|quedo|quedamos) con la sena(?: (?:de|del) (?:la |el )?(?P<c2>[^\d$,]{{2,40}}))?", rf"{_C} perdio la sena")]
_CUALES = re.compile(r"(?:(?:que|cuales|cuantas|mostrame|ver|decime) (?:son )?(?:las |mis )?senas(?: (?:tengo|hay|cobre|me dejaron|me dieron))?|(?:las |mis )?senas|quien(?:es)? (?:me |nos )?(?:dejo|dejaron|dio|dieron|seno|senaron|pago|pagaron)(?: (?:una |la )?senas?)?|cuant[oa](?: plata)? (?:tengo|hay)(?: de| en) senas?)")
_LINEA = re.compile(r"(?m)^Seña: \D{0,4}(?P<v>\d[\d.]*(?:,\d\d)?)\n?")


def encarga(texto):
    m = _QUIERE.fullmatch(N.llano(re.sub(r"\s+", " ", str(texto or "")).strip()))
    return bool(m and not _NO.match(m["c"]))


def _falta(texto, **mas):
    return {"que": "falta", "texto": texto, **mas}


def _es_nombre(neg, dicho):
    """Alguien de Clientes, o escrito con mayúscula."""
    return bool(neg.contacto(dicho)) or bool(dicho[:1].isupper() and not _COSA.match(N.llano(dicho)))


def _cosas(neg, q, encargo=False):
    """«2 tortas de chocolate por 1800 para el sábado» → ([(cantidad, qué, monto en centésimos o 0)], si es todo de Productos)."""
    p = N.llano(q)
    total, cada = 0, False
    if m := _TOTAL.search(p):
        total, cada = round(N._valor(m) * 100), bool(m["cu"]) or m["a"] == "a"
        q = q[:m.start()] + q[m.end():]
    q = re.sub(r"(?i)^(?:por|para)\s+(?=\S)", "", q.strip())
    lista, dudas = N.cosas_pedidas(q, neg, not encargo)
    sin = q[:m.start()] if (m := _DIA.search(N.llano(q))) else q
    sin = re.sub(r"(?i)^(?:por|para|de)\s+(?=\S)", "", sin.strip(" ,.;:"))
    if lista and not dudas:
        r = []
        for n, nombre, _ in lista:
            pr, por = neg.del_pedido(nombre)
            r.append((n, nombre, round(N.promos.vale(pr, n * por)) if pr else 0))
        if total and len(r) == 1:
            r = [(r[0][0], r[0][1], total * r[0][0] if cada else total)]
        if not total or len(r) == 1 or sum(x[2] for x in r) == total:
            return r, True
    if not sin or N.llano(sin) in ("el pedido", "un pedido", "pedido", "un encargo", "el encargo", "encargo", "un trabajo", "el trabajo"):
        return ([(1, "Trabajo", total)] if total else []), False
    m = re.match(rf"(?:(?P<n>\d{{1,3}})|(?P<c>{'|'.join(N.CANT)}))\s+(?=\S)", N.llano(sin))
    n = int(m["n"] or N.CANT[m["c"]]) if m and not re.search(r",| y ", sin) else 1
    que = sin[m.end():] if m and not re.search(r",| y ", sin) else re.sub(r"(?i)^(?:el|la|los|las|unos|unas)\s+", "", sin)
    que = re.sub(r"[•\n:]", " ", que).strip()[:80]
    return [(n or 1, que[:1].upper() + que[1:], total * (n or 1) if cada else total)], False


def _pedido(neg, t):
    """De quién es y qué pidió: (nombre, lo que pidió, si hay que confirmar el nombre) o None."""
    p = N.llano(t)
    for r in (_PEDIDO, _QUIERE):
        if (m := r.fullmatch(p)) and not _NO.match(m["c"]):
            return t[m.start("c"):m.end("c")], t[m.start("q"):m.end("q")], False
    if m := _DE.fullmatch(p):
        c = t[m.start("c"):m.end("c")]
        if not _NO.match(m["c"]) and not N.para_cuando("para " + c) and not _COSA.match(m["c"]):
            return c, t[:m.end("q")] + (t[m.start("t"):m.end("t")] if m["t"] else "") + (t[m.start("d"):m.end("d")] if m["d"] else ""), not _es_nombre(neg, c)
    return None


def _la_sena(p, o, neg):
    if x := re.match(r"(?i)(?:anot|acord|agend|record)\S* (?:que |de que )?", o):
        o = o[x.end():]
        p = N.llano(o)
    if x := re.fullmatch(rf"{_C} (?:me |nos )?seno (?P<q>(?:el|la|los|las|un|una|unos|unas|\d+) .+?) con {_V}{_M}", p):
        o = f"{o[:x.end('c')]} dejó {o[x.start('v'):]} de seña por {o[x.start('q'):x.end('q')]}"
        p = N.llano(o)
    if x := re.fullmatch(rf"(?:deje|dejamos|di|dimos|puse|entregue|adelante) (?:una sena de {_V}|{_V.replace('<v>', '<w>').replace('<vm>', '<wm>')} de sena)(?P<q> .+)?", p):   # la dejó quien usa Timai
        g = "v" if x["v"] else "w"
        return {"que": "movimiento", "tipo": "gasto", "monto": round(N._valor(x, g) * 100), "detalle": "seña" + (o[x.start("q"):x.end("q")] if x["q"] else ""), "contacto": ""}
    m = next((x for r in _PARTES if (x := r.search(p))), None)
    if not m or re.search(r"\b(?:le |les )?(?:vendi|vendimos|gaste|compre|pague)\b|\bme prest", p):   # «le vendí…, me dio 500 de seña» ya se entiende como venta
        return None
    monto = round(N._valor(m) * 100)
    medio = N._cual_medio(m) if m["ef"] or m["co"] or m["medio"] else ""
    antes, despues, dia = o[:m.start()].strip(" ,.;"), o[m.end():].strip(" ,.;"), date.today()
    if x := re.match(r"(?i)(hoy|ayer)\b,?\s*", antes):
        antes, dia = antes[x.end():], dia - timedelta(days=x[1].lower() == "ayer")
    if x := re.search(r"(?i)\s*\b(ayer|hoy)$", despues):
        despues, dia = despues[:x.start()], dia - timedelta(days=x[1].lower() == "ayer")
    quien, que, duda = "", "", False
    g = m.groupdict()
    if g.get("c"):
        quien, que = o[m.start("c"):m.end("c")], " ".join(x for x in (antes, despues) if x)
    elif antes and not despues or antes and (x := _pedido(neg, antes)):
        x = _pedido(neg, antes)
        if x:
            quien, que, duda = x
            que = f"{que} {despues}".strip()
        else:
            quien = antes
    elif antes:
        quien, que = antes, despues
    elif x := re.match(r"(?i)(?:de|a) (?:la |el )?(?P<c>[^\d$,:;]{2,40}?)(?:,? (?=por |para )|,|$)", despues):
        quien, que = x["c"], despues[x.end():]
    elif x := _pedido(neg, re.sub(r"(?i)^por\s+", "", despues)):
        quien, que, duda = x
    if not quien or _NO.match(N.llano(quien)) or len(quien.split()) > 4 or re.search(r"\d", quien):
        return _falta("¿Quién te dejó la seña? Decime, por ejemplo: «Lucía dejó 1000 de seña por un vestido de 5000».")
    nombre = N._nombre(quien)
    if duda:
        limpio = re.sub(rf"(?i),? {_SALE} (?:a )?(?=\$?\d)", " de ", re.sub(r"(?i)^(?:por|para)\s+", "", que))
        return _falta(f"¿La seña es de {nombre}?", opciones=[{"texto": f"Sí, de {nombre}", "frase": f"{nombre} dejó {N.corto(monto / 100)} de seña por {limpio}"}])
    lista = _cosas(neg, que)[0] if que else []
    total = sum(x[2] for x in lista)
    if lista and all(x[2] for x in lista) and total < monto:
        return _falta(f"La seña ({neg.plata(monto)}) es más que el total ({neg.plata(total)}). Fijate los números y escribilo de nuevo.")
    return {"que": "senas", "hace": "sena", "contacto": nombre, "monto": monto, "medio": medio, "lista": lista, "para": N.para_cuando("pedido " + que) if que else "", "dicho": o, "fecha": dia.isoformat()}


def entender(p, o, neg, pregunta=False):
    if _CUALES.fullmatch(p) and "sen" in p:
        return {"que": "senas", "hace": "cuales"}
    if pregunta:
        return None
    if m := _DEVOLVI.fullmatch(p):
        c = neg.contacto(o[m.start("c"):m.end("c")])
        if not c:
            return N._no_esta(o[m.start("c"):m.end("c")])
        monto = round(N._valor(m) * 100) if m["v"] else max(0, -c["me_debe"])
        return {"que": "senas", "hace": "devolver", "contacto": c["nombre"], "monto": monto} if 0 < monto <= -c["me_debe"] else {"que": "dice", "texto": f"{c['nombre']} no tiene {'tanta ' if monto else ''}plata a favor. Fijate en Clientes."}
    if m := next((x for r in _QUEDO if (x := r.fullmatch(p))), None):
        k = "c" if m["c"] else "c2"
        if not m.groupdict().get(k):
            return _falta("¿De quién era la seña? Decime, por ejemplo: «me quedé con la seña de Ana».")
        c = neg.contacto(o[m.start(k):m.end(k)])
        if not c:
            return N._no_esta(o[m.start(k):m.end(k)])
        return {"que": "senas", "hace": "quedar", "contacto": c["nombre"], "monto": -c["me_debe"]} if c["me_debe"] < 0 else {"que": "dice", "texto": f"{c['nombre']} no tiene ninguna seña sin usar."}
    m, fiado = next((x for r in _PAGO_RESTO if (x := r.fullmatch(p))), None), 0
    if not m:
        m, fiado = _DEBE_RESTO.fullmatch(p), 1
    if m and (c := neg.contacto(o[m.start("c"):m.end("c")])):
        l, g = abiertos(neg, c, True), m.groupdict()
        v, medio = round(N._valor(m) * 100) if g.get("v") else 0, "" if fiado or not (g["ef"] or g["co"] or g["medio"]) else N._cual_medio(m)
        if len(l) > 1:
            return _falta(f"{c['nombre']} tiene {len(l)} pedidos con seña. Elegí cuál en Anotaciones: los tres puntos y «Anotar la venta».")
        if l:
            return {"que": "senas", "hace": "resto", "nota": l[0]["id"], "contacto": c["nombre"], "monto": v, "medio": medio, "fiado": fiado}
        if not fiado and c["me_debe"] > 0:
            return {"que": "movimiento", "tipo": "cobro", "monto": v or c["me_debe"], "contacto": c["nombre"], "detalle": "", "medio": medio}
        if c["me_debe"] > 0:
            return {"que": "saldo", "contacto": c["id"]}
        return None
    if re.search(r"\bsen(?:a|as|o)\b", p) and re.search(r"\d", p):
        return _la_sena(p, o, neg)
    if (m := _QUIERE.fullmatch(p) or _PEDIDO.fullmatch(p)) and not _NO.match(m["c"]):   # un encargo sin seña, si todo está en Productos
        c = o[m.start("c"):m.end("c")]
        lista, todo = _cosas(neg, o[m.start("q"):m.end("q")], True) if _es_nombre(neg, c) else ([], False)
        if todo:
            return {"que": "senas", "hace": "encargo", "contacto": N._nombre(c), "lista": lista, "para": N.para_cuando("pedido " + o), "dicho": o}
    return None


# ---- lo que se guarda

def abiertos(neg, c, con_sena=False):
    """Los pedidos de esa persona que todavía no se vendieron."""
    r = [n for n in neg.notas() if N.VENDIDO not in n["texto"] and (con_sena or not n["hecha"]) and (m := re.match(r"Pedido de ([^\n]+)\n• ", n["texto"])) and N.llano(m[1]) == N.llano(c["nombre"])]
    return [n for n in r if de_la_nota(neg, n["texto"])[1]] if con_sena else r


def de_la_nota(neg, texto):
    """(de quién, cuánto dejó de seña). Si la seña se borró de la caja, no cuenta aunque el pedido la diga."""
    m, quien = _LINEA.search(texto), re.match(r"Pedido de ([^\n]+)", texto)
    c = neg.contacto(quien[1]) if m and quien else None
    if not c:
        return "", 0
    hubo = neg.a._uno("SELECT COALESCE(SUM(CASE WHEN tipo='cobro' THEN monto ELSE -monto END),0) AS v FROM neg_movimientos WHERE contacto_id=? AND que IN ('Seña','Seña devuelta','Seña que no se devuelve')", c["id"])["v"]
    return c["nombre"], max(0, min(round(N.numero(m["v"]) * 100), hubo))


def con_sena(neg, texto, monto):
    """El mismo pedido con la línea de la seña puesta al día."""
    texto = _LINEA.sub("", texto)
    if not monto:
        return texto
    linea = f"Seña: {neg.plata(monto)}"
    l = texto.split("\n")
    i = max((i for i, x in enumerate(l) if x.startswith(("• ", "Total: "))), default=0) + 1
    return "\n".join([*l[:i], linea, *l[i:]])


def _total(texto):
    r = N._renglones(texto)
    return sum(v or 0 for _, _, v in r[0]) if r and all(v for _, _, v in r[0]) else 0


def _guardar(neg, d, monto=0):
    S, lista = neg.plata, d["lista"]
    suma, sin = sum(v for _, _, v in lista), [q for _, q, v in lista if not v]
    texto = "\n".join([f"Pedido de {d['contacto']}", *(f"• {n} × {q}" + (f": {S(v)}" if v else "") for n, q, v in lista), *([f"Total: {S(suma)}"] if suma else []), "Dice: " + re.sub(r"\s+", " ", d["dicho"]).replace("•", "-")[:300]])
    return neg.guardar_nota(con_sena(neg, texto, monto), para=d["para"], hora=N.una_hora(d["dicho"]) or None), suma, sin


def hacer(neg, d):
    S, que = neg.plata, d["hace"]
    if que == "cuales":
        l = sorted((c for c in neg.contactos() if c["me_debe"] < 0), key=lambda c: c["me_debe"])
        if not l:
            return {"texto": "No tenés señas sin usar. Cuando alguien te deje una, escribí por ejemplo: «Lucía dejó 1000 de seña por un vestido de 5000»."}
        filas = []
        for c in l[:20]:
            falta = sum(max(0, _total(n["texto"]) - de_la_nota(neg, n["texto"])[1]) for n in abiertos(neg, c, True))
            filas.append(f"• {c['nombre']}: {S(-c['me_debe'])}" + (f", le falta pagar {S(falta)}" if falta else ""))
        return {"texto": f"Tenés {S(-sum(c['me_debe'] for c in l))} en señas:\n" + "\n".join(filas)}
    if que == "devolver":
        mid = neg.anotar("retiro", d["monto"], "Seña devuelta", None, d["contacto"], 1)
        return {"texto": f"Anotado: le devolviste {S(d['monto'])} de seña a {d['contacto']}. Sale de la caja y no cuenta como gasto.", "id": mid}
    if que == "quedar":
        mid = neg.anotar("venta", d["monto"], "Seña que no se devuelve", None, d["contacto"], 1)
        return {"texto": f"Anotado: te quedaste con la seña de {d['contacto']}, {S(d['monto'])}. Ahora sí cuenta como venta.", "id": mid}
    if que == "encargo":
        nid, suma, sin = _guardar(neg, d)
        return {"texto": f"Guardé el pedido de {d['contacto']} en Anotaciones{', para ' + N.dia_dicho(d['para']) if d['para'] else ''}." + (f" Son {S(suma)}." if suma and not sin else ""), "nota": nid, "pedido": {"contacto": d["contacto"], "para": d["para"]}}
    if que == "resto":
        n = next(n for n in neg.notas() if n["id"] == d["nota"])
        sin = [x for x in (N._renglones(n["texto"]) or ([],))[0] if not x[2]]
        if d["monto"] and len(sin) == 1 and len(N._renglones(n["texto"])[0]) == 1:   # no se sabía el precio: es la seña más lo que pagó ahora
            v = de_la_nota(neg, n["texto"])[1] + d["monto"]
            neg.guardar_nota(re.sub(r"(?m)^(• .+?)$", lambda m: f"{m[1]}: {S(v)}", n["texto"], count=1), n["id"], para=n["para"], hora=n["hora"])
            n = next(x for x in neg.notas() if x["id"] == d["nota"])
        elif sin:
            return {"texto": f"Falta el precio de «{sin[0][1]}». Decime cuánto te pagó: «{d['contacto']} me pagó el resto: 4000».", "falta": True}
        falta = _total(n["texto"]) - de_la_nota(neg, n["texto"])[1]
        if d["monto"] and d["monto"] != falta:
            return {"texto": f"A {d['contacto']} le faltaba pagar {S(falta)}, no {S(d['monto'])}. ¿Cómo lo anoto?", "falta": True, "opciones": [{"texto": f"Pagó {S(falta)}", "frase": f"{d['contacto']} me pagó el resto"}, {"texto": "Todavía me debe", "frase": f"{d['contacto']} me debe el resto"}]}
        return neg.vender_pedido(d["nota"], d["contacto"], d["fiado"], d["medio"])
    # la seña: si trae el pedido, se guarda; si no, va al que ya tenga
    c, nid, texto = neg.contacto(d["contacto"]), None, ""
    nombre = c["nombre"] if c else d["contacto"]
    ya = [] if d["lista"] else abiertos(neg, c or {"nombre": nombre})   # el cliente nuevo ya tiene pedido aunque todavía no esté en Clientes
    antes = de_la_nota(neg, ya[0]["texto"])[1] if len(ya) == 1 else 0
    if d["lista"]:
        nid = _guardar(neg, {**d, "contacto": nombre}, d["monto"])[0]
    mid = neg.anotar("cobro", d["monto"], "Seña", None, nombre, 0, d["fecha"], None, 0, d["medio"])
    if len(ya) == 1:
        neg.guardar_nota(con_sena(neg, ya[0]["texto"], antes + d["monto"]), ya[0]["id"], para=ya[0]["para"], hora=ya[0]["hora"])
    n = next((n for n in neg.notas() if n["id"] == (nid or (ya[0]["id"] if len(ya) == 1 else 0))), None)
    total = _total(n["texto"]) if n else 0
    t = f"Anotado: {nombre} dejó {S(d['monto'])} de seña" + (f" ({N.MEDIOS[d['medio']]})" if d["medio"] else "") + "."
    if total:
        falta = total - de_la_nota(neg, n["texto"])[1]
        t += f" Falta cobrar {S(falta)}." if falta > 0 else " Ya está todo pago."
    if n:
        t += f" {'Guardé el pedido' if nid else 'La sumé a su pedido'} en Anotaciones{', para ' + N.dia_dicho(n['para']) if n['para'] else ''}."
        t += f" No sé el precio: cuando se lo lleve, escribí «{nombre} me pagó el resto» y cuánta plata fue." if not total else f" Cuando se lo lleve, escribí «{nombre} me pagó el resto»." if falta > 0 else ""
    else:
        t += " La plata ya está en la caja y queda a su favor."
    return {"texto": t, "id": mid, "ids": [mid], **({"nota": nid} if nid else {})}
