"""Quiosco, panadería y veterinaria, como se dice atendiendo: «me dio 500 y son 340», «horneé 30 panes», «vacuné a Firulais, 1200», «¿cuándo le toca la vacuna a Firulais?».

Da vuelta la frase a una que el programa ya entiende. Si no está segura, no se mete."""

import re

from . import negocio as N

_C = r"(?P<c>[^\d$,:?]{2,30}?)"
_K = rf"(?:\d{{1,4}}|{'|'.join(N.CANT)})"
_V, _T = N._N.format("v") + r"(?: pesos)?", N._N.format("t") + r"(?: pesos)?"
_CUANTO = r"(?:,? (?:y )?(?:cuanto|que) (?:le |les )?(?:doy|devuelvo|es|tengo que dar|vuelto)(?: (?:de |el )?(?:vuelto|cambio|le doy))*)"
_DIO = r"(?:me |nos )?(?:dio|dieron|dan|da|pago|pagaron|paga|pagan) (?:con )?(?:un billete de )?"
_VUELTO = [re.compile(x) for x in (
    rf"(?:cuanto|que) (?:(?:le |les )?(?:doy|devuelvo|es|tengo que dar) )?(?:de |el )?(?:vuelto|cambio)(?: (?:le |les )?doy)?,? si {_DIO}{_V},? y (?:son|es|eran|era|sale|salia) {_T}",
    rf"{_DIO}{_V},? y (?:son|es|eran|era) {_T}{_CUANTO}?", rf"(?:son|eran|es) {_T},? (?:y )?{_DIO}{_V}{_CUANTO}?",
    rf"{_DIO}{_V} (?P<x>{_K} [^\d$,]{{2,60}}?){_CUANTO}")]
_SOLA = {"caja": "cuánto hay en la caja", "fiado": "quién me debe", "fiados": "quién me debe", "deudas": "quién me debe", "deudores": "quién me debe", "cuentas": "quién me debe", "turnos": "qué turnos tengo", "agenda": "qué tengo esta semana",
         "pedidos": "qué pedidos tengo", "encargos": "qué pedidos tengo", "ventas": "cuánto vendí hoy", "gastos": "cuánto gasté este mes", "stock": "qué me falta", "ganancia": "cuánto gané este mes", "ganancias": "cuánto gané este mes"}
_LUGAR = r"(?:esquina|lado|frente|vuelta|fondo|casa|barrio|local|siempre|ayer|hoy)\b"
_TRABAJO = {"vacune": "vacuna", "bane": "baño", "atendi": "consulta", "revise": "consulta", "castre": "castración", "desparasite": "desparasitación", "cure": "curación", "opere": "operación", "peine": "peinado", "depile": "depilación"}


def _producto(neg, x):
    p, por = neg.producto(re.sub(r"^(?:el|la|los|las) ", "", N.llano(x).strip()))
    return p if p and por == 1 else None


def _cuando_toca(neg, q, c):
    """Busca en Anotaciones lo que nombra a los dos: «vacuna» también encuentra «vacunar»."""
    raiz, quien = re.sub(r"(?:cion|ar|er|ir|a|o)$", "", N.llano(q).split()[-1]), N.llano(c)
    l = [x for x in neg.notas() if not x["hecha"] and re.search(rf"(?<!\w){re.escape(quien)}(?!\w)", N.llano(x["texto"])) and re.search(rf"\b{re.escape(raiz)}", N.llano(x["texto"]))]
    l = sorted((x for x in l if x["para"]), key=lambda x: (x["para"], x["hora"] or "")) or l
    if not l:
        return None
    x = l[0]
    dia = f"{N.dia_dicho(x['para'])}{' a las ' + x['hora'] if x['hora'] else ''}" if x["para"] else "sin día puesto"
    return {"que": "dice", "texto": f"{x['texto'].split(chr(10))[0][:100]}: {dia}."}


def _anotado(neg, c):
    """Lo que hay en Anotaciones sobre alguien que no es cliente ni producto: una mascota, un proveedor."""
    if neg.contacto(c) or neg.producto(c)[0]:
        return None
    l = [x for x in neg.notas() if not x["hecha"] and re.search(rf"(?<!\w){re.escape(N.llano(c))}(?!\w)", N.llano(x["texto"])) and len(N.llano(x["texto"])) > len(c) + 3]
    return {"que": "dice", "texto": "En Anotaciones:\n" + "\n".join("• " + x["texto"].split("\n")[0][:100] for x in l[:6]) + (f"\nY {len(l) - 6} más." if len(l) > 6 else "")} if l else None


def entender(p, o, neg, pregunta):
    de = lambda m, g: o[m.start(g):m.end(g)]
    for r in _VUELTO:
        if m := r.fullmatch(p):
            return f"cuánto es el vuelto de {de(m, 'x') if 'x' in m.groupdict() else N.corto(N._valor(m, 't'))} si me paga con {N.corto(N._valor(m))}?"
    if (m := re.fullmatch(rf"(?:cuando|que dia|para cuando) (?:le |les )?(?:toca|vence|es|tiene|tengo|hay)(?: que ir a)? (?:el |la |un |una |su )?(?P<q>[a-zñ]{{4,20}}) (?:a|de|para) (?:la |el )?{_C}", p)) and (x := _cuando_toca(neg, m["q"], de(m, "c"))):
        return x
    if m := re.fullmatch(r"(?:que|cuanto) (?:tengo|hay|tenemos) que (?:hornear|cocinar|amasar|preparar|entregar) (?:para )?(?P<d>hoy|manana|pasado manana|(?:el |este )[a-zñ]{5,9})", p):
        return f"qué pedidos hay para {de(m, 'd')}"
    if m := re.fullmatch(rf"cuanto le (?:pague|di|adelante) a (?P<c>[a-zñ]{{2,20}})(?: {N._PERIODO})?", p):
        return f"cuánto gasté en {de(m, 'c')}" + (f" {de(m, 'per')}" if m["per"] else "") if not neg.contacto(de(m, "c")) else None
    if m := re.fullmatch(r"(?:los |las )?(?P<q>pedidos|encargos|entregas|turnos) (?:para |del? )(?P<d>hoy|manana|pasado manana|(?:el )?(?:%s))" % "|".join(N._DIAS), p):
        return f"qué {'turnos' if m['q'] == 'turnos' else 'pedidos'} hay para {'el ' if m['d'] in N._DIAS else ''}{de(m, 'd')}"
    if m := re.fullmatch(r"(?:la |mi |mis |los |las |el )?(?P<q>[a-z]{4,10})(?: a cobrar)?", p):   # una palabra sola: lo que se quiere ver
        if m["q"] in _SOLA:
            return _SOLA[m["q"]]
        if m["q"] in ("ayuda", "ejemplos", "help"):
            return {"que": "dice", "texto": f"Escribí como lo contarías. Por ejemplo:\n• vendí 1 {next((x['nombre'].lower() for x in neg.productos() if x['precio']), 'torta a 900')}\n• le fié 300 a Ana\n• gasté 900 en harina\n• pedido de Luis para el sábado\n• cuánto vendí hoy"}
    if not pregunta and (m := re.fullmatch(r"(?:(?:busca|buscame|buscar|mostrame) (?:a |lo de )?)?(?P<c>[^\d$,:?]{3,40})", p)):
        c = de(m, "c")
        if (x := neg.contacto(c)) and N.llano(x["nombre"]) == N.llano(c):
            return f"cuánto me debe {x['nombre']}"
        if (x := _producto(neg, c)) and N.llano(x["nombre"]) == N.llano(c) and x["precio"]:
            return {"que": "falta", "texto": f"«{x['nombre']}» sale {neg.plata(x['precio'])}." + (f" Quedan {N.corto(x['stock'])}." if x["stock"] is not None else ""), "opciones": [{"texto": "Vendí uno", "frase": f"vendí 1 {x['nombre'].lower()}"}]}
    if (m := re.fullmatch(r"(?:busca|buscame|buscar|mostrame) (?:a |lo de |las notas de )?(?P<c>[^\d$,:?]{3,30})|que (?:tengo|hay|anote) (?:anotado |escrito )?(?:de|sobre) (?P<c2>[^\d$,:?]{3,30})|(?P<c3>[a-zñ]{4,20})", p)) and (x := _anotado(neg, de(m, next(g for g in ("c", "c2", "c3") if m[g])))):
        return x
    if pregunta:
        return None
    # ---- lo que se paga en el mostrador
    for r in (rf"(?:ya )?(?:vino|vinieron|paso|pasaron) (?:el|la|los|las) (?:chico |muchacho |senor )?de (?:la |el |los |las )?(?P<q>[^\d$,]{{3,30}}?)(?:,| y),? (?:y )?(?:le |les )?(?:pague|pagamos|di|dimos) {_V}",
              rf"(?:le |les )?(?:pague|pagamos) {_V} (?:al|a la|a los|a las) (?:chico |muchacho |senor )?de (?:la |el |los |las )(?P<q>[^\d$,]{{3,30}}?)"):
        if (m := re.fullmatch(r, p)) and not re.match(_LUGAR, m["q"]) and not neg.contacto("de la " + de(m, "q")):
            return f"gasté {N.corto(N._valor(m))} en {de(m, 'q')}"
    if (m := re.fullmatch(rf"(?:le )?(?:di (?:un )?)?(?:adelanto|adelante|adelantamos)(?: de)? {_V} a (?P<c>[a-zñ]{{2,20}}(?: [a-zñ]{{2,20}})?)", p)) and not neg.contacto(de(m, "c")):
        return f"gasté {N.corto(N._valor(m))} en adelanto de {de(m, 'c')}"
    if m := re.fullmatch(rf"(?:hice |vendi |cargue )?(?:una |1 )?(?:recarga|carga de saldo)(?: de)? {_V}(?: de saldo)?(?: (?:a|para) [^\d$,]{{2,30}})?|carg(?:ue|amos) (?P<w>\$? ?\d[\d.]*)(?: pesos)? de saldo(?: a [^\d$,]{{2,30}})?", p):
        return f"vendí recarga por {m['w'] if m['w'] else N.corto(N._valor(m))}"
    # ---- lo que se hace y lo que queda
    if (m := re.fullmatch(rf"(?:hoy )?(?:hornee|horneamos|amase|amasamos|cocine|cocinamos|elaboramos|fabrique|fabricamos|saque del horno) (?P<n>{_K}) (?P<q>[^\d$,]{{2,40}})", p)) and (x := _producto(neg, m["q"])):
        if x["stock"] is not None:
            return f"entraron {m['n']} {de(m, 'q')}"
        return {"que": "falta", "texto": f"¿Querés que te lleve la cuenta de «{x['nombre']}»? Así te digo cuánto queda.", "opciones": [{"texto": f"Sí, hay {m['n']}", "frase": f"quedan {m['n']} {de(m, 'q')}"}]}
    if (m := re.fullmatch(rf"(?:hoy )?(?:me |nos )?(?:quedaron|sobraron|sobro|quedo) (?P<n>{_K}) (?P<q>[^\d$,]{{2,40}})", p)) and _producto(neg, m["q"]):
        return f"quedan {m['n']} {de(m, 'q')}"
    if m := re.fullmatch(rf"(?:hoy )?(?P<t>{'|'.join(_TRABAJO)}) a (?:la |el )?{_C},? (?:por |a |cobre |le cobre |son )?{_V}", p):
        return f"vendí {_TRABAJO[m['t']]} de {de(m, 'c')} por {N.corto(N._valor(m))}"
    if m := re.fullmatch(rf"(?:me |nos )?encargaron (?P<x>{_K} [^\d$,]{{2,40}}? para (?:hoy|manana|pasado manana|el [^$,]{{2,30}}?)),? (?:es |son )?para (?P<c>(?!el |la |hoy|manana)[^\d$,]{{2,30}}?)(?:,? (?:por |a |son )?{_V})?", p):
        return f"{de(m, 'c')} encargó {de(m, 'x')}" + (f", {N.corto(N._valor(m))}" if m["v"] else "")
    return None
