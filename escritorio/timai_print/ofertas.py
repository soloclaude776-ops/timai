"""Ofertas por unos días: «poné la torta a 700 hasta el viernes». El precio cambia ya y vuelve solo cuando termina. «La torta a 700 del viernes al domingo» queda programada. Sin IA.

En la base, «prox» es la programada: «desde/hasta/precio». Queda ahí mientras corre, para saber qué día arrancó."""

import re
from datetime import date, timedelta

from . import negocio as N
from . import promos

_V = N._N.format("v")
_ART = r"(?:el |la |los |las )?"
_Q = r"(?P<q>[^\d$,]{2,60}?)"
_YA = rf"(?:(?:solo |solamente |nada mas )?(?:por )?(?P<hoy>hoy)(?: solo| nada mas)?|(?:solo )?(?:por )?(?P<sem>esta semana|toda la semana)|(?:solo )?(?:por )?(?:el |este )(?P<finde>finde|fin de semana)|(?:solo )?(?:por|durante) (?P<n>\d{{1,2}}|{'|'.join(N.CANT)}) (?P<u>dias?|semanas?)|hasta (?P<h>{N._DIA_PAGO}|fin de mes|el finde|el fin de semana))"
_D = rf"(?:(?:el |este )?(?:proximo )?(?:{'|'.join(N._DIAS)})(?: que viene| proximo)?|(?:pasado )?manana|hoy|(?:el )?\d{{1,2}}(?: de (?:{'|'.join(N._MESES)}|septiembre))?|\d{{1,2}}/\d{{1,2}})"
_LUEGO = rf"(?:(?:desde|a partir de|de)(?:l | )(?P<de>{_D}),? (?:hasta|a)(?:l | )(?P<a>{_D}|fin de mes|(?:el )?(?:finde|fin de semana))|(?:(?:solo |solamente |nada mas )(?:por )?|para |por )?(?P<dia>{_D})(?: solo| nada mas)?|(?:solo )?(?:para |por )?(?:el )?(?P<pf>proximo finde|proximo fin de semana|finde que viene|fin de semana que viene))"
_FIN = _YA[:-1] + "|" + _LUEGO[3:]
_CLARO = re.compile(r"\b(?:pone|poneme|poner|puse|deja|dejame|quiero poner|baja|bajame|oferta|precio especial|solo|solamente|nada mas|hasta|desde|al|finde)\b")   # «torta a 700 mañana» puede ser cualquier cosa
_PONER = [re.compile(x) for x in (
    rf"(?:pone|poneme|poner|puse|deja|dejame|deje|quiero poner|vendo|baja|bajame|baje) (?:en oferta )?{_ART}{_Q} (?:en oferta )?(?:a|en|por) {_V},? {_FIN}",
    rf"(?:(?:pone|poneme|poner|hace|haceme|hice|arma|armame|puse|quiero) )?(?:una |la )?(?:oferta|precio especial)(?: de| en| para)?:? {_ART}{_Q} (?:a|en|por) {_V},? {_FIN}",
    rf"{_ART}{_Q} (?:(?:en oferta |esta |estan |sale |salen )?a|sale|salen) {_V},? {_FIN}",
    rf"(?P<antes>{_FIN.replace('?P<', '?P<z')}),? (?:pone |poneme )?{_ART}{_Q} (?:sale |salen |esta |estan )?a {_V}")]
_SACAR = re.compile(rf"(?:ya )?(?:saca|sacar|sacame|saque|borra|borrar|quita|quitar|quitame|termina|terminar|termino|se termino|se acabo|cancela|corta) (?:la |el )?(?:oferta|precio especial)(?: (?:de|del|en|a) {_ART}(?P<q>[^\d$,]{{2,60}}))?")


def _hasta(m):
    """El último día de la oferta. None si no se entiende; "" si todavía no empezaría."""
    g, hoy = (lambda k: m[k] if k in m.re.groupindex and m[k] else m["z" + k] if "z" + k in m.re.groupindex else None), date.today()
    domingo = hoy + timedelta(days=6 - hoy.weekday())
    if g("hoy"):
        return hoy.isoformat()
    if g("sem"):
        return domingo.isoformat()
    if g("finde"):
        return domingo.isoformat() if hoy.weekday() >= 4 else ""
    if g("de") or g("dia") or g("pf"):
        return ""
    if g("n"):
        n = (N.CANT.get(g("n")) or int(g("n"))) * (7 if g("u").startswith("sem") else 1)
        return (hoy + timedelta(days=int(n) - 1)).isoformat() if n >= 1 else None
    h = g("h") or ""
    if "fin de mes" in h:
        return (date(hoy.year + hoy.month // 12, hoy.month % 12 + 1, 1) - timedelta(days=1)).isoformat()
    if "fin" in h:
        return domingo.isoformat()
    return hoy.isoformat() if h == "hoy" else N.para_cuando("para " + h.removeprefix("para ")) or None


def _cuando(m):
    """(desde, hasta) de una que empieza otro día. None si las fechas no cierran."""
    g, hoy = (lambda k: m[k] if k in m.re.groupindex and m[k] else m["z" + k] if "z" + k in m.re.groupindex else None), date.today()
    dia = lambda t, base: base if t == "hoy" else date.fromisoformat(f) if (f := N.para_cuando("para " + (t if re.match(r"el |este |(?:pasado )?manana|\d+/", t) else "el " + t), base)) else None
    if g("finde") or g("pf"):
        sabado = hoy + timedelta(days=(5 - hoy.weekday()) % 7 + (7 if g("pf") and hoy.weekday() >= 5 else 0))
        return (sabado, sabado + timedelta(days=1))
    desde = dia(g("de") or g("dia"), hoy)
    if not desde or not g("de"):
        return desde and (desde, desde)
    a = g("a")
    hasta = (date(desde.year + desde.month // 12, desde.month % 12 + 1, 1) - timedelta(days=1)) if a == "fin de mes" else desde + timedelta(days=6 - desde.weekday()) if "fin" in a else hoy if a == "hoy" else dia(a, desde)
    return (desde, hasta) if hasta and desde <= hasta and (hasta - desde).days <= 92 else None


def proxima(p):
    """(desde, hasta, precio) de la que todavía no empezó, o None."""
    d, h, v = (p["prox"] or "//").split("/")
    return (d, h, int(v)) if d > date.today().isoformat() else None


def al_dia(neg):
    """Las que ya terminaron vuelven a su precio y las programadas arrancan su día. Dice si cambió algo."""
    hoy, cambio = date.today().isoformat(), False
    if neg.a._uno("SELECT 1 AS hay FROM neg_productos WHERE antes>0 AND hasta<?", hoy):
        neg.a._hacer("UPDATE neg_productos SET precio=antes, antes=0, hasta='' WHERE antes>0 AND hasta<?", hoy)
        cambio = True
    for p in neg.a._leer("SELECT * FROM neg_productos WHERE prox>'' AND substr(prox,1,10)<=?", hoy):
        _, h, v = p["prox"].split("/")
        lista = p["antes"] or p["precio"]
        if h < hoy or int(v) >= (lista or 0):   # la PC estuvo apagada esos días, o ahora sale menos que en la oferta
            neg.a._hacer("UPDATE neg_productos SET prox='' WHERE id=?", p["id"])
        elif not promos.tiene(p) and (p["precio"], p["hasta"]) != (int(v), h):
            neg.a._hacer("UPDATE neg_productos SET precio=?, antes=?, hasta=? WHERE id=?", int(v), lista, h, p["id"])
            cambio = True
    return cambio


def cortar(neg, id=None, volver=False):
    """Termina la oferta: con volver, al precio de antes; si no, queda el que tiene."""
    neg.a._hacer(f"UPDATE neg_productos SET {'precio=antes, ' if volver else ''}antes=0, hasta='' WHERE antes>0" + (" AND id=?" if id else ""), *([int(id)] if id else []))
    neg.a._hacer("UPDATE neg_productos SET prox='' WHERE prox>'' AND substr(prox,1,10)<=?" + (" AND id=?" if id else ""), date.today().isoformat(), *([int(id)] if id else []))   # si no, volvería a arrancar


def _dias(d, h):
    return N.dia_dicho(d) if d == h else f"desde {N.dia_dicho(d)} hasta {N.dia_dicho(h)}"


def dicha(p, neg):
    luego = f"{_dias(x[0], x[1])} a {neg.plata(x[2])}" if (x := proxima(p)) else ""
    return luego if not p["antes"] else (luego and f"{luego}; ahora, ") + f"{neg.plata(p['precio'])} hasta {'hoy' if p['hasta'] == date.today().isoformat() else N.dia_dicho(p['hasta'])}, después vuelve a {neg.plata(p['antes'])}"


def entender(p, o, neg, pregunta):
    falta = lambda t: {"que": "falta", "texto": t}
    if pregunta:
        return None
    if m := _SACAR.fullmatch(p):
        en = [x for x in neg.productos() if x["antes"] or proxima(x)]
        prod = neg.producto(o[m.start("q"):m.end("q")])[0] if m["q"] else en[0] if len(en) == 1 else None
        if prod and (prod["antes"] or proxima(prod)):
            return {"que": "oferta", "producto": prod["id"], "fin": True}
        if not en and not m["q"]:
            return falta("No tenés ninguna oferta puesta.")
        return falta("¿Cuál? Tenés en oferta: " + ", ".join(x["nombre"] for x in en) + ".") if len(en) > 1 and not m["q"] else None
    if not re.search(r"\d", p) or re.search(r"\b(?:vendi|vendimos|cobre|gaste|compre|debe|pedido|encargo|turno)\b", p):
        return None
    for forma in _PONER:
        if not (m := forma.fullmatch(p)):
            continue
        prod, por = neg.producto(o[m.start("q"):m.end("q")])
        if not prod or por != 1:
            continue
        fin, v, S, desde = _hasta(m), round(N._valor(m) * 100), neg.plata, ""
        if fin is None:
            return None
        nombre = prod["nombre"].lower()
        if not fin:
            if not _CLARO.search(p):
                return None
            if not (dias := _cuando(m)):
                return falta(f"No me cierran esos días. Escribilo así: «{nombre} a {N.corto(v / 100)} desde el viernes hasta el domingo».")
            desde, fin = (x.isoformat() for x in dias)
            if desde <= date.today().isoformat():
                desde = ""
        lista = prod["antes"] or prod["precio"]
        if not lista:
            return falta(f"Primero decime cuánto sale siempre: «{nombre} sale 500».")
        if promos.tiene(prod):
            return falta(f"«{prod['nombre']}» ya tiene una promo ({promos.dicha(prod, neg)}). Para no mezclar, primero escribí «sacá la promo de {nombre}».")
        if not 0 < v < lista:
            return falta(f"Eso no es una oferta: «{prod['nombre']}» siempre sale {S(lista)}. Para cambiarle el precio, escribí «{nombre} sale {N.corto(v / 100)}».")
        return {"que": "oferta", "producto": prod["id"], "precio": v, "hasta": fin, "desde": desde}
    return None


def hacer(neg, d):
    S = neg.plata
    if d.get("desde"):
        neg.a._hacer("UPDATE neg_productos SET prox=? WHERE id=?", f"{d['desde']}/{d['hasta']}/{d['precio']}", d["producto"])
        neg._cambio()
        p = next(p for p in neg.productos() if p["id"] == d["producto"])
        t = f"Listo, queda programada: «{p['nombre']}» va a salir {S(d['precio'])} {_dias(d['desde'], d['hasta'])}{'' if d['desde'] == d['hasta'] else ' incluido'}. El precio cambia y vuelve solo."
        if (p["costo"] or 0) > d["precio"]:
            t += f" Ojo: te cuesta {S(p['costo'])}, así que perdés {S(p['costo'] - d['precio'])} en cada venta."
        return {"texto": t + f" Para anunciarla ya, escribí «haceme un post de {p['nombre'].lower()}»."}
    if d.get("fin") and (p := next(p for p in neg.productos() if p["id"] == d["producto"])) and not p["antes"]:
        neg.a._hacer("UPDATE neg_productos SET prox='' WHERE id=?", p["id"])
        neg._cambio()
        return {"texto": f"Listo, saqué la oferta programada de «{p['nombre']}». Sigue a {S(p['precio'])}."}
    if d.get("fin"):
        cortar(neg, d["producto"], volver=True)
        neg._cambio()
        p = next(p for p in neg.productos() if p["id"] == d["producto"])
        return {"texto": f"Listo, terminé la oferta. «{p['nombre']}» vuelve a valer {S(p['precio'])}." + (f" Sigue programada la otra: {dicha(p, neg)}." if proxima(p) else "")}
    neg.a._hacer("UPDATE neg_productos SET prox='' WHERE id=? AND substr(prox,1,10)<=?", d["producto"], date.today().isoformat())
    neg.a._hacer("UPDATE neg_productos SET antes=CASE WHEN antes>0 THEN antes ELSE precio END, precio=?, hasta=? WHERE id=?", d["precio"], d["hasta"], d["producto"])
    neg._cambio()
    p = next(p for p in neg.productos() if p["id"] == d["producto"])
    t = f"Listo: «{p['nombre']}» sale {S(p['precio'])} {'solo por hoy' if p['hasta'] == date.today().isoformat() else 'hasta ' + N.dia_dicho(p['hasta']) + ' incluido'}. Después vuelve a {S(p['antes'])}."
    if p["costo"]:
        gana = p["precio"] - p["costo"]
        t += f" Te deja {S(gana)} cada venta." if gana > 0 else f" Ojo: te cuesta {S(p['costo'])}, así que " + (f"perdés {S(-gana)} en cada venta." if gana else "no te deja nada.")
    return {"texto": t + f" Para mostrarla, escribí «haceme un post de {p['nombre'].lower()}»."}
