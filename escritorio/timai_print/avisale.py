"""«Recordale a Marta», «avisale a Ana que ya está el pedido», «mandale un mensaje a Juan por el turno»: deja el WhatsApp escrito para que lo mande la persona. Sin IA y sin mandar nada solo."""

import re
from datetime import date

from . import mensual, negocio as N

_V = r"(?P<v>recordale|recorda(?:rle)?|avisale|avisarle|mandale|manda(?:rle)?|escribile|escribirle|decile|decirle)"
_M = r"(?: (?:un |el )?(?:mensaje|recordatorio|aviso|whatsapp|wsp))?"
_C = r"(?P<c>[^\d$,:?]{2,40}?)"
_DEUDA = re.compile(rf"{_V}{_M} a {_C}(?: (?:que (?:me |nos )?(?:debe|pague|tiene que pagar(?:me)?|page|falta pagar(?:me)?)(?: (?:lo que (?:me )?debe|la cuenta|la deuda|el mes|la mensualidad|la cuota|\$?[\d.]+))?|(?:de |por )?(?:la deuda|la cuenta|lo que (?:me )?debe|el mes|la mensualidad|la cuota)))?")
_TURNO = re.compile(rf"{_V}{_M} a {_C} (?:que tiene (?:un |el )?|(?:de |del |por el |por la |el |la |su ))(?:turno|cita|clase|consulta|sesion|reunion)(?: (?:de )?(?:hoy|manana|del? .{{2,20}}))?")
_QUE = re.compile(rf"{_V}{_M} a {_C} (?:que |diciendo(?:le)? que )(?P<q>(?:ya|hoy|manana|el|la|los|las|su|sus|esta|estan|tengo|tenemos|no|llego|llegaron|abrimos|cerramos|abro|cierro|cambio|cambiaron|hay|puede pasar|puede venir|voy|vamos|estoy|estamos)\b.{{2,300}})")


def _saluda(c):
    return f"¡Hola {c.split(' ')[0]}!"


def _listo(nombre, telefono, texto):
    return {"que": "mensaje", "para": nombre, "telefono": telefono or "", "mensaje": texto}


def entender(p, o, neg, pregunta, hoy=None):
    if pregunta or not re.match(_V, p):
        return None
    hoy = hoy or date.today()
    de = lambda m, g: o[m.start(g):m.end(g)]
    if re.match(rf"{_V}{_M} a (?:todos|todas|los|las|mi|mis|el|la|un|una)\b", p):
        return None
    if (m := _TURNO.fullmatch(p)) and (l := _turno(neg, de(m, "c"), hoy)):
        return l
    if (m := _DEUDA.fullmatch(p)) and (c := neg.contacto(de(m, "c"))):
        solo = p.endswith(N.llano(de(m, "c")))   # no dijo de qué: lo que haya pendiente
        if solo and m["v"].startswith(("avis", "mand", "dec")) and not re.search(r"\b(?:mensaje|recordatorio|aviso|whatsapp|wsp)\b", p):
            return None
        hola = f"Hola {c['nombre'].split(' ')[0]}, ¿cómo estás?"
        if c["me_debe"] > 0:
            return _listo(c["nombre"], c["telefono"], f"{hola} Te recuerdo que quedó pendiente {neg.plata(c['toca'] or c['me_debe'])}. Cuando puedas, avisame. ¡Gracias!")
        if x := mensual.faltan(neg, c, hoy):
            v = mensual.leer(c)[0] * len(x)
            return _listo(c["nombre"], c["telefono"], f"{hola} Te recuerdo {'la mensualidad' if len(x) == 1 else 'las mensualidades'} de {mensual._y([mensual._nombre_mes(k, hoy) for k in x])}: {neg.plata(v)}. ¡Gracias!")
        return (solo and _turno(neg, de(m, "c"), hoy)) or {"que": "dice", "texto": f"{c['nombre']} está al día, no te debe nada." if not solo else f"{c['nombre']} no te debe nada ni tiene turno. Decime qué le querés avisar, por ejemplo: «avisale a {c['nombre']} que ya está el pedido»."}
    if m := _QUE.fullmatch(p):
        quien = de(m, "c")
        c = neg.contacto(quien)
        if not c and not quien[:1].isupper():
            return None
        nombre, q = c["nombre"] if c else N._nombre(quien), de(m, "q").strip().rstrip(".")
        cola = f" Podés pasar a buscarl{'a' if 'lista' in N.llano(q) else 'o'} cuando quieras." if re.match(r"(?:ya )?esta(?: list[oa])? (?:el|tu|su) (?:pedido|encargo|auto|coche|camioneta|moto|bici|bicicleta|celular|celu|compu|computadora|notebook|tele|televisor|heladera|lavarropas|maquina)$", N.llano(q)) else ""
        q = re.sub(r"(?i)\bsu(s?) (?=pedido|encargo|torta|turno|ropa|auto|moto|cuenta)", r"tu\1 ", q)
        q = re.sub(r"(?i)^puede (pasar|venir)", r"podés \1", q)
        return _listo(nombre, c["telefono"] if c else "", f"{_saluda(nombre)} Te {'recuerdo' if m['v'].startswith('record') else 'aviso'} que {q}.{cola}")
    return None


def _turno(neg, quien, hoy):
    l = sorted((x for x in neg._turnos_de(N._nombre(quien)) if x["para"] and x["para"] >= hoy.isoformat()), key=lambda x: (x["para"], x["hora"] or ""))
    if not l:
        return None
    x, c = l[0], neg.contacto(quien)
    dia, cita = N.dia_dicho(x["para"]), N.llano(x["texto"]).split(" ")[0]
    dia = f"de {dia}" if dia in ("hoy", "mañana", "pasado mañana") else f"d{dia}" if dia.startswith("el ") else dia
    return _listo(c["nombre"] if c else N._nombre(quien), c["telefono"] if c else "", f"{_saluda(N._nombre(quien))} Te recuerdo {'tu' if cita == 'turno' else 'la'} {cita} {dia}{' a las ' + x['hora'] if x['hora'] else ''}. Si no podés, avisame y lo cambiamos.")


def hacer(neg, d):
    return {"texto": f"Te dejé listo el mensaje para {d['para']}. Lo mandás vos: «{d['mensaje']}»", "mensaje": {"para": d["para"], "telefono": d["telefono"], "texto": d["mensaje"]}}
