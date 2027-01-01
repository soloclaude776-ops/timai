"""Los que pagan por mes (clases, gimnasio, abonos): «Sofía paga 2000 por mes el 5», «Sofía me pagó el mes», «¿quién no me pagó este mes?». Sin IA: los nombres no salen de la PC.

En el contacto se guarda «monto/día/desde» (centésimos, 0 si no tiene día, AAAA-MM). Lo que pagó sale de las ventas «Mensualidad de enero 2027»: si una se borra, ese mes vuelve a faltar."""

import re
from calendar import monthrange
from datetime import date

from . import negocio as N

_V = N._N.format("v")
_MES = "|".join([*N._MESES, "septiembre"])
_C = r"(?P<c>[^\d$,:?]{2,40}?)"
_CADA = r"(?:por mes|al mes|mensual(?:es)?|cada mes|todos los meses|de mensualidad)"
_DIA = rf"(?:,? {_CADA})?(?:,? (?:y )?(?:(?:me )?(?:lo )?paga )?(?:el |los )(?:dia )?(?P<dia>\d{{1,2}})(?: de cada mes)?)"
_ES = r"(?:mensualidad|abono|cuota mensual|cuota del mes)"
_PONE = [re.compile(x) for x in (
    rf"{_C} (?:me )?(?:paga|pagaria|va a pagar|tiene que pagar(?:me)?) {_V}(?: pesos)?(?: {_CADA}(?:{_DIA})?|,? (?:el |los )(?:dia )?(?P<dia2>\d{{1,2}}) de cada mes)",
    rf"(?:le )?cobro {_V}(?: pesos)? {_CADA} a {_C}(?:{_DIA})?", rf"(?:le )?cobro a {_C} {_V}(?: pesos)? {_CADA}(?:{_DIA})?",
    rf"(?:la |el )?{_ES} de {_C} (?:es|son|sale|pasa a|queda en)(?: de)? {_V}(?: pesos)?(?:{_DIA})?")]
_PAGO = re.compile(rf"{_C} (?:ya )?(?:me |nos )?(?:pago|abono) (?:el mes|este mes|la mensualidad|el abono|la cuota(?: del mes)?|(?:el mes de |la mensualidad de |la cuota de )?(?P<m>{_MES}))(?: entero| completo)?(?:{N._COMO.replace('(?:en', ' (?:en', 1)})?")
_FALTAN = re.compile(rf"(?:(?:a )?quien(?:es)?|que alumnos|que clientes|que socios) (?:(?:todavia )?no (?:me |nos )?(?:pago|pagaron|abono|abonaron)(?: todavia)?|(?:me |nos )?(?:falta|faltan) (?:por )?pagar|(?:me |nos )?deben?) (?:el mes|este mes|la mensualidad|el abono|la cuota)")
_TODOS = re.compile(rf"(?:ver |mostrame |cuales son )?(?:las |mis |los )?(?:mensualidades|abonos|pagos mensuales)|(?:quien(?:es)?|que (?:alumnos|clientes|socios)) (?:me |nos )?pagan? {_CADA}|cuanto (?:cobro|me pagan) de mensualidades|cuanto (?:cobro|me entra) {_CADA}(?: de mensualidades)")
_CUANTO = re.compile(rf"cuanto (?:me )?paga {_C}(?: {_CADA})?")
_SACA = [re.compile(x) for x in (rf"{_C} (?:ya no|no) (?:me )?paga mas(?: {_CADA})?|(?P<c2>[^\d$,:?]{{2,40}}?) ya no (?:me )?paga(?: {_CADA})", rf"(?:saca|borra|quita|elimina)(?:me|r|le)? (?:la |el )?{_ES} (?:de|a) {_C}")]


_JUNTOS = re.compile(r"(?P<l>[^\d$:?]{2,40}?(?:, [^\d$:?]{2,40}?)*) y (?P<u>[^\d$,:?]{2,40}?) (?:ya )?(?:me |nos )?pagaron (?:el mes|este mes|la mensualidad|el abono|la cuota)")
_PLATA = re.compile(rf"{_C} (?:ya )?(?:me |nos )?(?:pago|dio|abono) {_V}(?: pesos)?(?P<mes> (?:del mes|de la mensualidad|del abono|de este mes|de la cuota))?")
_SUBE = re.compile(rf"(?:subi|subile|aumenta|aumentale|bajale|cambiale|ponele) (?:(?:la |el )?{_ES} )?a {_C} a {_V}(?: pesos)?(?: {_CADA})?")
_SUBE_TODAS = re.compile(r"(?:subi|aumenta|subir|aumentar) (?:todas )?(?:las mensualidades|los abonos) (?:un |en un |el )?(?P<n>\d{1,3}) ?(?:%|por ciento)")


def leer(c):
    """(monto, día, desde) de un contacto, o None."""
    try:
        v, d, desde = str(c.get("mensual") or "").split("/")
        return (int(v), int(d), desde) if vale(c["mensual"]) else None
    except ValueError:
        return None


def vale(t):
    m = re.fullmatch(r"(\d{1,14})/(\d{1,2})/(\d{4})-(\d\d)", str(t))
    return bool(m and 0 < int(m[1]) <= N.TOPE and int(m[2]) <= 31 and 1 <= int(m[4]) <= 12 and 2000 <= int(m[3]) <= 2200)


def _sigue(mes, n=1):
    a, m = map(int, mes.split("-"))
    k = a * 12 + m - 1 + n
    return f"{k // 12}-{k % 12 + 1:02}"


def _nombre_mes(mes, hoy=None):
    a, m = mes.split("-")
    return N._MESES[int(m) - 1] + (f" {a}" if hoy and int(a) != hoy.year else "")


def _detalle(mes):
    return f"Mensualidad de {_nombre_mes(mes)} {mes[:4]}"


def faltan(neg, c, hoy=None):
    """Los meses sin pagar, del más viejo a este."""
    x, este = leer(c), (hoy or date.today()).isoformat()[:7]
    if not x:
        return []
    pagos = {m["que"] for m in neg.a._leer("SELECT que FROM neg_movimientos WHERE contacto_id=? AND tipo='venta' AND que LIKE 'Mensualidad de %'", c["id"])}
    l, mes = [], max(x[2], _sigue(este, -24))
    while mes <= este:
        if _detalle(mes) not in pagos:
            l.append(mes)
        mes = _sigue(mes)
    return l


def debe_el_mes(neg, c):
    """¿«Pagó el mes» es el mes, aunque deba otra cosa? No, si ya está anotado y lo que debe es el resto de ese mes."""
    return bool(faltan(neg, c)) or not neg.a._uno("SELECT 1 AS x FROM neg_movimientos WHERE contacto_id=? AND tipo='venta' AND que LIKE 'Mensualidad de %'", c["id"])


def _vence(mes, dia):
    a, m = map(int, mes.split("-"))
    return date(a, m, min(dia, monthrange(a, m)[1]))


def _y(l):
    return l[0] if len(l) == 1 else ", ".join(l[:-1]) + " y " + l[-1]


def para_ver(neg, hoy=None):
    """Lo que se muestra en Clientes: {id: «Paga $2.000 por mes · falta diciembre»}."""
    hoy, r = hoy or date.today(), {}
    for c in neg.contactos():
        if x := leer(c):
            todos = faltan(neg, c, hoy)
            l = [m for m in todos if not x[1] or _vence(m, x[1]) <= hoy]   # el que paga el 5 no está atrasado el 1
            r[c["id"]] = f"Paga {neg.plata(x[0])} por mes" + (f", el {x[1]}" if x[1] else "") + (f" · falta {_y([_nombre_mes(m, hoy) for m in l[-3:]])}" if l else " · todavía no le toca" if todos else " · al día")
    return r


def para_avisar(neg, hoy):
    """(los que pagan hoy, los que quedaron sin pagar ayer o hace una semana)."""
    de_hoy, tarde = [], []
    for c in neg.contactos():
        x = leer(c)
        if x and x[1]:
            dias = {(hoy - _vence(m, x[1])).days for m in faltan(neg, c, hoy)}
            if 0 in dias:
                de_hoy.append(f"{c['nombre']} ({neg.plata(x[0])})")
            elif dias & {1, 7}:
                tarde.append(f"{c['nombre']} ({neg.plata(x[0])})")
    corta = lambda l: ", ".join(l[:4]) + (f" y {len(l) - 4} más" if len(l) > 4 else "")
    return ([f"Hoy te {'paga' if len(de_hoy) == 1 else 'pagan'} el mes {corta(de_hoy)}."] if de_hoy else []) + ([f"Todavía no te {'pagó' if len(tarde) == 1 else 'pagaron'} el mes {corta(tarde)}."] if tarde else [])


def entender(p, o, neg, pregunta, hoy=None):
    hoy = hoy or date.today()
    de = lambda m, g: o[m.start(g):m.end(g)]
    dice, falta = lambda t: {"que": "dice", "texto": t}, lambda t, **k: {"que": "falta", "texto": t, **k}
    if not re.search(r"\b(?:mes|meses|mensual\w*|abonos?|cuota|pago|abono|paga|pagaron|subile|aumentale|bajale|cambiale|ponele)\b", p):
        return None
    if _FALTAN.fullmatch(p):
        con = [(c, faltan(neg, c, hoy)) for c in neg.contactos() if leer(c)]
        if not con:
            return None if "deb" in p else falta("Todavía no anotaste quién te paga por mes. Decime, por ejemplo: «Ana paga 2000 por mes el 5».")
        l = [(c, f) for c, f in con if f]
        if not l:
            return dice("Ya te pagaron todos el mes.")
        total = sum(leer(c)[0] * len(f) for c, f in l)
        return dice(f"Falta que te {'pague' if len(l) == 1 else 'paguen'} {neg.plata(total)}:\n" + "\n".join(f"• {c['nombre']}: {neg.plata(leer(c)[0] * len(f))} ({_y([_nombre_mes(m, hoy) for m in f])})" for c, f in l[:30]))
    if _TODOS.fullmatch(p):
        v, l = para_ver(neg, hoy), [c for c in neg.contactos() if leer(c)]
        if not l:
            return falta("Todavía no anotaste quién te paga por mes. Decime, por ejemplo: «Ana paga 2000 por mes el 5».")
        return dice(f"Te {'paga' if len(l) == 1 else 'pagan'} {neg.plata(sum(leer(c)[0] for c in l))} por mes:\n" + "\n".join(f"• {c['nombre']}: {v[c['id']][5:]}" for c in l[:30]))
    if (m := _CUANTO.fullmatch(p)) and (c := neg.contacto(de(m, "c"))) and leer(c):
        return dice(f"{c['nombre']}: {para_ver(neg, hoy)[c['id']][0].lower()}{para_ver(neg, hoy)[c['id']][1:]}.")
    if pregunta:
        return None
    if m := _JUNTOS.fullmatch(p):
        cs = [neg.contacto(x.strip()) for x in [*de(m, "l").split(","), de(m, "u")]]
        if not all(c and leer(c) for c in cs) or len({c["id"] for c in cs}) < len(cs):
            return None
        al_dia = [c["nombre"] for c in cs if not faltan(neg, c, hoy)]
        return falta(f"{_y(al_dia)} ya {'estaba' if len(al_dia) == 1 else 'estaban'} al día. Decime solo quién te pagó ahora.") if al_dia else {"que": "mensual", "varios": [{"contacto": c["id"], "mes": faltan(neg, c, hoy)[0]} for c in cs]}
    if m := _SUBE_TODAS.fullmatch(p):
        return {"que": "mensual", "sube": int(m["n"])} if any(leer(c) for c in neg.contactos()) and 0 < int(m["n"]) <= 300 else None
    if (m := _SUBE.fullmatch(p)) and (c := neg.contacto(de(m, "c"))) and leer(c):
        return {"que": "mensual", "quien": c["nombre"], "monto": round(N._valor(m) * 100), "dia": 0}
    if (m := _PLATA.fullmatch(p)) and (c := neg.contacto(de(m, "c"))) and (x := leer(c)) and c["me_debe"] <= 0 and (l := faltan(neg, c, hoy)):
        v = round(N._valor(m) * 100)
        if v == x[0]:
            return {"que": "mensual", "contacto": c["id"], "mes": l[0], "medio": ""}
        if m["mes"] and v < x[0]:
            return {"que": "mensual", "contacto": c["id"], "mes": l[0], "medio": "", "parte": v}
        if v < x[0]:
            return falta(f"¿Es una parte de {_nombre_mes(l[0], hoy)}? {c['nombre']} paga {neg.plata(x[0])} por mes.", opciones=[{"texto": "Sí, una parte", "frase": f"{c['nombre']} me pagó {N.corto(v / 100)} del mes"}, {"texto": "No, es otra cosa", "frase": f"le cobré {N.corto(v / 100)} a {c['nombre']}"}])
    for r in _SACA:
        if (m := r.fullmatch(p)) and (c := neg.contacto(de(m, "c" if m["c"] else "c2"))) and leer(c):
            return {"que": "mensual", "contacto": c["id"], "saca": True}
    if m := next((x for r in _PONE if (x := r.fullmatch(p))), None):
        g = m.groupdict()
        dia, quien = int(g.get("dia") or g.get("dia2") or 0), de(m, "c")
        if dia > 31 or re.match(r"(?:me|se|le|no|yo|que|el|la|los|las|un|una|mi|ya|todos|cada|quien|cuanto)\b", N.llano(quien)):
            return None
        parecidos = [] if neg.contacto(quien) else [x["nombre"] for x in neg.contactos() if N.llano(x["nombre"]).startswith(N.llano(quien) + " ")]
        if parecidos:
            return falta(f"¿Quién? Tenés a {', '.join(parecidos[:4])}. Decimelo con el nombre completo.")
        return {"que": "mensual", "quien": quien, "monto": round(N._valor(m) * 100), "dia": dia}
    if (m := _PAGO.fullmatch(p)) and (c := neg.contacto(de(m, "c"))):
        x = leer(c)
        if not x:
            if c["cuotas"] or m["m"]:
                return None
            if c["me_debe"] > 0:
                return falta(f"{c['nombre']} te debe {neg.plata(c['me_debe'])}. ¿Te pagó eso?", opciones=[{"texto": "Sí, todo", "frase": f"{c['nombre']} me pagó todo"}])
            return falta(f"¿Cuánto te paga {c['nombre']} por mes? Decime, por ejemplo: «{c['nombre']} paga 2000 por mes» y después «{c['nombre']} me pagó el mes».")
        l, este = faltan(neg, c, hoy), hoy.isoformat()[:7]
        if m["m"]:
            n = 9 if m["m"] == "septiembre" else N._MESES.index(m["m"]) + 1
            mes = next((k for k in l if int(k[5:]) == n), None)
            if not mes:   # adelantado: hasta once meses
                mes = next(k for i in range(12) if int((k := _sigue(este, i))[5:]) == n)
                pagado = neg.a._uno("SELECT 1 AS x FROM neg_movimientos WHERE contacto_id=? AND tipo='venta' AND que=?", c["id"], _detalle(mes))
                if pagado:
                    return dice(f"Ya tenías anotado que {c['nombre']} pagó {_nombre_mes(mes, hoy)}.")
        elif l:
            mes = este if "este mes" in p and este in l else l[0]
        else:
            sigue = _nombre_mes(_sigue(max(este, _sigue(x[2], -1))))
            return falta(f"{c['nombre']} está al día. ¿Te pagó {sigue} por adelantado?", opciones=[{"texto": f"Sí, {sigue}", "frase": f"{c['nombre']} me pagó {sigue}"}])
        return {"que": "mensual", "contacto": c["id"], "mes": mes, "medio": N._cual_medio(m) if m["ef"] or m["co"] or m["medio"] else ""}
    return None


def hacer(neg, d, hoy=None):
    hoy = hoy or date.today()
    este = hoy.isoformat()[:7]
    if "varios" in d:
        return {"texto": "\n".join(hacer(neg, x, hoy)["texto"] for x in d["varios"])}
    if "sube" in d:
        l = [(c, leer(c)) for c in neg.contactos() if leer(c)]
        for c, (v, dia, desde) in l:
            neg.a._hacer("UPDATE neg_contactos SET mensual=? WHERE id=?", f"{min(round(v * (100 + d['sube']) / 1000) * 10, N.TOPE)}/{dia}/{desde}", c["id"])
        neg._cambio()
        return {"texto": f"Listo, subí un {d['sube']}% lo que te {'paga' if len(l) == 1 else 'pagan'} por mes:\n" + "\n".join(f"• {c['nombre']}: {neg.plata(leer(c)[0])}" for c in neg.contactos() if leer(c))}
    if "todos" in d:
        l = [(c, leer(c)) for c in neg.contactos() if leer(c)]
        for c, (_, dia, desde) in l:
            neg.a._hacer("UPDATE neg_contactos SET mensual=? WHERE id=?", f"{d['todos']}/{dia}/{desde}", c["id"])
        neg._cambio()
        return {"texto": f"Listo: {_y([c['nombre'] for c, _ in l[:12]])}{f' y {len(l) - 12} más' if len(l) > 12 else ''} {'paga' if len(l) == 1 else 'pagan'} {neg.plata(d['todos'])} por mes."}
    if "monto" in d:
        id, nuevo = (c["id"], False) if (c := neg.contacto(d["quien"])) else (neg._persona(d["quien"]), True)
        c = next(c for c in neg.contactos() if c["id"] == id)
        antes = leer(c)
        dia = d["dia"] or (antes[1] if antes else 0)
        desde = antes[2] if antes else _sigue(este) if dia and dia < hoy.day else este
        neg.a._hacer("UPDATE neg_contactos SET mensual=? WHERE id=?", f"{d['monto']}/{dia}/{desde}", id)
        neg._cambio()
        t = f"Anotado: {c['nombre']} te paga {neg.plata(d['monto'])} por mes" + (f", el {dia}. Ese día te aviso." if dia and neg.config.get("negocio").get("avisar", "9") else f", el {dia}." if dia else ".")
        if not antes:
            t += f" Empieza en {_nombre_mes(desde)}. Cuando te pague, escribí «{c['nombre']} me pagó el mes»."
        return {"texto": t + (" Agregué su nombre a Clientes." if nuevo else "")}
    c = next((c for c in neg.contactos() if c["id"] == d["contacto"]), None)
    if not c or not leer(c):
        return {"texto": "Esa persona ya no está."}
    if d.get("saca"):
        neg.a._hacer("UPDATE neg_contactos SET mensual='' WHERE id=?", c["id"])
        neg._cambio()
        return {"texto": f"Listo, {c['nombre']} ya no paga por mes. Lo que te pagó queda anotado."}
    v = leer(c)[0]
    if d.get("parte"):   # el mes queda fiado y lo que dio es un cobro: el resto lo debe
        neg.anotar("venta", v, _detalle(d["mes"]), 1, c["nombre"], 1, hoy.isoformat())
        neg.anotar("cobro", d["parte"], "", None, c["nombre"], 0, hoy.isoformat())
        return {"texto": f"Anotado: {c['nombre']} te pagó {neg.plata(d['parte'])} de {_nombre_mes(d['mes'], hoy)}. Te debe {neg.plata(v - d['parte'])}."}
    neg.anotar("venta", v, _detalle(d["mes"]), 1, c["nombre"], 0, hoy.isoformat(), medio=d.get("medio", ""))
    l, debe = faltan(neg, c, hoy), neg.contacto(c["nombre"])["me_debe"]
    return {"texto": f"Anotado: {c['nombre']} te pagó {_nombre_mes(d['mes'], hoy)}, {neg.plata(v)}." + (f" Le falta {_y([_nombre_mes(m, hoy) for m in l])}." if l else "" if debe > 0 else " Está al día.") + (f" Aparte te debe {neg.plata(debe)}." if debe > 0 else "")}
