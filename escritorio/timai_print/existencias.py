"""Cuánto queda de cada cosa, dicho de corrido y sin IA: «stock: pan 10, coca 24, torta 2», «hice 6 tortas y 4 panes»,
«avisame cuando queden 5 panes», «¿qué se está por acabar?»."""

import re

from . import negocio as N

_K = rf"(?:\d{{1,6}}(?:[.,]\d{{1,3}})?|{'|'.join(N.CANT)})"
_COSA = re.compile(rf"(?:(?P<n>{_K}) (?:de )?(?P<q>[^\d$:]{{2,50}}?)|(?:el |la |los |las )?(?P<q2>[^\d$:]{{2,50}}?)(?::| x| por|,)? ?(?P<n2>{_K}))(?: unidades| en stock)?")
_ENTERO = re.compile(r"(?:(?:el |mi |este es el )?(?:stock|inventario|conteo)(?: de hoy| actual)?(?::| es| son)?|conte(?: el stock)?:?|(?:me |nos )?quedan?:?|tengo:?|tenemos:?|hay:?|en stock(?: tengo| hay)?:?) (?P<l>.+?)(?P<s> en (?:el )?stock| en total)?")
_SUMA = re.compile(r"(?P<v>agrega(?:r)?|suma(?:r)?|pone|poner|carga(?:r)?|mete|meter|entraron|llegaron|me llegaron|hice|hicimos|hornee|repuse|repusimos|amase|cocine|prepare|cosi|teji|arme|repongo) (?P<l>.+?)(?P<s> (?:al|en el|a mi) stock| mas)?")
_RESTA = re.compile(r"(?:saca(?:r)?|resta(?:r)?|descont(?:a|ar)|quita(?:r)?) (?P<l>.+?)(?P<s> (?:del|de mi) stock)?")
_CERO = re.compile(r"(?:estoy |quede |quedamos )?sin (?:mas )?(?:stock de )?(?P<q>[^\d$?]{2,50})|no (?:tengo|hay|queda|tenemos)(?: mas| nada de)? stock de (?P<q2>[^\d$?]{2,50})")
_MINIMO = re.compile(rf"(?:avisame|avisa|recordame|decime) (?:cuando|si) (?:me |solo |ya )?(?:queden?|haya|tenga)(?: solo| menos de)? (?P<n>{_K}) (?P<q>[^\d$?]{{2,50}}?)(?: en stock| o menos)?|(?:el )?(?:stock )?minimo (?:de |del |para )(?:el |la |los |las )?(?P<q2>[^\d$?:]{{2,50}}?)(?::| es| son| en| a)?(?: de)? (?P<n2>{_K})")
_POCO = re.compile(r"(?:avisame|avisa|decime) (?:cuando|si) (?:(?:me |ya )?(?:queden?|haya) poc[oa]s?|(?:se )?(?:me )?(?:este|esten|esta)? ?(?:por )?(?:acabar(?:se)?|terminar(?:se)?|acabando|terminando)|(?:se )?(?:me )?(?:acabe|termine)n?) (?:de )?(?:el |la |los |las )?(?P<q>[^\d$?]{2,50})")
_CONTAR = re.compile(r"(?:quiero |voy a |tengo que |ayudame a )?(?:contar|hacer|cargar|anotar|poner)(?: el| mi| todo el| un)? (?:stock|inventario|conteo)(?: de (?:hoy|todo))?")
_ACABA = re.compile(r"(?:que|cual(?:es)?)(?: productos?| cosas?)? (?:(?:es|son) (?:l[oa]s? )?que )?(?:se (?:me )?(?:esta|estan|va|van) (?:por |a )?(?:acaba(?:r|ndo)|termina(?:r|ndo))|(?:me |nos )?(?:queda|quedan|tengo|hay)(?: con)? (?:poc[oa]s?|menos)(?: stock)?|(?:esta|estan) por (?:acabarse|terminarse))")
_CUANTO = re.compile(r"(?:cuant[oa]s? )?(?:stock|unidades) (?:me |nos )?(?:tengo|hay|quedan?|tenemos) (?:de|del) (?:el |la |los |las )?(?P<q>[^\d$]{2,50})|(?:stock|inventario) (?:de|del) (?:el |la |los |las )?(?P<q2>[^\d$]{2,50})")
_DEVOLVIO = re.compile(rf"(?P<a>(?:le )?vend(?:i|imos)) (?P<n>\d{{1,3}}|{'|'.join(N.CANT)}) (?P<q>[^\d$,]{{2,50}}?),? (?:y|pero) (?P<m>\d{{1,3}}|{'|'.join(N.CANT)}) (?:me |nos )?(?:l[oa]s? )?(?:devolvieron|devolvio)")
_SERVICIO = re.compile(r"(?:clase|turno|cita|sesion|corte|consulta|reunion|visita)")


def _falta(t, *opciones):
    return {"que": "falta", "texto": t, **({"opciones": [{"texto": a, "frase": b} for a, b in opciones]} if opciones else {})}


def _num(t):
    return float(N.CANT.get(t) or N.numero(t))


def _lista(neg, t, vacia=False):
    """«pan 10, coca 24 y 2 tortas» → [(producto, cuántos)], [lo que no está]. None si no es una lista de cosas."""
    si, no, t = [], [], re.sub(r"\bmedia docena de\b", "6", re.sub(r"\buna docena de\b", "12", t))
    for x in re.split(r"\s*(?:[,;\n]|\by\b)\s*", t.strip(" ,;.")):
        if not x:
            continue
        m = _COSA.fullmatch(x)
        if not m:
            return None
        q, n = (m["q"], m["n"]) if m["q"] else (m["q2"], m["n2"])
        p, por = neg.producto(q)
        if p:
            si.append((p, round(_num(n) * por, 3)))
        else:
            no.append(q)
    return (si, no) if si or vacia and no else None


def _mover(l, sumar, arranca=True):
    """Una sola cosa va por el camino de siempre: otras frases («hice 6 tortas y vendí la mitad») se apoyan en él."""
    if len(l[0]) == 1 and not l[1] and (arranca or l[0][0][0]["stock"] is not None):
        return {"que": "poner_stock", "producto": l[0][0][0]["id"], "stock": l[0][0][1], "sumar": sumar}
    return {"que": "existencias", "hace": "sumar" if sumar else "poner", "lista": [(x["id"], n) for x, n in l[0]], "no": l[1], "arranca": arranca}


def devuelto(p, o):
    """«vendí 2 tortas y una la devolvieron» es una venta de una."""
    if m := _DEVOLVIO.fullmatch(p):
        n, k = _num(m["n"]), _num(m["m"])
        q = o[m.start("q"):m.end("q")]
        if n - k == 1:   # «1 torta», no «1 tortas»
            q = re.sub(r"^(\w+?)(?:(?<=[aeiouáéíóú])s|(?<=[^aeiouáéíóú])es)\b", r"\1", q)
        return f"{o[m.start('a'):m.end('a')]} {N.corto(n - k)} {q}" if n > k else None


def entender(p, o, neg, pregunta):
    if pregunta:
        if _ACABA.fullmatch(p):
            return {"que": "existencias", "hace": "poco"}
        if (m := _CUANTO.fullmatch(p)) and (x := neg.producto(m["q"] or m["q2"])[0]):
            return {"que": "stock", "producto": x["id"]}
        return None
    if not neg.productos():
        return None
    if _CONTAR.fullmatch(p):
        l = [x["nombre"].lower() for x in neg.productos() if not _SERVICIO.search(N.llano(x["nombre"]))][:4]
        return _falta("Contá y escribime todo junto, así: «stock: " + ", ".join(f"{x} {n}" for x, n in zip(l, (10, 24, 6, 3))) + "». Desde ahí descuento solo cada venta." if l else "Primero cargá tus productos en Productos.")
    if re.fullmatch(r"si (?:bajo|subo|vendo|pongo|dejo) (?:el |la |los |las )?[^\d$,]{2,50} a \$?\d[\d.,]*", p):
        return o + " cuánto gano"
    if (m := _MINIMO.fullmatch(p)) and (x := neg.producto(m["q"] or m["q2"])[0]):
        return {"que": "existencias", "hace": "minimo", "producto": x["id"], "n": _num(m["n"] or m["n2"])}
    if (m := _POCO.fullmatch(p)) and (x := neg.producto(m["q"])[0]):
        return _falta(f"¿Con cuántas de «{x['nombre']}» te aviso?", *((f"Cuando queden {n}", f"el mínimo de {x['nombre']} es {n}") for n in (3, 5, 10)))
    if (m := _CERO.fullmatch(p)) and (x := neg.producto(m["q"] or m["q2"])[0]):
        return {"que": "poner_stock", "producto": x["id"], "stock": 0, "sumar": False}
    stock = re.match(r"(?:el |mi |este es el )?(?:stock|inventario|conteo|conte|en stock)\b", p)
    if (m := _ENTERO.fullmatch(p)) and (l := _lista(neg, m["l"], bool(stock))):
        stock = stock or m["s"]
        if not l[0]:
            return _falta(f"No encontré en Productos: {', '.join(l[1])}. Cargalos ahí primero, con su precio.")
        if not stock and (l[1] or any(_SERVICIO.search(N.llano(x["nombre"])) for x, _ in l[0])):
            return None   # «tengo 3 clases y 2 perros»
        return _mover(l, False)
    if (m := _RESTA.fullmatch(p)) and (l := _lista(neg, m["l"])) and not l[1]:
        return _mover(([(x, -n) for x, n in l[0]], []), True, False)
    if (m := _SUMA.fullmatch(p)) and (l := _lista(neg, m["l"])):
        stock = bool(m["s"] and "stock" in m["s"])
        if not stock and (l[1] or not any(x["stock"] is not None for x, _ in l[0]) or re.match(r"pon|carg|met", m["v"])):
            return None
        return _mover(l, True, stock)
    # «pan 10, coca 24, torta 2» solo: pueden ser cantidades o precios
    if re.fullmatch(r"[^\d$,:?]{2,40} \d{1,5}(?:, [^\d$,:?]{2,40} \d{1,5})+(?:,? y [^\d$,:?]{2,40} \d{1,5})?", p) and (l := _lista(neg, p)) and not l[1] and len(l[0]) > 1:
        return _falta("¿Eso es lo que te queda de cada cosa, o son los precios?", ("Es lo que me queda", "stock: " + o), ("Son los precios", "precios: " + o))
    if m := re.fullmatch(r"(?:los |mis )?precios(?: nuevos)?: ?(?P<l>[^?]+)", p):
        l = _lista(neg, m["l"])
        if l and not l[1]:
            return {"que": "existencias", "hace": "precios", "lista": [(x["id"], n) for x, n in l[0]]}
    return None


def hacer(neg, d):
    hace, todos = d["hace"], {x["id"]: x for x in neg.productos()}
    if hace == "poco":
        l = sorted((x for x in todos.values() if x["stock"] is not None), key=lambda x: x["stock"])
        if not l:
            return {"texto": "Todavía no sé cuánto tenés de cada cosa. Escribime, por ejemplo: «stock: " + ", ".join(f"{x['nombre'].lower()} {n}" for x, n in zip(todos.values(), (10, 24))) + "»."}
        poco = [x for x in l if x["stock"] <= max(x["minimo"] or 0, 3)]
        return {"texto": ("Te queda poco de:\n" if poco else "Por ahora no se acaba nada. Lo que menos te queda:\n") + "\n".join(f"• {x['nombre']}: {N.corto(x['stock'])}" for x in (poco or l[:3])[:12])}
    if hace == "minimo":
        x = todos[d["producto"]]
        neg.a._hacer("UPDATE neg_productos SET minimo=? WHERE id=?", d["n"], x["id"])
        neg._cambio()
        return {"texto": f"Listo: cuando vendas y queden {N.corto(d['n'])} o menos de «{x['nombre']}», te aviso." + (f" Ahora tenés {N.corto(x['stock'])}." if x["stock"] is not None else f" Todavía no sé cuántas tenés: escribime «stock: {x['nombre'].lower()} 10».")}
    if hace == "precios":
        for i, n in d["lista"]:
            neg.a._hacer("UPDATE neg_productos SET precio=? WHERE id=?", min(N.TOPE, round(n * 100)), i)
        neg._cambio()
        return {"texto": "Listo, cambié los precios:\n" + "\n".join(f"• {todos[i]['nombre']}: {neg.plata(todos[i]['precio'])} → {neg.plata(min(N.TOPE, round(n * 100)))}" for i, n in d["lista"])}
    queda, sin = {}, []
    for i, n in d["lista"]:
        antes = queda.get(i, todos[i]["stock"])
        if hace == "sumar" and antes is None and not d["arranca"]:
            sin.append(todos[i]["nombre"])
            continue
        queda[i] = round((antes or 0) + n if hace == "sumar" or i in queda else n, 3)
    for i, n in queda.items():
        neg.a._hacer("UPDATE neg_productos SET stock=? WHERE id=?", n, i)
    if queda:
        neg._cambio()
    t = f"Anotado: de «{todos[i]['nombre']}» quedan {N.corto(n)}." if len(queda) == 1 else "Anotado, te queda:\n" + "\n".join(f"• {todos[i]['nombre']}: {N.corto(n)}" for i, n in queda.items()) if queda else ""
    if sin:
        t += ("\n" if queda else "") + f"De «{'», «'.join(sin)}» todavía no sé cuántas tenías. Decime, por ejemplo: «stock: {sin[0].lower()} 10»."
    if d["no"]:
        t += f"\nNo encontré en Productos: {', '.join(d['no'])}."
    return {"texto": t.strip(), **({} if queda else {"falta": True})}
