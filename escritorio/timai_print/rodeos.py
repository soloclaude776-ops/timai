"""Lo que se dice de pie, atrás de un mostrador o subido a una escalera: «se llevó yerba don Carlos», «terminé lo de Marta». Sin IA.

entender() devuelve un pedido (dict), la misma cuenta dicha derecha (str), o None."""

import re

from . import amedida, mensual, negocio as N

_K = rf"(?:\d{{1,4}}|{'|'.join(N.CANT)})"
_C = r"(?P<c>[^\d$,:]{2,40}?)"
_V = N._N.format("v") + r"(?: pesos)?"
_CADA = r"(?: (?:cada un[oa]|c/u|la unidad))"
_HORA = r"a las? \d{1,2}(?:[:.]\d{2})?(?: y media| y cuarto)?(?: de la (?:manana|tarde|noche))?"
_CUANDO = rf"(?P<d>(?:hoy|manana|pasado manana|(?:el |este )(?:{'|'.join(N._DIAS)}|\d{{1,2}}(?:/\d{{1,2}})?))(?:,? (?:de|a|por) la (?:manana|tarde|noche))?(?:,? {_HORA})?)"
_VOY = r"(?:voy|vamos|paso|pasamos|tengo que (?:ir|pasar)|hay que ir)"
_LO_DE = r"(?:a|por) (?:lo de|la casa de|casa de) (?P<c>[^\d$,:]{2,40}?)(?P<r> (?:a|para|por) [a-zñ]+[aei]r\b.*)?"
_VISITA = [re.compile(x) for x in (rf"{_CUANDO},? {_VOY} {_LO_DE}", rf"{_VOY} {_CUANDO},? {_LO_DE}", rf"{_VOY} (?:a|por) (?:lo de|la casa de|casa de) (?P<c>[^\d$,:]{{2,40}}?),? {_CUANDO}(?P<r>,? (?:a|para|por) [a-zñ]+[aei]r\b.*)?")]
_CITA = r"(?:la visita|el turno|la cita|el trabajo|el arreglo)"
_TERMINE = re.compile(rf"(?:ya )?(?:termine|terminamos|hice|hicimos|cumpli)(?: con)? (?:lo|{_CITA}) (?:de|a|con) {_C}|(?:ya )?(?:atendi|atendimos) a {_C.replace('<c>', '<c2>')}|ya (?:fui|fuimos|pase) (?:a|por) lo de {_C.replace('<c>', '<c3>')}|{_C.replace('<c>', '<c4>')} ya (?:vino|se atendio)")
_PAPEL = re.compile(rf"(?P<h>(?:me )?(?:hace|haceme|hacele|arma|armame|prepara|preparame|quiero|necesito|dame) )?(?:un |una |el |la )?(?P<p>recibo|boleta|factura|comprobante) (?P<a>para|a|de) {_C}(?: (?:por|de) {_V})?")


def _producto(neg, x):
    """El producto, con o sin la cantidad adelante; nada si no es de Productos."""
    p, por = neg.producto(re.sub(rf"^(?:{_K}|el|la|los|las|al) ", "", N.llano(x)))
    return p if p and por == 1 else None


def _con_cantidad(x):
    x = re.sub(r"(?i)^(?:el|la|los|las) ", "", x.strip())
    return x if re.match(rf"{_K} ", N.llano(x)) else "1 " + x


def _persona(neg, x):
    """¿Es alguien? Ya está en Clientes, va con mayúscula o es «don», «la vecina»."""
    return bool(neg.contacto(x) or x[:1].isupper() or re.match(r"(?:don|dona|el|la|mi) [a-zñ]{3,}", N.llano(x)))


def _sin_don(x):
    return re.sub(r"(?i)^do(?:n|ña|na) (?=\S)", "", x)


def _se_llevo(x, neg):
    """«yerba don Carlos» → («yerba», «Carlos»): hasta dónde llega el producto."""
    l = x.split()
    for i in range(len(l) - 1, 0, -1):
        que, quien = " ".join(l[:i]), " ".join(l[i:])
        if _producto(neg, que) and not _producto(neg, quien) and _persona(neg, quien):
            return _con_cantidad(que), _sin_don(quien)


def _con_pedido(quien, neg):
    """Si tiene un pedido sin entregar, «anotale 2 panes» puede ser para el pedido: eso lo pregunta otro."""
    return any(not n["hecha"] and re.match(r"(?:pedido|encargo)\b", N.llano(n["texto"])) and re.search(rf"\b{re.escape(N.llano(quien))}\b", N.llano(n["texto"])) for n in neg.notas())


def _recibo(m, c, neg, de):
    persona = neg.contacto(c)
    if m["a"] == "de" and not (m["h"] and persona):   # «boleta de luz» es un gasto
        return None
    nombre = persona["nombre"] if persona else N._nombre(c)
    mov = next((x for x in sorted(neg.movimientos(contacto=persona["id"]), key=lambda x: -x["id"]) if x["tipo"] == "cobro" or x["tipo"] == "venta" and not x["fiado"]), None) if persona else None
    if m["v"]:
        monto = round(N._valor(m) * 100)
        mov = mov if mov and mov["monto"] == monto else {"tipo": "venta", "monto": monto}
    r = {k: mov[k] for k in ("tipo", "monto", "que", "cantidad", "medio", "fecha") if mov.get(k)} if mov else {}
    t = f"Abrí el recibo para {nombre}" + (f", por {neg.plata(r['monto'])}." if r.get("monto") else ". Poné cuánta plata te dio.")
    return {"que": "dice", "texto": t + (" Es un recibo común: la factura de la DGI va aparte." if m["p"] in ("boleta", "factura") else ""), "recibo": {**r, "contacto": nombre}}


def entender(p, o, neg, pregunta):
    de = lambda m, g: o[m.start(g):m.end(g)]
    # ---- la agenda de quien va a las casas
    if m := re.fullmatch(r"(?:que|cuales|cuant[oa]s) (?:trabajos?|visitas?|turnos?|citas?|clientes?|arreglos?|clases?|alumnos?) (?:tengo|hay|me quedan?) (?P<d>(?:para )?(?:hoy|manana|pasado manana|esta semana|la semana que viene|(?:el |este )[a-zñ]{5,9}))", p):
        return "qué tengo " + re.sub(r"(?i)^para ", "", de(m, "d"))
    if m := re.fullmatch(rf"(?:cuando|que dia|a que hora) (?:voy|vamos|tengo que ir|paso) a lo de {_C}", p):
        return "cuándo viene " + de(m, "c")
    if m := re.fullmatch(rf"(?:ya )?cobre (?:el mes|la mensualidad|el abono) (?:de|a) (?:la |el )?{_C}", p):
        return f"{de(m, 'c')} me pagó el mes"
    if not pregunta and (m := mensual._PAGO.fullmatch(p)) and "cuota" not in p and (c := neg.contacto(de(m, "c"))) and mensual.leer(c) and c["me_debe"] > 0 and mensual.debe_el_mes(neg, c):
        return mensual.entender(p, o, neg, pregunta)   # tenía una deuda de antes: el mes es aparte
    if re.fullmatch(r"cuant[oa]s (?:alumn|pacient|soci)[a-zñ]{1,3} tengo", p):
        return "cuántos clientes tengo"
    if (m := re.fullmatch(r"(?:cuanto|que) (?:le )?(?:gano|saco|ganancia tengo) (?:a|en) (?:cada |un |una |el |la |los |las )?(?P<q>[^\d$,]{2,50})", p)) and _producto(neg, m["q"]):
        return "cuánto gano con " + _producto(neg, m["q"])["nombre"]
    if pregunta:
        return None
    for r in _VISITA:
        if m := r.fullmatch(p):
            return f"visita a {de(m, 'c')} {de(m, 'd')}" + (de(m, "r").lstrip(",") if m["r"] else "")
    if (m := re.fullmatch(rf"(?P<v>pasa|cambia|move|corre)(?:me)? lo de {_C} (?P<r>(?:para |al |a las? ).+)", p)) and (l := neg._turnos_de(de(m, "c"))):
        return f"pasá {'la visita' if N.llano(l[0]['texto']).startswith('visita') else 'el turno'} de {de(m, 'c')} {de(m, 'r')}"
    if (m := re.fullmatch(rf"(?:cancela|cancelo|cancelar|saca|borra|suspendo|suspende) (?:el |la )?(?:turno|cita|clase|visita) (?:de|con|a) {_C} (?:del? |para )?(?P<d>(?:el )?(?:{'|'.join(N._DIAS)})|hoy|manana)", p)) and (dia := N.para_cuando("turno " + ("el " if m["d"][:2] != "el" and m["d"] not in ("hoy", "manana") else "") + m["d"])):
        return f"cancelá el turno de {de(m, 'c')} del {int(dia[8:])}/{int(dia[5:7])}"
    if (m := _TERMINE.fullmatch(p)) and neg._turnos_de(c := next(de(m, g) for g in ("c", "c2", "c3", "c4") if m[g])):
        return {"que": "cerrar_pedido", "de": N._nombre(c), "entregado": True, "turno": True}
    if m := _PAPEL.fullmatch(p):
        return _recibo(m, de(m, "c"), neg, de)
    if x := amedida.entender(p, o, neg, pregunta):
        return x
    if m := re.fullmatch(rf"{_C} (?:ya )?(?:retiro|se llevo|levanto|(?:paso|vino) a (?:buscar|retirar|levantar)) (?:el |la |su )(?:auto|moto|camioneta|camion|bici|bicicleta|coche|celular|celu|compu|computadora|notebook|ropa|arreglo|trabajo|televisor|tele|maquina|heladera|lavarropas)(?: y|,) (?:me |nos )?(?:lo |la )?pago {_V}", p):
        return f"le cobré a {_sin_don(de(m, 'c'))} {N.corto(N._valor(m))}"
    if re.fullmatch(r"(?:ya )?(?:cerre|cerramos|termine|terminamos) (?:el dia|por hoy|la jornada)|(?:como|con cuanto) (?:cerro|cerre|cerramos|termino) (?:el dia|la jornada|hoy)", p):
        return "cerrar el día"
    if m := re.fullmatch(r"(?:me |nos )?(?:quede|quedamos|estoy|estamos) sin (?P<q>[^\d$,]{2,40})|(?:ya )?no (?:me |nos )?(?:queda|quedan|hay) (?:mas |ningun[oa]? |nada de )*(?P<q2>[^\d$,]{2,40})|se (?:me |nos )?(?:termino|terminaron|acabo|acabaron) (?:el |la |los |las )?(?P<q3>[^\d$,]{2,40})", p):
        q = de(m, next(g for g in ("q", "q2", "q3") if m[g]))
        if x := _producto(neg, q):   # lo que se vende ya sabe ponerse en cero
            return None if p.startswith("se ") else f"se me terminaron {x['nombre'].lower()}"
        if len(q.split()) <= 3 and not re.match(r"(?:luz|agua|internet|wifi|plata|tiempo|ganas|nada|nadie|trabajo|clientes|ideas|voz|bateria|lugar|turnos?|apuro|problema|dia|mes|ano|fiesta|feriado|liquidacion|descuento|temporada)", N.llano(q)):
            return {"que": "falta", "texto": f"¿Sumo {q} a la lista de compras?", "opciones": [{"texto": "Sí, sumalo", "frase": f"agregá {q} a la lista de compras"}]}
    if m := re.fullmatch(r"cuanto (?:me |nos )?(?:cuesta|sale) (?:hacer|preparar|producir) (?:un |una |el |la )?(?P<q>[^\d$,]{2,50})", p) or re.fullmatch(rf"(?:la receta de )?(?:un |una |el |la )(?P<q>[^\d$,:]{{2,40}}?) lleva:? {_K} (?:g|gr|gramos|kg|kilos?|huevos?|litros?|ml|tazas?)\b.*", p):
        x = _producto(neg, m["q"])
        if x and p.startswith("cuanto"):
            return None
        if not x:
            return {"que": "falta", "texto": f"Primero cargá «{de(m, 'q')}» en Productos: escribí, por ejemplo, «{N.llano(de(m, 'q'))} sale 900». Después, en los puntitos, «Qué lleva», ponés los ingredientes y te digo cuánto te cuesta hacerla."}
        return {"que": "falta", "texto": f"Eso se carga en Productos, en los puntitos de «{x['nombre']}», «Qué lleva». Ahí ponés los ingredientes y te digo cuánto te cuesta."}
    # ---- la ropa: ofertas y liquidación
    if (m := re.fullmatch(rf"(?:(?:pone|poneme|poner|deja|puse) )?(?:el |la |los |las )?(?P<q>[^\d$,:]{{2,50}}?) (?:en|de) (?:oferta|liquidacion|promocion) (?:a|por|en) {_V}", p) or re.fullmatch(rf"(?:pone |poneme )?(?:en )?(?:oferta|liquidacion|promocion)(?: de|:)? (?:el |la |los |las )?(?P<q>[^\d$,:]{{2,50}}?) (?:a|por|en) {_V}", p)) and (x := _producto(neg, m["q"])):
        f = f"{x['nombre']} a {N.corto(N._valor(m))}"
        return {"que": "falta", "texto": f"¿Hasta cuándo dejo «{x['nombre']}» a {neg.plata(round(N._valor(m) * 100))}? Después el precio vuelve solo.", "opciones": [{"texto": "Solo hoy", "frase": f + " hoy"}, {"texto": "Esta semana", "frase": f + " esta semana"}, {"texto": "Hasta fin de mes", "frase": f + " hasta fin de mes"}, {"texto": "Es el precio nuevo", "frase": f"{x['nombre']} sale {N.corto(N._valor(m))}"}]}
    if (m := re.fullmatch(r"(?:(?:hago|hice|pone|arranca|empieza|empezo) )?(?:la |una )?(?:liquidacion|descuento|oferta|rebaja)?(?: de| del|:)? ?(?P<n>\d{1,2}) ?%(?: de (?:descuento|rebaja))? (?:en|a) (?:todo|toda la ropa|todos los productos|todo el local|toda la tienda)|(?:todo|toda la ropa) (?:con|al) (?P<n2>\d{1,2}) ?%(?: de (?:descuento|rebaja))?", p)) and neg.productos():
        n = int(m["n"] or m["n2"])
        return {"que": "falta", "texto": f"¿Bajo todos tus precios {n}%? Guardo los de ahora. Cuando termine, escribí «terminó la liquidación» y vuelven.", "opciones": [{"texto": f"Sí, bajar todo {n}%", "frase": f"bajá los precios {n}%"}]} if 0 < n < 91 else None
    if re.fullmatch(r"(?:ya )?(?:termin[oae]|se termino|se acabo|saca|corta) (?:la |el )?(?:liquidacion|descuento|rebaja)(?: (?:de|en|a) todo)?", p) and neg._precios_antes:
        return "volvé los precios"
    if (m := re.fullmatch(rf"{_C} (?:me )?paga (?:el |la |los |las |un |una )?(?P<x>[^\d$,]{{2,50}}) en (?P<n>\d{{1,2}}) cuotas", p)) and _producto(neg, m["x"]) and not _con_pedido(de(m, "c"), neg):
        return f"le vendí a {de(m, 'c')} {_con_cantidad(de(m, 'x'))} en {m['n']} cuotas"
    # ---- el fiado
    if m := re.fullmatch(rf"se llev(?:o|aron) (?P<x>[^$,]{{4,70}}?)(?P<f>(?:,| y)? (?:fiad[oa]s?|(?:me |nos )?(?:debe|lo debe|la debe|queda debiendo)|(?:me |nos )?(?:paga|pagan) (?:despues|luego)))?(?P<r>,? (?:y )?(?:me|nos) pagan? .+)?", p):
        if l := _se_llevo(de(m, "x"), neg):
            return f"le vendí a {l[1]} {l[0]}" + (" fiado" if m["f"] or m["r"] else "") + (", " + re.sub(r"(?i)^[, ]*(?:y )?", "", de(m, "r")) if m["r"] else "")
    if (m := re.fullmatch(rf"(?:anotale|anotales|fiale|fiado|fiad[oa]s)(?::)? (?:a|al) {_C} (?P<x>(?:{_K} )?[^\d$,]{{2,50}})", p)) and m["x"]:
        if (l := _al_reves(f"{de(m, 'c')} {de(m, 'x')}", neg)) and not _con_pedido(l[0], neg):
            return f"le vendí a {l[0]} {l[1]} fiado"
    if (m := re.fullmatch(rf"(?:anotale|anotales|fiale|fiado:?) (?P<x>(?:{_K} )?[^\d$,]{{2,50}}?) (?:a|al) {_C}", p)) and _producto(neg, m["x"]) and not _con_pedido(de(m, "c"), neg):
        return f"le vendí a {_sin_don(de(m, 'c'))} {_con_cantidad(de(m, 'x'))} fiado"
    if m := re.fullmatch(rf"(?:me |nos )?(?:qued[oa] debiendo|debe) {_V} {_C}", p) or re.fullmatch(rf"(?:me |nos )?qued[oa] debiendo {_C} {_V}", p):
        if _persona(neg, c := de(m, "c")) and not re.match(r"(?:de|por|del|para) ", m["c"]):
            return f"{_sin_don(c)} me debe {N.corto(N._valor(m))}"
    if m := re.fullmatch(rf"{_C} (?:me |nos )?(?:pago|dio|dejo|entrego|trajo) {_V} a cuenta", p) or re.fullmatch(rf"(?:me |nos )?(?:pago|dio|dejo|entrego) {_C} {_V} a cuenta", p):
        return f"{_sin_don(de(m, 'c'))} me pagó {N.corto(N._valor(m))}"
    # ---- la mercadería
    if (m := re.fullmatch(rf"(?:me |nos )?(?:trajeron|trajo|dejaron|llegaron) (?P<x>{_K} [^\d$,]{{2,50}}?) (?P<a>a|por) {_V}(?P<u>{_CADA})?", p)):
        return f"compré {de(m, 'x')} {'a' if m['u'] else m['a']} {N.corto(N._valor(m))}"
    if (m := re.fullmatch(rf"se (?P<v>rompi(?:o|eron)|echar?on a perder|cay(?:o|eron)|pudri(?:o|eron)) (?P<x>{_K} [^\d$,]{{2,50}})", p)) and _producto(neg, m["x"]):
        return "se me rompieron " + de(m, "x")
    if (m := re.fullmatch(rf"(?:subi|subile|aumenta|aumentale|aumente) {_V} (?:a |al |el |la |los |las |a los |a las |a la )(?P<q>[^\d$,]{{2,50}})", p)) and (x := _producto(neg, m["q"])) and x["precio"]:
        return f"{x['nombre']} sale {N.corto(x['precio'] / 100 + N._valor(m))}"
    if (m := re.fullmatch(r"(?:sumale|sumales|agregale|agregales|ponele) (?P<v>\d{1,5}) (?:a |al )(?P<q>[^\d$,]{2,50})", p)) and (x := _producto(neg, m["q"])):
        sube = neg.plata(x["precio"] + int(m["v"]) * 100)
        return {"que": "falta", "texto": f"¿Le sumo {m['v']} a cuántos tenés de «{x['nombre']}», o al precio?", "opciones": [{"texto": "A los que tengo", "frase": f"entraron {m['v']} {x['nombre']}"}, {"texto": f"Al precio: queda {sube}", "frase": f"{x['nombre']} sale {N.corto(x['precio'] / 100 + int(m['v']))}"}]}
    return None


def _al_reves(x, neg):
    """«Carlos 2 panes», «la vecina pan» → («Carlos», «2 panes»)."""
    l = x.split()
    for i in range(1, len(l)):
        quien, que = " ".join(l[:i]), " ".join(l[i:])
        if _producto(neg, que) and _persona(neg, quien):
            return _sin_don(quien), _con_cantidad(que)
