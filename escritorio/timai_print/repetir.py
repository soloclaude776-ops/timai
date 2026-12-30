"""Lo que se repite: «Juan tiene turno todos los martes a las 18», «todos los lunes comprar harina», «cada 15 días cortar el pasto». Se renueva solo. Sin IA.

La columna «repite» de la anotación: serie|cada cuánto|cuántas quedan a la vista|la última fecha que se anotó. Cada cuánto: 1, 7 o 15 días, o «m» y el día del mes."""

import re
import time
import uuid
from calendar import monthrange
from datetime import date, datetime, timedelta

from . import negocio as N

_D = "|".join(N._DIAS)
_H = r"(?P<h>,? a las? \d{1,2}(?::\d\d| y (?:media|cuarto))?(?: de la (?:manana|tarde|noche)| hs| horas)?)?"
_CADA = (rf"(?P<cada>(?:todos los dias|todas las (?:mananas|tardes|noches)|cada dia|(?:todos los|todas las|cada|los) (?P<dias>(?:{_D})(?:(?:,| y| y los) (?:{_D}))*)"
         r"|todas las semanas|cada semana|cada (?:15 dias|quince dias|dos semanas|2 semanas)|(?:todos los meses|cada mes)(?: el (?:dia )?(?P<dm>\d{1,2}))?|(?:todos )?(?:el|los) (?:dia )?(?P<dm2>\d{1,2}) de (?:cada mes|todos los meses)|todos los (?P<dm3>\d{1,2})))")
_Q = r"(?P<q>[a-zñ]{2,14}(?:ar|er|ir)(?:l[eao]s?|me|nos|se)?\b[^\d$:?]{0,80}?)"
_PONE = r"(?:(?:recordame|anota(?:me)?|agenda(?:me)?|avisame|tengo que|hay que)(?: que)?(?: tengo que| hay que)? )?"
_ANTES = re.compile(rf"{_PONE}{_CADA}{_H},? (?:tengo que |hay que )?{_Q}")
_DESPUES = re.compile(rf"{_PONE}{_Q} {_CADA}{_H}")
_BASTA = re.compile(r"(?:no me (?:recuerdes|avises) mas|no repitas mas|deja de (?:repetir|recordarme|avisarme)|ya no (?:me )?(?:repitas|recuerdes))(?: (?:de |lo de |que )?(?P<q>.{3,60}))?")
_FUERA = re.compile(r"(?P<c>[^\d$,:?]{2,40}?) (?:no viene mas|ya no viene(?: mas)?|dejo de venir|dejo las clases|se dio de baja|no va a venir mas)")


def leer(x):
    try:
        serie, paso, cuantas, ultima = (x.get("repite") or "").split("|")
        return (serie, paso, int(cuantas), date.fromisoformat(ultima)) if re.fullmatch(r"1|7|15|m(?:[1-9]|[12]\d|3[01])", paso) and re.fullmatch(r"\w{1,40}", serie) and 1 <= int(cuantas) <= 8 else None
    except (ValueError, AttributeError):
        return None


def vale(s):
    return leer({"repite": s}) is not None


def _dia_del_mes(a, m, d):
    a, m = a + (m - 1) // 12, (m - 1) % 12 + 1
    return date(a, m, min(d, monthrange(a, m)[1]))


def _sigue(paso, f):
    if paso[0] != "m":
        return f + timedelta(days=int(paso))
    d = int(paso[1:])
    este = _dia_del_mes(f.year, f.month, d)
    return este if este > f else _dia_del_mes(f.year, f.month + 1, d)


def dicho(x):
    """«cada martes», para mostrar."""
    if not (r := leer(x)):
        return ""
    return {"1": "todos los días", "15": "cada 15 días"}.get(r[1]) or (f"los {r[1][1:]} de cada mes" if r[1][0] == "m" else "cada " + ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")[r[3].weekday()])


def poner(neg, texto, paso, desde, hora="", cuantas=1):
    """Anota la serie: la primera (o las primeras) y deja dicho cómo sigue."""
    serie, f = uuid.uuid4().hex[:12], desde
    fechas = [f]
    while len(fechas) < cuantas:
        fechas.append(_sigue(paso, fechas[-1]))
    for f in fechas:
        id = neg.guardar_nota(texto, para=f.isoformat(), hora=hora)
        neg.a._hacer("UPDATE neg_notas SET repite=? WHERE id=?", f"{serie}|{paso}|{cuantas}|{fechas[-1].isoformat()}", id)
    return fechas


def renovar(neg, hoy=None):
    with neg.a._lock:   # el reloj y la pantalla pueden pedirlo a la vez
        nuevas = _renovar(neg, hoy or date.today())
    if nuevas:
        neg._cambio()
    return nuevas


def _renovar(neg, hoy):
    """Anota las que siguen. Lo que quedó sin hacer se ve atrasado hasta que toca la próxima, y ahí pasa a la próxima: no se juntan."""
    filas = neg.a._leer("SELECT * FROM neg_notas WHERE COALESCE(repite,'')<>'' ORDER BY id")
    if not filas:
        return 0
    series, nuevas = {}, 0
    for x in filas:
        if r := leer(x):
            series.setdefault(r[0], []).append((x, r))
    for serie, l in series.items():
        x, (_, paso, cuantas, _) = l[-1]
        ultima, vivas = max(r[3] for _, r in l), [x for x, _ in l if not x["hecha"]]
        antes = ultima
        if cuantas == 1:
            sigue = _sigue(paso, ultima)
            if vivas and sigue <= hoy:
                while _sigue(paso, sigue) <= hoy:
                    sigue = _sigue(paso, sigue)
                neg.a._hacer("UPDATE neg_notas SET para=? WHERE id=?", sigue.isoformat(), vivas[-1]["id"])
                ultima = sigue
            elif not vivas:
                while sigue < hoy:
                    sigue = _sigue(paso, sigue)
                neg.a._hacer("INSERT INTO neg_notas(texto, creado, para, hora, repite) VALUES(?,?,?,?,?)", x["texto"], time.time(), sigue.isoformat(), x["hora"], x["repite"])
                ultima = sigue
        else:
            tope = hoy + timedelta(days=int(paso) * cuantas - 1)
            while (sigue := _sigue(paso, ultima)) <= tope:
                if sigue >= hoy:
                    neg.a._hacer("INSERT INTO neg_notas(texto, creado, para, hora, repite) VALUES(?,?,?,?,?)", x["texto"], time.time(), sigue.isoformat(), x["hora"], x["repite"])
                ultima = sigue
        if ultima != antes:
            nuevas += 1
            neg.a._hacer("UPDATE neg_notas SET repite=? WHERE repite LIKE ?", f"{serie}|{paso}|{cuantas}|{ultima.isoformat()}", serie + "|%")
    return nuevas


def desmarcar(neg, id):
    """Se tildó por error: vuelve esa y se va la que se había anotado para después."""
    x = neg.a._uno("SELECT * FROM neg_notas WHERE id=?", int(id))
    if x and (r := leer(x)) and r[2] == 1 and x["para"]:
        neg.a._hacer("DELETE FROM neg_notas WHERE repite LIKE ? AND id>? AND hecha=0", r[0] + "|%", x["id"])
        neg.a._hacer("UPDATE neg_notas SET repite=? WHERE repite LIKE ?", f"{r[0]}|{r[1]}|1|{x['para']}", r[0] + "|%")


def basta(neg, id):
    """No se repite más: queda esta y se van las de después."""
    x = neg.a._uno("SELECT * FROM neg_notas WHERE id=?", int(id))
    if x and (r := leer(x)):
        neg.a._hacer("DELETE FROM neg_notas WHERE repite LIKE ? AND hecha=0 AND id<>? AND para>?", r[0] + "|%", x["id"], x["para"] or "")
        neg.a._hacer("UPDATE neg_notas SET repite='' WHERE repite LIKE ?", r[0] + "|%")
        neg._cambio()


def _desde(m, hora, hoy):
    """[(cada cuánto, primera fecha)]"""
    tarde = bool(hora) and hora <= datetime.now().strftime("%H:%M")
    if m["dias"]:
        r = []
        for t in dict.fromkeys(re.findall(_D, m["dias"])):
            f = hoy + timedelta(days=(N._DIAS.index(t) - hoy.weekday()) % 7)
            r.append(("7", f + timedelta(days=7) if f == hoy and tarde else f))
        return r
    if d := m["dm"] or m["dm2"] or m["dm3"]:
        if not 1 <= int(d) <= 31:
            return []
        f = _dia_del_mes(hoy.year, hoy.month, int(d))
        return [(f"m{int(d)}", f if f > hoy or f == hoy and not tarde else _dia_del_mes(hoy.year, hoy.month + 1, int(d)))]
    paso = "1" if re.search(r"dias$|dia$|mananas|tardes|noches", m["cada"]) and not re.search(r"15|quince", m["cada"]) else "7" if m["cada"] in ("todas las semanas", "cada semana") else f"m{hoy.day}" if "mes" in m["cada"] else "15"
    return [(paso, _sigue(paso, hoy) if tarde else hoy)]


def entender(p, o, neg, pregunta, hoy=None):
    if pregunta:
        return None
    hoy = hoy or date.today()
    if (m := _BASTA.fullmatch(p)):
        l = [x for x in neg.notas() if leer(x) and not x["hecha"]]
        q = N.llano(m["q"] or "")
        l = list({leer(x)[0]: x for x in reversed(l) if not q or q in N.llano(x["texto"])}.values())
        if len(l) == 1:
            return {"que": "repetir", "basta": l[0]["id"]}
        return {"que": "falta", "texto": "No encontré nada así que se repita." if not l else "¿Cuál no repito más?", "opciones": [{"texto": x["texto"][:40], "frase": f"no repitas más {x['texto'][:60]}"} for x in l[:5]] if 1 < len({N.llano(x['texto']) for x in l}) else []}
    if (m := _FUERA.fullmatch(p)) and neg._turnos_de(N._nombre(o[m.start("c"):m.end("c")])):
        return {"que": "conversa", "hace": "cortar", "de": N._nombre(o[m.start("c"):m.end("c")])}
    for r in (_ANTES, _DESPUES):
        if m := r.fullmatch(p):
            hora = N.una_hora(m["h"]) if m["h"] else ""
            if l := _desde(m, hora, hoy):
                q = o[m.start("q"):m.end("q")].strip(" ,.")
                return {"que": "repetir", "texto": q[:1].upper() + q[1:], "l": [(a, f.isoformat()) for a, f in l], "hora": hora}
    return None


def hacer(neg, d):
    if "basta" in d:
        x = neg.a._uno("SELECT * FROM neg_notas WHERE id=?", d["basta"])
        basta(neg, d["basta"])
        return {"texto": f"Listo, «{x['texto'].split(chr(10))[0][:80]}» no se repite más. Queda anotado {N.dia_dicho(x['para'])}." if x["para"] else "Listo, no se repite más."}
    if any(leer(x) and not x["hecha"] and N.llano(x["texto"]) == N.llano(d["texto"]) and leer(x)[1] == d["l"][0][0] for x in neg.notas()):
        return {"texto": "Ya lo tenía anotado así."}
    for paso, f in d["l"]:
        poner(neg, d["texto"], paso, date.fromisoformat(f), d["hora"])
    cual = [dicho({"repite": f"x|{paso}|1|{f}"}) for paso, f in d["l"]]
    primera = min(f for _, f in d["l"])
    return {"texto": f"Anotado: {d['texto']}, {' y '.join(cual)}{' a las ' + d['hora'] if d['hora'] else ''}. Empieza {N.dia_dicho(primera)}. Cuando lo tachás, aparece el que sigue."}
