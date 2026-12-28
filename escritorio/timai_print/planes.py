"""Las preguntas que miran para adelante: cuánto vender para ganar algo, si alcanza la plata, a cuánto poner un precio.

Todo sale de lo anotado (precios, costos, recetas, gastos de todos los meses) y sin IA: son cuentas, y ahí la IA se equivoca.
"""

import json
import math
import re
from datetime import timedelta

from . import negocio as N

_CUANTO = r"(?:a cuanto|que precio|a que precio)"
_MONTO = N._N.format("v")
_CADA = r"(?:cada |el |la |los |las |un |una |mis? )?"


def _arriba(centesimos):
    """A pesos enteros, para arriba: con unos centésimos menos no se llega."""
    return math.ceil(centesimos / 100) * 100


def _redondo(centesimos):
    """Lo que es aproximado, de a 100 pesos y para arriba."""
    return math.ceil(centesimos / 10000) * 10000 if centesimos >= 100000 else _arriba(centesimos)


def _una(texto, por=1):
    """«cada una» o «cada uno», según cómo se llama."""
    return "docena" if por == 12 else "una" if re.sub(r"s$", "", N.llano(texto).split()[0]).endswith("a") else "uno"


def _deja(neg, prod, por=1):
    """(lo que queda de cada una, None) o (0, por qué no se puede saber)."""
    if not prod["costo"] or not prod["precio"] or prod["precio"] <= prod["costo"]:
        return 0, {"que": "dice", "texto": neg._deja(prod)}
    return (prod["precio"] - prod["costo"]) * por, None


def _margen(neg):
    """De cada peso vendido, cuánto queda después del costo (0 a 1). Con lo vendido en tres meses o, si no hay, con la lista."""
    hoy = N.date.today()
    f = neg.a._uno(f"""SELECT COALESCE(SUM({N.NETO}),0) AS v, COALESCE(SUM(p.costo * m.unidades),0) AS c FROM neg_movimientos m JOIN neg_productos p ON p.id=m.producto_id
        WHERE m.tipo IN ('venta','devolucion') AND p.costo>0 AND m.unidades<>0 AND m.fecha>=?""", (hoy - timedelta(days=90)).isoformat())
    if f["v"] > 0:
        return (f["v"] - f["c"]) / f["v"], "lo que vendiste en estos tres meses"
    l = [p for p in neg.productos() if p["precio"] and p["costo"]]
    return (sum((p["precio"] - p["costo"]) / p["precio"] for p in l) / len(l), "tu lista de precios") if l else (0, "")


def _para_ganar(neg, quiere, fijos, S):
    """Cuánto hay que vender, en plata, para que queden `quiere` centésimos."""
    m, de = _margen(neg)
    if not de:
        return "Para hacer esa cuenta necesito saber cuánto te cuesta lo que vendés. Decime, por ejemplo: «la torta me cuesta 420»."
    if m <= 0:
        return f"Según {de}, hoy no te queda nada de cada venta: los costos se comen el precio. Primero hay que subir precios o bajar costos."
    t = f"Tenés que vender unos {S(_redondo(quiere / m))} para que te queden {S(quiere)}: según {de}, de cada $100 te quedan ${round(m * 100)}." if quiere else ""
    if fijos:
        t += ("\n" if t else "") + f"Para cubrir {'también ' if quiere else ''}tus gastos de todos los meses ({S(fijos)}), son unos {S(_redondo((quiere + fijos) / m))} por mes."
    return t


def _mes(neg, S):
    """¿Llego a fin de mes? Lo que entró y salió, lo que falta pagar y lo que falta entrar."""
    hoy = N.date.today()
    d, fin = hoy.replace(day=1), (hoy.replace(day=1) + timedelta(days=31)).replace(day=1) - timedelta(days=1)
    r, fijos = neg.totales(d.isoformat(), hoy.isoformat()), neg.fijos()
    if not r["cuantos"] and not fijos:
        return "Este mes todavía no hay nada anotado. Anotá lo que vendés y lo que gastás, y te digo cómo venís."
    falta, hay = sum(f["monto"] for f in fijos if not f["pagado"] and not f["espera"]), r["entro"] - r["salio"]
    deben = sum(c["me_debe"] for c in neg.contactos() if c["me_debe"] > 0)
    t = f"Este mes entraron {S(r['entro'])} y salieron {S(r['salio'])}." if r["entro"] or r["salio"] else "Este mes todavía no entró ni salió plata."
    if not fijos:
        t += (f" Vas {S(hay)} arriba." if hay > 0 else f" Vas {S(-hay)} abajo." if hay < 0 else "") + " Si me decís lo que pagás todos los meses («el alquiler son 12000 por mes»), lo tengo en cuenta."
    else:
        t += f" Te falta pagar {S(falta)} de lo de todos los meses." if falta else " Lo de todos los meses ya está pago."
        sobra, quedan = hay - falta, (fin - hoy).days + 1
        t += (f"\nTe alcanza, y te quedan {S(sobra)}." if sobra > 0 else "\nTe alcanza justo." if not sobra else
              f"\nTe faltan {S(-sobra)}" + (f": son {S(_arriba(-sobra / quedan))} por día hasta fin de mes." if quedan > 1 else " y es el último día del mes."))
        if sobra < 0 < deben:
            t += f" Te deben {S(deben)}: " + ("cobrando eso, llegás." if deben >= -sobra else "cobrando eso, te acercás.")
    return t


def _rinde(neg, prod, insumo):
    """(cuánto lleva cada una, en la medida más chica, la medida) de ese insumo en ese producto."""
    r = json.loads(prod["receta"]) if prod["receta"] else None
    x = next((x for x in r["partes"] if x[0] == insumo["id"]), None) if r else None
    return (x[1] * N.UNIDADES[x[2]][1] / r["salen"], "u" if x[2] == "docena" else x[2]) if x else None


def entender(p, o, neg):
    """Lo que hay que contestar, o None."""
    p, S = re.sub(r"\s+", " ", re.sub(r"[¿?]", " ", p)).strip(" ,."), neg.plata
    dice = lambda t, **mas: {"que": "dice", "texto": t, **mas}
    fijos = lambda: sum(f["monto"] for f in neg.fijos())
    cual = lambda t: neg.producto(re.sub(r"^(?:el|la|los|las|un|una|mis?|cada) ", "", t))
    n_de = lambda t: float(N.CANT.get(t) or N.numero(t))
    ganar = r"(?:ganar|que me queden?|sacar|llegar a ganar|hacer)"
    # ---- cuántas hay que vender
    if m := re.fullmatch(rf"cuant[oa]s? (?P<que>[^\d$,]{{2,50}}?) (?:tengo que|tendria que|debo|necesito|hay que|hace falta) vender(?: (?:por mes|este mes|al mes))? (?:para|si quiero) (?:{ganar} {_MONTO}|(?P<f>(?:cubrir|pagar) (?:los |mis |todos los )?(?:gastos(?: fijos| de todos los meses| del mes)?|alquiler)|no perder(?: plata)?|empatar))(?: (?:por mes|este mes|al mes|limpios?))?", p):
        prod, por = cual(m["que"])
        if prod:
            g, no = _deja(neg, prod, por)
            if no:
                return no
            nombre = m["que"] if m["que"].endswith("s") else f"de «{prod['nombre']}»"
            f, quiere = fijos(), 0 if m["f"] else round(N._valor(m) * 100)
            if not quiere and not f:
                return dice("Todavía no anotaste lo que pagás todos los meses. Decime, por ejemplo: «el alquiler son 12000 por mes».")
            cuantas = lambda v: f"{math.ceil(v / g)} {nombre}"
            t = f"Tenés que vender {cuantas(quiere)}: cada {_una(m['que'], por)} te deja {S(g)}." if quiere else f"Tenés que vender {cuantas(f)} por mes para cubrir {S(f)}: cada {_una(m['que'], por)} te deja {S(g)}."
            return dice(t + (f"\nPara cubrir también tus gastos de todos los meses ({S(f)}), son {math.ceil((quiere + f) / g)}." if quiere and f else ""))
    if m := re.fullmatch(rf"cuanto (?:(?:tengo|tendria|hay) que|debo|necesito|me falta) (?:vender|facturar) (?:(?:por mes|este mes|al mes) )?(?:para|si quiero) (?:{ganar} {_MONTO}|(?P<f>(?:cubrir|pagar) (?:los |mis |todos los )?gastos(?: fijos| de todos los meses| del mes)?|no perder(?: plata)?|empatar))(?: (?:por mes|este mes|al mes|limpios?))?", p) or re.fullmatch(rf"quiero (?:ganar|que me queden) {_MONTO}(?P<f>)(?: (?:por mes|este mes|al mes|limpios?))?", p):
        f = fijos()
        if m["f"] and not f:
            return dice("Todavía no anotaste lo que pagás todos los meses. Decime, por ejemplo: «el alquiler son 12000 por mes».")
        return dice(_para_ganar(neg, 0 if m["f"] else round(N._valor(m) * 100), f, S))
    if re.fullmatch(r"cuanto (?:tengo que|tendria que|debo|necesito|hay que) vender (?:por dia|cada dia|hoy)(?: para (?:llegar(?: a la meta)?|cubrir los gastos))?", p):
        if neg.meta and "gastos" not in p:
            return {"que": "ver_meta"}
        f = fijos()
        m, _ = _margen(neg)
        return dice(f"Para cubrir tus gastos de todos los meses ({S(f)}), unos {S(_arriba(f / m / 30))} por día." if f and m > 0 else "Poné una meta y te digo cuánto es por día: «mi meta es vender 50000».")
    # ---- la plata del mes
    if re.fullmatch(r"(?:(?:vos )?(?:decis|crees) que )?(?:llego|llegamos|voy a llegar|vamos a llegar|me alcanza(?: la plata)?(?: para llegar)?|nos alcanza(?: para llegar)?|como llego)(?: bien)? a (?:fin|final) de mes|(?:cuanto me falta para |me alcanza (?:la plata )?para |llego a )(?:cubrir|pagar)(?: todos)? (?:los |mis )?(?:gastos(?: fijos| de todos los meses| del mes)?|cuentas)|me alcanza la plata(?: este mes)?", p):
        return dice(_mes(neg, S))
    # ---- lo que rinde lo que hay
    if m := (re.fullmatch(rf"(?:(?:con|tengo) (?P<n>\d+(?:[.,]\d+)?|{'|'.join(N.CANT)}) (?P<x>[^\d$,]{{2,60}}?),? )(?:para )?cuant[oa]s? (?P<que>[^\d$,]{{2,50}}?) (?:puedo hacer|me salen|salen|hago|rinde|alcanza)", p)
              or re.fullmatch(rf"(?:para )?cuant[oa]s? (?P<que>[^\d$,]{{2,50}}?) (?:puedo hacer|me salen|salen|hago) con (?P<n>\d+(?:[.,]\d+)?|{'|'.join(N.CANT)}) (?P<x>[^\d$,]{{2,60}})", p)):
        prod, por = cual(m["que"])
        c = N.comprado(n_de(m["n"]), m["x"], neg) if prod else None
        if c and (r := _rinde(neg, prod, c[0])):
            hace = math.floor(c[1] / r[0] / por + 1e-9)
            return dice(f"Te alcanza para {hace} {m['que']}: cada {_una(m['que'], por)} lleva {N._medida(r[0] * por / N.UNIDADES[r[1]][1], r[1])} de {c[0]['nombre'].lower()}." if hace else f"No te alcanza ni para {_una(m['que'], por)}: lleva {N._medida(r[0] * por / N.UNIDADES[r[1]][1], r[1])} de {c[0]['nombre'].lower()}.")
    if m := re.fullmatch(rf"(?:me |nos )?alcanzan? (?:el |la |los |las )?(?P<x>[^\d$,]{{2,60}}?) (?:que tengo )?para (?:hacer )?(?P<n>\d+|{'|'.join(N.CANT)}) (?P<que>[^\d$,]{{2,50}})", p):
        (prod, por), x = cual(m["que"]), neg.insumo(m["x"])
        if prod and not prod["receta"]:
            return {"que": "que_lleva", "producto": prod["id"], "cuantas": n_de(m["n"]) * por, "dicho": True}
        if prod and x and (r := _rinde(neg, prod, x)):
            n = n_de(m["n"])
            return dice(f"Para {N.corto(n)} {m['que']} necesitás {N._medida(n * por * r[0] / N.UNIDADES[r[1]][1], r[1])} de {x['nombre'].lower()}. Cuánto te queda no lo llevo: fijate y comparalo.")
    if m := re.fullmatch(rf"que (?:me |nos )?(?:falta|hace falta) para (?:hacer )?(?P<n>\d+|{'|'.join(N.CANT)}) (?P<que>[^\d$,]{{2,50}})", p):
        prod, por = cual(m["que"])
        if prod:
            return {"que": "que_lleva", "producto": prod["id"], "cuantas": n_de(m["n"]) * por, "dicho": True}
    if m := re.fullmatch(r"(?:para )?cuant[oa]s? (?P<que>[^\d$,]{2,50}?) (?:puedo|podemos) hacer(?: con lo que (?:tengo|hay))?", p):
        prod, por = cual(m["que"])
        if prod and prod["receta"] and (partes := json.loads(prod["receta"])["partes"]):
            x = next((x["nombre"].lower() for x in neg.insumos() if x["id"] == partes[0][0]), "harina")
            return dice(f"Decime cuánto tenés y te digo para cuánto alcanza: «¿cuánt{'os' if _una(m['que']) == 'uno' else 'as'} {m['que']} puedo hacer con 3 kilos de {x}?».")
        if prod:
            return {"que": "que_lleva", "producto": prod["id"], "cuantas": float(por), "dicho": False}
    if m := re.fullmatch(rf"cuanto (?:me |nos )?(?:queda|quedo|va quedando) (?:limpio|en limpio|de ganancia|libre)(?: {N._PERIODO})?", p):
        return {"que": "resumen", "periodo": N._periodo_dicho(m["per"])}
    # ---- probar un precio
    if m := re.fullmatch(rf"si (?:subo|bajo|pongo|vendo|cobro|dejo) (?P<que>[^\d$,]{{2,50}}?) (?:a|en) {_MONTO},? (?:cuanto|que) (?:gano|me queda|me deja|ganaria|me quedaria|me dejaria)(?: (?:con )?cada una?| por cada una?)?", p):
        prod, por = cual(m["que"])
        if prod and prod["costo"]:
            v = round(N._valor(m) * 100 / por)
            g, antes = v - prod["costo"], prod["precio"] - prod["costo"]
            t = f"A {S(v)} te deja {S(g)} cada {_una(prod['nombre'])}" if g > 0 else f"A {S(v)} no te deja nada: te cuesta {S(prod['costo'])}" if not g else f"A {S(v)} perdés {S(-g)} en cada {_una(prod['nombre'])}: te cuesta {S(prod['costo'])}"
            return dice(t + (f". Hoy, a {S(prod['precio'])}, te deja {S(antes)}." if prod["precio"] and antes > 0 and v != prod["precio"] else "."))
        if prod:
            return dice(neg._deja(prod))
    if m := re.fullmatch(rf"si (?:vendo|hago|vendiera) (?P<n>\d{{1,6}}|{'|'.join(N.CANT)}) (?P<que>[^\d$,]{{2,50}}?),? (?:cuanto|que) (?:gano|me queda|me deja|me quedan|ganaria|me quedaria|saco)", p):
        prod, por = cual(m["que"])
        if prod:
            g, no = _deja(neg, prod, por)
            n = n_de(m["n"])
            return no or dice(f"Vendés {S(round(n * por * prod['precio']))} y te quedan {S(round(n * g))} después del costo.")
    if m := re.fullmatch(rf"{_CUANTO} (?:tengo que |tendria que |deberia |debo |puedo |conviene |le )?(?:vender|cobrar|poner|vendo|cobro|pongo)(?:le)? {_CADA}(?P<que>[^\d$,]{{2,50}}?) (?:para|si quiero) (?:ganar|sacar|que me queden?|ganarle|sacarle)(?: el| un)? (?:(?P<p>\d{{1,3}}) ?%|{_MONTO})(?: (?:con )?(?:cada|por) un[oa])?", p):
        prod, _ = cual(m["que"])
        if prod and not prod["costo"]:
            return dice(neg._deja(prod))
        if prod:
            c = prod["costo"]
            if not m["p"]:
                return dice(f"A {S(_arriba(c + round(N._valor(m) * 100)))}: te cuesta {S(c)}.")
            k = int(m["p"])
            t = f"Te cuesta {S(c)}. Sumándole el {k}% a eso, son {S(_arriba(c * (100 + k) / 100))}."
            return dice(t + (f" Si querés que el {k}% del precio sea ganancia, son {S(_arriba(c * 100 / (100 - k)))}." if 0 < k < 95 else ""))
    if m := re.fullmatch(rf"(?:que |cual )?(?:me )?(?:conviene(?: mas)?|deja mas|rinde mas)(?: plata)?,? (?:hacer |vender )?{_CADA}(?P<a>[^\d$,]{{2,50}}?) o {_CADA}(?P<b>[^\d$,]{{2,50}})", p):
        a, b = cual(m["a"])[0], cual(m["b"])[0]
        if bool(a) != bool(b):
            return dice(f"«{m['b' if a else 'a']}» no está en Productos. Agregalo con su precio y lo que te cuesta, y los comparo.")
        if a and b and a["id"] != b["id"]:
            for x in (a, b):
                if _deja(neg, x)[1]:
                    return dice(neg._deja(x))
            g = lambda x: x["precio"] - x["costo"]
            parte = lambda x: g(x) / x["precio"]
            t = "\n".join(f"• {x['nombre']}: te deja {S(g(x))} cada {_una(x['nombre'])}, el {round(parte(x) * 100)}% del precio." for x in (a, b))
            mas, rinde = max((a, b), key=g), max((a, b), key=parte)
            return dice(t + (f"\n{mas['nombre']} te deja más." if mas is rinde else f"\nPor unidad te deja más {mas['nombre']}. Por cada peso que vendés, {rinde['nombre']}.") + " No cuento cuánto tardás en hacer cada una, salvo que lo hayas puesto en «Qué lleva».")
    # ---- porcentajes y descuentos
    if m := re.fullmatch(rf"(?:(?:cuanto|que) (?:es|son|da|sale|queda|vale|seria)|precio de|cuanto) (?:el )?(?P<p>\d{{1,3}}) ?% de {_MONTO}", p):
        return dice(f"El {m['p']}% de {S(round(N._valor(m) * 100))} es {S(round(N._valor(m) * int(m['p'])))}.")
    if m := re.fullmatch(rf"(?:(?:cuanto|a cuanto|en cuanto) (?:es|sale|queda|vale|seria|quedaria|me queda|dejo)|precio de) {_CADA}(?P<que>.+?) (?:con|menos) (?:un |el )?(?P<p>\d{{1,2}}) ?%(?: (?:de )?(?:descuento|rebaja|off|menos))?", p):
        k, v = int(m["p"]), re.fullmatch(N._N.format("x"), m["que"])
        prod, por = (None, 1) if v else cual(m["que"])
        antes = round(N._valor(v, "x") * 100) if v else prod["precio"] * por if prod else 0
        if antes:
            queda = round(antes * (100 - k) / 100)
            mas = "" if not prod or not prod["costo"] else f" Te deja {S(queda - prod['costo'] * por)}." if queda > prod["costo"] * por else f" Ojo: te cuesta {S(prod['costo'] * por)}, así que no ganás nada."
            return dice(f"{S(antes)} menos el {k}% son {S(queda)}.{mas}")
    if m := re.fullmatch(rf"(?:hacele |haceme |le hice |le hago |hice |le doy |le di |poner(?:le)? |ponele )?(?:un )?(?:descuento|rebaja) (?:de |del )?(?:(?P<p>\d{{1,2}}) ?%|{_MONTO})(?: de descuento)? (?:a |para )(?P<c>[^\d$,]{{2,40}})|(?:hacele |le hice |le hago |le doy |le di |ponele )(?:un |el )?(?:(?P<p2>\d{{1,2}}) ?%|{N._N.format('w')}) (?:de )?(?:descuento|rebaja|menos) (?:a |para )(?P<c2>[^\d$,]{{2,40}})", p):
        k = "c" if m["c"] else "c2"
        c = neg.contacto(o.strip(" ¿?¡!.,")[m.start(k):m.end(k)]) or neg.contacto(m[k])
        if not c:
            return N._no_esta(m[k])
        if c["me_debe"] <= 0:
            return dice(f"{c['nombre']} no te debe nada. El descuento va con la venta: «le vendí a {c['nombre']} 1 torta con 10% de descuento».")
        pc = m["p"] or m["p2"]
        monto = round(c["me_debe"] * int(pc) / 100) if pc else round(N._valor(m, "v" if m["v"] else "w") * 100)
        if not 0 < monto <= c["me_debe"]:
            return dice(f"{c['nombre']} te debe {S(c['me_debe'])}: el descuento no puede ser más que eso.")
        return {"que": "movimiento", "tipo": "devolucion", "monto": monto, "contacto": c["nombre"], "detalle": "Descuento"}
    return None
