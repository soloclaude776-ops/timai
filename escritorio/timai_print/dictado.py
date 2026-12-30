"""Lo que se dice hablando y no hace a la cuenta: «eh, bueno, Timai, anotame que vendí tres panes, por favor».
También las horas en palabras («a las cinco y media de la tarde») y los signos puestos como salgan («1200$», «+1200 torta»)."""
import re

from . import negocio as N

_VERBO = r"(?:le |les |me |te )?(?:vend|gast|compr|pagu|pague|cobr|fie\b|regal|saqu|puse|retir)"
_ORDEN = r"(?:hoy|ayer|anteayer|anot|registr|(?:quiero|quisiera|necesito|podes)(?: que)?(?: me)? (?:anot|registr|saber)|cuant|quien|que |cual|como |turno|cita|reserva|pedido|encargo|borr|deshac|cancel|correg|cambi|agreg|sum|recorda|venta|gasto|\S+ (?:me |nos )?(?:pago|debe|compro|encargo)\b|" + _VERBO + ")"
_RELLENO = re.compile(rf"(?:(?:eh+|e+m+|mm+|este|bueno|bien|ah|a ver|che|hola|buenas(?: tardes| noches)?|buen dia|dale|ok|mira|escucha|perdon|timai|por favor|porfa)[\s,.:;!…]+)+(?={_ORDEN})")
_COLA = re.compile(r"(?:(?:\s*,\s*|\s+)(?:por favor|porfa(?:vor)?|gracias|muchas gracias)|\s*,\s*(?:timai|che|dale)|(?<! a)(?<! de)(?<! con)(?<!para)(?<! en)\s+timai)+(?P<fin>[\s.!?]*)$")
_PEDIR = r"(?:(?:quiero|quisiera|necesito|podes|me podes|te pido)\s+(?:que\s+)?)?(?:(?:me\s+)?(?:anot|registr|agreg|carg|sum|pon)(?:a|as|ame|ar|arme|es|e|eme|er|erme)\b\s*:?\s*)"
_VENTA = re.compile(rf"(?:{_PEDIR})(?:una|la|otra)\s+venta\s+(?:de|por)\s+")
_GASTO = re.compile(rf"(?:{_PEDIR})(?:un|el|otro)\s+gasto\s+(?:de|por)\s+(?=\$?\d|mil\b|cien|dosc|tresc|cuatroc|quin|seisc|setec|ochoc|novec)")
_PELADO = re.compile(rf"(?:quiero|quisiera|necesito|podes|me podes|te pido)\s+(?:que\s+)?(?:me\s+)?anot(?:ar|arme|es)\s+que\s+(?={_ORDEN})")
_BORRA = re.compile(r"(?:no+|uy|ay|perdon|me equivoque|mal)[\s,.]+(?=(?:borr|deshac|cancel|sac)a\w*\b)")
_DESPUES = re.compile(rf"(?:\s*[,;.]\s*|\s+)(?:y\s+)?(?:despues|luego|tambien|ademas)\s+(?=(?:tambien\s+)?{_VERBO})")
_NUM = {"una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14, "quince": 15, "dieciseis": 16,
        "diecisiete": 17, "dieciocho": 18, "diecinueve": 19, "veinte": 20, "veintiuna": 21, "veintidos": 22, "veintitres": 23}
_H = "|".join(sorted(_NUM, key=len, reverse=True))
_MIN = {"media": 30, "cuarto": 15, "treinta": 30, "quince": 15, "diez": 10, "cinco": 5, "veinte": 20, "veinticinco": 25, "cuarenta": 40, "cuarenta y cinco": 45, "cincuenta": 50}
_M = "|".join(sorted(_MIN, key=len, reverse=True))
_FIN = r"(?=$|[\s]*[,.;?!]|\s+(?:de|por|en|para|con|hoy|manana|pasado|el|hs|horas|y|se|viene|a)\b)"
_HORA = re.compile(rf"\b(?P<a>(?:a|para|tipo|desde|hasta) las? )(?P<h>{_H}|\d{{1,2}})(?: (?P<s>y|menos)? ?(?P<m>{_M}))?(?: en punto)?{_FIN}")
_HORA_AVISO = re.compile(_HORA.pattern.replace(_FIN, r"(?=$|\W)"))
_HORA_SOLA = re.compile(rf"(?<!las )(?<!la )(?<![\d:.])\b(?P<h>{_H}|\d{{1,2}})(?: (?P<s>y|menos) (?P<m>media|cuarto))?(?= de la (?:tarde|noche|manana)\b)")
_ANTES = re.compile(r"(?P<c>hoy|ayer|anteayer|(?:en )?(?:este|esta|el|la) (?:mes|semana|ano)(?: pasad[oa])?),? (?P<q>(?:cuant|quien|que |a quien)[^?]*)(?P<f>\??)")   # «este mes cuánto vendí»
_AVISO = re.compile(r"(?P<v>(?:recorda|avisa)(?:me|nos|r)?) (?P<c>(?:(?:hoy|manana) )?a las? \d{1,2}(?::\d\d)?(?: de la (?:manana|tarde|noche))?) (?P<que>que )?(?:de )?(?P<q>(?!de |en |por |para |del )[^?]{3,})")
_MEDIO = re.compile(rf"\b(?P<n>\d+|{_H}) y medi[oa] (?P<u>kilos?|litros?|metros?|docenas?|horas?)\b")
_CORTES = re.compile(r"(?:hola|buenas|buen dia|buenas tardes|buenas noches|(?:muchas |mil )?gracias|ok|oka|okey|listo|dale|bien|genial|perfecto|joya|buenisimo|si|no|ya esta|eso es todo|nada|nada mas|chau|adios|hasta manana)(?:[\s,]+(?:timai|gracias|che))*")


def _cambia(o, patron, por):
    """re.sub sobre el texto con tildes, buscando en el texto sin ellas."""
    p, fin, r = N.llano(o), 0, []
    for m in patron.finditer(p):
        nuevo = por(m) if callable(por) else por
        if nuevo is None:
            continue
        r += [o[fin:m.start()], nuevo]
        fin = m.end()
    return "".join(r) + o[fin:]


def _hora(m):
    h = _NUM.get(m["h"]) or int(m["h"])
    minutos = _MIN[m["m"]] if m["m"] else 0
    if not m["h"].isdigit() or m["m"]:
        if m["s"] == "menos":
            h, minutos = (h - 1 or 12), 60 - minutos
        a = m.groupdict().get("a") or "a las "
        return f"{a}{h}" + (f":{minutos:02d}" if minutos else "") if h < 24 else None
    return None if "a" in m.groupdict() else f"a las {h}"


def limpio(texto):
    """La misma frase sin las vueltas de hablar. Si es larga o tiene renglones (un pedido pegado), no la toca."""
    o = str(texto or "")
    if len(o) > 300 or "\n" in o.strip() or "•" in o or cortesia(o):
        return texto
    o = re.sub(r"\s+", " ", o).strip()
    for patron in (_RELLENO, _BORRA, _RELLENO):
        if m := patron.match(N.llano(o)):
            o = o[m.end():]
    if (m := _COLA.search(N.llano(o))) and m.start() > 3:
        o = o[:m.start()] + m["fin"].strip()
    for patron, por in ((_PELADO, ""), (_VENTA, "vendí "), (_GASTO, "gasté ")):
        if m := patron.match(N.llano(o)):
            o = por + o[m.end():]
    o = _cambia(o, _DESPUES, " y ")
    o = _cambia(o, _HORA, _hora)
    if re.match(r"(?:recorda|avisa)", N.llano(o)):   # «recordame a las cinco llamar a Ana»
        o = _cambia(o, _HORA_AVISO, _hora)
    if re.search(r"\b(?:turno|cita|reserva|visita|entrega|clase|recorda\w*)\b", N.llano(o)):
        o = _cambia(o, _HORA_SOLA, _hora)
    if re.fullmatch(r"(?:borra|cancela|saca)(?:me)? (?:la|el) ultim[oa][.!]?", N.llano(o)):
        o = "borrá lo último"
    if m := _AVISO.fullmatch(N.llano(o)):   # la hora al final, que es donde se la busca
        o = f"Recordame {'que ' if m['que'] else ''}{o[m.start('q'):m.end('q')]} {o[m.start('c'):m.end('c')]}"
    if m := _ANTES.fullmatch(N.llano(o)):
        o = f"{o[m.start('q'):m.end('q')].strip()} {o[m.start('c'):m.end('c')].lower()}{m['f']}"
    o = _cambia(o, _MEDIO, lambda m: f"{m['n']} {m['u']} y {'media' if m['u'][0] in 'dh' else 'medio'}")
    o = re.sub(r"(?<![\d.,$])(\d+(?:[.,]\d+)*) ?\$(?!\d)", r"$\1", o)
    if m := re.fullmatch(r"([+-]) ?\$?(\d+(?:[.,]\d+)*)(?: (?:de |en |por )?([^\d+*/=-]{2,60}))?", o):
        plata, que = m[2], (m[3] or "").strip()
        o = (f"vendí {que} por {plata}" if que else f"vendí {plata}") if m[1] == "+" else f"gasté {plata}" + (f" en {que}" if que else "")
    return o


def cortesia(texto):
    """«Gracias», «hola», «listo»: no es para anotar. Lo que se contesta, o ""."""
    p = re.sub(r"[.!¡,\s]+$", "", N.llano(str(texto or ""))).strip(" ¡")
    if not _CORTES.fullmatch(p):
        return ""
    return "De nada." if "gracias" in p else "Hola. Decime qué anoto." if re.match(r"hola|buen", p) and p != "buenisimo" else "Chau." if re.match(r"chau|adios|hasta", p) else "Dale."
