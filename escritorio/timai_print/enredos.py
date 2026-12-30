"""Lo que se dice a medias: «vendí media torta», «Ana me pagó con un billete de 1000», «se llevó una torta y pagó la anterior». Sin IA.

entender() devuelve un pedido (dict), la misma frase dicha de una forma que el resto ya entiende (str), o None."""

import re

from . import mezclas as M, negocio as N

_K, _V, _C, _Y, _CUANDO, _GASTE = M._K, M._V, M._C, M._Y, M._CUANDO, M._GASTE
_VENDI = rf"(?P<a>{_CUANDO}(?:le |les )?vend(?:i|imos) (?:(?:a|al) [^\d$,]{{2,40}}? )?)"
_MEDIDA = r"(?!de\b|docenas?\b|horas?\b|kilos?\b|litros?\b|metros?\b|cientos?\b|millon|luca|kg\b|cuadras?\b)"
_FIN = r"(?P<f>(?: (?:a|al) [^\d$,]{2,40}?)?(?:,? (?:fiad[oa]s?|con tarjeta|con debito|por transferencia|en efectivo))?(?:,? (?:a|por|en) \$?\d[\d.,]*(?: pesos)?)?)"
_MEDIO = re.compile(rf"{_VENDI}medi[oa] {_MEDIDA}(?P<q>[^\d$,]{{2,40}}?){_FIN}")
_Y_MEDIO = re.compile(rf"{_VENDI}(?P<n>{_K}) {_MEDIDA}(?P<q>[^\d$,]{{2,40}}?) y medi[oa]{_FIN}")
_DOCENA = re.compile(rf"{_VENDI}(?:una )?docena y media (?:de )?(?P<q>[^\d$,]{{2,40}}?){_FIN}")
_DEVOLVIERON = re.compile(rf"{_CUANDO}{_GASTE} .+?{_Y}(?:me |nos )(?:la |lo |los |las )?(?:devolvieron|devolvio|reintegraron)(?: (?:todo|toda|(?:toda )?la plata|todo el dinero|el dinero))?")
_SOBRO = re.compile(rf"(?P<a>{_CUANDO}{_GASTE} .*\d.*?){_Y}(?:me |nos )(?:quede con|quedaron|quedan|quedo|queda|sobraron|sobro|sobran) \$?\d[\d.,]*(?: [^\d$,]{{2,30}})?")
_UNA_A = re.compile(rf"(?P<a>{_CUANDO}(?:le |les )?vend(?:i|imos) )(?P<n>{_K}) (?P<q>[^\d$,]{{2,40}}?)(?P<c> (?:a|al) [^\d$,]{{2,40}}?)?(?:,|:) (?P<k>una|uno) (?:(?:(?:de|con|sin) [^\d$,]{{2,30}}?|(?:mas |muy )?(?:rot|chic|viej|golpead|quemad|decorad|usad|fallad|pequen|especial|grande)\w*) )?a {_V}(?: pesos)?")
_REPARTIDAS = re.compile(rf"(?P<a>{_CUANDO}vend(?:i|imos) )(?P<n>{_K}) (?P<q>[^\d$,]{{2,40}}?)(?:,|:) (?P<k>{_K}) (?P<c1>(?:a|al) [^\d$,]{{2,30}}?)(?:,? y |, )(?P<j>{_K}|otr[oa]) (?P<c2>(?:a|al) [^\d$,]{{2,30}})")
_STOCK = re.compile(r"(?P<a>(?:(?:hoy|ayer),? )?vend(?:i|imos) )(?:todo el stock|todo lo que (?:tenia|habia|quedaba)|todo lo que me quedaba) de (?P<q>[^\d$,]{2,40})")
_TODO = re.compile(r"(?:(?:hoy|ayer),? )?(?:lo |la )?vend(?:i|imos) (?:todo|toda|todos|todas)(?: hoy)?")
_BILLETE = re.compile(rf"{_C} (?:me |nos )?(?:pago|dio) (?:con )?(?P<b>un billete de )?{_V}(?: pesos)?(?P<di>{_Y}(?:le )?(?:di|dimos) (?:el )?(?:vuelto|cambio))?")
_ANTERIOR = re.compile(rf"{_C} (?:se |me |nos )?(?:llevo|compro) (?P<x>.+?){_Y}(?:me |nos )?pago (?:la|el) (?:(?P<q>[^\d$,]{{2,40}}?) )?(?:anterior|otr[oa]|de (?:antes|la otra vez|la vez pasada|ayer|la semana pasada))")
_LA_VIEJA = re.compile(rf"{_C} (?:me |nos )?pago (?:la|el) (?P<q>[^\d$,]{{2,40}}?)(?: (?:anterior|de (?:antes|la otra vez|la vez pasada|ayer|la semana pasada)))?")
_LUEGO = re.compile(rf"{_C} se llevo (?P<x>{_K} [^\d$,]{{2,40}}?){_Y}(?:(?:despues|luego|mas adelante|otro dia|manana) (?:me |nos )?(?:la |lo |las |los )?paga|(?:me |nos )?(?:la |lo |las |los )?paga (?:despues|luego|mas adelante|otro dia))")


def _precio(neg, q):
    p, por = neg.producto(q)
    return p["precio"] * por if p and p["precio"] else 0


def _falta(texto, *opciones):
    return {"que": "falta", "texto": texto, **({"opciones": [{"texto": a, "frase": b} for a, b in opciones]} if opciones else {})}


def _fiada(neg, c, x):
    return M._lista(neg, f"le vendí a {c['nombre']} {x} fiado")


def entender(p, o, neg, pregunta):
    if pregunta:
        return None
    de = lambda m, g: o[m.start(g):m.end(g)] if m[g] else ""
    S, plata = neg.plata, lambda c: N.corto(c / 100)
    # ---- mitades: con el producto cargado se sabe el precio y se descuenta
    m = _MEDIO.fullmatch(p) or _Y_MEDIO.fullmatch(p)
    if m and neg.producto(de(m, "q"))[0]:
        n = (N.CANT.get(m["n"]) or int(m["n"])) if "n" in m.groupdict() else 0
        fin = de(m, "f")
        if not n:   # «media torta a 400» son 400 en total, no 800 la torta
            fin = re.sub(r"(?i)\ba (?=\$?\d)", "por ", fin)
        return f"{de(m, 'a')}{n},5 {de(m, 'q')}{fin}"
    if re.match(_VENDI, p) and re.search(r"\bmedi[oa] ", p):   # «media torta y un budín»
        nueva = o
        for x in reversed(list(re.finditer(rf"\bmedi[oa] {_MEDIDA}(?P<q>[^\d$,]{{2,40}}?)(?=,| y |$)", p))):
            if neg.producto(o[x.start("q"):x.end("q")])[0]:
                nueva = f"{nueva[:x.start()]}0,5 {nueva[x.start('q'):]}"
        if nueva != o:
            return nueva
    if (m := _DOCENA.fullmatch(p)) and neg.producto(de(m, "q"))[0] and not re.search(r"\ba \$?\d", m["f"]):
        return f"{de(m, 'a')}18 {de(m, 'q')}{de(m, 'f')}"
    # ---- compras que se deshicieron, o lo que quedó en el bolsillo
    if _DEVOLVIERON.fullmatch(p):
        return _falta("Si te devolvieron toda la plata, no gastaste nada: no lo anoté. Si fue una parte, decime cuánto: «gasté 500 en harina y me devolvieron 200».")
    if m := _SOBRO.fullmatch(p):
        return de(m, "a")
    # ---- varias unidades y no todas iguales
    if (m := _UNA_A.fullmatch(p)) and (n := N.CANT.get(m["n"]) or int(m["n"])) > 1:
        q, c, v, resto = de(m, "q"), de(m, "c"), N.corto(N._valor(m)), n - 1
        otra = _precio(neg, q)
        una = f"{de(m, 'a')}{n} {q}{c}, una a {v} y {'otra' if n == 2 else resto} a " if m["k"] != "uno" else f"{de(m, 'a')}{n} {q}{c}, uno a {v} y {'otro' if n == 2 else resto} a "
        op = [(f"{'Las dos' if n == 2 else 'Todas'} a {S(round(N._valor(m) * 100))}", f"{de(m, 'a')}{n} {q}{c} a {v}")]
        if otra and otra != round(N._valor(m) * 100):
            op.insert(0, (f"Una a {S(round(N._valor(m) * 100))} y {'la otra' if n == 2 else 'el resto'} a {S(otra)}", una + plata(otra)))
        return _falta(f"¿A cuánto {'la otra' if n == 2 else 'las demás'}? Escribilo así: «{una}850».", *op)
    if m := _REPARTIDAS.fullmatch(p):
        n, k, j = (N.CANT.get(m[g]) or (1 if m[g].startswith("otr") else int(m[g])) for g in ("n", "k", "j"))
        if k + j != n:
            return _falta(f"Dijiste {n}, pero {k} y {j} son {k + j}. Fijate y escribilo de nuevo.")
        q = de(m, "q")
        return M._lista(neg, f"{de(m, 'a')}{k} {M._suelto(q, k)} {de(m, 'c1')}", f"{de(m, 'a')}{j} {M._suelto(q, j)} {de(m, 'c2')}")
    if (m := _STOCK.fullmatch(p)) and (x := neg.producto(de(m, "q"))[0]):
        return f"{de(m, 'a')}{N.corto(x['stock'])} {de(m, 'q')}" if (x["stock"] or 0) > 0 else None
    if _TODO.fullmatch(p):
        return _falta("¡Qué bien! Decime qué vendiste, o cuánta plata entró: «vendí todas las tortas» o «hoy hice 5400».")
    # ---- lo que paga un cliente que ya debía
    if (m := _BILLETE.fullmatch(p)) and (m["b"] or m["di"] or re.search(r" (?:pago|dio) con \$?\d", p)):
        c, v = neg.contacto(de(m, "c")), round(N._valor(m) * 100)
        if not c:
            return None
        debe = c["me_debe"]
        if debe <= 0:
            return _falta(f"{c['nombre']} no te debe nada. ¿Qué compró? Por ejemplo: «le vendí una torta a {c['nombre']}, me pagó con {plata(v)}».")
        if debe >= v:
            return f"{c['nombre']} me pagó {plata(v)}"
        if m["di"]:
            return f"{c['nombre']} me pagó todo"
        return _falta(f"{c['nombre']} te debe {S(debe)}. Si te pagó con {S(v)}, el vuelto es {S(v - debe)}. ¿Te pagó todo?", ("Sí, todo", f"{c['nombre']} me pagó todo"))
    if (m := _ANTERIOR.fullmatch(p)) and (c := neg.contacto(de(m, "c"))) and c["me_debe"] > 0:
        x = re.sub(r"(?i)^otr([oa]) ", r"un\1 ", de(m, "x")).replace("uno ", "un ", 1)
        v = _precio(neg, de(m, "q") or re.sub(rf"(?i)^(?:{_K}) ", "", x))
        return M._lista(neg, f"{c['nombre']} me pagó {plata(v) if 0 < v < c['me_debe'] else 'todo'}", f"le vendí a {c['nombre']} {x} fiado")
    if (m := _LUEGO.fullmatch(p)) and not re.search(r"\d", m["c"]):
        return f"le vendí a {de(m, 'c')} {de(m, 'x')} fiado"
    if (m := _LA_VIEJA.fullmatch(p)) and (c := neg.contacto(de(m, "c"))) and c["me_debe"] > 0 and (v := _precio(neg, de(m, "q"))):
        return f"{c['nombre']} me pagó {plata(v) if v < c['me_debe'] else 'todo'}"
    return None


def valor_del_encargo(neg, texto):
    """Cuánto es «me encargaron 2 tortas para el sábado», si todo está en Productos y no se dijo un precio. Si no, 0."""
    m = re.match(r"(?i)(?:hoy |ayer )?(?:me|nos) (?:encargaron|pidieron|reservaron) (?=\S)", texto)
    if not m or re.search(r"(?i)\$|\b(?:por|a) \d{2,}(?![:\d])|presupuesto|para \d+ personas", texto):
        return 0
    lista, dudas = N.cosas_pedidas(texto[m.end():], neg)
    v = [n * _precio(neg, q) for n, q, _ in lista]
    return sum(v) if v and all(v) and not dudas else 0


def cantidad(n, q):
    """2,5 tortas → «2 ½ tortas». Los kilos y litros quedan con coma."""
    if n % 1 != 0.5 or n > 99 or N.medidas.de_que(N.llano(q or "")) or re.match(r"(?:horas?|kilos?|litros?|metros?)\b", N.llano(q or "")):
        return N.corto(n)
    return f"{int(n)} ½" if n >= 1 else "½"
