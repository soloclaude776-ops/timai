"""Entiende cuándo avisar algo, dicho como lo dice la gente, sin IA ni internet.

  «agendame para mañana a las 3 que tengo que mirar el mail» · «todos los días a las 10 tomar agua»
  «cada 2 horas, de 9 a 18, estirar las piernas» · «los martes y jueves a las 8 y media, gimnasia»

`entender(texto, plano, ahora)` devuelve (accion, args) o None. `proxima(repite, desde)` dice cuándo toca de nuevo.
Una repetición es {"dias": [0..6], "horas": ["10:00"]} (0 = lunes) o {"cada": minutos, "desde": "09:00", "hasta": "18:00"}.
"""

import re
from datetime import datetime, timedelta

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
_DIAS = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]
_MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
NUMEROS = {"un": 1, "una": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8,
           "nueve": 9, "diez": 10, "once": 11, "doce": 12, "quince": 15, "veinte": 20, "veinticinco": 25, "treinta": 30,
           "cuarenta": 40, "cuarenta y cinco": 45, "cincuenta": 50, "media": 0.5}
_N = r"(\d+(?:[.,]\d+)?|" + "|".join(sorted(NUMEROS, key=len, reverse=True)) + ")"
_UNIDAD = r"(segundos?|seg|minutos?|min|horas?|hs|h|dias?|semanas?)\b"
_SEGUNDOS = {"s": 1, "m": 60, "h": 3600, "d": 86400}

_VERBO = re.compile(
    r"\b(?:(recordatorio)|(recorda(?:me|r|rme|melo)?|acorda(?:me|rme)|hace(?:me|rme)? acordar(?:me)?|avisa(?:me|rme)?)|"
    r"(desperta(?:me|rme)?|alarma|temporizador|timer)|(?<!una )(?<!la )(?<!mi )(?<!un )(agenda(?:me|melo|r|rme)?)|(anota(?:me|melo)?))\b")
_DURACION = re.compile(rf"\b(en|de|dentro de)\s+{_N}\s+{_UNIDAD}( y media\b)?")
_HORA_Y_MEDIA = re.compile(r"\b(?:en|dentro de)\s+hora y media\b")
_PARTE = r"(?:(?:de|a|por|en)\s+la\s+(manana|tarde|noche|madrugada)|([ap])\.?\s?m\b\.?)"
_RELOJ = re.compile(
    rf"\b(?:(?:a eso de |tipo |para |sobre )?(?:a )?las?|tipo|y a las?)\s+(?!\d+\s*(?:minutos|horas|dias)\b){_N}"
    r"(?:\s*[:.]\s*(\d{2})\b|\s+y\s+(media|cuarto|\d{1,2}|diez|veinte|veinticinco|cinco)\b(?!\s+a\b)|\s+menos\s+(cuarto|diez|cinco|veinte|veinticinco|\d{1,2})\b)?"
    rf"(?:\s*(?:hs|horas|en punto)\b)?(?:\s*{_PARTE})?")
_FRANJA = re.compile(rf"\b(?:de|entre|desde)\s+(?:las? )?{_N}(?:[:.](\d{{2}}))?\s+(?:a|y|hasta)\s+(?:las? )?{_N}(?:[:.](\d{{2}}))?(?:\s*(?:hs|horas)\b)?(?!\s*(?:de |minutos|personas))")
_CADA = re.compile(rf"\bcada\s+(?:{_N}\s+)?(minutos?|min|horas?|hs|media hora)\b( y media\b)?")
_DIA = "(" + "|".join(_DIAS) + ")"
_DE_A = re.compile(rf"\b(?:de|desde el)\s+{_DIA}\s+(?:a|hasta el)\s+{_DIA}\b")
_SEMANAL = re.compile(rf"\b(?:todos los|cada|los)\s+({_DIA}s?(?:(?:\s*,\s*|\s+y\s+|\s+)(?:los\s+|el\s+)?{_DIA}s?)*)\b")
_TODOS = re.compile(r"\b(?:todos los (?:santos )?dias|cada dia|a diario|diariamente|todas las (mananas|tardes|noches))\b")
_FINDE = re.compile(r"\b(?:(?:todos )?los fines de semana|cada fin de semana)\b")
_HABILES = re.compile(r"\b(?:(?:todos )?los dias (?:de semana|habiles)|entre semana)\b")
_PARTE_SUELTA = re.compile(r"\b(?:(?:de|a|por|en)\s+la\s+(manana|tarde|noche)|esta\s+(manana|tarde|noche))\b")
_MANANA = re.compile(r"\b(pasado manana|(?<!la )(?<!esta )manana|hoy|esta (?=noche|tarde|manana))\b")
_EL_DIA = re.compile(rf"\b(?:(?:para |este )?el (?:proximo )?|este |proximo ){_DIA}\b(?: que viene)?")
_FECHA = re.compile(r"\b(?:para )?el (?:dia )?(\d{1,2})(?:\s+de\s+(" + "|".join(_MESES) + r")|/(\d{1,2}))?\b(?!\s*(?:%|por|hs|horas|minutos))")
_PUNTO = re.compile(r"\b(?:(?:al|a) (mediodia|medio dia|medianoche)|a (?:esta(?: misma)? hora))\b")
_HORA_PARTE = {"manana": (9, 0), "tarde": (15, 0), "noche": (21, 0)}
_PREGUNTA = re.compile(r"^\W*(?:que|como|cual|cuales|quien|quienes|cuanto|cuantos|donde|por que|cuando)\b.*\b(?:es|era|fue|son|eran|se|hay|dije|dijiste|hablamos)\b")


def _numero(s):
    return NUMEROS[s] if s in NUMEROS else float(s.replace(",", "."))


def _hhmm(h, m=0):
    return f"{int(h):02d}:{int(m):02d}"


def _limpiar(t):
    return re.sub(r"\s+", " ", t).strip(" ¿?¡!.,;:-")


def _reloj(m):
    """(hora, minuto, ¿aclaró si es de mañana o de tarde?) o None si no existe."""
    crudo = m.group(1)
    h = _numero(crudo)
    if h != int(h) or crudo == "media":
        return None
    h = int(h)
    if m.group(2):
        minuto = int(m.group(2))
    elif m.group(3) or m.group(4):
        x = m.group(3) or m.group(4)
        minuto = {"media": 30, "cuarto": 15}.get(x) or int(_numero(x))
    else:
        minuto = 0
    if m.group(4):
        h, minuto = (h - 1) % 24, 60 - minuto
    if h > 23 or not 0 <= minuto < 60:
        return None
    parte, am = m.group(5), m.group(6)
    if (parte in ("tarde", "noche") or am == "p") and h < 12:
        h = 0 if parte == "noche" and h == 0 else h + 12
    elif parte == "noche" and h == 12 or (parte == "madrugada" or am == "a") and h == 12:
        h = 0
    return h, minuto, bool(parte or am) or h > 12 or h == 0 or len(crudo) == 2 and crudo[0] == "0"


def _de_dia(h, alarma):
    """«a las 3» sin aclarar: nadie se agenda algo a las 3 de la madrugada; una alarma sí puede ser a las 6."""
    return h + 12 if 1 <= h <= (3 if alarma else 6) else h


def proxima(repite, desde=None):
    """El próximo momento (datetime) de una repetición, siempre después de `desde`."""
    desde = desde or datetime.now()
    if repite.get("cada"):
        cuando = desde + timedelta(minutes=repite["cada"])
        a, b = repite.get("desde"), repite.get("hasta")
        if a and b:
            hora = cuando.strftime("%H:%M")
            if not a <= hora <= b or cuando.date() != desde.date() and hora > a:
                dia = cuando if hora < a or cuando.date() != desde.date() else cuando + timedelta(days=1)
                cuando = dia.replace(hour=int(a[:2]), minute=int(a[3:]), second=0, microsecond=0)
        return cuando
    for n in range(8):
        dia = desde + timedelta(days=n)
        if dia.weekday() not in repite["dias"]:
            continue
        for h in sorted(repite["horas"]):
            cuando = dia.replace(hour=int(h[:2]), minute=int(h[3:]), second=0, microsecond=0)
            if cuando > desde:
                return cuando
    return None


def _lista(cosas):
    return cosas[0] if len(cosas) == 1 else ", ".join(cosas[:-1]) + " y " + cosas[-1]


def decir(repite):
    """La repetición en palabras: «todos los días a las 10:00»."""
    if repite.get("cada"):
        n = repite["cada"]
        base = "cada hora" if n == 60 else "cada media hora" if n == 30 else f"cada {n // 60} horas" if n % 60 == 0 else f"cada {n} minutos"
        return base + (f", de {repite['desde']} a {repite['hasta']}" if repite.get("desde") else "")
    dias = sorted(repite["dias"])
    cuales = "todos los días" if len(dias) == 7 else "de lunes a viernes" if dias == [0, 1, 2, 3, 4] else "los fines de semana" if dias == [5, 6] \
        else "los " + _lista([DIAS[d] + ("s" if d > 4 else "") for d in dias])
    return f"{cuales} a las {_lista(sorted(repite['horas']))}"


def tiene_cuando(t):
    return any(p.search(t) for p in (_DURACION, _HORA_Y_MEDIA, _RELOJ, _CADA, _SEMANAL, _TODOS, _FINDE, _HABILES, _DE_A, _PUNTO,
                                     _MANANA, _EL_DIA, _FECHA, _PARTE_SUELTA))


def entender(texto, t, ahora):
    """`t` es el texto sin tildes ni mayúsculas, del mismo largo que `texto`."""
    verbo = _VERBO.search(t)
    borrar = re.search(r"\b(borra|cancela|saca|elimina|olvida)\w*\b", t)
    if borrar and re.search(r"\b(recordatorios?|alarmas?|temporizador(?:es)?|timers?|agenda)\b", t):
        m = re.search(r"\b(?:recordatorio|alarma)s?\s+(?:de |del |para |que dice )(?:la |el |las |los )?(.+)", t)
        if m and not re.search(r"\btod[oa]s\b", t):
            return "olvidar_recordatorio", {"texto": _limpiar(texto[m.start(1):m.end(1)])}
        return "borrar_recordatorios", {}
    if re.search(r"^\W*(?:(?:decime|mostra(?:me)?|ver?|cuales son)\s+)?(?:que (?:recordatorios|alarmas)|(?:mis|los|las) (?:recordatorios|alarmas)|mi agenda|"
                 r"que tengo (?:agendado|anotado|pendiente|para hoy|para manana|que hacer hoy|que hacer manana|hoy|manana))\b", t) \
            or re.search(r"\b(?:tengo|ver|mostra\w*)\s+(?:\w+ )?(?:recordatorios|alarmas)\b", t) and not re.search(r"\d", t):
        return "recordatorios", {}

    repite_dicho = _TODOS.search(t) or _SEMANAL.search(t) or _CADA.search(t) or _DE_A.search(t) or _FINDE.search(t) or _HABILES.search(t)
    if not verbo:
        # «todos los días a esta hora tengo que tomar agua»: no dijo «recordame», pero se entiende
        if not (repite_dicho and len(t) < 140 and re.search(r"\btengo que\b", t) and (_RELOJ.search(t) or _PUNTO.search(t) or _CADA.search(t))):
            return None
    alarma = bool(verbo and verbo.group(3))
    hay = tiene_cuando(t)
    if not hay:
        if verbo.group(5) or re.search(r"\b(termin\w*|impresion|pieza|impresora)\b", t):
            return None   # «anotame ideas…» no es para la agenda; «avisame cuando termine» ya lo hace la impresora
        resto = t[verbo.end():]
        if verbo.group(2) and _PREGUNTA.search(resto):
            return None   # «recordame qué es la fotosíntesis» es una pregunta para la IA
        if verbo.group(3) and not re.match(r"^\W*(?:pone\w*|programa(?:me)?|activa(?:me)?|quiero|necesito)?\s*(?:una?|el|la)?\s*$", t[:verbo.start()]):
            return None
        if verbo.group(4) and not re.search(r"\bagenda(?:me|melo|r|rme)\b", t):
            return None
    if verbo and verbo.group(4) == "agenda" and re.search(r"\b(haceme|hace|crea\w*|disena\w*|quiero)\b", t[:verbo.start()]):
        return None

    tramos = [verbo.span()] if verbo else []

    def usar(m):
        tramos.append(m.span())
        return m

    def mensaje():
        resto = list(texto)
        for a, b in tramos:
            resto[a:b] = " " * (b - a)
        msg = _limpiar("".join(resto))
        for _ in range(8):
            antes = msg
            msg = _limpiar(re.sub(r"^(?:que tengo que|tengo que|que|de que|de|para|por favor|pone(?:me|r)?|poné(?:me)?|podes|podés|podrias|podrías|"
                                  r"quiero|necesito|y|o|a|en|me|un|una|hola|che|dale|bueno)\b(?!\s*$)\s*", "", msg, flags=re.I))
            msg = _limpiar(re.sub(r"\s+(?:por favor|para|de|que|a|y|o|en|el|los|las)$", "", msg, flags=re.I))
            if msg == antes:
                break
        if re.fullmatch(r"(?:para|de|que|a|y|o|en|un|una|me|el|la|los|las|algo|por favor)?", msg, flags=re.I):
            return ""
        return msg[:1].upper() + msg[1:200]

    def listo(cuando, **mas):
        return "recordar", {"cuando": cuando.timestamp(), "texto": mensaje(), "tipo": "alarma" if alarma else "recordatorio", **mas}

    def error(que, falta=False):
        return "recordar", {"error": que, "texto": mensaje(), **({"falta": True, "tipo": "alarma" if alarma else "recordatorio"} if falta else {})}

    # --- cada tantos minutos u horas
    m = _CADA.search(t)
    if m:
        usar(m)
        minutos = 30 if m.group(2) == "media hora" else (_numero(m.group(1)) if m.group(1) else 1) * (60 if m.group(2)[0] == "h" else 1)
        minutos = int(minutos + (30 if m.group(3) else 0))
        if not 5 <= minutos <= 24 * 60:
            return error("Puedo repetirlo cada 5 minutos o más, hasta una vez por día.")
        repite = {"cada": minutos}
        f = _FRANJA.search(t)
        if f:
            a, b = _numero(f.group(1)), _numero(f.group(3))
            if a == int(a) and b == int(b) and a < 24 and b <= 24:
                b = b + 12 if b <= a and b < 12 else b
                if a < b:
                    usar(f)
                    repite.update(desde=_hhmm(a, f.group(2) or 0), hasta=_hhmm(min(b, 23), 59 if b == 24 else f.group(4) or 0))
        for p in (_TODOS, _PARTE_SUELTA):
            x = p.search(t)
            if x:
                usar(x)
        return listo(proxima(repite, ahora), repite=repite)

    # --- dentro de un rato
    m = _HORA_Y_MEDIA.search(t)
    if m:
        usar(m)
        return listo(ahora + timedelta(minutes=90))
    d = next((x for x in _DURACION.finditer(t) if x.group(1) != "de" or alarma), None)
    if d and d.group(3)[0] in "smh" and not d.group(3).startswith("sem"):
        usar(d)
        n = _numero(d.group(2)) + (0.5 if d.group(4) else 0)
        return listo(ahora + timedelta(seconds=n * _SEGUNDOS[d.group(3)[0]]))

    # --- a qué hora
    horas, claras = [], []
    for m in _RELOJ.finditer(t):
        r = _reloj(m)
        if r is None:
            if re.search(r"\d", m.group(1)):
                return error("Esa hora no existe. Probá con «a las 18:30».")
            continue
        usar(m)
        horas.append((r[0], r[1]))
        claras.append(r[2])
        # «a las 10, 14 y 18»
        cola = re.match(r"((?:\s*,\s*\d{1,2}(?::\d{2})?)*\s+y\s+\d{1,2}(?::\d{2})?)(?=\W*(?:$|[a-z]))(?!\s*(?:minutos|personas))", t[m.end():])
        if cola and not m.group(3):
            tramos.append((m.end(), m.end() + cola.end()))
            for x in re.finditer(r"(\d{1,2})(?::(\d{2}))?", cola.group(1)):
                if int(x.group(1)) < 24:
                    horas.append((int(x.group(1)), int(x.group(2) or 0)))
                    claras.append(int(x.group(1)) > 12)
    p = _PUNTO.search(t)
    if p:
        usar(p)
        horas.append({"mediodia": (12, 0), "medio dia": (12, 0), "medianoche": (0, 0)}.get(p.group(1), (ahora.hour, ahora.minute)))
        claras.append(True)
    parte = _PARTE_SUELTA.search(t) if not any(a <= x.start() < b for x in [_PARTE_SUELTA.search(t)] if x for a, b in tramos) else None
    if parte:
        usar(parte)
        cual = parte.group(1) or parte.group(2)
        if horas:
            horas = [(h + 12 if cual != "manana" and h < 12 and not c else h, mi) for (h, mi), c in zip(horas, claras)]
            claras = [True] * len(horas)

    # --- qué días se repite
    dias, m = None, _DE_A.search(t)
    if m:
        a, b = _DIAS.index(m.group(1)), _DIAS.index(m.group(2))
        dias = [(a + i) % 7 for i in range((b - a) % 7 + 1)]
    elif _HABILES.search(t):
        m, dias = _HABILES.search(t), [0, 1, 2, 3, 4]
    elif _FINDE.search(t):
        m, dias = _FINDE.search(t), [5, 6]
    elif _TODOS.search(t):
        m, dias = _TODOS.search(t), list(range(7))
        if m.group(1):
            cual = {"mananas": "manana", "tardes": "tarde", "noches": "noche"}[m.group(1)]
            horas = [(h + 12 if cual != "manana" and h < 12 and not c else h, mi) for (h, mi), c in zip(horas, claras)] or [_HORA_PARTE[cual]]
            claras = [True] * len(horas)
    elif _SEMANAL.search(t):
        m = _SEMANAL.search(t)
        dias = sorted({_DIAS.index(x) for x in re.findall(_DIA, m.group(1))})
    if dias is not None:
        usar(m)
        if not horas and parte:
            horas, claras = [_HORA_PARTE[parte.group(1) or parte.group(2)]], [True]
        if not horas:
            return error("¿A qué hora?", falta=True)
        repite = {"dias": dias, "horas": sorted({_hhmm(h if c else _de_dia(h, alarma), mi) for (h, mi), c in zip(horas, claras)})}
        return listo(proxima(repite, ahora), repite=repite)

    # --- qué día
    fecha, hoy = None, False
    m = _MANANA.search(t)
    if m:
        usar(m)
        hoy = m.group(1).startswith(("hoy", "esta"))
        fecha = ahora + timedelta(days=0 if hoy else 2 if m.group(1).startswith("pasado") else 1)
        otro = _MANANA.search(t, m.end())   # «para mañana o para hoy»: vale lo último que dijo
        if otro:
            usar(otro)
            hoy = otro.group(1).startswith(("hoy", "esta"))
            fecha = ahora + timedelta(days=0 if hoy else 2 if otro.group(1).startswith("pasado") else 1)
    elif _EL_DIA.search(t):
        m = usar(_EL_DIA.search(t))
        fecha = ahora + timedelta(days=(_DIAS.index(m.group(1)) - ahora.weekday()) % 7 or 7)
    elif _FECHA.search(t):
        m = usar(_FECHA.search(t))
        mes = _MESES.index(m.group(2)) + 1 if m.group(2) else int(m.group(3)) if m.group(3) else None
        for n in range(13 if mes is None else 3):
            try:
                cual = ahora.replace(year=ahora.year + (n if mes else (ahora.month - 1 + n) // 12), month=mes or (ahora.month - 1 + n) % 12 + 1, day=int(m.group(1)))
            except ValueError:
                continue
            if cual.date() >= ahora.date():
                fecha = cual
                break
        if fecha is None:
            return error("Esa fecha no existe.")
    elif d:   # «en 3 días», «en una semana»
        usar(d)
        fecha = ahora + timedelta(days=_numero(d.group(2)) * (7 if d.group(3).startswith("sem") else 1))

    if not horas:
        if parte:
            horas, claras = [_HORA_PARTE[parte.group(1) or parte.group(2)]], [True]
        elif fecha and not hoy:
            horas, claras = [(9, 0)], [True]
        else:
            return error("¿A qué hora?" if hoy else "¿Para cuándo?", falta=True)

    momentos = []
    for (h, mi), clara in zip(horas, claras):
        if fecha:
            cuando = fecha.replace(hour=h if clara else _de_dia(h, alarma), minute=mi, second=0, microsecond=0)
            if cuando <= ahora and not clara and h < 12:
                cuando = cuando.replace(hour=h + 12)
            if cuando <= ahora:
                if h == 0 and hoy:   # «hoy a medianoche» es dentro de un rato
                    cuando += timedelta(days=1)
                else:
                    return error("Esa hora de hoy ya pasó. ¿A qué hora te aviso?", falta=True)
        else:
            cuando = ahora.replace(hour=h, minute=mi, second=0, microsecond=0)
            if cuando <= ahora and not clara and h < 12 and not alarma:
                cuando += timedelta(hours=12)
            if cuando <= ahora:
                cuando = ahora.replace(hour=h if clara else _de_dia(h, alarma), minute=mi, second=0, microsecond=0) + timedelta(days=1)
        momentos.append(cuando)
    momentos = sorted(set(momentos))
    return listo(momentos[0], **({"mas": [x.timestamp() for x in momentos[1:]]} if len(momentos) > 1 else {}))
