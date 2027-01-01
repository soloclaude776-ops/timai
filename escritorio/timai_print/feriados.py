"""Feriados de Uruguay y fiestas que cambian de fecha, calculados: la IA los dice de memoria y les erra. Lo usan la PC y el celular.

Ley 16.805 (con la 17.414): los que no están exceptuados se corren. Sábado, domingo o lunes, quedan; martes y miércoles pasan al lunes anterior; jueves y
viernes, al siguiente. No laborables pagos: 1/1, 1/5, 18/7, 25/8, 25/12 y, cada cinco años, el 1/3 (cambio de gobierno).
"""

import re
from datetime import date, timedelta

DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "setiembre", "octubre", "noviembre", "diciembre")


def pascua(a):
    b, c = divmod(a, 100)
    n, d, e = a % 19, *divmod(b, 4)
    h = (19 * n + b - d - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    i, k = divmod(c, 4)
    j = (32 + 2 * e + 2 * i - h - k) % 7
    m, r = divmod(h + j - 7 * ((n + 11 * h + 22 * j) // 451) + 114, 31)
    return date(a, m, r + 1)


def _corrido(f):
    return f + timedelta(days={1: -1, 2: -2, 3: 4, 4: 3}.get(f.weekday(), 0))


def carnaval(a):
    return pascua(a) - timedelta(days=48)


def turismo(a):
    return pascua(a) - timedelta(days=6)


def madre(a):   # segundo domingo de mayo
    f = date(a, 5, 1)
    return f + timedelta(days=(6 - f.weekday()) % 7 + 7)


def del_anio(a):
    """[(primer día, último día, nombre, ¿no laborable pago?, fecha original si se corrió)]"""
    l = [(date(a, 1, 1), "Año Nuevo", True), (date(a, 1, 6), "Reyes", False), (date(a, 5, 1), "Día de los Trabajadores", True), (date(a, 6, 19), "natalicio de Artigas", False),
         (date(a, 7, 18), "Jura de la Constitución", True), (date(a, 8, 25), "Declaratoria de la Independencia", True), (date(a, 11, 2), "Día de los Difuntos", False), (date(a, 12, 25), "Navidad", True)]
    if a % 5 == 0:
        l.append((date(a, 3, 1), "cambio de gobierno", True))
    r = [(f, f, n, p, None) for f, n, p in l]
    for m, d, n in ((4, 19, "Desembarco de los 33 Orientales"), (5, 18, "Batalla de Las Piedras"), (10, 12, "Día de la Raza")):
        f = date(a, m, d)
        r.append((_corrido(f), _corrido(f), n, False, f if _corrido(f) != f else None))
    r += [(carnaval(a), carnaval(a) + timedelta(days=1), "Carnaval", False, None), (turismo(a), turismo(a) + timedelta(days=4), "Semana de Turismo", False, None)]
    return sorted(r)


def _dia(f, con_anio=None):
    return f"{DIAS[f.weekday()]} {f.day} de {MESES[f.month - 1]}" + (f" de {f.year}" if con_anio and f.year != con_anio else "")


def _cuando(x, hoy, anio=True):
    a, b, n, pago, era = x
    d = _dia(a, hoy.year if anio else None) if a == b else f"{'del ' if n != 'Carnaval' else ''}{_dia(a)} {'al' if n != 'Carnaval' else 'y'} {_dia(b, hoy.year if anio else None)}"
    return d + f", {n}" + (f" (es el {era.day}, se corre)" if era else "") + (": no se trabaja, es pago" if pago else "")


def _faltan(f, hoy):
    n = (f - hoy).days
    return "hoy" if n == 0 else "mañana" if n == 1 else f"en {n} días"


_ACA = r"(?: (?:en|de|del|aca en) (?:el )?(?:uruguay|aca|pais))?"
_ES = r"(?:va a ser |es |hay |sera |cae |toca )?"


def contestar(p, hoy, uruguay=True):
    """`p`: la pregunta en minúsculas y sin tildes. Sin saber que está en Uruguay, solo si lo nombra."""
    p = re.sub(r"^(?:(?:che|timai|por favor|me decis|decime|sabes|hola|y)[, ]+)+", "", p)
    if "feriado" not in p or not (uruguay or re.search(r"\buruguay\b", p)):
        return None
    if m := re.fullmatch(r"cuantos (?:dias )?feriados?(?: (?P<t>no laborables?|pagos|laborables?))?(?: (?:pagos|hay|tiene|tenemos|son))?(?: (?:en|tiene) uruguay)?(?: (?:por|al|en el|en|este) (?:ano|(?P<y>20\d\d)))?[?. ]*", p):
        a = int(m["y"] or hoy.year)
        l = del_anio(a)
        no, si = [x for x in l if x[3]], [x for x in l if not x[3]]
        if (m["t"] or "").startswith("laborable"):
            return f"En {a} hay {len(si)} fechas de feriado laborable: {', '.join(x[2] for x in si)}. Cada lugar decide si abre."
        return f"En {a} hay {len(no)} feriados no laborables y pagos en Uruguay: {', '.join(f'{x[2]} ({x[0].day}/{x[0].month})' for x in no)}. Los demás son laborables: cada lugar decide si abre."
    todos = [x for a in (hoy.year, hoy.year + 1, hoy.year + 2) for x in del_anio(a)]
    if re.fullmatch(rf"(?:(?:cuando|que dia|cual) {_ES}(?:el |los )?|que |cuanto (?:falta|queda) para (?:el |un )?|hay |(?:los |el )?)?(?:proxim[oa]s? )?(?:otro )?feriados?(?: (?:que )?(?:viene|vienen|sigue|hay|quedan?|es|mas cercano|proximo|proximos))?{_ACA}", p) and p not in ("feriado", "feriados", "hay feriado"):
        l = [x for x in todos if x[1] >= hoy][:4]
        x, n = l[0], (l[0][0] - hoy).days
        t = f"Hoy es feriado: {_cuando(x, hoy)}." if n <= 0 else f"El próximo es {'mañana, ' if n == 1 else ''}{_cuando(x, hoy)}." + (f" Faltan {n} días." if n > 1 else "")
        return t + "\n\nDespués vienen:\n" + "\n".join("- " + _cuando(y, hoy)[0].upper() + _cuando(y, hoy)[1:] for y in l[1:])
    if m := re.fullmatch(rf"(?:cuales son |cuando son |que |lista de |todos )?(?:los )?feriados(?: que)?(?: hay| quedan| van a haber| tiene)?{_ACA}(?: (?:(?:en|de|del|para) )?(?:el )?(?:ano )?(?P<q>\d{{4}}|este ano|ano que viene|proximo ano|{'|'.join(MESES)}|septiembre)(?: (?:de|del) (?P<y>\d{{4}}))?)?{_ACA}", p):
        q = (m["q"] or "este ano").replace("septiembre", "setiembre")
        mes = MESES.index(q) + 1 if q in MESES else 0
        a = int(m["y"] or (q if q.isdigit() else 0)) or (hoy.year + 1 if q in ("ano que viene", "proximo ano") or (mes and mes < hoy.month) else hoy.year)
        if not 2002 <= a <= 2099:
            return None
        l = [x for x in del_anio(a) if not mes or mes in (x[0].month, x[1].month)]
        if not l:
            return f"En {q} de {a} no hay feriados."
        return f"Feriados de {q + ' de ' if mes else ''}{a} en Uruguay:\n" + "\n".join("- " + (t := _cuando(x, hoy, False))[0].upper() + t[1:] for x in l)
    if m := re.fullmatch(rf"(?:el |este )?(?P<d>hoy|manana|pasado manana|pasado|lunes|martes|miercoles|jueves|viernes|sabado|domingo)(?: que viene)? {_ES}(?:un )?feriado{_ACA}|{_ES}feriado (?:el |este )?(?P<e>hoy|manana|pasado manana|pasado|lunes|martes|miercoles|jueves|viernes|sabado|domingo){_ACA}", p):
        d = m["d"] or m["e"]
        f = hoy + timedelta(days={"hoy": 0, "manana": 1, "pasado": 2, "pasado manana": 2}[d]) if d in ("hoy", "manana", "pasado", "pasado manana") else \
            hoy + timedelta(days=(["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"].index(d) - hoy.weekday() - 1) % 7 + 1)
        x = next((x for x in todos if x[0] <= f <= x[1]), None)
        if x:
            return f"Sí. {_dia(f).capitalize()} es {x[2]}" + (f" (es el {x[4].day}, se corre)" if x[4] else "") + (": no se trabaja y es pago." if x[3] else ". Es feriado laborable: cada lugar decide si abre.")
        s = next(x for x in todos if x[0] > f)
        return f"No, el {_dia(f)} no es feriado. El próximo es {'' if s[2] == 'Semana de Turismo' else 'el '}{_cuando(s, hoy)}."
    return None
