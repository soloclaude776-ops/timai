"""Las fechas para vender: «¿cuándo es el Día de la Madre?», «¿cuánto vendí para Reyes?» y el aviso una semana antes. Sin IA.

Los días salen de negocio.fechas_del_ano(), que los calcula."""

import re
from datetime import date, timedelta

from . import negocio as N

_DICHAS = (("Año Nuevo", r"ano nuevo|fin de ano"), ("Reyes", r"(?:dia de )?(?:los )?reyes(?: magos)?"), ("Día de los Enamorados", r"(?:dia de )?(?:los enamorados|san valentin)"), ("Carnaval", r"carnaval"),
           ("Día de la Mujer", r"dia de la mujer"), ("Pascua y Semana de Turismo", r"(?:las )?pascuas?|semana de turismo|semana santa|turismo"), ("Día de la Madre", r"dia de las? madres?"), ("Día del Abuelo", r"dia de(?:l| los) abuelos?"),
           ("Día del Padre", r"dia de(?:l| los) padres?"), ("Día del Niño", r"dia de(?:l| los| las) (?:nin[oa]s?|infancias?)"), ("Noche de la Nostalgia", r"(?:noche de )?la nostalgia"), ("Primavera", r"(?:dia de )?(?:la )?primavera"),
           ("Halloween", r"halloween|noche de brujas"), ("Navidad", r"navidad|nochebuena"))
_CUAL = "|".join(x for _, x in _DICHAS)
_CUANDO = re.compile(rf"(?:(?:decime |sabes )?(?:cuando|que dia|en que fecha) (?:es|cae|son)|cuanto(?:s dias)? falta(?:n)? para) (?:el |la |los |las )?(?P<f>{_CUAL})(?: (?:este|el proximo|el) ano)?")
_VENDI = re.compile(rf"cuanto (?:vendi|vendimos|hice|hicimos) (?:para|en|el|la|por|la semana de|en la semana de|los dias de)(?: el| la| los| las)? ?(?P<f>{_CUAL})(?: (?:del ano pasado|el ano pasado|pasad[oa]))?")


def _cual(dicho):
    return next(q for q, x in _DICHAS if re.fullmatch(x, dicho))


def _dia(d):
    return f"{N.dia_dicho(d.isoformat()).split(' ')[1]} {d.day} de {N._MESES[d.month - 1]}"


def ventas_de(neg, cual, hoy=None):
    """(día, lo vendido esa semana, hasta la fecha) de la última vez que pasó, o None si no tiene un día fijo."""
    hoy = hoy or date.today()
    l = [d for q, d in N.fechas_del_ano(date(hoy.year - 1, 1, 1)) if q == cual and d < hoy]
    if not l:
        return None
    d = l[-1]
    return d, sum(m["monto"] for m in neg.movimientos((d - timedelta(days=6)).isoformat(), d.isoformat()) if m["tipo"] == "venta")


def entender(p, o, neg, pregunta, hoy=None):
    hoy = hoy or date.today()
    if m := _CUANDO.fullmatch(p):
        cual = _cual(m["f"])
        q, d = next(x for x in N.fechas_del_ano(hoy) if x[0].startswith(cual))
        if "a confirmar" in q:
            return {"que": "dice", "texto": f"El {cual} es un domingo de {N._MESES[d.month - 1]}. Fijate cuál es este año, porque cambia."}
        n = (d - hoy).days
        el = "La" if cual in ("Noche de la Nostalgia", "Primavera") else "El" if cual.startswith("Día") else ""
        nombre = f"{el} {cual}".strip()
        return {"que": "dice", "texto": f"{nombre} es hoy." if not n else f"{nombre} es mañana." if n == 1 else f"{nombre} es el {_dia(d)}{f' de {d.year}' if d.year != hoy.year else ''}. Faltan {n} días."}
    if m := _VENDI.fullmatch(p):
        cual = _cual(m["f"])
        r = ventas_de(neg, cual, hoy)
        if not r:
            return None
        d, v = r
        return {"que": "dice", "texto": f"En la semana {'del' if cual.startswith('Día') else 'de la' if cual.startswith('Noche') else 'de'} {cual}, hasta el {d.day} de {N._MESES[d.month - 1]} de {d.year}, " + (f"vendiste {neg.plata(v)}." if v else "no hay ventas anotadas.")}
    return None


def para_avisar(neg, hoy, ya=""):
    """(clave, texto) del aviso de la fecha que viene, entre 7 y 5 días antes y una sola vez. («», «») si no hay."""
    for q, d in N.fechas_del_ano(hoy):
        clave = f"{q} {d.year}"
        if not 5 <= (d - hoy).days <= 7:
            continue
        if "a confirmar" in q or q == "Año Nuevo" or clave == ya or not neg.a._uno("SELECT 1 AS x FROM neg_movimientos LIMIT 1"):
            return "", ""
        el = "" if not q.startswith(("Día", "Noche")) else "el " if q.startswith("Día") else "la "
        antes = ventas_de(neg, q, hoy)
        return clave, f"Se viene {el}{q}: es el {_dia(d)}." + (f" La vez pasada, esa semana vendiste {neg.plata(antes[1])}." if antes and antes[1] else "") + f" Si querés, pedime «Armame una promo para {el}{q}»."
    return "", ""
