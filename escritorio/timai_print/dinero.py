"""Plata que no es ni venta ni gasto común (perdida, regalada, la que va y viene del banco) y consejos con los números del negocio: a cuánto vender, a qué hora se vende más, qué promocionar. Sin IA."""

import re
from datetime import date, datetime, timedelta

from . import negocio as N
from . import promos

_V = N._N.format("v")
_W = N._N.format("w")
_CUANDO = r"(?:(?P<dia>hoy|ayer|anteayer),? )?"
_BANCO = r"(?:(?:al|en el|del|de el) banco|(?:a|en|de) (?:la|mi) cuenta(?: del banco)?|(?:a|en|de) la caja de ahorro|(?:del|en el|de un) cajero)"
_COSA = r"(?:el |la |los |las )?"
_AFUERA = {"Al banco": ("pasaste {} al banco. Sale de la caja, pero no es un gasto.", "retiro"), "Del banco": ("trajiste {} del banco. Entra a la caja, pero no es una venta.", "aporte")}


def dicho(tipo, detalle, monto):
    """Cómo se cuenta un movimiento de estos, o None si es de los comunes."""
    if detalle in _AFUERA and _AFUERA[detalle][1] == tipo:
        return "Anotado: " + _AFUERA[detalle][0].format(monto)
    if tipo == "aporte" and detalle and re.match(r"Regalo|Plata encontrada|Premio|Devolución de ", detalle):
        return f"Anotado: te entraron {monto} ({detalle[:1].lower() + detalle[1:]}). No cuenta como venta."
    return None


def _fecha(m):
    return {"fecha": (date.today() - timedelta(days={"ayer": 1, "anteayer": 2}[m["dia"]])).isoformat()} if m["dia"] in ("ayer", "anteayer") else {}


def _lindo(c, arriba=False):
    """Un precio fácil de decir y de pagar, en centésimos."""
    return redondo(c, paso_para(c), arriba)


def redondo(c, paso, arriba=False):
    return max(paso, -(-c // paso) * paso if arriba else (c + paso // 2) // paso * paso)


def paso_para(c):
    return 500 if c < 10000 else 1000 if c < 100000 else 5000


def _promocionar(neg):
    S, hoy = neg.plata, date.today()
    v = {f["p"]: f["n"] for f in neg.a._leer("SELECT producto_id AS p, SUM(unidades) AS n FROM neg_movimientos WHERE tipo='venta' AND producto_id IS NOT NULL AND fecha>=? GROUP BY producto_id", (hoy - timedelta(days=30)).isoformat())}
    l = [p for p in neg.productos() if p["precio"] and p["costo"] and p["precio"] > p["costo"] and p["stock"] != 0]
    if not l:
        return "Para aconsejarte necesito saber cuánto te cuesta hacer cada cosa. Decime, por ejemplo: «la torta me cuesta 200»."
    p = min(l, key=lambda p: (v.get(p["id"], 0) * p["precio"] / (p["precio"] - p["costo"]), -(p["precio"] - p["costo"])))
    n, nombre = v.get(p["id"], 0), p["nombre"]
    t = f"Yo promocionaría «{nombre}»: te deja {S(p['precio'] - p['costo'])} cada vez que vendés una unidad y en 30 días " + ("no vendiste ninguna." if not n else f"vendiste {N.corto(n)}.")
    if p["stock"]:
        t += f" Te quedan {N.corto(p['stock'])}."
    if not promos.tiene(p):
        dos = _lindo(round(p["precio"] * 2 * 0.9))
        if dos > p["costo"] * 2 and dos < p["precio"] * 2 and not p["unidad"]:
            t += f" Una idea: 2 por {S(dos)}, que te deja {S(dos - p['costo'] * 2)}. Para ponerla, escribí «{nombre.lower()} van 2 por {N.corto(dos / 100)}»."
    return t + f" Y para mostrarla: «haceme un post de {nombre.lower()}»."


def _hora(neg):
    horas, n = {}, 0
    for m in neg.movimientos():
        if m["tipo"] == "venta" and m["creado"] and (c := datetime.fromtimestamp(m["creado"])).date().isoformat() == m["fecha"]:   # las de otro día no dicen a qué hora fueron
            horas[c.hour] = horas.get(c.hour, 0) + m["monto"]
            n += 1
    if n < 5:
        return "Todavía son pocas ventas para saberlo. Anotalas en el momento y en unos días te digo a qué hora vendés más."
    l = sorted(horas.items(), key=lambda x: -x[1])
    return f"Vendés más entre las {l[0][0]} y las {(l[0][0] + 1) % 24}: {neg.plata(l[0][1])}" + (f". Después, entre las {l[1][0]} y las {(l[1][0] + 1) % 24}: {neg.plata(l[1][1])}" if len(l) > 1 else "") + ". Lo saco de la hora en que anotás cada venta."


def entender(p, o, neg, pregunta):
    """Un pedido (dict), la frase dicha de otra manera (str) o None."""
    de = lambda m, g: o[m.start(g):m.end(g)]
    dice = lambda t: {"que": "dice", "texto": t}
    falta = lambda t: {"que": "falta", "texto": t}
    S = neg.plata
    # ---- consejos
    if re.fullmatch(r"(?:a )?que hora(?:s|rio)? (?:es (?:cuando|en la que) )?(?:vendo|vendemos|se vende) mas|(?:cual es )?(?:mi |la )?mejor hora(?: para vender)?|en que horario (?:vendo|se vende) mas", p):
        return dice(_hora(neg))
    if re.fullmatch(r"que (?:producto )?(?:me conviene|conviene|deberia|puedo|podria) (?:promocionar|promover|poner en (?:oferta|promo|promocion)|publicar)(?: hoy| esta semana)?", p) and neg.productos():
        return dice(_promocionar(neg))
    if m := (re.fullmatch(rf"(?:quiero|quisiera|necesito) ganar(?:le)? (?:un )?(?:{_V}(?P<pc>%)?) (?:con|en|a|por|de|al)(?: cada)? {_COSA}(?P<q>[^\d$,]{{2,50}})", p)
             or re.fullmatch(rf"a (?:cuanto|que precio) (?:vendo|tengo que vender|deberia vender|pongo) {_COSA}(?P<q>[^\d$,]{{2,50}}?) (?:para|si quiero) ganar(?:le)? (?:un )?(?:{_V}(?P<pc>%)?)", p)):
        prod, por = neg.producto(de(m, "q"))
        if prod and por == 1:
            if not prod["costo"]:
                return falta(f"Me falta saber cuánto te cuesta. Decime, por ejemplo: «{prod['nombre'].lower()} me cuesta 200».")
            v = N._valor(m)
            justo = round(prod["costo"] * (100 + v) / 100) if m["pc"] else prod["costo"] + round(v * 100)
            precio = _lindo(justo, True)
            hoy = f" Hoy está a {S(prod['precio'])}" + (f" y te deja {S(prod['precio'] - prod['costo'])}." if prod["precio"] > prod["costo"] else ".") if prod["precio"] else ""
            return dice(f"A {S(precio)}: te cuesta {S(prod['costo'])}" + (f" y le sumás {N.corto(v)}%." if m["pc"] else ".") + hoy + (f" Si querés cambiarlo, escribí «{prod['nombre'].lower()} sale {N.corto(precio / 100)}»." if precio != prod["precio"] else " Ya la tenés a ese precio."))
    if m := re.fullmatch(r"cuanto (?:tengo|hay|me queda) en (?:el banco|la cuenta(?: del banco)?)", p):
        x = neg.a._uno("SELECT COALESCE(SUM(CASE WHEN tipo='retiro' AND que='Al banco' THEN monto END),0) AS fue, COALESCE(SUM(CASE WHEN tipo='aporte' AND que='Del banco' THEN monto END),0) AS vino FROM neg_movimientos")
        return dice(f"El saldo del banco no lo veo. Según lo que anotaste, pasaste {S(x['fue'])}" + (f" y trajiste {S(x['vino'])}." if x["vino"] else ".") if x["fue"] or x["vino"] else "El saldo del banco no lo veo. Si querés llevar lo que depositás, escribí «pasé 2000 al banco».")
    if pregunta:
        return None
    # ---- precios de todo
    if m := re.fullmatch(r"(?P<v>subi|subir|subime|aumenta|aumentar|baja|bajar|bajame)(?:le)? (?:(?:a )?todos? (?:los |mis )?(?:productos|precios)?|(?:a )?todo) ?(?:en )?(?:un )?(?P<n>\d{1,2}(?:[.,]\d)?) ?%", p):
        return f"{'baja' if m['v'].startswith('baj') else 'subi'} los precios {m['n']}%"
    if (m := re.fullmatch(r"redondea(?:r|me)? (?:todos )?(?:los |mis )?precios(?: (?:a|de a|en) (?P<n>5|10|50|100|500|1000))?", p)) and neg.productos():
        return {"que": "precios", "por": 0, "redondo": int(m["n"] or 0) * 100}
    if (m := re.fullmatch(rf"(?:pone|poneme|poner|deja) {_COSA}(?P<q>[^\d$,]{{2,50}}?) (?:a|en) {_V}(?: pesos)? (?:solo |solamente )?(?:por )?(?:hoy|manana|este finde|esta semana)", p)) and (prod := neg.producto(de(m, "q"))[0]):
        v = N.corto(N._valor(m))
        return falta(f"Un precio por unos días no lo sé cambiar solo. Podés anotar cada venta con ese precio: «vendí 1 {prod['nombre'].lower()} a {v}». O cambiarlo del todo: «{prod['nombre'].lower()} sale {v}».")
    if (m := re.fullmatch(rf"(?:pone|poneme|poner|quiero poner) (?:en (?:oferta|promo|promocion) {_COSA}(?P<q>[^\d$,]{{2,50}})|{_COSA}(?P<q2>[^\d$,]{{2,50}}?) en (?:oferta|promo|promocion))", p)) and (prod := neg.producto(de(m, "q" if m["q"] else "q2"))[0]):
        dos = _lindo(round((prod["precio"] or 50000) * 2 * 0.9)) / 100
        return falta(f"¿Cuál es la promo? Decímela así: «{prod['nombre'].lower()} van 2 por {N.corto(dos)}».")
    # ---- plata que entra o sale
    mov = lambda tipo, m, detalle: {"que": "movimiento", "contacto": "", "tipo": tipo, "monto": round(N._valor(m) * 100), "detalle": detalle, **_fecha(m)}
    if m := re.fullmatch(rf"{_CUANDO}(?:(?:pase|pasamos|deposite|depositamos|lleve|llevamos|mande|puse|meti|guarde) {_V}(?: pesos)? (?:de la caja )?{_BANCO})", p):
        return mov("retiro", m, "Al banco")
    if m := re.fullmatch(rf"{_CUANDO}(?:(?:saque|sacamos|retire|retiramos|traje) {_V}(?: pesos)? {_BANCO})(?: para (?:la caja|el negocio|cambio))?", p):
        return mov("aporte", m, "Del banco")
    if m := re.fullmatch(rf"{_CUANDO}(?:(?:perdi|perdimos|se me perdieron|se me cayeron) {_V}(?: pesos)?)(?: (?:en la calle|de la caja))?", p):
        return f"{m['dia'] + ' ' if m['dia'] else ''}gasté {N.corto(N._valor(m))} en plata perdida"
    for forma, detalle in ((rf"(?:(?:me|nos) regal(?:o|aron)) {_V} pesos|(?:me|nos) regalaron {_W}", "Regalo"), (rf"(?:(?:me )?encontre) {_V}(?: pesos)?(?: (?:en|tirados?) [^\d$,]{{2,40}})?", "Plata encontrada"),
                           (rf"(?:gane|me gane|ganamos|nos ganamos) {_V}(?: pesos)? (?:en|con) (?:una |la |un |el )?(?P<q>rifa|sorteo|quiniela|bingo|concurso|premio|loteria)", "Premio")):
        if m := re.fullmatch(_CUANDO + f"(?:{forma})", p):
            g = "v" if m["v"] else "w"
            if N._valor(m, g) < 20:   # «me regalaron 3»: no es plata
                return None
            return {"que": "movimiento", "contacto": "", "tipo": "aporte", "monto": round(N._valor(m, g) * 100), "detalle": detalle, **_fecha(m)}
    if m := re.fullmatch(rf"{_CUANDO}(?:me|nos) devolvieron {_V}(?: pesos)? (?:de|del|por) (?P<q>(?:la |el |los |las )?(?:luz|agua|gas|internet|telefono|alquiler|ute|ose|antel|impuestos?|dgi|bps|iva|banco|seguro|flete|envio|proveedor))", p):
        return mov("aporte", m, "Devolución de " + de(m, "q"))
    if m := re.fullmatch(rf"{_CUANDO}(?:me|nos) (?:cobraron|cobro el banco|sacaron|descontaron) {_V}(?: pesos)? (?:de|por) (?:la |el )?(?P<q>[^\d$,]{{2,40}})", p):
        return f"{m['dia'] + ' ' if m['dia'] else ''}gasté {N.corto(N._valor(m))} en {de(m, 'q')}"
    if m := re.fullmatch(rf"(?P<c>[^\d$,]{{2,30}}?) (?:me |nos )?(?:dejo|dio) {_V}(?: pesos)? de propina", p):
        return f"vendí propina por {N.corto(N._valor(m))}"
    if (m := re.fullmatch(rf"(?P<a>.*\bvend(?:i|imos)\b.+?),? y (?:me |nos )?(?:dieron|dejaron|dejo|dio) {_V}(?: pesos)? de propina", p)) and (a := N.entender(de(m, "a"), neg)):
        l = a["lista"] if a["que"] == "varios" else [a] if a["que"] == "movimiento" else None
        return {"que": "varios", "lista": [*l, {"que": "movimiento", "tipo": "venta", "monto": round(N._valor(m) * 100), "detalle": "propina", "contacto": ""}]} if l else a
    if m := re.fullmatch(rf"{_CUANDO}(?:gaste|gastamos|compre|pague) {_V}(?: pesos)? (?:en|de) (?P<q>[^\d$,]{{2,50}}?)(?:,|:| de los cuales| y)? (?P<r>\$?\d.*)", p):
        partes = re.fullmatch(rf"{_V}(?: pesos)?(?: (?:son|eran|es|fueron))? (?P<x>para el negocio|del negocio|para mi|mios|mio|para la casa|para casa|personales|personal)(?:(?:,| y|, y) {_W}(?: pesos)?(?: (?:son|eran|es|fueron))? (?P<y>para el negocio|del negocio|para mi|mios|mio|para la casa|para casa|personales|personal))?", m["r"])
        if partes:
            todo, a, b = round(N._valor(m) * 100), round(N._valor(partes) * 100), round(N._valor(partes, "w") * 100) if partes["w"] else None
            suyo = "negocio" not in partes["x"]
            if b is None:
                b = todo - a
            elif suyo == ("negocio" not in partes["y"]):
                return None
            if a + b != todo or min(a, b) <= 0:
                return falta(f"No me dan las cuentas: {S(a)} y {S(b)} no suman {S(todo)}. Fijate y escribilo de nuevo." if b > 0 else f"{S(a)} es más que {S(todo)}. Fijate y escribilo de nuevo.")
            mio, neg_ = (a, b) if suyo else (b, a)
            q = de(m, "q")
            return {"que": "varios", "lista": [{"que": "movimiento", "contacto": "", "tipo": "gasto", "monto": neg_, "detalle": q, **_fecha(m)}, {"que": "movimiento", "contacto": "", "tipo": "retiro", "monto": mio, "detalle": "Para mí, en " + q, **_fecha(m)}]}
    if m := re.fullmatch(rf"(?:di|dimos|deje|entregue) (?P<q>(?:\d{{1,3}}|{'|'.join(N.CANT)}) [^\d$,]{{2,40}}?) (?:de|como) (?:muestra|regalo|cortesia)(?: gratis)?", p):
        return f"regalé {de(m, 'q')}"
    return None
