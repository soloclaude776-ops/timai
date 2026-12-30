"""Seguir la venta que se acaba de anotar: «y 3 cocas», «agregale un budín a 200», «lo mismo para Juan». Sin IA."""

import re
import time

from . import conversa, mezclas, negocio as N

_K = rf"(?:\d{{1,4}}|{'|'.join(N.CANT)})"
_MAS = re.compile(rf"(?:(?:ah |ah, )?y(?: tambien| ademas)?|tambien|ademas|(?:y )?(?:agregale|sumale|agrega|suma|anotale|ponele)(?: tambien)?),? (?P<x>(?:media docena de |una docena de |{_K} )(?!(?:product|client|proveedor|gasto|turno|pedido|nota|recordatorio|insumo|fijo|cita|clase|tarea)(?:e|o|a)?s?\b)[^?:]{{2,80}})")
_IGUAL = re.compile(r"(?:y )?(?:(?:lo mismo|igual|otro igual|otra igual)(?: (?:para|a) (?P<c>[^\d$,:?]{2,40}))?|otra vez(?: lo mismo)?|lo mismo (?:otra vez|de nuevo)|repeti(?:lo|me)? ?(?:eso|la venta|lo ultimo|la ultima venta)?)")
_TEL = re.compile(r"(?:anota|anotame|agenda|agendame|guarda|guardame) (?:el )?(?:telefono|celular|numero|whatsapp|cel|tel) (?:de |del )(?P<c>[^\d$,:+]{2,40}?)(?: que es(?: el)?| es(?: el)?)?:? (?P<t>\+?\d[\d ()-]{6,20})")
_VIVE = re.compile(r"(?:donde vive|cual es la direccion de|(?:la )?direccion de|donde queda la casa de) (?P<c>[^\d$,:?]{2,40})")
_ROBO = re.compile(rf"(?:(?:me |nos )(?:robaron|falta(?:n|ron)?|desaparecieron)|perdi|perdimos|se me perdieron) {N._N.format('v')}(?: pesos)?(?: (?:de|en) la caja)?")


def entender(p, o, neg, pregunta):
    de = lambda m, g: o[m.start(g):m.end(g)]
    if m := _VIVE.fullmatch(p):
        if not (c := neg.contacto(de(m, "c"))):
            return None
        l = [x for x in re.split(r"(?<=[.;])\s+|\n", c["nota"] or "") if re.search(r"\b(?:vive en|direccion)\b", N.llano(x))]
        return {"que": "dice", "texto": f"{c['nombre']}: {' '.join(l)}" if l else f"No tengo la dirección de {c['nombre']}. Decime, por ejemplo: «{c['nombre']} vive en Rivera 1234»."}
    if re.fullmatch(r"a quien(?:es)? (?:le |les )?(?:vendi|vendo) mas(?P<p>.*)", p):
        return mezclas._otra("¿quién me compró más" + (re.search(r"mas(.*)$", p)[1] or " este mes") + "?", neg)
    if pregunta:
        return None
    if (m := re.fullmatch(r"(?:agrega|agregame|suma|anota|crea) (?:a )?(?:un |una |el |la )?(?:nuev[oa] )?client[ea](?: nuev[oa])?:? (?:que se llama |llamad[oa] )?(?P<c>[^\d$,:?]{2,40})", p)) and not neg.contacto(de(m, "c")):
        return {"que": "cliente_nuevo", "nombre": N._nombre(de(m, "c")), "telefono": ""}
    if m := _TEL.fullmatch(p):
        c, tel = neg.contacto(de(m, "c")), m["t"].strip()
        return {"que": "telefono", "contacto": c["id"], "poner": tel} if c else {"que": "cliente_nuevo", "nombre": N._nombre(de(m, "c")), "telefono": tel}
    if m := _ROBO.fullmatch(p):
        return mezclas._otra(f"gasté {de(m, 'v')}{' mil' if (m.groupdict().get('vm') or '') in ('mil', 'k', 'luca', 'lucas') else ''} en {'robo' if 'rob' in p else 'plata que falta'}", neg)
    m, igual = _MAS.fullmatch(p), _IGUAL.fullmatch(p)
    if not (m or igual) or not (l := conversa._ultimos(neg)) or any(x["tipo"] != "venta" for x in l) or time.time() - (l[0]["creado"] or 0) > 900:
        return None
    nombre = lambda i: next((c["nombre"] for c in neg.contactos() if c["id"] == i), "")
    if m:
        quien = nombre(l[0]["contacto_id"]) if l[0]["contacto_id"] else ""
        r = N.entender(f"vendí {de(m, 'x')}{' a ' + quien if quien else ''}{' fiado' if l[0]['fiado'] and quien else ''}", neg)
        return r if r and r["que"] in ("movimiento", "varios", "falta") else None
    quien = N._nombre(de(igual, "c")) if igual["c"] else nombre(l[0]["contacto_id"]) if l[0]["contacto_id"] else ""
    if l[0]["contacto_id"]:   # «2 panes a Marta», «y 3 cocas»: todo lo que se llevó recién
        l = l + [x for x in neg.a._leer("SELECT * FROM neg_movimientos WHERE id<? AND contacto_id=? AND tipo='venta' AND creado>? ORDER BY id DESC", l[-1]["id"], l[0]["contacto_id"], l[0]["creado"] - 180)]
    if any(not x["que"] or not x["cantidad"] for x in l):
        return None
    return mezclas._lista(neg, *(f"vendí {N.corto(x['cantidad'])} {x['que']} por {N.corto(x['monto'] / 100)}{' a ' + quien if quien else ''}{' fiado' if x['fiado'] and quien else ''}" for x in reversed(l)))
