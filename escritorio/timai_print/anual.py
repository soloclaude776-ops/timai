"""El año del negocio: «¿cómo me fue este año?», «¿cuánto gané en 2026?», «mejor cliente de diciembre». Sin IA.

entender() devuelve un pedido (dict) o None. de_la_imagen() da los números que se pueden compartir: nunca plata ni nombres de clientes."""

import re
from datetime import date

from . import negocio as N

_ANO = r"(?P<a>(?:de |del |en |en el |el )?(?:20\d\d)|(?:de |en )?(?:este|mi|todo el) ano|(?:del |de |en )?(?:el )?ano pasado|(?:del |de |en |de el )?(?:el )?ano)"
_COMO_FUE = re.compile(rf"(?:(?:decime |contame |mostrame )?(?:como|que tal) (?:me |nos )?(?:fue|va|viene|cerre|cerramos|termine|terminamos|estuvo|anduvo|anduve)(?: el negocio)?|(?:(?:haceme|dame|mostrame|quiero|ver|armame) )?(?:un |el |mi )?(?:resumen|balance|cierre)(?: anual)?) {_ANO}|(?:(?:haceme|dame|mostrame|quiero|ver|armame) )?(?:el |un |mi )?(?:resumen|balance|cierre) anual")
_CUANTO = re.compile(r"cuanto (?P<v>vendi|vendimos|gane|ganamos|gaste|gastamos|facture|facturamos|me quedo) (?:en |el |en el )?(?:ano )?(?P<a>20\d\d|ano pasado)")
_CLIENTE = re.compile(rf"(?:quien (?:fue|es) |cual (?:fue|es) )?(?:mi |el |la )?mejor client[ea] (?:de |del |en )?{N._PERIODO}")


def _cual(dicho, hoy):
    if m := re.search(r"20\d\d", dicho or ""):
        return int(m[0])
    if "pasado" in (dicho or ""):
        return hoy.year - 1
    # en enero, «el resumen del año» es el del que recién terminó
    return hoy.year - 1 if hoy.month == 1 and "este" not in (dicho or "") else hoy.year


def cuentas(neg, ano):
    d, h = f"{ano}-01-01", f"{ano}-12-31"
    t = neg.totales(d, h)
    leer = lambda que, *a: neg.a._leer(que, d, h, *a)
    meses = leer(f"SELECT substr(fecha,6,2) AS mes, SUM({N.NETO}) AS v FROM neg_movimientos WHERE tipo IN ('venta','devolucion') AND fecha>=? AND fecha<=? GROUP BY mes HAVING v>0 ORDER BY v DESC")
    ventas = leer("SELECT COUNT(*) AS n, COUNT(DISTINCT contacto_id) AS c FROM neg_movimientos WHERE tipo='venta' AND fecha>=? AND fecha<=?")[0]
    producto = leer(f"SELECT p.nombre, SUM({N.NETO}) AS v, SUM(m.unidades) AS n FROM neg_movimientos m JOIN neg_productos p ON p.id=m.producto_id WHERE m.tipo IN ('venta','devolucion') AND m.fecha>=? AND m.fecha<=? GROUP BY p.id HAVING v>0 ORDER BY v DESC LIMIT 1")
    return {**t, "ano": ano, "meses": meses, "cuantas": ventas["n"], "clientes": ventas["c"], "producto": producto[0] if producto else None}


def mejor_cliente(neg, d, h):
    l = neg.a._leer(f"SELECT c.nombre, SUM({N.NETO}) AS v FROM neg_movimientos m JOIN neg_contactos c ON c.id=m.contacto_id WHERE m.tipo IN ('venta','devolucion') AND m.fecha>=? AND m.fecha<=? GROUP BY c.id HAVING v>0 ORDER BY v DESC LIMIT 1", d, h)
    return l[0] if l else None


def de_la_imagen(neg, hoy=None):
    """Para la imagen de fin de año: cuántas ventas, cuánta gente y el producto que más salió. Del año que se está cerrando."""
    hoy = hoy or date.today()
    x = cuentas(neg, hoy.year - (hoy.month < 3))
    return {"ano": x["ano"], "ventas": x["cuantas"], "clientes": x["clientes"], "producto": x["producto"]["nombre"] if x["producto"] else ""}


def entender(p, o, neg, pregunta, hoy=None):
    hoy = hoy or date.today()
    if m := _CUANTO.fullmatch(p):
        return {"que": "ano_total", "ano": _cual(m["a"], hoy)}
    if m := _COMO_FUE.fullmatch(p):
        return {"que": "ano", "ano": _cual(m["a"], hoy)}
    if re.fullmatch(r"(?:quien (?:fue|es) |cual (?:fue|es) )?mi mejor client[ea]", p):
        return {"que": "mejores"}
    if m := _CLIENTE.fullmatch(p):
        return {"que": "mejor_cliente", "periodo": N._periodo_dicho(m["per"])}
    return None


def hacer(neg, pedido, hoy=None):
    hoy, S = hoy or date.today(), neg.plata
    if pedido["que"] == "mejor_cliente":
        d, h, titulo = neg.periodo(pedido["periodo"], hoy)
        c = mejor_cliente(neg, d.isoformat(), h.isoformat())
        return {"texto": f"{titulo} quien más te compró fue {c['nombre']}: {S(c['v'])}." if c else f"{titulo} no hay ventas anotadas a nombre de alguien."}
    a = pedido["ano"]
    x = cuentas(neg, a)
    sigue = a == hoy.year and (hoy.month, hoy.day) < (12, 31)
    if a > hoy.year:
        return {"texto": f"{a} todavía no empezó. ¡Que sea un gran año!"}
    if not x["cuantos"]:
        return {"texto": f"En {a} no hay nada anotado."}
    queda = f"Te {'quedan' if sigue else 'quedaron'} {S(x['queda'])}." if x["queda"] >= 0 else f"{'Vas' if sigue else 'Terminaste'} {S(-x['queda'])} abajo."
    if pedido["que"] == "ano_total":
        return {"texto": f"En {a} vendiste {S(x['ventas'])} y gastaste {S(x['gastos'])}. {queda}"}
    r = [f"Vendiste {S(x['ventas'])}" + (f", en {x['cuantas']} ventas." if x["cuantas"] > 1 else "."), f"Gastaste {S(x['gastos'])}. {queda}"]
    if len(x["meses"]) > 1:
        r.append(f"Tu mejor mes fue {N._MESES[int(x['meses'][0]['mes']) - 1]}: {S(x['meses'][0]['v'])}.")
    if q := x["producto"]:
        r.append(f"Lo que más vendiste: {q['nombre']}, {S(q['v'])}" + (f" ({N.corto(q['n'])} en total)." if q["n"] and q["n"] > 1 else "."))
    if c := mejor_cliente(neg, f"{a}-01-01", f"{a}-12-31"):
        r.append(f"Quien más te compró: {c['nombre']}, {S(c['v'])}.")
    antes = neg.totales(f"{a - 1}-01-01", f"{a - 1}-{hoy:%m-%d}" if sigue else f"{a - 1}-12-31")["ventas"]
    if antes > 0 and x["ventas"] > 0:
        cambio = round((x["ventas"] - antes) * 100 / antes)
        r.append(f"Contra {a - 1}{' a esta altura' if sigue else ''}: " + (f"{cambio}% más." if cambio > 0 else f"{-cambio}% menos." if cambio < 0 else "casi igual."))
    if a == hoy.year and (debe := sum(max(c["me_debe"], 0) for c in neg.contactos())):
        r.append(f"Todavía te deben {S(debe)}.")
    mas = {"opciones": [{"texto": "Hacer la imagen para compartir", "frase": "haceme la imagen de mi año"}]} if x["cuantas"] > 1 and a == de_la_imagen(neg, hoy)["ano"] else {}
    return {"texto": f"Tu {a}{' hasta hoy' if sigue else ''}:\n" + "\n".join("• " + t for t in r), **mas}
