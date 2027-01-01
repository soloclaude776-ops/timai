"""El que arregla cosas de otros: «Ford Fiesta de Gustavo: cambio de aceite 2500», «el auto de Gustavo está listo», «Pablo aceptó el presupuesto». Cada trabajo es un pedido más. Sin IA."""

import json
import re

from . import negocio as N
from . import pedidos, senas

_COSA = (r"(?:auto|coche|camioneta|camion|moto|motito|bici|bicicleta|celular|celu|telefono|tablet|compu|computadora|notebook|laptop|impresora|tele|televisor|lavarropas|heladera|microondas|aire|maquina|cortadora|"
         r"motosierra|bordeadora|guitarra|reloj|lentes|pantalon|vestido|campera|zapatos|botas|cartera|silla|sillon|mesa|"
         r"ford|chevrolet|fiat|volkswagen|vw|renault|peugeot|citroen|toyota|nissan|suzuki|hyundai|kia|honda|yamaha|yumbo|winner|baccio|byd|chery|gol|corsa|onix|uno|palio|clio|kangoo|saveiro|hilux|"
         r"iphone|samsung|motorola|xiaomi|redmi|play|playstation|xbox)")
_LO = rf"(?:el |la |los |las |un |una )?(?P<a>{_COSA}(?: (?!(?:en|a|con|para|por|que|y|de)\b)[a-z0-9]+){{0,3}}?)"
_C = r"(?:don |dona )?(?P<c>[^\d$,:;]{2,40}?)"
_V = N._N.format("v") + r"(?: pesos)?"
_ENTRA = [re.compile(x) for x in (
    rf"{_LO} de {_C} ?: ?(?P<x>.+)",
    rf"(?:entro|ingreso|llego|trajeron|dejaron) {_LO} de {_C}(?:,? (?:para|por|con) (?P<x>.+))?",
    rf"{_C} (?:me |nos )?trajo {_LO}(?:,? (?:para|por) (?P<x>.+))?",
    rf"{_C} (?:me |nos )?dejo {_LO},? (?:para|por) (?P<x>.+)")]
_LISTO = [re.compile(x) for x in (rf"(?:ya )?(?:esta|estan|quedo|quedaron) list[oa]s? {_LO} de {_C}", rf"{_LO} de {_C} (?:ya )?(?:esta|estan|quedo|quedaron) list[oa]s?", rf"(?:ya )?(?:termine|terminamos|arregle|arreglamos) (?:con )?{_LO} de {_C}")]
_RETIRO = re.compile(rf"{_C} (?:ya )?(?:retiro|se llevo|levanto|(?:paso|vino) a (?:buscar|retirar|levantar)) (?:el |la |su |los |las |sus )(?P<a>{_COSA}|arreglo|trabajo|ropa)(?:(?: y|,) (?:me |nos )?(?:lo |la )?(?:pago {_V}|(?P<todo>pago(?: todo)?)|(?P<debe>(?:me |nos )?(?:lo |la )?debe|no pago)))?")
_CUALES = re.compile(rf"(?:que|cuales|cuantos) (?:trabajos|arreglos|autos|motos|equipos|celulares|maquinas) (?:tengo|hay|me quedan|quedan|faltan)(?: (?:pendientes?|por hacer|para hacer|en el taller|sin entregar|por entregar|para arreglar))?|(?:trabajos|arreglos) pendientes|que (?:hay|tengo) en el taller")
_ACEPTO = re.compile(rf"(?:{_C} (?:me |nos )?(?P<no>no )?(?:acepto|aprobo|confirmo|agarro|quiere|rechazo) (?:el |su )?presupuesto|(?:el )?presupuesto de (?P<c2>[^\d$,:;]{{2,40}}?) (?:fue |esta |quedo )?(?P<si2>aceptado|aprobado|confirmado|rechazado))")
_ESPERAN = re.compile(r"(?:que |cuales |cuantos )?presupuestos (?:tengo |hay |me quedan |estan )?(?:sin contestar|sin respuesta|pendientes|sin aceptar|esperando)|que presupuestos (?:hice|mande|pase|tengo)|(?:a )?quien(?:es)? (?:no )?me contest(?:o|aron) el presupuesto")
_TOPE = 30


# ---- los presupuestos que esperan respuesta: {nombre llano: {"para", "items", "dia"}}
def esperando(neg):
    try:
        d = json.loads(neg.config.datos["negocio"]["presupuestos"])
        return {str(k): v for k, v in d.items() if v["para"] and isinstance(v["items"], list)}
    except (ValueError, KeyError, TypeError, AttributeError):
        return {}


def _poner(neg, d):
    neg.config.actualizar({"negocio": {"presupuestos": json.dumps(dict(list(d.items())[-_TOPE:]), ensure_ascii=False) if d else ""}})


def guardar(neg, para, items):
    """El último que se le hizo a cada uno: si acepta, pasa a ser un pedido con esos precios."""
    para, buenos = str(para or "").strip()[:60], []
    for x in (items or [])[:30]:
        try:
            que, n, precio = str(x["que"]).strip()[:120], float(x["n"]), int(x["precio"])
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
        if que and 0 < n < 10000 and 0 <= precio <= N.TOPE:
            buenos.append({"que": que, "n": int(n) if n == int(n) else n, "precio": precio})
    if para and buenos:
        d = esperando(neg)
        d.pop(N.llano(para), None)
        _poner(neg, {**d, N.llano(para): {"para": para, "items": buenos, "dia": N.date.today().isoformat()}})


def _el_de(neg, quien):
    d, q = esperando(neg), N.llano(quien).strip()
    if q in d:
        return q, d[q]
    l = [k for k in d if k.startswith(q + " ")]
    return (l[0], d[l[0]]) if len(l) == 1 else (q, None)


def _renglones_de(cosa, x):
    """«cambio de aceite 2500 y filtro 600» → [(1, «Ford Fiesta: cambio de aceite», 250000), (1, «Filtro», 60000)]. None si no se entiende entero."""
    filas = []
    for t in re.split(r"\s*;\s*|,\s+(?:y\s+)?|(?<=\d)\s+(?:y|más|mas)\s+", x.strip(" .")):
        m = re.fullmatch(rf"(?P<q>[^\d$]{{3,70}}?)(?:,? (?:a|por|son|sale))? ?{_V}", N.llano(t))
        q = t[:m.end("q")] if m else t
        if not m and (len(q) < 3 or re.search(r"^\d|\d{3}|\$", q)):
            return None
        filas.append((1, (f"{cosa}: {q[:1].lower() + q[1:]}" if not filas else q[:1].upper() + q[1:])[:80], round(N._valor(m) * 100) if m else 0))
    return filas if filas and len(filas) <= 10 and sum(v for *_, v in filas) <= N.TOPE else None


def _bien(neg, quien):
    return bool(quien[:1].isupper() or neg.contacto(quien)) and not re.match(r"(?:me|nos|le|la|el|los|las|un|una|mi|su|hoy|ayer|ya|no|que|quien)\b", N.llano(quien))


def entender(p, o, neg, pregunta):
    de = lambda m, g: o[m.start(g):m.end(g)]
    if _CUALES.fullmatch(p):
        return "qué pedidos tengo"
    if _ESPERAN.fullmatch(p):
        l = list(esperando(neg).values())
        if not l:
            return {"que": "dice", "texto": "No tenés presupuestos esperando respuesta. Para hacer uno, escribí: «presupuesto para Pablo: cambio de pastillas 1800 y mano de obra 900»."}
        return {"que": "dice", "texto": "Esperan respuesta:\n" + "\n".join(f"• {x['para']}: {neg.plata(sum(round(i['n'] * i['precio']) for i in x['items']))}, del {int(x['dia'][8:])}/{int(x['dia'][5:7])}" for x in l) + "\nSi te dicen que sí, escribí, por ejemplo: «" + l[0]["para"] + " aceptó el presupuesto»."}
    if pregunta:
        return None
    if m := _ACEPTO.fullmatch(p):
        quien = de(m, "c" if m["c"] else "c2")
        k, x = _el_de(neg, quien)
        if not x or not _bien(neg, x["para"]):
            return None
        if m["no"] or "rechaz" in p:
            return {"que": "trabajo", "hace": "rechazo", "clave": k, "para": x["para"]}
        return {"que": "trabajo", "hace": "acepto", "clave": k, "para": x["para"], "items": x["items"], "dicho": o}
    for r in _LISTO:
        if (m := r.fullmatch(p)) and _bien(neg, quien := de(m, "c")):
            cosa = N.llano(m["a"]).split(" ")[0]
            plural, ella = cosa.endswith("s") and cosa not in ("lavarropas",), re.match(r"(?:moto|bici|camioneta|tablet|compu|notebook|laptop|impresora|tele$|heladera|maquina|cortadora|bordeadora|guitarra|campera|botas|cartera|silla|mesa)", cosa)
            return f"avisale a {N._nombre(quien)} que ya est{'án' if plural else 'á'} list{'a' if ella else 'o'}{'s' if plural else ''} tu{'s' if plural else ''} {cosa}"
    if m := _RETIRO.fullmatch(p):
        quien = N._nombre(de(m, "c"))
        l = pedidos.abiertos(neg, quien)
        if len(l) != 1:
            return f"le cobré a {quien} {N.corto(N._valor(m))}" if m["v"] else None
        suma, sena = senas._total(l[0]["texto"]), senas.de_la_nota(neg, l[0]["texto"])[1]
        sin = [x for x in N._renglones(l[0]["texto"])[0] if not x[2]]
        if m["v"] and sin:
            return {"que": "senas", "hace": "resto", "nota": l[0]["id"], "contacto": quien, "monto": round(N._valor(m) * 100), "medio": "", "fiado": 0}
        if m["v"] and round(N._valor(m) * 100) != suma - sena:
            return {"que": "falta", "texto": f"A {quien} le faltaba pagar {neg.plata(suma - sena)}, no {neg.plata(round(N._valor(m) * 100))}. ¿Cómo lo anoto?",
                    "opciones": [{"texto": f"Pagó {neg.plata(suma - sena)}", "frase": f"entregué el pedido de {quien} y me pagó"}, {"texto": "Todavía me debe", "frase": f"entregué el pedido de {quien} y me debe"}]}
        return f"entregué el pedido de {quien}" + (" y me pagó" if m["v"] or m["todo"] else " y me debe" if m["debe"] else "")
    for r in _ENTRA:
        if not (m := r.fullmatch(p)) or not _bien(neg, quien := de(m, "c")):
            continue
        cosa = de(m, "a")
        cosa = cosa[:1].upper() + cosa[1:]
        para = N.para_cuando("pedido " + o)
        x = de(m, "x") if m["x"] else ""
        x = re.sub(r"(?i),? (?:para |el )(?:el |la |este |esta )?(?:hoy|mañana|pasado mañana|lunes|martes|mi[eé]rcoles|jueves|viernes|s[aá]bado|domingo)\b.*$", "", x) if para else x
        filas = _renglones_de(cosa, x) if x else [(1, cosa, 0)]
        if filas:
            return {"que": "senas", "hace": "encargo", "contacto": N._nombre(quien), "lista": filas, "para": para, "dicho": o}
    return None


def hacer(neg, d):
    todos = esperando(neg)
    todos.pop(d["clave"], None)
    if d["hace"] == "rechazo":
        _poner(neg, todos)
        return {"texto": f"Anotado: {d['para']} no aceptó el presupuesto. Ya no lo espero."}
    filas = []
    for x in d["items"]:
        entero = x["n"] == int(x["n"]) and x["n"] < 1000
        filas.append((int(x["n"]) if entero else 1, x["que"] if entero else f"{x['que']} ({N.corto(x['n'])})", round(x["n"] * x["precio"])))
    r = senas.hacer(neg, {"hace": "encargo", "contacto": d["para"], "lista": filas, "para": "", "dicho": d["dicho"]})
    _poner(neg, todos)
    total = sum(v for *_, v in filas)
    return {**r, "texto": f"¡Bien! Pasé el presupuesto de {d['para']} a pedido: {neg.plata(total)}. Está en Anotaciones. Si te deja una seña, escribí «{d['para']} me dejó 500 de seña»."}
