"""Entiende cuándo avisar algo, dicho como lo dice la gente, sin IA ni internet.

  «agendame para mañana a las 3 que tengo que mirar el mail» · «todos los días a las 10 tomar agua»
  «cada 2 horas, de 9 a 18, estirar las piernas» · «los martes y jueves a las 8 y media, gimnasia»

`entender(texto, plano, ahora)` devuelve (accion, args) o None. `proxima(repite, desde)` dice cuándo toca de nuevo.
Una repetición es {"dias": [0..6], "horas": ["10:00"]} (0 = lunes) o {"cada": minutos, "desde": "09:00", "hasta": "18:00"},
{"mes": 1, "hora": "09:00"} (el 1 de cada mes; 31 = el último día), {"mes_dia": [1, 0], "hora": "09:00"} (el primer lunes de cada mes; -1 = el último) o {"cada_dias": 15, "hora": "09:00", "ancla": "2026-12-24"}.
"""

import calendar
import re
from datetime import datetime, timedelta

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
_DIAS = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]
MESES = _MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
NUMEROS = {"un": 1, "una": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8,
           "nueve": 9, "diez": 10, "once": 11, "doce": 12, "quince": 15, "veinte": 20, "veinticinco": 25, "treinta": 30,
           "cuarenta": 40, "cuarenta y cinco": 45, "cincuenta": 50, "media": 0.5}
_N = r"(\d+(?:[.,]\d+)?|" + "|".join(sorted(NUMEROS, key=len, reverse=True)) + ")"
_UNIDAD = r"(segundos?|seg|minutos?|min|horas?|hs|h|dias?|semanas?)\b"
_SEGUNDOS = {"s": 1, "m": 60, "h": 3600, "d": 86400}

_VERBO = re.compile(
    r"\b(?:(recordatorio)|(recorda(?:me|r|rme|melo)?|acorda(?:me|rme)|hace(?:me|rme)? acordar(?:me)?|avisa(?:me|rme)?|me (?:recuerdes|avises|hagas acordar))|"
    r"(desperta(?:me|rme)?|me despiertes|alarma|temporizador|timer)|(?<!una )(?<!la )(?<!mi )(?<!un )(agenda(?:me|melo|r|rme)?|me agendes)|(anota(?:me|melo)?))\b")
_DURACION = re.compile(rf"\b(en|dentro de|de aca a|de aqui a|de)\s+{_N}\s+{_UNIDAD}( y (?:medi[ao]|cuarto)\b)?(?:(?: y |,? ){_N}\s+(minutos?|min|segundos?|seg)\b)?")
_HORA_Y_MEDIA = re.compile(r"\b(?:en|dentro de)\s+hora y media\b")
_PARTE = r"(?:(?:de|a|por|en)\s+la\s+(manana|tarde|noche|madrugada)|([ap])\.?\s?m\b\.?)"
_RATO = re.compile(r"\b(?:en|dentro de)\s+un\s+rat(?:o|ito)\b")
_MINUTOS_PELADOS = re.compile(r"\ben\s+(\d{1,3})\s*[.!]*\s*$")
_RELOJ = re.compile(
    rf"\b(?:(?:a eso de |tipo |para |sobre |antes de )?(?:a )?las?|tipo|y a las?)\s+(?!\d+\s*(?:minutos|horas|dias)\b){_N}"
    r"(?:\s*[:.]\s*(\d{2})\b|\s+y\s+(media|cuarto|\d{1,2}|diez|veinte|veinticinco|cinco)\b(?!\s+a\b)|\s+menos\s+(cuarto|diez|cinco|veinte|veinticinco|\d{1,2})\b)?"
    rf"(?:\s*(?:hs|horas|en punto)\b)?(?:\s*{_PARTE})?")
# «mañana 18:30», «hoy 20hs», «los lunes 8am»: la hora sin decir «a las». Mismos grupos que _RELOJ.
_RELOJ_SUELTO = re.compile(r"(?<![\d:.,/$])(?<!\bde )(?<!\ben )(?<!\bcada )(?<!\bpor )(?<!\bunas )(?<!\bdurante )\b(\d{1,2})(?=:\d\d\b|\s?hs\b|\s?[ap]\.?m\b)(?::(\d{2}))?((?!))?((?!))?"
                           r"(?:\s?hs\b)?(?:\s*(?:(?:de|a|por|en)\s+la\s+(manana|tarde|noche|madrugada)|([ap])\.?m\b\.?))?")
_DESDE_HASTA = re.compile(r"\bde\s+(\d{1,2}:\d{2})\s+a\s+\d{1,2}:\d{2}\b")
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
_MENSUAL = re.compile(r"\b(?:(?:el |los )?(?:dias? )?(\d{1,2}) de (?:cada mes|todos los meses)|(?:a |el )?(fin) de cada mes|(?:todos los meses|cada mes|una vez (?:por|al) mes)(?:,? (?:a (fin) de mes|el (?:dia )?(\d{1,2})\b(?!\s*(?:de|hs|/))))?)")
_ORDEN = {"primer": 1, "segundo": 2, "tercer": 3, "cuarto": 4, "ultimo": -1}
_NESIMO = re.compile(rf"\b(?:todos )?(?:para )?(?:el |los )?(primer|segundo|tercer|cuarto|ultimo)(?:o?s)? {_DIA}s? (?:de cada mes|de todos los meses|del mes)\b")
_NESIMO_DE = re.compile(rf"\b(?:para )?el (primer|segundo|tercer|cuarto|ultimo) {_DIA} (?:del (?:mes que viene|proximo mes)|(?:del mes de|de) ({'|'.join(_MESES)}))\b")
_QUINCENA = re.compile(r"\b(?:todos )?los (?:dias )?(\d{1,2}) y (?:los |el )?(\d{1,2})\b(?: de (?:cada mes|todos los meses))?(?!\s*(?:de |/|hs|:|por))")
_CADA_DIAS = re.compile(rf"\b(?:cada\s+{_N}\s+(dias|semanas)|(dia por medio|un dia si y (?:un dia|otro) no)|(semana por medio)|(una vez (?:por|a la) semana|cada semana|todas las semanas))\b")
_UN_FINDE = re.compile(r"\b(?:(?:para )?(?:el|este) (?:proximo )?(?:fin de semana|finde))\b(?: que viene)?")
_FIN_DE_MES = re.compile(r"\b(?:a|para) fin(?:es)? de mes\b")
_FIESTA = re.compile(r"\b(?:en|el dia de) (navidad|nochebuena|fin de ano|ano nuevo|reyes)\b")
_FIESTAS = {"navidad": (25, 12), "nochebuena": (24, 12), "fin de ano": (31, 12), "ano nuevo": (1, 1), "reyes": (6, 1)}
_MOMENTO = re.compile(r"\b(?:a (primera hora)|(?<=manana )(?:bien )?(temprano)|(?:a|en|por) la (tardecita|nochecita))\b")
_HORA_MOMENTO = {"primera hora": (8, 0), "temprano": (8, 0), "tardecita": (18, 0), "nochecita": (20, 0)}
_MOVER = re.compile(r"\b(?:cambi\w+|pasa(?:me|lo|r)?|corre(?:me|r)?|move\w*|pospon\w+|atrasa\w*|adelanta\w*)\s+(?:\w+\s+){0,2}?(?:recordatorio|alarma)s?\b(.*?)\s(?=(?:a|para|al)\s+(?:las?|el|manana|pasado|hoy|mediodia|medianoche|primera)\b[^,]*$|(?:en|dentro de)\s+\S+\s+\S+$)")
_EL_DIA = re.compile(rf"\b(?:(?:para |este )?el (?:proximo )?|este |proximo ){_DIA}\b(?: que viene)?")
_FECHA = re.compile(r"\b(?:para )?(?:(?:el |este )?(?:" + "|".join(_DIAS) + r"),? (?:el )?|el (?:dia )?|(?=\d+ de (?:" + "|".join(_MESES) + r")))"
                    r"(\d{1,2})(?:\s+de\s+(" + "|".join(_MESES) + r")(?:\s+del?\s+(20\d\d))?|/(\d{1,2}))?\b(?!\s*(?:%|:\d|por|hs|horas|minutos|[ap]\.?m\b))")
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
    """El próximo momento (datetime) de una repetición, siempre después de `desde`. None si ya terminó («por 7 días»)."""
    cuando = _proxima(repite, desde or datetime.now())
    return None if cuando and repite.get("fin") and cuando >= datetime.fromisoformat(repite["fin"]) else cuando


def _nesimo(ano, mes, cual, dia):
    """El primer lunes de un mes, el último viernes…"""
    primero, largo = calendar.monthrange(ano, mes)
    d = (dia - primero) % 7 + 1
    return d + 7 * (cual - 1) if cual > 0 else d + (largo - d) // 7 * 7


def _proxima(repite, desde):
    if repite.get("mes_dia"):
        (cual, dia), h = repite["mes_dia"], repite["hora"]
        for n in range(3):
            ano, mes = desde.year + (desde.month - 1 + n) // 12, (desde.month - 1 + n) % 12 + 1
            cuando = datetime(ano, mes, _nesimo(ano, mes, cual, dia), int(h[:2]), int(h[3:]))
            if cuando > desde:
                return cuando
    if repite.get("ano"):
        (dia, mes), h = repite["ano"], repite["hora"]
        for n in range(2):
            cuando = datetime(desde.year + n, mes, min(dia, calendar.monthrange(desde.year + n, mes)[1]), int(h[:2]), int(h[3:]))
            if cuando > desde:
                return cuando
    if repite.get("cada"):
        cuando = desde + timedelta(minutes=repite["cada"])
        a, b = repite.get("desde"), repite.get("hasta")
        if a and b:
            hora = cuando.strftime("%H:%M")
            if not a <= hora <= b or cuando.date() != desde.date() and hora > a:
                dia = cuando if hora < a or cuando.date() != desde.date() else cuando + timedelta(days=1)
                cuando = dia.replace(hour=int(a[:2]), minute=int(a[3:]), second=0, microsecond=0)
        return cuando
    if repite.get("mes") or repite.get("cada_dias"):
        h, m = int(repite["hora"][:2]), int(repite["hora"][3:])
        if repite.get("mes"):
            for n in range(3):
                ano, mes = desde.year + (desde.month - 1 + n) // 12, (desde.month - 1 + n) % 12 + 1
                for d in sorted(x for x in (repite["mes"], repite.get("mes2")) if x):
                    cuando = datetime(ano, mes, min(d, calendar.monthrange(ano, mes)[1]), h, m)
                    if cuando > desde:
                        return cuando
        cuando = datetime.strptime(repite["ancla"], "%Y-%m-%d").replace(hour=h, minute=m)
        if cuando <= desde:
            n = repite["cada_dias"]
            cuando += timedelta(days=((desde - cuando).days // n) * n)
            cuando += timedelta(days=n if cuando <= desde else 0)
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


def proximas_veces(lista, ahora, dias=7, tope=300):
    """Cada momento en que toca avisar en los próximos días. Lo de «cada 2 horas» no va: con la PC apagada no hace falta."""
    fin, salida = ahora + timedelta(days=dias), []
    for r in lista:
        cuando, repite = datetime.fromtimestamp(r["cuando"]), r.get("repite") or {}
        if repite.get("cada"):
            continue
        while cuando and cuando <= fin and len(salida) < tope * 4:
            if cuando > ahora:
                salida.append({"cuando": cuando.timestamp(), "texto": r.get("texto") or "", "tipo": r.get("tipo") or "recordatorio"})
            cuando = proxima(repite, cuando) if repite else None
    return sorted(salida, key=lambda x: x["cuando"])[:tope]


def _lista(cosas):
    return cosas[0] if len(cosas) == 1 else ", ".join(cosas[:-1]) + " y " + cosas[-1]


def decir(repite):
    """La repetición en palabras: «todos los días a las 10:00»."""
    if repite.get("fin"):
        ultimo = datetime.fromisoformat(repite["fin"]) - timedelta(minutes=1)
        return _decir(repite) + f", hasta el {ultimo.day} de {MESES[ultimo.month - 1]}"
    return _decir(repite)


def _decir(repite):
    if repite.get("ano"):
        return f"todos los años, el {repite['ano'][0]} de {MESES[repite['ano'][1] - 1]} a las {repite['hora']}"
    if repite.get("mes_dia"):
        cual, dia = repite["mes_dia"]
        return f"el {({1: 'primer', 2: 'segundo', 3: 'tercer', 4: 'cuarto', -1: 'último'})[cual]} {DIAS[dia]} de cada mes a las {repite['hora']}"
    if repite.get("cada"):
        n = repite["cada"]
        base = "cada hora" if n == 60 else "cada media hora" if n == 30 else f"cada {n // 60} horas" if n % 60 == 0 else f"cada {n} minutos"
        return base + (f", de {repite['desde']} a {repite['hasta']}" if repite.get("desde") else "")
    if repite.get("mes"):
        dicho = _lista(["último día" if d == 31 else str(d) for d in sorted(x for x in (repite["mes"], repite.get("mes2")) if x)]).replace(" y ", " y el ")
        return f"todos los meses, el {dicho} a las {repite['hora']}"
    if repite.get("cada_dias"):
        n = repite["cada_dias"]
        return f"{'día por medio' if n == 2 else 'una vez por semana' if n == 7 else f'cada {n // 7} semanas' if n % 7 == 0 else f'cada {n} días'} a las {repite['hora']}"
    dias = sorted(repite["dias"])
    cuales = "todos los días" if len(dias) == 7 else "de lunes a viernes" if dias == [0, 1, 2, 3, 4] else "los fines de semana" if dias == [5, 6] \
        else "los " + _lista([DIAS[d] + ("s" if d > 4 else "") for d in dias])
    return f"{cuales} a las {_lista(sorted(repite['horas']))}"


def tiene_cuando(t):
    return any(p.search(t) for p in (_DURACION, _HORA_Y_MEDIA, _RELOJ, _CADA, _SEMANAL, _TODOS, _FINDE, _HABILES, _DE_A, _PUNTO, _RATO, _QUINCENA, _NESIMO,
                                     _MINUTOS_PELADOS, _RELOJ_SUELTO, _DESDE_HASTA, _MENSUAL, _CADA_DIAS, _UN_FINDE, _FIN_DE_MES, _FIESTA, _MOMENTO,
                                     _MANANA, _EL_DIA, _FECHA, _PARTE_SUELTA))


def respuesta(texto, t):
    """Lo que contestó a «¿para cuándo?»: «18» o «mañana 18» son horas, aunque no diga «a las»."""
    m = re.fullmatch(rf"\W*((?:para )?(?:hoy|manana|pasado manana|(?:el )?{_DIA})\s+)?(\d{{1,2}}(?:[:.]\d{{2}})?)\W*", t)
    return f"{m.group(1) or ''}a las {m.group(m.lastindex)}" if m else texto


def nombrando(texto, t, nombres):
    """«cambiá el dentista para las 16»: si hay un recordatorio que se llama así, es «cambiá el recordatorio de dentista…». Si no, queda igual."""
    m = re.match(r"\W*(?:cambi\w+|pasa(?:me)?|corre(?:me)?|move(?:me)?|pospone(?:me)?|atrasa(?:me)?|adelanta(?:me)?)\s+(?P<q>(?:el |la |los |las |lo del? |mi )[^,.;:]+?)\s"
                 r"(?=(?:a|para|al)\s+(?:las?|el|manana|pasado|hoy|mediodia|medianoche|primera|\d{1,2}(?: de|/)|" + "|".join(_DIAS) + r")\b[^,]*$|(?:en|dentro de)\s+\S+\s+\S+$)", t)
    if not m or len(t) > 110 or re.search(r"\b(?:recordatorio|alarma)", t):
        return texto
    q = re.sub(rf"\s+(?:del? |de las? )(?:{_DIA}|\d{{1,2}}(?:[:.]\d\d)?|manana|hoy|proximo {_DIA})$", "", m["q"])
    palabras = {x for x in re.findall(r"\w+", q) if len(x) > 2 and x not in ("los", "las", "del")}
    if not palabras or not any(palabras <= set(re.findall(r"\w+", n)) for n in nombres):
        return texto
    cola = re.sub(rf"^al (?={_DIA}|\d)", "para el ", t[m.end():])
    return f"{t[:m.start('q')]}el recordatorio de {' '.join(x for x in re.findall(r'\w+', q) if x in palabras)} {cola}"


def _que_cambia(t):
    """Al mover uno: ¿dijo el día?, ¿dijo la hora?, ¿aclaró si es de mañana o de tarde? Lo que no dijo queda como estaba."""
    r = _RELOJ.search(t) or _RELOJ_SUELTO.search(t)
    clara = bool(r and (_reloj(r) or (0, 0, False))[2])
    otra = any(p.search(t) for p in (_PUNTO, _MOMENTO, _PARTE_SUELTA))
    lapso = bool(_DURACION.search(t) or _RATO.search(t))
    return {"dia": lapso or any(p.search(t) for p in (_MANANA, _EL_DIA, _FECHA, _UN_FINDE, _FIN_DE_MES, _FIESTA)),
            "reloj": lapso or bool(r) or otra, "clara": lapso or clara or otra}


# Un pedido de crear otra cosa: «una app que me avise…». No «haceme un favor, recordame…» ni «creame una alarma».
_CREAR = re.compile(r"\b(?:hace(?:me|r)?|crea(?:me|r)?|disena(?:me|r)?|arma(?:me|r)?|escribi(?:me|r)?|programa(?:me|r)?|quiero|necesito|genera(?:me|r)?)\s+"
                    r"(?:(?:una?|el|la|otr[oa])\s+)(?!(?:favor|recordatorio|alarma|temporizador|timer|aviso|evento)\b)[a-z]{3,}|\b(?:pagina|app|aplicacion|programa|sistema|bot) (?:para|de|que)\b")
# Lo que va entre el «cuándo» y el «qué» en un pedido sin verbo: «los martes a las 8, gimnasia».
_NEXO = re.compile(r"^\s*([,:;-]?)\s*(?:(?:hs|horas)\b\s*([,:;-]?)\s*)?")
_INFINITIVO = re.compile(r"(?:no )?[a-z]*(?:ar|er|ir)(?:me|se|lo|la|los|las|le|les)?\b")
_NO_INFINITIVO = re.compile(r"(?:ayer|mujer|taller|lugar|hogar|bar|mar|par|celular|familiar|popular|similar|cualquier|primer|tercer|alquiler)\b")


def _pelado(t, repite):
    """«todos los días a las 10, tomar agua» o «mañana a las 5 llevar el auto»: empieza por el cuándo y sigue lo que hay que hacer.
    Es estricto a propósito: «cada 2 horas se me apaga la impresora» o «los lunes a las 8 juega Nacional» no son pedidos."""
    if len(t) > 110 or re.search(r"[?¿\n]", t):
        return False
    t = re.sub(r"^\W+", "", t)
    cuando = repite if repite else _MANANA.search(t) or _EL_DIA.search(t)
    if not cuando or not re.match(re.escape(cuando.group(0)), t):
        return False
    reloj = max((m.end() for r in (_RELOJ, _RELOJ_SUELTO, _PUNTO, _FRANJA) for m in r.finditer(t) if m.start() < cuando.end() + 25), default=0)
    if not reloj and not _CADA.match(t):
        return False
    corte = max(reloj, cuando.end())
    mas = re.match(r"(?:\s*,\s*\d{1,2}(?::\d{2})?)*\s+y\s+\d{1,2}(?::\d{2})?(?=\s*(?:,|hs|horas|[a-z]))", t[corte:]) if reloj else None
    resto = t[corte + (mas.end() if mas else 0):]   # «a las 9, 14 y 20 tomar…»
    nexo = _NEXO.match(resto)
    que = resto[nexo.end():].strip(" .!")
    if _INFINITIVO.match(que) and not _NO_INFINITIVO.match(que):
        return True
    return bool(repite and (nexo.group(1) or nexo.group(2)) and 0 < len(que.split()) <= 3
                and not re.match(r"(?:se|me|te|le|nos|no|hay|es|esta|estan|son|voy|va|van|vamos|juega\w*|pasa\w*|empieza\w*|tengo|tenemos|que|por|como|si|y)\b", que))


# ---- otras formas de decirlo: se pasan a una que ya se entiende
_ANTES_DE = re.compile(rf"\b(?:{_N}\s+(minutos?|minutitos|min|horas?|dias?|semanas?)|(media hora)|(hora y media|una hora y media)) antes (?=del? |que |de)")
# «tengo dentista el jueves a las 15, avisame una hora antes»: el «antes» al final, sin decir de qué. Mismos grupos.
_ANTES_SOLO = re.compile(rf"(?:(?<=avisame )|(?<=recordame )|(?<=despertame )|(?<=acordar )|(?<=con ))(?:{_N}\s+(minutos?|minutitos|min|horas?|dias?|semanas?)|(media hora)|(hora y media|una hora y media)) antes\b(?! del? | que )")
_POR_TANTO = re.compile(rf",?\s*\b(?:(?:por|durante) (?:los proximos )?{_N}\s+(dias|semanas|mes(?:es)?)|hasta el (?:({'|'.join(_DIAS)})|(\d{{1,2}})(?: de ({'|'.join(_MESES)}))?))\b(?!\s*(?:hs|:|horas))")
_TODOS_LOS_ANOS = re.compile(r",?\s*\b(?:de )?(?:todos los anos|cada ano|una vez (?:por|al) ano)\b,?")
_VIENE = re.compile(rf"\b(?:(?:el |para el )?({'|'.join(_DIAS)}) (?:de )?(?:la semana (?:que viene|proxima)|la proxima semana)|(?:para )?(?:la semana (?:que viene|proxima)|la proxima semana)"
                    rf"|(?:el (?:dia )?(\d{{1,2}}) del? )?(?:para )?(?:el )?(?:(mes|ano) que viene|proximo (mes|ano))|(?:en|dentro de) {_N} (mes(?:es)?|anos?))\b")
_OTRA_VEZ = re.compile(rf"\W*(?:pospone(?:r|la|lo|me|mela|melo)?|(?:avisame|recordame(?:lo)?|sona) (?:de nuevo|otra vez|mas tarde))(?: (la alarma|el recordatorio))?(?:\s+(?:(?:en|por|para dentro de)\s+)?{_N}\s+(minutos?|minutitos|min|horas?))?\W*")
_BASTA = re.compile(r"\W*(?:(?:deja de|no me|ya no me) (?:recordarme|avisarme|recuerdes|avises)(?: mas)?|no me (?:recuerdes|avises) mas)(?: (?:lo |que tengo que |que |de |del )?(?:el |la |los |las )?(?P<q>.+?))?(?: mas)?\W*")


def _otra_forma(texto, t, ahora):
    def pone(a, b, nuevo):
        nonlocal texto, t
        texto, t = texto[:a] + nuevo + texto[b:], t[:a] + nuevo + t[b:]

    # «recuérdame», «ponme»: lo mismo dicho de tú
    for r, nuevo in ((r"\brecuerdame(?=(?:lo)?\b)", "recordame"), (r"\bdespiertame\b", "despertame"), (r"\bacuerdame\b", "acordame"), (r"\bponme\b", "poneme"), (r"\bhazme\b", "haceme"),
                     (rf"\b(?:un poco|un rat(?:o|ito)) antes\b", "15 minutos antes"),
                     (rf"\bcuando (?:pasen|hayan pasado) (?={_N} {_UNIDAD})", "en "),
                     (rf"(?<=avisame )(?={_N} (?:minutos?|min|horas?)\W*$)", "en "),
                     (rf"(?<=manana )de (?=(?:tarde|noche|tardecita)\b)", "a la "), (rf"(?<=hoy )de (?=(?:tarde|noche|tardecita)\b)", "a la "),
                     (rf"(?:(?<=lunes )|(?<=martes )|(?<=miercoles )|(?<=jueves )|(?<=viernes )|(?<=sabado )|(?<=domingo ))de (?=(?:tarde|noche|manana|tardecita)\b)", "a la "),
                     (r"\b(?:el |los )?(?:primer dia|primero|principio)s? de (?=cada mes|todos los meses)", "el 1 de "),
                     (r"\b(?:el |los )?ultimo dia de (?:cada mes|todos los meses)\b", "a fin de cada mes"), (r"\bel ultimo dia del mes\b(?! que| de)", "a fin de mes")):
        if m := re.search(r, t):
            pone(m.start(), m.end(), nuevo)
    if m := re.search(r"\btodos los (?:dias )?(\d{1,2})\b(?!\s*(?:y |de |,|/|:|minutos|min\b|hs|horas|h\b|dias|segundos|anos|meses|semanas))", t):   # «todos los 10»
        pone(m.start(), m.end(), f"el {m.group(1)} de cada mes")
    if m := re.search(rf"\b(?:todos los dias|cada dia) (?:menos|excepto|salvo) ((?:(?:los |el )?{_DIA}s?(?:,? y |, | )?)+)", t):   # «todos los días menos el domingo»
        van = [x for x in _DIAS if x not in re.findall(_DIA, m.group(1))]
        if van:
            pone(m.start(), m.end(), "los " + " ".join(van) + (" " if m.group(1)[-1:] in ", " else ""))
    if m := _NESIMO_DE.search(t):   # «el primer lunes del mes que viene», «el último viernes de marzo»
        mes = _MESES.index(m.group(3)) + 1 if m.group(3) else ahora.month % 12 + 1
        ano = ahora.year + (mes < ahora.month)
        d = _nesimo(ano, mes, _ORDEN[m.group(1)], _DIAS.index(m.group(2)))
        if datetime(ano, mes, d).date() < ahora.date():
            ano += 1
            d = _nesimo(ano, mes, _ORDEN[m.group(1)], _DIAS.index(m.group(2)))
        pone(m.start(), m.end(), f"el {d} de {_MESES[mes - 1]} de {ano}")
    for r, nuevo in ((r"^(\W*)(?:pone(?:me|r)? )?(?:un |el )?cronometro (?:de|por)(?= \d)", "timer de"), (r"^(\W*)conta(?:me|r)?(?= \S+ (?:minutos?|segundos?)\W*$)", "timer de"),
                     (r"\b()tres cuartos de hora\b", "45 minutos"), (r"\b()un cuarto de hora\b", "15 minutos"), (r"\b()(?:cuando sean?|apenas sean?) las?(?= )", "a las"),
                     (r"^(\W*)acordate (?:de )?(?:que )?(?=.*\b(?:a las?|al mediodia|\d ?hs)\b)", "recordame "),
                     (r"^(\W*)(?:que no|no quiero|no me dejes|para no|no dejes que) (?:me |se me )?olvid\w+(?: de)?(?: que)?\b", "recordame"),
                     (r"\b()en (?=(\d{1,3}) (?:[a-z]{2,}(?:ar|er|ir)\b))(?!\d+ (?:ayer|mujer))", None)):
        if m := re.search(r, t):
            if nuevo is None:
                pone(m.end() + len(m.group(2)), m.end() + len(m.group(2)), " minutos")
            else:
                pone(m.end(1), m.end(), nuevo)
    if m := _VIENE.search(t):
        dia, numero, que, que2, n, unidad = m.groups()
        if (que or que2 or unidad) and not (n and n == "media"):
            cuantos = int(_numero(n)) if n else 1
            meses = cuantos * (12 if (que or que2 or unidad).startswith("ano") else 1)
            a, me = ahora.year + (ahora.month - 1 + meses) // 12, (ahora.month - 1 + meses) % 12 + 1
            if (que or que2 or "").startswith("ano"):
                me, d = 1, 1
            else:
                d = int(numero) if numero else ahora.day if unidad else 1
            f = datetime(a, me, max(1, min(d, calendar.monthrange(a, me)[1])))
        else:
            f = ahora + timedelta(days=7 - ahora.weekday() + (_DIAS.index(dia) if dia else 0))
        pone(m.start(), m.end(), f"el {f.day} de {_MESES[f.month - 1]} de {f.year}")
    return texto, t


def entender(texto, t, ahora):
    """`t` es el texto sin tildes ni mayúsculas, del mismo largo que `texto`."""
    if m := _OTRA_VEZ.fullmatch(t):
        minutos = max(1, int(_numero(m.group(2)) * (60 if m.group(3)[0] == "h" else 1))) if m.group(2) else 10
        return "posponer", {"minutos": minutos, **({"sino": {"cuando": (ahora + timedelta(minutes=minutos)).timestamp(), "alarma": "alarma" in m.group(1)}} if m.group(1) and m.group(2) else {})}   # si no sonó nada, es la que está puesta
    if m := _BASTA.fullmatch(t):
        return ("olvidar_recordatorio", {"texto": _limpiar(texto[m.start("q"):m.end("q")])}) if m["q"] else ("olvidar_recordatorio", {"texto": "", "cual": "recordatorio"})
    if re.fullmatch(r"\W*(?:(?:a que hora|para cuando|cuando|para que hora) (?:es|suena|esta|tengo|puse|me pusiste)(?: puesta)?|cuanto falta para) (?:la |mi |el )?(?:proxim[ao] )?(?:alarma|recordatorio|despertador)\W*", t):
        return "recordatorios", {}
    texto, t = _otra_forma(texto, t, ahora)
    antes, por, anual = _ANTES_DE.search(t) or _ANTES_SOLO.search(t), None if _DE_A.search(t) else _POR_TANTO.search(t), _TODOS_LOS_ANOS.search(t)
    if anual and not _VERBO.search(t) and re.search(r"\b(?:cumple|aniversario)", t) and _FECHA.search(t) and not re.search(r"[?¿]", t):
        texto, t = "recordame " + texto, "recordame " + t
        antes, por, anual = _ANTES_DE.search(t), None, _TODOS_LOS_ANOS.search(t)
    if antes:
        otro = [v for v in _VERBO.finditer(t[:antes.start()])]
        if len(otro) > 1 and not t[otro[-1].end():antes.start()].strip():   # «recordame el cumple…, avisame dos días antes»
            a, b = otro[-1].span()
            texto, t = texto[:a] + " " * (b - a) + texto[b:], t[:a] + " " * (b - a) + t[b:]
        cada_ano = anual or re.search(r"\bcumple(?:anos)?\b", t) and _FECHA.search(t)
        if anual:
            blanco = " " * (anual.end() - anual.start())
            texto, t = texto[:anual.start()] + blanco + texto[anual.end():], t[:anual.start()] + blanco + t[anual.end():]
        r = _entender(texto[:antes.start()] + texto[antes.end():], t[:antes.start()] + t[antes.end():], ahora)
        if r and r[0] == "recordar" and r[1].get("cuando"):
            n = 30 if antes.group(3) else 90 if antes.group(4) else _numero(antes.group(1)) * {"m": 1, "h": 60, "d": 1440, "s": 10080}[antes.group(2)[0]]
            r[1]["texto"] = re.sub(r"^De ", "", re.sub(r"^Del (?=\w+(?:ar|er|ir)\b)", "", r[1]["texto"]))
            r[1]["texto"] = re.sub(r"^Del ", "El ", r[1]["texto"][:1].upper() + r[1]["texto"][1:])
            if n % 1440 and not r[1].get("repite") and not _que_cambia(t[:antes.start()] + t[antes.end():])["reloj"]:
                return "recordar", {"error": "¿A qué hora es? Decímelo todo junto, por ejemplo: «tengo dentista el jueves a las 15, avisame una hora antes».", "texto": r[1]["texto"]}
            r = _adelantar(r[1], timedelta(minutes=n), ahora)
            if cada_ano and r[1].get("cuando") and not r[1].get("repite") and not r[1].get("mas"):
                f = datetime.fromtimestamp(r[1]["cuando"])
                r[1]["repite"] = {"ano": [f.day, f.month], "hora": _hhmm(f.hour, f.minute)}
            return r
    if por:
        r = _entender(texto[:por.start()] + texto[por.end():], t[:por.start()] + t[por.end():], ahora)
        if r and r[0] == "recordar" and r[1].get("repite"):
            primera, f = datetime.fromtimestamp(r[1]["cuando"]), None
            if por.group(1):
                f = primera + timedelta(days=int(_numero(por.group(1)) * {"d": 1, "s": 7, "m": 30}[por.group(2)[0]]))
                if not r[1]["repite"].get("cada"):
                    f = f.replace(hour=0, minute=0)
            elif por.group(3):
                f = (ahora + timedelta(days=(_DIAS.index(por.group(3)) - ahora.weekday()) % 7 + 1)).replace(hour=0, minute=0)
            else:
                x = _entender(f"recordame el {por.group(4)}" + (f" de {por.group(5)}" if por.group(5) else ""), f"recordame el {por.group(4)}" + (f" de {por.group(5)}" if por.group(5) else ""), ahora)
                f = datetime.fromtimestamp(x[1]["cuando"]).replace(hour=0, minute=0) + timedelta(days=1) if x and x[1].get("cuando") else None
            if f and primera < f:
                r[1]["repite"]["fin"] = f.replace(second=0, microsecond=0).isoformat(timespec="minutes")
                return r
    cumple = re.search(r"\bcumple(?:anos)?\b", t) and (x := _FECHA.search(t)) and (x.group(2) or x.group(4)) and not x.group(3)
    if anual or cumple:
        r = _entender(texto[:anual.start()] + " " + texto[anual.end():], t[:anual.start()] + " " + t[anual.end():], ahora) if anual else _entender(texto, t, ahora)
        if r and r[0] == "recordar" and r[1].get("cuando") and not r[1].get("repite") and not r[1].get("mas"):
            f = datetime.fromtimestamp(r[1]["cuando"])
            r[1]["repite"] = {"ano": [f.day, f.month], "hora": _hhmm(f.hour, f.minute)}
        return r
    return _entender(texto, t, ahora)


def _adelantar(d, cuanto, ahora):
    """«10 minutos antes de las 5»."""
    rep, tarde = d.get("repite"), ("recordar", {"error": "Para eso ya es tarde. ¿A qué hora te aviso?", "texto": d["texto"], "falta": True, "tipo": d["tipo"]})
    if rep:
        if dias := cuanto.days if cuanto >= timedelta(days=1) and not cuanto.seconds else 0:   # «el 10 de cada mes, avisame dos días antes»
            otra = None
            if "horas" in rep:
                otra = {**rep, "dias": sorted((x - dias) % 7 for x in rep["dias"])}
            elif rep.get("mes") and not rep.get("mes2") and dias < rep["mes"] < 29:
                otra = {**rep, "mes": rep["mes"] - dias}
            elif rep.get("cada_dias"):
                otra = {**rep, "ancla": f"{datetime.fromisoformat(rep['ancla']) - timedelta(days=dias):%Y-%m-%d}"}
            if otra:
                return "recordar", {**d, "repite": otra, "cuando": proxima(otra, ahora).timestamp()}
            return "recordar", {"error": "Ese aviso no lo puedo adelantar solo. Decime directamente qué día te aviso, por ejemplo: «el 8 de cada mes».", "texto": d["texto"]}

        def corre(h):
            return (datetime(2024, 1, 2, int(h[:2]), int(h[3:])) - cuanto)
        if rep.get("cada") or cuanto >= timedelta(days=1) or any(corre(h).day != 2 for h in rep.get("horas") or [rep["hora"]]):
            return "recordar", {"error": "Decime directamente a qué hora te aviso, por ejemplo: «todos los días a las 7:50».", "texto": d["texto"]}
        rep = {**rep, **({"horas": sorted(f"{corre(h):%H:%M}" for h in rep["horas"])} if "horas" in rep else {"hora": f"{corre(rep['hora']):%H:%M}"})}
        return "recordar", {**d, "repite": rep, "cuando": proxima(rep, ahora).timestamp()}
    todos = [c - cuanto.total_seconds() for c in (d["cuando"], *d.get("mas", ())) if c - cuanto.total_seconds() > ahora.timestamp()]
    return ("recordar", {**{k: v for k, v in d.items() if k != "mas"}, "cuando": todos[0], **({"mas": todos[1:]} if todos[1:] else {})}) if todos else tarde


def _entender(texto, t, ahora):
    mover = _MOVER.search(t)
    if mover:   # «cambiá la alarma de las 7 a las 8», «pasá el recordatorio del dentista para mañana a las 5»
        nuevo = _entender("recordame " + texto[mover.end():], "recordame " + t[mover.end():], ahora)
        if nuevo and nuevo[0] == "recordar" and nuevo[1].get("cuando") and not nuevo[1].get("repite"):
            vieja, quien = _RELOJ.search(" " + mover.group(1)), mover.group(1)
            r = _reloj(vieja) if vieja else None
            return "mover_recordatorio", {"texto": "" if r else _limpiar(re.sub(r"^\W*(?:del?|para|que dice)\s+(?:(?:la|el|las|los)\s+)?", "", quien)),
                                          "hora": _hhmm(r[0], r[1]) if r else "", "cuando": nuevo[1]["cuando"], "alarma": "alarma" in t[mover.start():mover.start(1)], **_que_cambia(t[mover.end():])}
    verbo = _VERBO.search(t)
    borrar = re.search(r"\b(borra|cancela|saca|elimina|olvida|apaga|desactiva|quita)\w*\b", t)
    if borrar and not (verbo and (verbo.group(2) or verbo.group(5)) and verbo.start() < borrar.start()) and re.search(r"\b(recordatorios?|alarmas?|temporizador(?:es)?|timers?|agenda)\b", t):
        m = re.search(r"\b(?:recordatorio|alarma)s?\s+(?:de |del |para |que dice )(?:la |el |las |los )?(.+)", t)
        if m and not re.search(r"\btod[oa]s\b", t):
            r = re.fullmatch(_RELOJ, "las " + _limpiar(t[m.start(1):m.end(1)]))
            r = _reloj(r) if r else None
            return "olvidar_recordatorio", {"texto": "", "hora": _hhmm(r[0], r[1])} if r else {"texto": _limpiar(texto[m.start(1):m.end(1)])}
        if not re.search(r"\btod[oa]s\b", t):   # «cancelá la alarma»: esa, no todo lo que hay
            if m := re.search(r"\b(alarma|temporizador|timer|recordatorio)\b", t):
                return "olvidar_recordatorio", {"texto": "", "cual": "recordatorio" if m.group(1) == "recordatorio" else "alarma"}
        if re.search(r"\b(?:alarmas|temporizadores|timers)\b", t) and not re.search(r"\brecordatorios\b", t):
            return "olvidar_recordatorio", {"texto": "", "cual": "alarmas"}
        return "borrar_recordatorios", {}
    if re.search(r"^\W*(?:(?:decime|mostra(?:me)?|ver?|cuales son)\s+)?(?:que (?:recordatorios|alarmas)|(?:mis|los|las) (?:recordatorios|alarmas)|mi agenda|"
                 r"que tengo (?:agendado|anotado|pendiente|para hoy|para manana|que hacer hoy|que hacer manana|hoy|manana))\b", t) \
            or re.search(r"\b(?:tengo|ver|mostra\w*)\s+(?:\w+ )?(?:recordatorios|alarmas)\b", t) and not re.search(r"\d", t):
        return "recordatorios", {}

    repite_dicho = _TODOS.search(t) or _SEMANAL.search(t) or _CADA.search(t) or _DE_A.search(t) or _FINDE.search(t) or _HABILES.search(t) or _NESIMO.search(t) or _MENSUAL.search(t) or _CADA_DIAS.search(t)
    if not verbo:
        # «todos los días a esta hora tengo que tomar agua»: no dijo «recordame», pero se entiende
        dicho = repite_dicho and len(t) < 140 and re.search(r"\btengo que\b", t) and (_RELOJ.search(t) or _PUNTO.search(t) or _CADA.search(t))
        if not (dicho or _pelado(t, repite_dicho)):
            return None
    alarma = bool(verbo and verbo.group(3))
    hay = tiene_cuando(t)
    if not hay:
        if re.search(r"\b(?:escribi|redacta|traduci)\w*\b", t[:verbo.start()]):
            return None   # «escribime un recordatorio amable para un cliente»: quiere el texto
        if verbo.group(5) or re.search(r"\b(termin\w*|impresion|pieza|impresora)\b", t):
            return None   # «anotame ideas…» no es para la agenda; «avisame cuando termine» ya lo hace la impresora
        resto = t[verbo.end():]
        if verbo.group(2) and _PREGUNTA.search(resto):
            return None   # «recordame qué es la fotosíntesis» es una pregunta para la IA
        if verbo.group(3) and not re.match(r"^\W*(?:pone\w*|programa(?:me)?|activa(?:me)?|quiero|necesito)?\s*(?:una?|el|la)?\s*$", t[:verbo.start()]):
            return None
        if verbo.group(4) and not re.search(r"\b(?:agenda(?:me|melo|r|rme)|me agendes)\b", t):
            return None
    if verbo and _CREAR.search(t[:verbo.start()]):   # «haceme una página para agendar turnos» es para la IA
        return None

    tramos = [verbo.span()] if verbo else []
    if verbo:   # «haceme un favor, recordame…», «creame una alarma…»: eso no es parte del mensaje
        tramos += [m.span() for m in re.finditer(r"\b(?:me )?hace(?:me|s)? (?:un|el) favor\b|\b(?:hace|crea|programa|arma|genera|activa)(?:me|r|rme)?\s+(?:una?\s+|el\s+|la\s+)?$", t[:verbo.start()])]

    def usar(m):
        tramos.append(m.span())
        return m

    def mensaje():
        resto = list(texto)
        for a, b in tramos:
            resto[a:b] = " " * (b - a)
        msg = _limpiar("".join(resto))
        msg = re.sub(r"\s+,", ",", msg)
        for _ in range(8):
            antes = msg
            msg = re.sub(r"^del (?=\w)", "", msg, flags=re.I) if re.match(r"del \w+(?:ar|er|ir)\b", msg, flags=re.I) else re.sub(r"^del (?=\w)", "el ", msg, flags=re.I)
            msg = _limpiar(re.sub(r"^(?:que tengo que|tengo que|que|de que|de|para|por favor|pone(?:me|r)?|poné(?:me)?|podes|podés|podrias|podrías|"
                                  r"quiero|necesito|y|o|a|en|me|un|una|timai|hola|che|dale|bueno)\b(?!\s*$)\s*", "", msg, flags=re.I))
            msg = _limpiar(re.sub(r"\s+(?:por favor|para|del?|que|a|y|o|en|el|los|las)$", "", msg, flags=re.I))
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
        n = _numero(d.group(2)) + (0 if not d.group(4) else 0.25 if "cuarto" in d.group(4) else 0.5)
        resto = _numero(d.group(5)) * _SEGUNDOS[d.group(6)[0]] if d.group(5) else 0   # «en 1 hora y 20 minutos»
        return listo(ahora + timedelta(seconds=n * _SEGUNDOS[d.group(3)[0]] + resto))

    m = _RATO.search(t) or _MINUTOS_PELADOS.search(t)
    if m:   # «en un ratito» son 15 minutos; «despertame en 20», 20
        usar(m)
        return listo(ahora + timedelta(minutes=int(m.group(1)) if m.re is _MINUTOS_PELADOS else 15))

    # --- a qué hora
    horas, claras, antes = [], [], False
    for m in _RELOJ.finditer(t):
        r = _reloj(m)
        if r is None:
            if re.search(r"\d", m.group(1)):
                return error("Esa hora no existe. Probá con «a las 18:30».")
            continue
        usar(m)
        horas.append((r[0], r[1]))
        claras.append(r[2])
        antes = antes or "antes de" in m.group(0)
        # «a las 10, 14 y 18»
        cola = re.match(r"((?:\s*,\s*\d{1,2}(?::\d{2})?)*\s+y\s+\d{1,2}(?::\d{2})?)(?=\W*(?:$|[a-z]))(?!\s*(?:minutos|personas))", t[m.end():])
        if cola and not m.group(3):
            tramos.append((m.end(), m.end() + cola.end()))
            for x in re.finditer(r"(\d{1,2})(?::(\d{2}))?", cola.group(1)):
                if int(x.group(1)) < 24:
                    horas.append((int(x.group(1)), int(x.group(2) or 0)))
                    claras.append(int(x.group(1)) > 12)
    if not horas:
        m = _DESDE_HASTA.search(t)
        if m:   # «reunión de 14:00 a 16:00»: avisa al empezar, y el horario queda en el texto
            horas, claras = [(int(m.group(1)[:-3]), int(m.group(1)[-2:]))], [True]
        else:
            m = _RELOJ_SUELTO.search(t)
            if m:
                usar(m)
                r = _reloj(m)
                if r is None:
                    return error("Esa hora no existe. Probá con «a las 18:30».")
                horas, claras = [(r[0], r[1])], [r[2]]
        if horas and not (horas[0][0] < 24 and horas[0][1] < 60):
            return error("Esa hora no existe. Probá con «a las 18:30».")
    p = _PUNTO.search(t)
    if p:
        usar(p)
        horas.append({"mediodia": (12, 0), "medio dia": (12, 0), "medianoche": (0, 0)}.get(p.group(1), (ahora.hour, ahora.minute)))
        claras.append(True)
    momento = _MOMENTO.search(t)
    if momento and not horas:
        usar(momento)
        horas, claras = [_HORA_MOMENTO[next(x for x in momento.groups() if x)]], [True]
    parte = _PARTE_SUELTA.search(t) if not any(a <= x.start() < b for x in [_PARTE_SUELTA.search(t)] if x for a, b in tramos) else None
    if parte:
        usar(parte)
        cual = parte.group(1) or parte.group(2)
        if horas:
            horas = [(h + 12 if cual != "manana" and h < 12 and not c else h, mi) for (h, mi), c in zip(horas, claras)]
            claras = [True] * len(horas)

    # --- una vez por mes, o cada tantos días
    if m := _NESIMO.search(t):   # «el primer lunes de cada mes»; «el primer lunes del mes» es una sola vez
        usar(m)
        if not horas:
            horas, claras = [_HORA_PARTE[parte.group(1) or parte.group(2)] if parte else (9, 0)], [True]
        repite = {"mes_dia": [_ORDEN[m.group(1)], _DIAS.index(m.group(2))], "hora": _hhmm(horas[0][0] if claras[0] else _de_dia(horas[0][0], alarma), horas[0][1])}
        return listo(proxima(repite, ahora), **({} if m.group(0).endswith("del mes") else {"repite": repite}))
    m = _MENSUAL.search(t)
    if dos := _QUINCENA.search(t):   # «los días 1 y 15»
        usar(dos)
        horas, claras = horas or [(9, 0)], claras or [True]
        a, b = sorted((int(dos.group(1)), int(dos.group(2))))
        if not 1 <= a < b <= 31:
            return error("Ese día no existe.")
        repite = {"mes": a, "mes2": b, "hora": _hhmm(horas[0][0] if claras[0] else _de_dia(horas[0][0], alarma), horas[0][1])}
        return listo(proxima(repite, ahora), repite=repite)
    cada = None if m else _CADA_DIAS.search(t)
    if m or cada:
        usar(m or cada)
        if not horas:
            horas, claras = [_HORA_PARTE[parte.group(1) or parte.group(2)] if parte else (9, 0)], [True]
        hora = _hhmm(horas[0][0] if claras[0] else _de_dia(horas[0][0], alarma), horas[0][1])
        if m:
            dia = 31 if m.group(2) or m.group(3) else int(m.group(1) or m.group(4) or ahora.day)
            if not 1 <= dia <= 31:
                return error("Ese día no existe.")
            repite = {"mes": dia, "hora": hora}
        else:
            n = _numero(cada.group(1)) * (7 if cada.group(2) == "semanas" else 1) if cada.group(1) else 2 if cada.group(3) else 14 if cada.group(4) else 7
            if n != int(n) or not 1 <= n <= 366:
                return error("Puedo repetirlo cada 1 a 366 días.")
            dia = _EL_DIA.search(t) or _SEMANAL.search(t)
            primera = ahora + timedelta(days=(_DIAS.index(re.search(_DIA, dia.group(1)).group(1)) - ahora.weekday()) % 7 or 7) if dia else ahora
            if dia:
                usar(dia)
            elif hora <= ahora.strftime("%H:%M"):
                primera += timedelta(days=1)
            repite = {"cada_dias": int(n), "hora": hora, "ancla": primera.strftime("%Y-%m-%d")}
        return listo(proxima(repite, ahora), repite=repite)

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
    elif _EL_DIA.search(t) and not _FECHA.search(t):
        m = usar(_EL_DIA.search(t))
        fecha = ahora + timedelta(days=(_DIAS.index(m.group(1)) - ahora.weekday()) % 7 or 7)
    elif _UN_FINDE.search(t):
        usar(_UN_FINDE.search(t))
        fecha = ahora + timedelta(days=(5 - ahora.weekday()) % 7 or 7)
    elif _FIN_DE_MES.search(t):
        usar(_FIN_DE_MES.search(t))
        fecha = ahora.replace(day=calendar.monthrange(ahora.year, ahora.month)[1])
    elif _FIESTA.search(t):
        dia_f, mes_f = _FIESTAS[usar(_FIESTA.search(t)).group(1)]
        fecha = ahora.replace(day=dia_f, month=mes_f)
        if fecha.date() < ahora.date():
            fecha = fecha.replace(year=ahora.year + 1)
    elif _FECHA.search(t):
        m = usar(_FECHA.search(t))
        mes = _MESES.index(m.group(2)) + 1 if m.group(2) else int(m.group(4)) if m.group(4) else None
        for n in range(13 if mes is None else 9):   # 9: un 29 de febrero puede estar a 8 años
            try:
                cual = ahora.replace(year=ahora.year + (n if mes else (ahora.month - 1 + n) // 12), month=mes or (ahora.month - 1 + n) % 12 + 1, day=int(m.group(1)))
            except ValueError:
                continue
            if cual.date() >= ahora.date() and (not m.group(3) or cual.year == int(m.group(3))):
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
    if antes:   # «antes de las 5»: media hora antes, si todavía hay tiempo
        momentos = [x - timedelta(minutes=30) if x - timedelta(minutes=30) > ahora else x for x in momentos]
    momentos = sorted(set(momentos))
    return listo(momentos[0], **({"mas": [x.timestamp() for x in momentos[1:]]} if len(momentos) > 1 else {}))
