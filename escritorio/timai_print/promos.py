"""Precio por cantidad: «los alfajores van 3 por 250», «2x1 en budines». Queda guardado en el producto y se usa solo al vender. Sin IA."""

import re

from . import negocio as N

_K = rf"(?:\d{{1,2}}|{'|'.join(N.CANT)})"
_TRATO = rf"(?P<lleva>{_K}) ?(?:por|x) ?{N._N.format('v')}"
_ART = r"(?:el |la |los |las |de |en )*"
_QUE = r"(?P<que>[^\d$,]{2,60}?)"
_PROMO = r"(?:promo(?:cion)?|oferta)"
_PONER = [re.compile(x) for x in (
    rf"(?:(?:pone|poneme|pones?|puse|deja|dejame|deje|hace|haceme|hice|arma|armame|arme|agrega|nueva|hay|tengo|quiero) )?(?:una |la )?{_PROMO}(?: de| en)?:? (?P<lleva>{_K}) (?!(?:por|x) ){_QUE} (?:por|x|a) {N._N.format('v')}",
    rf"(?:(?:pone|poneme|pones?|puse|deja|dejame|deje|hace|haceme|hice|arma|armame|arme|agrega|nueva|hay|tengo|quiero) )?(?:una |la )?{_PROMO}(?: de| en)?:? {_ART}{_QUE}:?,? (?:a |en )?{_TRATO}",
    rf"(?:(?:pone|poneme|puse|deja|dejame|deje|hace|haceme|hice|vendo|vendemos|dejo) )?{_ART}{_QUE} (?:(?:ahora|hoy|desde hoy) )?(?:estan?|van?|salen?|valen?|cuestan?|quedan?|los vendo|las vendo|los dejo|las dejo|en {_PROMO}|de {_PROMO})(?: ahora| hoy)?(?: (?:en|de) {_PROMO})?:? (?:a |en )?{_TRATO}",
    rf"(?:pone|poneme|puse|deja|dejame|deje|hace|haceme|hice|vendo|vendemos|dejo) {_ART}{_QUE} (?:a |en )?{_TRATO}",
    rf"(?:(?:pone|poneme|puse|hace|haceme|hice|hay|arma|armame) )?(?:un |el )?{_TRATO} (?:en|para|de) {_ART}{_QUE}",
    rf"(?P<lleva>{_K}) {_QUE} (?:ahora )?(?:salen|valen|cuestan|van a|estan a|los dejo a|las dejo a) {N._N.format('v')}")]
_SACAR = re.compile(rf"(?:ya )?(?:saca|sacar|sacame|saque|borra|borrar|borrame|quita|quitar|quitame|elimina|termina|terminar|termino|se termino|se acabo|no va mas|cancela|corta) (?:la |el |los |las )?(?:{_PROMO}|\d ?x ?\d+)(?: \d ?(?:x|por) ?\d+)? {_ART}{_QUE}")
_CUALES = re.compile(rf"(?:que|cuales?|mis|las|mostrame (?:las|mis)|ver (?:las|mis)) (?:son (?:las |mis )?)?(?:promos|promociones|ofertas)(?: (?:tengo|hay|tenemos|puse|estan)(?: puestas| activas)?)?")
# «vendí 10 alfajores a 3 por 250»: solo en esta venta.
_VENTA = re.compile(rf"(?P<a>.*\bvend(?:i|imos) (?:al? [^\d$,]{{2,40}}? )?)(?P<n>\d{{1,4}}|{'|'.join(N.CANT)}) (?P<q>[^\d$,]{{2,40}}?),? (?:(?:a|en|con) )?(?:(?:la |el )?(?:{_PROMO} )?(?:de )?)?{_TRATO}(?P<z>(?:,? .*)?)")
_VENDI_PROMO = re.compile(rf"(?P<a>.*\bvend(?:i|imos) (?:al? [^\d$,]{{2,40}}? )?)(?P<n>\d{{1,3}}|{'|'.join(N.CANT)}) (?:promos?|promociones|ofertas?) (?:de )?(?P<q>[^\d$,]{{2,40}}?)(?P<z>(?: a [^\d$,]{{2,40}}|,? fiad[oa]s?|,? en efectivo|,? con tarjeta|,? por transferencia)?)")


def _cuantos(t):
    return N.CANT.get(t) or int(t)


def _pack(m, precio):
    """(cuántas lleva, cuánto sale todo) en centésimos. «2x1» es pagar una: el segundo número es más chico que el primero."""
    n, v = _cuantos(m["lleva"]), N._valor(m)
    return n, (int(v) * precio if v < n and v == int(v) else round(v * 100))


def tiene(p):
    return bool(p and p["promo_n"] and p["promo_precio"] and not p["unidad"])


def vale(p, n):
    """Lo que salen n de ese producto, en centésimos (sin redondear), con la promo si llega."""
    if not tiene(p) or n < p["promo_n"]:
        return p["precio"] * n
    k = int(n // p["promo_n"])
    return k * p["promo_precio"] + p["precio"] * (n - k * p["promo_n"])


def usa(p, n):
    return tiene(p) and n >= p["promo_n"]


def dicha(p, neg):
    if not tiene(p):
        return ""
    paga = p["promo_precio"] / p["precio"] if p["precio"] else 0
    return f"{p['promo_n']}x{int(paga)}" if paga and paga == int(paga) else f"{p['promo_n']} por {neg.plata(p['promo_precio'])}"


def filas(p, n, neg):
    """Los renglones de un presupuesto: las promos enteras y lo que queda suelto."""
    if not usa(p, n):
        return [{"que": p["nombre"], "n": n, "precio": p["precio"]}]
    k = int(n // p["promo_n"])
    resto = round(n - k * p["promo_n"], 3)
    return [{"que": f"{p['nombre']} ({dicha(p, neg)})", "n": k, "precio": p["promo_precio"]}] + ([{"que": p["nombre"], "n": resto, "precio": p["precio"]}] if resto else [])


def leer(texto, precio):
    """Lo que se escribe en la ficha del producto: «3 por 250» o «2x1». Vacío es sin promo."""
    t = N.llano(str(texto or "")).strip(" .")
    if not t:
        return 0, 0
    m = re.fullmatch(_TRATO, t)
    if not m:
        raise N.ErrorNegocio("Escribí la promo así: «3 por 250» o «2x1».")
    n, v = _pack(m, precio)
    if mal := _mal(n, v, precio):
        raise N.ErrorNegocio(mal)
    return n, v


def _mal(n, v, precio, S=None):
    if not precio:
        return "Primero poné cuánto sale uno solo, y después la promo."
    if n < 2 or v <= 0:
        return "La promo tiene que ser de dos o más. Por ejemplo: «3 por 250»."
    if v >= precio * n:
        return f"Eso no es una promo: {n} sueltos salen {(S or N.plata)(precio * n)}."
    return ""


def entender(p, o, neg, pregunta):
    if _CUALES.fullmatch(p):
        return {"que": "promos"}
    if pregunta or not re.search(rf"\d|\b(?:{'|'.join(N.CANT)}|{_PROMO}s?|promociones)\b", p):
        return None
    if m := _VENTA.fullmatch(p):
        prod, por = neg.producto(m["q"])
        n = _cuantos(m["n"])
        lista = prod["precio"] * por if prod else 0
        if N._valor(m) < _cuantos(m["lleva"]) and not lista:   # «2x1» de algo sin precio
            return {"que": "falta", "texto": "¿Cuánto sale uno solo? Con eso saco la cuenta de la promo. O decime por cuánta plata fue."}
        lleva, v = _pack(m, lista)
        if lleva < 2:
            return None
        k, resto = divmod(n, lleva)
        if not k or resto and not lista:
            return {"que": "falta", "texto": f"¿Por cuánta plata fue en total? Con la promo de {lleva} no me da justo para {n}."}
        r = N.entender(f"{o[:m.end('q')]} por {N.corto((k * v + resto * lista) / 100)}{o[m.start('z'):]}", neg)
        if r and r["que"] == "movimiento":
            r["promo"] = f"{lleva} por {neg.plata(v)}"
        return r
    if (m := _VENDI_PROMO.fullmatch(p)) and not neg.producto(f"promo de {m['q']}")[0]:
        prod, por = neg.producto(m["q"])
        if tiene(prod) and por == 1:
            return N.entender(f"{o[:m.end('a')]}{_cuantos(m['n']) * prod['promo_n']} {o[m.start('q'):]}", neg)
        if prod:
            return {"que": "falta", "texto": f"«{prod['nombre']}» no tiene promo puesta. Decime cuál es: «{prod['nombre'].lower()} van 3 por 250»."}
        return None
    if m := _SACAR.fullmatch(p):
        prod, por = neg.producto(m["que"])
        return None if not prod else {"que": "poner_promo", "producto": prod["id"], "n": 0, "precio": 0} if tiene(prod) else {"que": "falta", "texto": f"«{prod['nombre']}» no tiene ninguna promo puesta."}
    for forma in _PONER:
        if (m := forma.fullmatch(p)) and (l := neg.producto(m["que"]))[0] and l[1] == 1:
            prod = l[0]
            if prod["unidad"]:
                return {"que": "falta", "texto": f"«{prod['nombre']}» se vende por medida, y las promos son para lo que se vende de a uno."}
            n, v = _pack(m, prod["precio"])
            if n == 1:
                return None
            if mal := _mal(n, v, prod["precio"], neg.plata):
                return {"que": "falta", "texto": mal if prod["precio"] else f"Primero decime cuánto sale uno solo, por ejemplo: «{prod['nombre'].lower()} sale 100»."}
            return {"que": "poner_promo", "producto": prod["id"], "n": n, "precio": v}
    return None


def hacer(neg, d):
    S = neg.plata
    if d["que"] == "promos":
        l = [f"• {p['nombre']}: {ofertas.dicha(p, neg) if p['antes'] or ofertas.proxima(p) else dicha(p, neg)}" for p in neg.productos() if tiene(p) or p["antes"] or ofertas.proxima(p)]
        return {"texto": "Tus promos:\n" + "\n".join(l) if l else "No tenés promos puestas. Decime, por ejemplo: «los alfajores van 3 por 250» o «la torta a 700 hasta el viernes»."}
    neg.a._hacer("UPDATE neg_productos SET promo_n=?, promo_precio=? WHERE id=?", d["n"], d["precio"], d["producto"])
    neg._cambio()
    p = next(p for p in neg.productos() if p["id"] == d["producto"])
    if not d["n"]:
        return {"texto": f"Listo, saqué la promo de «{p['nombre']}». Vuelve a valer {S(p['precio'])}."}
    n, v = p["promo_n"], p["promo_precio"]
    t = f"Listo: «{p['nombre']}», {dicha(p, neg)}. Cuando vendas {n} o más, saco la cuenta con la promo."
    if p["costo"]:
        gana = v - p["costo"] * n
        t += f" Cada promo te deja {S(gana)}; sueltos te dejan {S((p['precio'] - p['costo']) * n)}." if gana > 0 else f" Ojo: hacer {n} te cuesta {S(p['costo'] * n)}, así que " + ("no te deja nada." if not gana else f"perdés {S(-gana)}.")
    return {"texto": t}


def al_cambiar_precio(neg, id):
    """La promo sigue, salvo que con el precio nuevo ya no convenga. Devuelve qué decir."""
    p = neg.a._uno("SELECT * FROM neg_productos WHERE id=?", id)
    if not tiene(p):
        return ""
    if p["promo_precio"] < p["precio"] * p["promo_n"]:
        return f" La promo sigue: {dicha(p, neg)}."
    neg.a._hacer("UPDATE neg_productos SET promo_n=0, promo_precio=0 WHERE id=?", id)
    return " Saqué la promo, porque con este precio ya no convenía."


from . import ofertas  # noqa: E402 — se usan entre ellas
