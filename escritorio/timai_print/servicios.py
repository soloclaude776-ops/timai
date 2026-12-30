"""Peluquería, taller, almacén, clases: «hice 3 cortes», «le corté el pelo a Juan», «anotale 2 panes a Marta», «Juan pasó el turno para el sábado». Sin IA.

entender() devuelve un pedido (dict), la misma frase dicha de una forma que el resto ya entiende (str), o None."""

import re
from datetime import date

from . import mezclas as M, negocio as N, oficios, pedidos

_K, _C = M._K, M._C
_L = rf"(?P<l>{_K} [^\d$,]{{2,40}}?(?:(?:,| y) {_K} [^\d$,]{{2,40}}?)*)"
_V = N._N.format("v")
_HOY = r"(?P<d>hoy |ayer |anteayer )?"
_HICE = re.compile(rf"{_HOY}(?:le |les )?(?:hice|hicimos|di|dimos) {_L}(?: (?:a|al) {_C})?(?P<h> hoy| ayer| anteayer)?")
_VERBO = re.compile(rf"{_HOY}(?:le |les )(?P<v>{'|'.join(k for k, v in oficios._HACER.items() if v)}) (?P<q>[^\d$,]{{2,40}}?) (?:a|al) {_C}(?P<h> hoy| ayer| anteayer)?")
_SERVICIO = re.compile(rf"(?:{oficios._COSA}|alineacion(?:es)?|balanceos?|turnos?|viajes?|visitas?|mantenimientos?|alquiler(?:es)?|mechas?|alisados?|kinesiolog\w*|tatuajes?|piercings?|perforacion(?:es)?|soldaduras?)\b")
_LLEVO = re.compile(rf"{_C} (?:se |me )?(?:llevo|saco|compro) {_L},? (?:y )?(?:fiad[oa]s?|sin pagar|(?:me |nos )?(?:l[oa]s? )?(?:debe|queda debiendo|quedo debiendo|paga despues)|no (?:me )?(?:l[oa]s? )?pago)(?: todavia)?")
_ANOTALE = re.compile(rf"(?:anotale|anotarle|cargale|ponele|sumale) {_L} (?:a|al|en la cuenta de|a la cuenta de) {_C}(?: a la cuenta| en la cuenta| en la libreta)?")
_CUENTA = re.compile(rf"(?:pone|poneme|anota|anotame|carga|cargale|suma|agrega)(?:le)? (?:en|a) la (?:cuenta|libreta) de {_C} (?:{_V}(?: pesos)?|{_L})")
_PARTE = re.compile(rf"{_C} (?:me |nos )?(?:pago|dio|entrego) (?P<x>\$?\d[\d.,]*(?: mil)?)(?: pesos)? de (?:lo que (?:me )?debe|la cuenta|la deuda|lo que debia)")
_ME_PAGO = re.compile(rf"{_C} (?:me |nos )(?:pago|abono) (?P<n>{_K}) (?P<q>[^\d$,]{{2,40}}?)")
_TOMO = re.compile(rf"{_C} (?:tomo|tuvo|se hizo|hizo) {_L}")
_TOTAL = re.compile(rf"(?:(?:hoy )?(?:en total|total)|hoy en el dia),? (?:hoy )?(?:vendi|vendimos|hice|hicimos) {_V}(?: pesos)?|(?:hoy )?(?:vendi|vendimos) (?:en total|en todo el dia) {N._N.format('w')}(?: pesos)?(?: hoy)?")
_CUANDO = r"(?P<x>(?:(?:para )?(?:el |este )?(?:proximo )?(?:" + "|".join(N._DIAS) + r")|hoy|manana|pasado manana|el \d{1,2}(?:/\d{1,2}| de [a-z]+)?)\b.*)"
_CITA = r"(?:turno|cita|hora|clase|consulta|sesion)"
_PASO = re.compile(rf"{_C} (?:me )?(?:paso|cambio|movio|corrio|quiere pasar|quiere cambiar) (?:el |la |su )(?P<t>{_CITA}) (?:para |a |al )?(?P<x>(?:el |manana|pasado|hoy|{'|'.join(N._DIAS)}|la|las ).*)")
_RESERVA = [re.compile(x) for x in (
    rf"(?:reserva|reservale|anota|anotale|agendale|guardale|dale|ponele)(?:me)? (?:(?:un |una )?{_CITA} )?(?:a|al|para) {_C} (?:para )?{_CUANDO}",
    rf"(?:anota |anotame |agenda )?(?:un |una )?(?:turno|cita) (?:para|a|al|de|con) {_C} (?:para )?{_CUANDO}")]
_VIENE = (re.compile(rf"{_C} (?:viene|va a venir|me viene) {_CUANDO}"), re.compile(rf"(?P<x>(?:hoy|manana|pasado manana|el (?:{'|'.join(N._DIAS)})) a las? [^a-z]*(?:y media|y cuarto|de la (?:tarde|manana|noche)| )*) ?(?:tengo a|viene|lo tengo a|la tengo a) {_C}"))
_FALTO = re.compile(rf"{_C} (?:no vino|falto|no aparecio|no se presento|me planto)(?: al turno| hoy| al final)*")
_LLEGO = re.compile(rf"(?:me |nos )?(?:llegaron|entraron|llego|entro|trajeron) (?P<n>{_K}) (?P<q>[^\d$,]{{2,40}}?)")
_PRESU = re.compile(r"(?P<a>(?:(?:hace|haceme|hacele|arma|armame|prepara|preparame|pasame) )?(?:un |el )?presupuesto(?: (?:para|a) [^\d$,:]{2,40})?: ?)(?P<l>[^\d$]{4,200})")


def _partes(l):
    return [(m[1], m[2].strip()) for x in re.split(rf",| y (?={_K} )", l) if (m := re.fullmatch(rf"({_K}) (.+)", x.strip()))]


def _servicio(neg, t):
    """El producto, si es un trabajo (un corte, una clase) y no algo que se fabrica o se guarda."""
    x = neg.producto(t)[0]
    return x if x and x["precio"] and x["stock"] is None and _SERVICIO.match(N.llano(x["nombre"])) else None


def _todos(neg, l, sabe):
    ps = _partes(l)
    return bool(ps) and all(sabe(q) for _, q in ps)


def _es_persona(neg, t):
    return bool(neg.contacto(t)) or t[:1].isupper()


def entender(p, o, neg, pregunta, hoy=None):
    if pregunta:
        return None
    de = lambda m, g: o[m.start(g):m.end(g)] if m[g] else ""
    otra = lambda t: M._otra(t, neg)
    hay = lambda t: neg.producto(t)[0]
    # ---- trabajos hechos, sin decir el precio
    if (m := _HICE.fullmatch(p)) and _todos(neg, m["l"], lambda q: _servicio(neg, q)) and (not m["c"] or _es_persona(neg, de(m, "c"))):
        return otra(f"{de(m, 'd')}{'le vendí' if m['c'] else 'vendí'} {de(m, 'l')}{' a ' + de(m, 'c') if m['c'] else ''}{de(m, 'h')}")
    if (m := _VERBO.fullmatch(p)) and _es_persona(neg, de(m, "c")):
        que = f"{oficios._HACER[m['v']]} de {re.sub(r'^(?:el|la|los|las|su|sus) ', '', m['q'])}"
        x = _servicio(neg, que) or (_servicio(neg, oficios._HACER[m["v"]]) if re.search(r"\b(?:pelo|barba|cabello)\b", m["q"]) else None)
        if x:
            return otra(f"{de(m, 'd')}le vendí 1 {x['nombre'].lower()} a {de(m, 'c')}{de(m, 'h')}")
        if neg.contacto(de(m, "c")):
            return {"que": "falta", "texto": f"¿Cuánto le cobraste? Escribilo así: «{o.strip().rstrip('.')} por 600»."}
    if (m := _TOMO.fullmatch(p)) and neg.contacto(de(m, "c")) and _todos(neg, m["l"], lambda q: _servicio(neg, q)):
        c, l = neg.contacto(de(m, "c"))["nombre"], de(m, "l")
        return {"que": "falta", "texto": f"¿{c} ya te pagó?", "opciones": [{"texto": "Sí, me pagó", "frase": f"le vendí {l} a {c}"}, {"texto": "Me lo debe", "frase": f"le vendí {l} a {c} fiado"}]}
    # ---- la libreta
    if (m := _LLEVO.fullmatch(p)) and _es_persona(neg, de(m, "c")) and _todos(neg, m["l"], hay):
        return otra(f"le vendí {de(m, 'l')} a {de(m, 'c')} fiado")
    if (m := _ANOTALE.fullmatch(p)) and _es_persona(neg, de(m, "c")) and _todos(neg, m["l"], hay):
        c, l = de(m, "c"), de(m, "l")
        if pedidos.abiertos(neg, c):
            return {"que": "falta", "texto": f"{N._nombre(c)} tiene un pedido sin entregar. ¿Se lo sumo al pedido o te lo debe?", "opciones": [{"texto": "Al pedido", "frase": f"sumale {l} al pedido de {c}"}, {"texto": "Me lo debe", "frase": f"le vendí {l} a {c} fiado"}]}
        return otra(f"le vendí {l} a {c} fiado")
    if m := _CUENTA.fullmatch(p):
        if m["l"] and _todos(neg, m["l"], hay):
            return otra(f"le vendí {de(m, 'l')} a {de(m, 'c')} fiado")
        return otra(f"{de(m, 'c')} me debe {de(m, 'v')}{' mil' if m['vm'] else ''}") if m["v"] else None
    if (m := _PARTE.fullmatch(p)) and neg.contacto(de(m, "c")):
        return otra(f"{de(m, 'c')} me pagó {de(m, 'x')}")
    if (m := _ME_PAGO.fullmatch(p)) and (c := neg.contacto(de(m, "c"))):
        x, por = neg.producto(de(m, "q"))
        if x and x["precio"]:
            n = N.CANT.get(m["n"]) or int(m["n"])
            return otra(f"{c['nombre']} me pagó {N.corto(x['precio'] * por * n / 100)}" if c["me_debe"] > 0 else f"le vendí {de(m, 'n')} {de(m, 'q')} a {c['nombre']}")
    if m := _TOTAL.fullmatch(p):
        k = "v" if m["v"] else "w"
        return otra(f"hoy vendí {de(m, k)}{' mil' if m[k + 'm'] else ''}")
    # ---- turnos
    if (m := _PASO.fullmatch(p)) and _turnos(neg, de(m, "c")):
        x = de(m, "x")
        return otra(f"pasá el {m['t']} de {de(m, 'c')} {'a ' if m['x'].startswith(('las', 'la ')) else 'para '}{x}")
    for r in _RESERVA:
        if (m := r.fullmatch(p)) and _es_persona(neg, de(m, "c")) and N.una_hora(m["x"]):
            return otra(f"{de(m, 'c')} tiene turno {re.sub(r'(?i)^para ', '', de(m, 'x'))}")
    for r in _VIENE:
        if (m := r.fullmatch(p)) and neg.contacto(de(m, "c")) and N.una_hora(m["x"]):
            return otra(f"{de(m, 'c')} tiene turno {de(m, 'x').strip()}")
    if m := _FALTO.fullmatch(p):
        l = _turnos(neg, de(m, "c"))
        if l and l[0]["para"] <= (hoy or date.today()).isoformat():
            return otra(f"cancelá el turno de {de(m, 'c')} del {int(l[0]['para'][8:])}/{int(l[0]['para'][5:7])}")
    # ---- mercadería sin cuenta de stock, y presupuesto sin cantidades
    if (m := _LLEGO.fullmatch(p)) and (x := hay(de(m, "q"))) and x["stock"] is None and not _servicio(neg, de(m, "q")):
        return {"que": "falta", "texto": f"Todavía no llevo la cuenta de cuántos te quedan de «{x['nombre']}». Con lo que llegó, ¿cuántos hay en total?", "opciones": [{"texto": f"Hay {de(m, 'n')}", "frase": f"quedan {de(m, 'n')} {de(m, 'q')}"}]}
    if m := _PRESU.fullmatch(p):
        ps = [x.strip() for x in re.split(r"(?i),| y ", de(m, "l")) if x.strip()]
        if len(ps) > 1 and all(hay(re.sub(r"(?i)^(?:un|una|el|la) ", "", x)) for x in ps):
            return otra(de(m, "a") + ", ".join("1 " + re.sub(r"(?i)^(?:un|una|el|la) ", "", x) for x in ps))
    return None


def _turnos(neg, quien):
    q = N.llano(N._nombre(quien))
    return sorted((n for n in neg.notas() if not n["hecha"] and n["para"] and re.match(rf"(?:turno|cita|clase|consulta|sesion|hora) (?:de|para|con) {re.escape(q)}\b", N.llano(n["texto"]))), key=lambda n: n["para"])
