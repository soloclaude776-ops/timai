"""Ofertas por unos días: «poné la torta a 700 hasta el viernes». El precio cambia ya y vuelve solo cuando termina. Sin IA."""

import re
from datetime import date, timedelta

from . import negocio as N
from . import promos

_V = N._N.format("v")
_ART = r"(?:el |la |los |las )?"
_Q = r"(?P<q>[^\d$,]{2,60}?)"
_FIN = rf"(?:(?:solo |solamente |nada mas )?(?:por )?(?P<hoy>hoy)(?: solo| nada mas)?|(?:solo )?(?:por )?(?P<sem>esta semana|toda la semana)|(?:solo )?(?:por )?(?:el |este )(?P<finde>finde|fin de semana)|(?:solo )?(?:por|durante) (?P<n>\d{{1,2}}|{'|'.join(N.CANT)}) (?P<u>dias?|semanas?)|hasta (?P<h>{N._DIA_PAGO}|fin de mes|el finde|el fin de semana))"
_PONER = [re.compile(x) for x in (
    rf"(?:pone|poneme|poner|puse|deja|dejame|deje|quiero poner|vendo|baja|bajame|baje) (?:en oferta )?{_ART}{_Q} (?:en oferta )?(?:a|en|por) {_V},? {_FIN}",
    rf"(?:(?:pone|poneme|poner|hace|haceme|hice|arma|armame|puse|quiero) )?(?:una |la )?(?:oferta|precio especial)(?: de| en| para)?:? {_ART}{_Q} (?:a|en|por) {_V},? {_FIN}",
    rf"{_ART}{_Q} (?:en oferta |esta |estan |sale |salen )?a {_V},? {_FIN}",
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
    if g("n"):
        n = (N.CANT.get(g("n")) or int(g("n"))) * (7 if g("u").startswith("sem") else 1)
        return (hoy + timedelta(days=int(n) - 1)).isoformat() if n >= 1 else None
    h = g("h") or ""
    if "fin de mes" in h:
        return (date(hoy.year + hoy.month // 12, hoy.month % 12 + 1, 1) - timedelta(days=1)).isoformat()
    if "fin" in h:
        return domingo.isoformat()
    return hoy.isoformat() if h == "hoy" else N.para_cuando("para " + h.removeprefix("para ")) or None


def al_dia(neg):
    """Las que ya terminaron vuelven a su precio. Dice si cambió algo."""
    hoy = date.today().isoformat()
    if not neg.a._uno("SELECT 1 AS hay FROM neg_productos WHERE antes>0 AND hasta<?", hoy):
        return False
    neg.a._hacer("UPDATE neg_productos SET precio=antes, antes=0, hasta='' WHERE antes>0 AND hasta<?", hoy)
    return True


def cortar(neg, id=None, volver=False):
    """Termina la oferta: con volver, al precio de antes; si no, queda el que tiene."""
    neg.a._hacer(f"UPDATE neg_productos SET {'precio=antes, ' if volver else ''}antes=0, hasta='' WHERE antes>0" + (" AND id=?" if id else ""), *([int(id)] if id else []))


def dicha(p, neg):
    return f"{neg.plata(p['precio'])} hasta {'hoy' if p['hasta'] == date.today().isoformat() else N.dia_dicho(p['hasta'])}, después vuelve a {neg.plata(p['antes'])}"


def entender(p, o, neg, pregunta):
    falta = lambda t: {"que": "falta", "texto": t}
    if pregunta:
        return None
    if m := _SACAR.fullmatch(p):
        en = [x for x in neg.productos() if x["antes"]]
        prod = neg.producto(o[m.start("q"):m.end("q")])[0] if m["q"] else en[0] if len(en) == 1 else None
        if prod and prod["antes"]:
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
        fin, v, S = _hasta(m), round(N._valor(m) * 100), neg.plata
        if fin is None:
            return None
        nombre = prod["nombre"].lower()
        if not fin:
            return falta(f"Las ofertas arrancan en el momento. Escribímelo el sábado: «{nombre} a {N.corto(v / 100)} hasta el domingo».")
        lista = prod["antes"] or prod["precio"]
        if not lista:
            return falta(f"Primero decime cuánto sale siempre: «{nombre} sale 500».")
        if promos.tiene(prod):
            return falta(f"«{prod['nombre']}» ya tiene una promo ({promos.dicha(prod, neg)}). Para no mezclar, primero escribí «sacá la promo de {nombre}».")
        if not 0 < v < lista:
            return falta(f"Eso no es una oferta: «{prod['nombre']}» siempre sale {S(lista)}. Para cambiarle el precio, escribí «{nombre} sale {N.corto(v / 100)}».")
        return {"que": "oferta", "producto": prod["id"], "precio": v, "hasta": fin}
    return None


def hacer(neg, d):
    S = neg.plata
    if d.get("fin"):
        cortar(neg, d["producto"], volver=True)
        neg._cambio()
        p = next(p for p in neg.productos() if p["id"] == d["producto"])
        return {"texto": f"Listo, terminé la oferta. «{p['nombre']}» vuelve a valer {S(p['precio'])}."}
    neg.a._hacer("UPDATE neg_productos SET antes=CASE WHEN antes>0 THEN antes ELSE precio END, precio=?, hasta=? WHERE id=?", d["precio"], d["hasta"], d["producto"])
    neg._cambio()
    p = next(p for p in neg.productos() if p["id"] == d["producto"])
    t = f"Listo: «{p['nombre']}» sale {S(p['precio'])} {'solo por hoy' if p['hasta'] == date.today().isoformat() else 'hasta ' + N.dia_dicho(p['hasta']) + ' incluido'}. Después vuelve a {S(p['antes'])}."
    if p["costo"]:
        gana = p["precio"] - p["costo"]
        t += f" Te deja {S(gana)} cada venta." if gana > 0 else f" Ojo: te cuesta {S(p['costo'])}, así que " + (f"perdés {S(-gana)} en cada venta." if gana else "no te deja nada.")
    return {"texto": t + f" Para mostrarla, escribí «haceme un post de {p['nombre'].lower()}»."}
