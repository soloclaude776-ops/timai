"""Peluquería, feria y verdulería, como se dice: «le hice corte y tintura a Lucía», «vendí un cuarto de tomate», «en la feria vendí 4500».

Da vuelta la frase a una que el programa ya entiende. Si no es de Productos, no se mete."""

import re

from . import negocio as N

_C = r"(?P<c>[^\d$,:?]{2,40}?)"
_V = N._N.format("v")
_POR = rf"(?:(?:,? (?:por|a))? {_V})?"
_Q = r"(?P<q>[^\d$:?]{3,90}?)"
_HIZO = [re.compile(x) for x in (
    rf"(?:hoy )?le (?:hice|hicimos) {_Q} a {_C}{_POR}", rf"(?:hoy )?a {_C} le (?:hice|hicimos) {_Q}{_POR}", rf"{_C} (?:vino a hacerse|vino por|se hizo|se hace) {_Q}{_POR}", rf"{_Q} (?:para|a) {_C}{_POR}")]
_UNIDAD = {"kg": "kilo", "l": "litro", "m": "metro"}
_PARTE = re.compile(r"(?P<a>^|.*? (?:y )?)(?P<n>(?:un |1 |tres |3 )?cuartos?|medi[oa]) (?:de )?(?P<q>(?!(?:kilos?|kgs?|litros?|lts?|metros?|docenas?)\b)[^\d$,]{2,40}?)(?P<r>(?: y|,| a| por| para) .+)?")


def _producto(neg, x):
    p, por = neg.producto(re.sub(r"^(?:el|la|los|las|un|una|1) ", "", N.llano(x).strip()))
    return p if p and por == 1 else None


def _servicios(neg, q):
    """«corte y tintura» → ["corte", "tintura"], si los dos están en Productos."""
    l = [re.sub(r"(?i)^(?:el|la|un|una) ", "", x.strip()) for x in re.split(r"\s*,\s*|\s+y\s+", q) if x.strip()]
    return l if l and len(l) <= 6 and all(_producto(neg, x) for x in l) else []


def _propinas(neg, per):
    from . import preguntas
    l, titulo, *_ = preguntas.lapso_de(neg, per)
    l = [x for x in l if x["tipo"] == "venta" and re.search(r"\bpropinas?\b", N.llano(x["que"] or ""))]
    return preguntas._dice(f"{titulo} te dejaron {neg.plata(sum(x['monto'] for x in l))} de propina." if l else f"{titulo} no anotaste propinas.")


def entender(p, o, neg, pregunta):
    de = lambda m, g: o[m.start(g):m.end(g)]
    if m := re.fullmatch(rf"cuanto (?:hice|saque|junte|tuve|hubo|llevo|me dejaron|vendi|gane|recibi)(?: yo)? (?:de|en) propinas?(?: {N._PERIODO})?", p):
        return _propinas(neg, m["per"])
    if pregunta:
        return None
    if m := re.fullmatch(rf"(?P<l>en (?:la|el|una) (?:feria|puesto|local|evento|expo|fiesta)(?: de [a-z ]{{3,25}})?),? (?:hoy )?(?P<v>vendi|vendimos|hice|hicimos) (?P<r>\S.*)", p):
        r = de(m, "r")
        if re.fullmatch(_V, N.llano(r)):
            return f"vendí {r} {de(m, 'l').lower()}"
        return f"vendí {r}" if m["v"][0] == "v" else None
    for i, r in enumerate(_HIZO):
        if (m := r.fullmatch(p)) and (l := _servicios(neg, de(m, "q"))):
            c = re.sub(r"(?i)^(?:la |el |don |doña |dona )(?=[A-ZÁÉÍÓÚÑ])", "", de(m, "c"))
            if not (neg.contacto(c) or c[:1].isupper()) or i == 3 and len(l) < 2 or re.search(rf"\b(?:hoy|manana|ayer|{'|'.join(N._DIAS)})\b", N.llano(c)) or i == 3 and N.para_cuando(o):
                continue
            total = f" por {N.corto(N._valor(m))}" if m["v"] else ""
            if total and len(l) > 1:   # un solo precio por todo: se reparte entre las cosas
                return "vendí " + " y ".join("1 " + x for x in l) + total + " a " + c
            que = " y ".join("1 " + x for x in l)
            if i == 3 and not total:   # «corte y tintura para Ana»: no dice si ya está hecho
                return {"que": "falta", "texto": f"¿Cómo lo anoto para {c}?", "opciones": [{"texto": "Ya me lo pagó", "frase": f"le vendí a {c} {que}"}, {"texto": "Me lo debe", "frase": f"le vendí a {c} {que} fiado"}, {"texto": "Es un pedido", "frase": f"pedido de {c}: {que}"}]}
            return f"le vendí a {c} " + " y ".join("1 " + x for x in l) + total
    if re.match(r"(?:le )?vend(?:i|imos) ", p) and (m := _PARTE.fullmatch(p)) and (x := _producto(neg, m["q"])) and x["unidad"] in _UNIDAD:
        n = {"m": "medio", "t": "tres cuartos", "3": "tres cuartos"}.get(m["n"][0], "un cuarto")
        return f"{de(m, 'a')}{n} {_UNIDAD[x['unidad']]} de {de(m, 'q')}{de(m, 'r') if m['r'] else ''}"
    return None
