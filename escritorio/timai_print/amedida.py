"""Lo que se encarga a medida y no está en Productos: «Marta encargó una torta de 3 pisos para el domingo a 1500, dejó 500». Queda como cualquier pedido, con su seña. Sin IA."""

import re

from . import negocio as N

_C = r"(?P<c>[^\d$,:;]{2,40}?)"
_K = rf"(?:\d{{1,3}}|{'|'.join(N.CANT)})"
_PEDIDO = [re.compile(x, re.S) for x in (
    rf"(?:anot\w+ )?(?:el |un )?(?:pedido|encargo) (?:de|para) {_C}(?: ?[:,] ?| (?={_K} ))(?P<x>{_K} .+)",
    rf"{_C} (?:me |nos )?(?:encargo|pidio) (?P<x>{_K} .+)")]
_SENA = re.compile(rf",? (?:y )?(?:me |ya |ya me )?(?:dejo|adelanto|deja|dio|señó|seno) (?:una |de )?(?:seña |sena )?(?:de )?{N._N.format('v')}(?: pesos)?(?: (?:de|como) sena)?$")
_DIAS = rf"(?:hoy|manana|pasado manana|(?:el |este )(?:{'|'.join(N._DIAS)})(?: \d{{1,2}}(?:/\d{{1,2}})?)?|el \d{{1,2}}(?:/\d{{1,2}}| de (?:{'|'.join(N._MESES)}|septiembre))?)"
_PARA = re.compile(rf",? (?:para |el )(?:{_DIAS})(?:,? (?:a|a la|de la|por la|a las?) (?:\d{{1,2}}(?:[:.]\d{{2}})?(?!\d|[.,]\d)|manana|tarde|noche)(?: y media)?(?: (?:hs|horas))?)*")
_PRECIO = re.compile(rf"(?P<u>,? (?:a|por|en|son|sale|total|cobro)|,)? \$? ?{N._N.format('v')}(?: pesos)?(?P<cu> (?:cada un[oa]|c/u))?$")


def leer(x):
    """«una torta para el domingo a 1500, dejó 500» → (1, «torta», 150000, 50000). None si no se entiende entero o no tiene precio."""
    crudo, sena = x.strip(" ."), 0
    if len(N.llano(crudo)) != len(crudo):
        return None
    if m := _SENA.search(N.llano(crudo)):
        sena, crudo = round(N._valor(m) * 100), crudo[:m.start()]
    if m := _PARA.search(N.llano(crudo)):
        crudo = (crudo[:m.start()] + crudo[m.end():]).strip(" ,")
    m = _PRECIO.search(N.llano(crudo))
    if not m or N._valor(m) < 20:
        return None
    valor, crudo = round(N._valor(m) * 100), crudo[:m.start()].strip(" ,")
    c = re.fullmatch(rf"(?P<n>{_K}) (?P<q>.+)", N.llano(crudo))
    if not c or len(c["q"]) > 70 or re.search(r"\$|, | (?:y|mas) (?:un|una|unos|unas|\d)|^(?:docenas?|kilos?|litros?|turno|cita|hora|dias?|semanas?|favor|presupuesto|prestad\w*|plata|pesos)\b", c["q"]):
        return None
    if re.search(r"\d", re.sub(r"\b(?:para|de|en|x|talle|numero|n°) \d{1,3}(?: ?(?:personas|porciones|pisos|cm|metros|x \d+))?", "", c["q"])):
        return None
    n = int(c["n"]) if c["n"].isdigit() else N.CANT[c["n"]]
    suelto = n > 1 and (m["cu"] or (m["u"] or "").strip(" ,") == "a" and not (n >= 20 and valor >= 50000))   # «100 sándwiches a 2500» es por todos
    total = valor * n if suelto else valor
    return (n, crudo[c.start("q"):], total, sena) if 0 < n < 1000 and total <= N.TOPE and sena <= total else None


def entender(p, o, neg, pregunta):
    if pregunta:
        return None
    for r in _PEDIDO:
        if (m := r.fullmatch(p)) and (x := leer(o[m.start("x"):m.end("x")])):
            quien = N._nombre(o[m.start("c"):m.end("c")])
            if re.match(r"(?:me|nos|le|les|se|yo|ya|hoy|ayer|no|que|quien|un|una|mi|su)\b", N.llano(quien)):
                return None
            n, que, total, sena = x
            d = {"que": "senas", "contacto": quien, "lista": [(n, que[0].upper() + que[1:], total)], "para": N.para_cuando("pedido " + o), "dicho": o}
            return {**d, "hace": "sena", "monto": sena, "medio": "", "fecha": neg.hoy() if hasattr(neg, "hoy") else N.date.today().isoformat()} if sena else {**d, "hace": "encargo"}
    return None
