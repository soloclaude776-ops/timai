"""Gimnasio, panadería y taller: «cuota de Nico 1800», «¿a quién se le venció la cuota?», «Laura retiró la torta», «cambio de aceite al Corsa de Silvia 2800».

Como atendiendo.py: da vuelta la frase a una que el programa ya entiende, y si no está segura no se mete."""

import re
from datetime import date

from . import mensual, negocio as N, trabajos

_C = r"(?P<c>[^\d$,:?]{2,40}?)"
_V = N._N.format("v") + r"(?: pesos)?"
_CUOTA = r"(?:cuota|mensualidad|abono)"
_K = rf"(?:\d{{1,2}}|{'|'.join(N.CANT)})"
_DONDE = r"(?: (?:en|a|al|para) (?:el |la |las |los )?(?:gimnasio|gym|club|clases?|academia|pilates|yoga|funcional|musculacion))?"


def _del_mes(neg):
    """El precio de «Cuota», «Mes de clases»… si está en Productos."""
    return next((x for x in neg.productos() if x["precio"] and re.search(r"\b(?:cuota|mes|mensual\w*|abono)\b", N.llano(x["nombre"]))), None)


def _cuanto_paga(neg, quien, dia=""):
    x = _del_mes(neg)
    v = N.corto(x["precio"] / 100) if x else ""
    return {"que": "falta", "texto": f"¿Cuánto paga {quien} por mes? Decime, por ejemplo: «{quien} paga {v or '2000'} por mes{dia}».",
            **({"opciones": [{"texto": f"Paga {neg.plata(x['precio'])}", "frase": f"{quien} paga {v} por mes{dia}"}]} if x else {})}


def entender(p, o, neg, pregunta):
    de = lambda m, g: o[m.start(g):m.end(g)]
    hoy = date.today()
    # ---- las cuotas
    if re.fullmatch(rf"(?:a )?quien(?:es)? (?:se )?(?:les? |tiene |tienen )?(?:vence|vencio|vencieron|vencida)(?: hoy| ya)? (?:la |su )?{_CUOTA}(?: vencida)?|(?:que |cuales )?{_CUOTA}s (?:vencidas|atrasadas|sin pagar)(?: hay| tengo)?|quien(?:es)? (?:esta|estan) atrasad[oa]s?(?: con la cuota)?|(?:socios|alumnos) atrasados", p):
        return "quién no me pagó el mes"
    if re.fullmatch(rf"cuanto (?:entro|cobre|junte|hice|va)(?: (?:de|en|por))? (?:las )?{_CUOTA}s?(?: (?:este mes|en el mes|del mes))?", p):
        l = [m for m in neg.movimientos(hoy.isoformat()[:7] + "-01", hoy.isoformat()) if m["tipo"] == "venta" and str(m["que"]).startswith("Mensualidad de ")]
        if l or any(mensual.leer(c) for c in neg.contactos()):
            return {"que": "dice", "texto": f"Este mes cobraste {neg.plata(sum(m['monto'] for m in l))} de {len(l)} {'mensualidad' if len(l) == 1 else 'mensualidades'}." if l else "Este mes todavía no anotaste ninguna mensualidad."}
    if re.fullmatch(r"cuant[oa]s (?:soci|alumn)[oa]s tengo", p) and (l := [c for c in neg.contactos() if mensual.leer(c)]):
        return {"que": "dice", "texto": f"Te {'paga' if len(l) == 1 else 'pagan'} por mes {len(l)}: {mensual._y([c['nombre'] for c in l[:20]])}{f' y {len(l) - 20} más' if len(l) > 20 else ''}."}
    if (m := re.fullmatch(rf"que le (?:hice|hicimos|arregle|arreglamos|cambie) (?:a |al )(?:la |el )?{trabajos._COSA} (?:de|a) {_C}", p)) and neg.contacto(de(m, "c")):
        return f"qué compró {de(m, 'c')}"
    if pregunta:
        return None
    if (m := re.fullmatch(rf"{_C} (?:ya )?se (?:anoto|inscribio|apunto|sumo){_DONDE}", p)) and trabajos._bien(neg, de(m, "c")) and (_del_mes(neg) or any(mensual.leer(c) for c in neg.contactos())):
        c = neg.contacto(de(m, "c"))
        return None if c and mensual.leer(c) else _cuanto_paga(neg, de(m, "c"))
    if (m := re.fullmatch(rf"(?:la )?{_CUOTA} de {_C},? (?:es de |son |es |a )?{_V}", p)) and de(m, "c")[:1].isupper() and not re.search(r" del? ", de(m, "c")):
        c, v = neg.contacto(de(m, "c")), N.corto(N._valor(m))
        quien = c["nombre"] if c else de(m, "c")
        if c and mensual.leer(c):
            return {"que": "falta", "texto": f"¿{quien} te pagó la cuota, o cambia a {neg.plata(round(N._valor(m) * 100))} por mes?", "opciones": [{"texto": "Me pagó", "frase": f"{quien} me pagó {v}"}, {"texto": "Cambia la cuota", "frase": f"{quien} paga {v} por mes"}]}
        return None if c and c["cuotas"] else f"{quien} paga {v} por mes"
    m = re.fullmatch(rf"a (?:la |el )?{_C} (?:se )?le vence (?:la |su )?{_CUOTA} (?:el |los )(?:dia )?(?P<d>\d{{1,2}})(?: de cada mes)?", p) or re.fullmatch(rf"(?:la )?{_CUOTA} de {_C} vence (?:el |los )(?:dia )?(?P<d>\d{{1,2}})(?: de cada mes)?", p)
    if m and 1 <= int(m["d"]) <= 31 and not ((c := neg.contacto(de(m, "c"))) and c["cuotas"]) and trabajos._bien(neg, de(m, "c")):
        x = c and mensual.leer(c)
        return f"{c['nombre']} paga {N.corto(x[0] / 100)} por mes el {m['d']}" if x else _cuanto_paga(neg, de(m, "c"), f" el {m['d']}")
    if (m := re.fullmatch(rf"{_C} (?:ya )?(?:me |nos )?(?:pago|abono) (?P<n>{_K}) (?:meses|cuotas|mensualidades)(?: por adelantado| adelantad[oa]s| juntos| juntas)?", p)) and (c := neg.contacto(de(m, "c"))) and mensual.leer(c):
        n = int(m["n"]) if m["n"].isdigit() else N.CANT[m["n"]]
        if 2 <= n <= 12:
            l, este = mensual.faltan(neg, c, hoy), hoy.isoformat()[:7]
            ya = {x["que"] for x in neg.movimientos(contacto=c["id"])}
            l += [k for i in range(1, 25) if mensual._detalle(k := mensual._sigue(max(este, mensual._sigue(mensual.leer(c)[2], -1)), i)) not in ya]
            return {"que": "mensual", "varios": [{"contacto": c["id"], "mes": k} for k in l[:n]]}
    if (m := re.fullmatch(rf"{_C} (?:se dio de baja|dejo (?:el gimnasio|el gym|las clases|de venir)|no viene mas|ya no viene|se borro(?: del gimnasio)?)", p)) and (c := neg.contacto(de(m, "c"))) and mensual.leer(c):
        return f"{c['nombre']} ya no paga por mes"
    if m := re.fullmatch(rf"(?:(?:subo|subi|subimos|aumento|aumente|cambio|cambie|pongo|puse) (?:la |las )?{_CUOTA}s? a|(?:la |las )?{_CUOTA}s? (?:pasan?|suben?|salen?|ahora (?:es|son|sale))(?: a| de)?) {_V}(?P<t> (?:a|para) todos)?(?: desde .{{3,20}})?", p):
        l, v = [c for c in neg.contactos() if mensual.leer(c)], round(N._valor(m) * 100)
        if l and 0 < v <= N.TOPE:
            if m["t"] or len(l) == 1:
                return {"que": "mensual", "todos": v}
            return {"que": "falta", "texto": f"¿Le pongo {neg.plata(v)} por mes a los {len(l)} que te pagan?", "opciones": [{"texto": "Sí, a todos", "frase": f"subo la cuota a {N.corto(v / 100)} a todos"}]}
    # ---- lo encargado
    if (m := re.fullmatch(rf"(?:me |nos )?encargaron (?P<x>{_K} [^\d$,]{{2,40}}? para (?:hoy|manana|pasado manana|el [^$,]{{2,30}}?)), ?(?:a nombre de |de )?{_C}(?:,? (?:por |a |son )?{_V})?", p)) and de(m, "c")[:1].isupper():
        return f"{de(m, 'c')} encargó {de(m, 'x')}" + (f", {N.corto(N._valor(m))}" if m["v"] else "")
    # ---- el taller
    if (m := re.fullmatch(rf"(?P<q>(?:{_K} )?[^\d$,]{{3,50}}?) (?:al |a la |del |de la )(?P<a>{trabajos._COSA}) de {_C},? (?:por |a |son )?{_V}", p)) and trabajos._bien(neg, de(m, "c")) and not re.match(r"(?:compre|gaste|pague|vendi|cobre|le|me|nos|anota|presupuesto|recorda\w*)\b", m["q"]) and not re.match(r"\S*[éí]\b", de(m, "q")):
        que = de(m, "q")
        return f"le vendí a {de(m, 'c')} {que if re.match(rf'{_K} ', m['q']) else '1 ' + que[:1].lower() + que[1:]} del {de(m, 'a')} por {N.corto(N._valor(m))}"
    if (m := re.fullmatch(rf"{_C} (?:me |nos )?(?:dijo que si|acepto|dio el ok|quiere que lo haga)", p)) and trabajos._el_de(neg, de(m, "c"))[1]:
        return f"{de(m, 'c')} aceptó el presupuesto"
    # ---- lo que se hace para vender y todavía no está en Productos
    if (m := re.fullmatch(rf"(?:hoy )?(?:hice|hicimos|hornee|horneamos|prepare|preparamos) (?P<n>{_K.replace('1,2', '1,4')}) (?P<q>[a-zñ]{{4,25}}(?: de [a-zñ]{{3,20}})?)", p)) and re.search(r"s\b", m["q"]) and not re.match(r"(?:clases|horas|visitas|viajes|ventas|trabajos|cosas|pedidos|presupuestos|llamadas|kilos|litros|metros|cuadras|dias|minutos|meses|veces)\b", m["q"]):
        if neg.productos() and not neg.producto(m["q"])[0]:   # si ya está en Productos, eso lo entiende otro
            q = de(m, "q")
            return {"que": "falta", "texto": f"¿A cuánto vendés cada uno? Decime, por ejemplo: «los {q} salen 50». Después escribí «quedan {m['n']} {q}» y te llevo la cuenta."}
    return None
