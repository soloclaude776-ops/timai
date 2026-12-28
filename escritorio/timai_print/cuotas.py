"""Lo que comprás en cuotas: «compré un horno en 12 cuotas de 1500». Es un gasto de todos los meses que sabe cuántas van y termina solo. Sin IA."""

import re
from datetime import date, timedelta

from . import negocio as N

_PAGUE = re.compile(r",? (?:y )?(?:ya )?(?:pague|pagamos|di|dimos|deje) la primera(?: cuota)?(?=$|[\s,])")
_QUE_VIENE = re.compile(r",? (?:y )?(?:(?:la primera(?: cuota)?(?: es| vence| la pago)?|empiezo(?: a pagar(?:la|lo)?)?|empieza|arranco|arranca|desde|a partir de(?:l)?|(?:lo |la )?empiezo a pagar) )(?:en )?(?:el )?(?P<x>mes que viene|mes proximo|proximo mes)(?=$|[\s,])")
_VAN = re.compile(r",? (?:y )?(?:ya )?(?:(?:pague|pagamos|van|llevo|llevamos)(?: pagas| pagadas)? (?P<n>\d{1,2})(?: cuotas| pagas)?)$")
_N_CUOTA = r"(?:\d{1,2}|una|un|dos|tres|cuatro|cinco|seis)"
_ART = r"(?:de |del |por )?(?:el |la |los |las |mi |mis )?"


def comprar(o, m, sin, n, cada, desde, neg):
    """El pedido para una compra en cuotas mensuales, o None si no se puede seguir mes a mes."""
    if cada != "mes" or not 2 <= n <= 99:
        return None
    if x := _QUE_VIENE.search(N.llano(sin)):
        d = (date.today().replace(day=1) + timedelta(days=31)).replace(day=1)
        ultimo = ((d + timedelta(days=31)).replace(day=1) - timedelta(days=1)).day
        desde, sin = d.replace(day=min(date.today().day, ultimo)).isoformat(), N._limpiar(sin[:x.start()] + sin[x.end():])
    ya = van = 0
    if x := _PAGUE.search(N.llano(sin)):
        ya, sin = 1, N._limpiar(sin[:x.start()] + sin[x.end():])
    elif x := _VAN.search(N.llano(sin)):
        van, sin = int(x["n"]), N._limpiar(sin[:x.start()] + sin[x.end():])
    if m["v"] and not re.search(r"\d{3}", sin):
        sin = f"{sin} por {N.corto(n * N._valor(m))}"
    r = N._una(sin, neg)
    if not r or r["que"] != "movimiento" or r["tipo"] != "gasto" or not r["detalle"]:
        return None
    una = round(N._valor(m) * 100) if m["v"] else round(r["monto"] / n)
    cosa = " ".join(x for x in (N.corto(r["cantidad"]) if (r.get("cantidad") or 1) != 1 else "", r["detalle"]) if x)
    pide = {"que": "fijo", "nombre": f"Cuota de {cosa}", "monto": una / 100, "cuotas": n, "van": van, "ya": ya, "desde": desde, "dia": int(desde[8:]) if desde else date.today().day if ya else 0, **({"medio": r["medio"]} if r.get("medio") else {})}
    if van >= n:
        return {"que": "falta", "texto": f"Si son {n} cuotas y ya pagaste {van}, no queda nada por pagar."}
    if ya or van or desde:
        return pide
    S = neg.plata
    return {"que": "falta", "texto": f"Son {S(una * n)} en {n} cuotas de {S(una)}. ¿Cómo venís?", "opciones": [
        {"texto": "Ya pagué la primera", "frase": f"{o}, ya pagué la primera"}, {"texto": "Empiezo el mes que viene", "frase": f"{o}, la primera el mes que viene"}, {"texto": f"Pagué todo junto: {S(una * n)}", "frase": sin}]}


def van(f):
    return f"va{'n' if f['pagas'] != 1 else ''} {f['pagas']} de {f['cuotas']}"


def _quedan(f, S):
    k = f["cuotas"] - f["pagas"]
    return f"te queda{'n' if k != 1 else ''} {k} de {S(f['monto'])} ({S(k * f['monto'])})" if k > 1 else f"te queda una de {S(f['monto'])}"


def al_pagar(neg, detalle):
    """Lo que se agrega al anotar el pago: cuántas van."""
    dicho = set(neg._raiz(detalle or "").split())
    f = "cuota" in dicho and next((f for f in neg.fijos() if f["cuotas"] and set(neg._raiz(f["que"]).split()) <= dicho), None)
    if not f:
        return ""
    return " Era la última cuota: terminaste de pagar." if f["pagas"] >= f["cuotas"] else f" {van(f)[:1].upper() + van(f)[1:]}, {_quedan(f, neg.plata)}."


def entender(p, o, neg, pregunta):
    if re.fullmatch(r"(?:(?:que|cuales|cuantas) (?:son )?)?(?:(?:mis|las) )?cuotas(?: que)?(?: tengo| debo| pago| me (?:faltan|quedan))*(?: (?:por|para) pagar| pendientes)?|que (?:compre|tengo|debo) en cuotas|cuanto (?:debo|pago) (?:de|en) cuotas(?: por mes)?|mis compras en cuotas", p):
        l = [f for f in neg.fijos() if f["cuotas"] and f["pagas"] < f["cuotas"]]
        S = neg.plata
        return {"que": "dice", "texto": f"Pagás {S(sum(f['monto'] for f in l))} de cuotas por mes.\n" + "\n".join(f"• {f['que'].removeprefix('Cuota de ')[:1].upper() + f['que'].removeprefix('Cuota de ')[1:]}: {van(f)}, {_quedan(f, S)}." for f in l) if l else "No tenés compras en cuotas anotadas. Decime, por ejemplo: «compré un horno en 12 cuotas de 1500»."}
    if m := re.fullmatch(rf"cuant(?:o|as) (?:cuotas )?(?:me |nos )?(?:falta|queda|debo|van|llevo)n?(?: cuotas)?(?: (?:por |para )?pagar)? {_ART}(?:cuotas? )?{_ART}(?P<q>[^\d$,]{{2,50}})", p):
        if f := de(neg, m["q"]):
            return {"que": "dice", "texto": f"{f['que']}: {van(f)}, {_quedan(f, neg.plata)}." if f["pagas"] < f["cuotas"] else f"{f['que']}: ya pagaste las {f['cuotas']}."}
    if not pregunta and (m := re.fullmatch(rf"(?:ya )?pag(?:ue|amos) (?P<c>(?:(?:la|otra|(?P<n>{_N_CUOTA})) (?:ultima |primera )?)?cuotas?(?: \d{{1,2}})? )?{_ART}(?P<q>[^\d$,]{{2,50}}?)(?: del mes| de este mes)?(?: (?P<medio>en efectivo|(?:con|por) (?:transferencia|tarjeta|debito|credito)))?", p)) and (f := de(neg, m["q"])):
        k = N.CANT.get(m["n"]) or int(m["n"]) if m["n"] else 1
        falta = f["cuotas"] - f["pagas"]
        if falta > 1 and re.search(r"\bultima\b", m["c"] or ""):
            return {"que": "falta", "texto": f"Según lo anotado, {van(f)}. ¿Pagaste una o las {falta} que quedaban?", "opciones": [{"texto": "Una", "frase": f"pagué otra cuota de {f['que'].removeprefix('Cuota de ')}"}, {"texto": f"Las {falta}", "frase": f"pagué {falta} cuotas de {f['que'].removeprefix('Cuota de ')}"}]}
        if f["pagado"] and falta and not m["n"] and "otra" not in (m["c"] or ""):
            return {"que": "falta", "texto": f"La de este mes ya está paga: {van(f)}. ¿Pagaste otra?", "opciones": [{"texto": "Sí, otra más", "frase": f"pagué otra cuota de {f['que'].removeprefix('Cuota de ')}"}]}
        if k > falta:
            return {"que": "falta", "texto": f"De «{f['que']}» {'ya pagaste todo' if not falta else 'te queda una sola cuota' if falta == 1 else f'te quedan {falta} cuotas'}."}
        o2 = f"gasté {N.corto(k * f['monto'] / 100)} en x" + (f" {m['medio']}" if m["medio"] else "")
        medio = (N._una(o2, neg) or {}).get("medio")
        return {"que": "movimiento", "tipo": "gasto", "monto": k * f["monto"], "contacto": "", "detalle": f["que"][:1].lower() + f["que"][1:], **({"medio": medio} if medio else {})}
    return None


def de(neg, nombre):
    """La compra en cuotas que se llama así: «el horno», «horno eléctrico»."""
    r = set(neg._raiz(nombre).split()) - {"cuota"}
    l = [f for f in neg.fijos() if f["cuotas"] and r and r <= set(neg._raiz(f["que"]).split())]
    return l[0] if len(l) == 1 else None
