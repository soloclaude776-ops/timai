"""Ventas que no son «vendí 3 tortas»: con descuento dicho de otra forma, de varias cosas por un solo precio, y cambios. Sin IA.

entender() devuelve un pedido (dict), la misma frase dicha de una forma que el resto ya entiende (str), o None."""

import re

from . import negocio as N

_K = rf"(?:\d{{1,3}}|{'|'.join(N.CANT)})"
_V = N._N.format("v")
_VENDI = r"(?:(?:hoy|ayer|anteayer),? )?(?:le |les )?vend(?:i|imos) "
_PCT = r"(?P<d>\d{1,2}) ?%"
_MENOS = rf"(?:(?:un |el )?{_PCT}(?: de)?(?: descuento| rebaja| off| menos)?|(?:un )?descuento del? {_PCT.replace('<d>', '<d2>')}|(?:un descuento de )?{_V}(?: pesos)?(?: de descuento| de rebaja| menos)?)"
_LE_HICE = re.compile(rf"(?P<dia>(?:hoy|ayer|anteayer),? )?(?:hacele|haceles|le hice|le hicimos|le hago|les hice) {_MENOS} (?:a|al) (?P<c>[^\d$,]{{2,40}}?) (?:en|por) (?P<x>(?:{_K}|la|el) [^\d$]{{2,60}})")
_DESPUES = re.compile(rf"(?P<a>{_VENDI}.+?)(?:,| y| pero|, y|, pero) (?:le |les )?(?:hice|hicimos|descontue|desconte|descontamos|rebaje|rebajamos) {_MENOS}")
_RECARGO = re.compile(r",? con (?:un )?(?:(?P<d>\d{1,2}) ?% (?:de recargo|mas)|recargo del? (?P<e>\d{1,2}) ?%)")
_AL_FINAL = re.compile(r",? (?:todo )?con (?:un )?(?P<d>\d{1,2}) ?%(?: de)?(?: descuento| rebaja| off)?$")
_REGALO = re.compile(rf"(?P<a>{_VENDI})(?P<n>{_K}) (?P<q>[^\d$,]{{2,40}}?)(?:,| y|, y) (?P<g>{_K}) (?:fue(?:ron)? |va(?:n)? )?(?:de regalo|gratis)")
_PARTE = re.compile(rf"(?:,? (?:y |pero )|, )(?:(?P<debe>me (?:debe|quedo debiendo))|(?:me |nos )?(?:pago|dio|dejo)) {_V}(?: pesos)?(?:,? (?:y )?(?:me )?(?:debe|queda debiendo) (?:el resto|lo demas))?$")
_CAMBIOS = [re.compile(x) for x in (
    r"(?:le )?(?:cambie|cambiamos) (?:a|al) (?P<c>[^\d$,]{2,30}?) (?P<x>.+?) por (?P<y>.+)",
    r"(?:le )?(?:cambie|cambiamos) (?P<x>.+?) por (?P<y>.+?) (?:a|al) (?P<c>[^\d$,]{2,30})",
    r"(?:cambie|cambiamos|me cambiaron|nos cambiaron) (?P<x>.+?) por (?P<y>.+)",
    r"(?P<c>[^\d$,]{2,30}?) (?:me |nos )?(?:cambio|cambia) (?P<x>.+?) por (?P<y>.+)",
    r"(?P<c>[^\d$,]{2,30}?) (?:me |nos )?(?:devolvio|trajo de vuelta) (?P<x>.+?)(?:,| y|, y) (?:se )?llevo (?P<y>.+)")]
_COSA = re.compile(rf"(?P<n>{_K}|la|el) (?P<q>[^\d$,%]{{2,60}})")
_VARIAS = re.compile(rf"(?P<ini>{_VENDI}(?:(?:a|al) [^\d$,]{{2,40}}? )?)(?P<x>{_K} [^\d$,%]{{2,40}}?(?:(?:, y |, | y ){_K} [^\d$,%]{{2,40}}?)+)(?: (?P<pr>a|por) {_V}(?: pesos)?(?P<todo> (?:en total|todo|por todo))?)?(?P<fin>(?: (?:a|al) [^\d$,]{{2,40}}| con (?:tarjeta|debito|credito|mercado ?pago|transferencia)| por transferencia| en efectivo|,? fiad[oa]s?)*)")


def _n(t):
    return 1 if t in ("la", "el") else N.CANT.get(t) or int(t)


def _cosas(neg, x):
    """«una torta y 3 budines» → [(1, torta), (3, budín)], o None si algo no está en Productos."""
    l = []
    for parte in re.split(r", y |, | y ", x.strip()):
        m = _COSA.fullmatch(parte)
        prod = m and neg.del_pedido(m["q"])
        if not prod or not prod[0] or not prod[0]["precio"]:
            return None
        l.append((_n(m["n"]) * prod[1], prod[0]))
    return l


def _ventas(neg, frase):
    r = N.entender(frase, neg)
    l = r["lista"] if r and r["que"] == "varios" else [r] if r and r["que"] == "movimiento" else []
    return l if l and all(x["tipo"] == "venta" for x in l) else None


def _todas(l):
    return {"que": "varios", "lista": l} if len(l) > 1 else l[0]


def _repartir(l, total):
    """Un solo precio para varias cosas: a cada una le toca según lo que vale en la lista."""
    suma, queda = sum(x["monto"] for x in l), total
    for x in l[:-1]:
        x["monto"] = max(1, round(total * x["monto"] / suma / 100) * 100)
        queda -= x["monto"]
    l[-1]["monto"] = queda
    for x in l:
        x.update(unitario=0, de_lista=False)
        x.pop("promo", None)
    return {"que": "varios", "lista": l} if queda > 0 else None


def _cambio(p, o, neg):
    for f in _CAMBIOS:
        if not (m := f.fullmatch(p)):
            continue
        vuelve, sale = _cosas(neg, m["x"]), _cosas(neg, m["y"])
        if not vuelve or not sale:
            continue
        c = neg.contacto(o[m.start("c"):m.end("c")]) if m.groupdict().get("c") else None
        quien, l = c["nombre"] if c else "", []
        for n, prod in vuelve:
            r = N.entender(f"{quien} me devolvió {n} {prod['nombre']}".strip(), neg)
            if not r or r["que"] != "movimiento" or r["tipo"] != "devolucion":
                return None
            l.append(r)
        for n, prod in sale:
            r = _ventas(neg, f"vendí {n} {prod['nombre']}")
            if not r or len(r) > 1:
                return None
            l.append({**r[0], "contacto": quien, "fiado": int(bool(c and c["me_debe"] > 0))})
        return {"que": "cambio", "lista": l, "contacto": quien}
    return None


def _varias(p, o, neg):
    if not (m := _VARIAS.fullmatch(p)):
        return None
    cosas = []
    for parte in re.finditer(rf"(?:^|, y |, | y )(?P<n>{_K}) (?P<q>.+?)(?=, y |, | y |$)", m["x"]):
        a, b = m.start("x") + parte.start("n"), m.start("x") + parte.end("q")
        prod, por = neg.producto(parte["q"])
        cosas.append({"n": _n(parte["n"]), "q": parte["q"], "dice": o[a:b], "vale": prod["precio"] * por if prod else 0, "esta": bool(prod and prod["precio"])})
    ultima, faltan = cosas[-1], [x for x in cosas if not x["esta"]]
    antes, fin = o[:m.end("ini")], o[m.start("fin"):m.end("fin")]
    if len(faltan) == len(cosas) or any(re.match(r"(?:por|en|con|sin|de|a|al|para|que|fue|fueron|me|se|le|son|eran|cada|mas|menos|pesos)\b|.* (?:a|al|por|para|con) ", x["q"]) for x in faltan):   # «…, 2 por transferencia y una en efectivo»
        return None
    if not m["pr"]:
        if not faltan:
            return None
        cual = faltan[0]
        otras = " y ".join(x["dice"] for x in cosas if x is not cual)
        return {"que": "falta", "texto": f"No tengo «{cual['q']}» en Productos. ¿A cuánto fue? Decime, por ejemplo: «{antes}{cual['dice']} a 90 y {otras}{fin}»."}
    v = round(N._valor(m) * 100)
    lista_, suelto = sum(x["n"] * x["vale"] for x in cosas), ultima["vale"]
    if faltan:
        if len(faltan) > 1 or faltan[0] is not ultima:
            return None
        if not m["todo"] and v < lista_:   # «una torta y una coca a 90»: los 90 son de la coca
            return f"{antes}{ultima['dice']} {m['pr']} {N.corto(v / 100)} y {' y '.join(x['dice'] for x in cosas[:-1])}{fin}"
        if v - lista_ < v * 0.05:
            return None
        l = _ventas(neg, f"{antes}{' y '.join(x['dice'] for x in cosas[:-1])}{fin}")
        if not l or len(l) != len(cosas) - 1:
            return None
        return _todas([*l, {**l[0], "monto": v - sum(x["monto"] for x in l), "detalle": ultima["q"], "cantidad": float(ultima["n"]), "unitario": 0, "de_lista": False, "producto": None, "unidades": 0}])
    por_todo = m["todo"] or m["pr"] == "por" and v > lista_ * 0.4 or abs(v - lista_) / lista_ < abs(v - suelto) / suelto
    if not por_todo:
        return f"{antes}{ultima['dice']} {m['pr']} {N.corto(v / 100)} y {' y '.join(x['dice'] for x in cosas[:-1])}{fin}"
    l = _ventas(neg, f"{antes}{' y '.join(x['dice'] for x in cosas)}{fin}")
    return _repartir(l, v) if l and len(l) == len(cosas) else None


def entender(p, o, neg, pregunta):
    if pregunta:
        return None
    de = lambda m, g: o[m.start(g):m.end(g)]
    if r := _cambio(p, o, neg):
        return r
    if m := _LE_HICE.fullmatch(p):
        if not _cosas(neg, m["x"]):
            return None
        x = re.sub(r"^(?:la|el) ", "1 ", de(m, "x"))
        return f"{de(m, 'dia') if m['dia'] else ''}le vendí a {de(m, 'c')} {x} con " + _dicho(m)
    if (m := _DESPUES.fullmatch(p)) and (m["d"] or re.search(r"descuento|descont|rebaj|menos", p[m.end("a"):])) and N.entender(de(m, "a"), neg):
        return entender_de_nuevo(f"{de(m, 'a')} con {_dicho(m)}", neg)
    if not re.match(_VENDI, p):
        return None
    cambio = re.sub(r"(?i) (?:a|por) (?:la )?mitad de(?:l)? precio\b", " con 50% de descuento", o)
    cambio = re.sub(r"(?i) con (\$?\d[\d.,]*)(?: pesos)? menos\b", r" con \1 de descuento", cambio)
    if not re.search(rf" (?:a|por) {_V}", p):
        cambio = re.sub(rf"(?i)\b({_K}) docenas y media (?:de )?", lambda x: f"{_n(x[1].lower()) * 12 + 6} ", cambio)
    if cambio != o:
        return entender_de_nuevo(cambio, neg)
    if m := _REGALO.fullmatch(p):
        n, g = _n(m["n"]), _n(m["g"])
        l = _ventas(neg, f"{de(m, 'a')}{n - g} {de(m, 'q')}") if n > g else None
        if l and len(l) == 1 and l[0].get("unidades"):
            return {**l[0], "unidades": l[0]["unidades"] * n / (n - g)}
        return None
    if m := _RECARGO.search(p):
        l = _ventas(neg, o[:m.start()] + o[m.end():])
        return _todas([{**x, "monto": round(x["monto"] * (100 + int(m["d"] or m["e"])) / 100), "unitario": 0} for x in l]) if l else None
    if (m := _AL_FINAL.search(p)) and (l := _ventas(neg, o[:m.start()])) and len(l) > 1 and 0 < int(m["d"]) < 100:   # el descuento es de todo, no de lo último
        return _todas([{**x, "monto": round(x["monto"] * (100 - int(m["d"])) / 100), "unitario": 0, "descuento": int(m["d"])} for x in l])
    if (m := _PARTE.search(p)) and _VARIAS.fullmatch(p[:m.start()]):   # «le vendí a Ana una torta y un budín a 1000, me debe 300»
        l = _ventas(neg, o[:m.start()])
        quien, total, v = l and l[0].get("contacto"), sum(x["monto"] for x in l or []), round(N._valor(m) * 100)
        if not l or len(l) < 2 or not quien or any(x.get("contacto") != quien for x in l) or not 0 < v < total:
            return None
        for x in l:
            x["fiado"] = 1
        return {"que": "varios", "lista": [*l, {"que": "movimiento", "tipo": "cobro", "monto": total - v if m["debe"] else v, "contacto": quien, "detalle": ""}]}
    return _varias(p, o, neg)


def entender_de_nuevo(frase, neg):
    """La frase cambiada puede tener otra vuelta: «…y 3 budines a mitad de precio»."""
    return entender(N.llano(frase), frase, neg, False) or frase


def _dicho(m):
    return f"{m['d'] or m['d2']}% de descuento" if m["d"] or m["d2"] else f"{N.corto(N._valor(m))} de descuento"


def hacer(neg, d):
    """El cambio: vuelve una cosa, sale otra, y cuánto es la diferencia."""
    S, l = neg.plata, d["lista"]
    ids = [neg._movimiento(x)["id"] for x in l]
    dicho = lambda tipo: " y ".join(f"{N.corto(x['cantidad'])} × {x['detalle']} ({S(x['monto'])})" for x in l if x["tipo"] == tipo)
    dif = sum(x["monto"] * (1 if x["tipo"] == "venta" else -1) for x in l)
    c = neg.contacto(d["contacto"]) if d["contacto"] else None
    if l[-1]["fiado"]:
        fin = f"La diferencia quedó en su cuenta: {c['nombre']} te debe {S(c['me_debe'])}." if c["me_debe"] > 0 else f"{c['nombre']} ya no te debe nada."
    else:
        fin = "Valen lo mismo, no hay diferencia." if not dif else f"{'Te tiene que dar' if dif > 0 else 'Le tenés que dar'} {S(abs(dif))}."
    return {"texto": f"Anoté el cambio{' de ' + c['nombre'] if c else ''}. Volvió: {dicho('devolucion')}. Se llevó: {dicho('venta')}. {fin}", "ids": ids}
