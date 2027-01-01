"""Modo Empresa: ventas, gastos, deudas, clientes, productos y anotaciones de un negocio chico.

Todo queda en timai.db, en esta PC. La plata se guarda en centésimos (enteros), para que las cuentas den justas.

- entender(texto, negocio): reconoce «vendí 3 tortas a 450» y devuelve {"que": …} o None. No usa IA.
- Negocio: guarda, suma y contesta.

Cuatro tipos de movimiento: venta, gasto, cobro (me pagan una deuda) y pago (pago una deuda mía). Lo fiado es una venta o un
gasto con fiado=1: no movió plata todavía, y suma al saldo de esa persona hasta que haya un cobro o un pago.
Un préstamo es un aporte (me prestaron) o un retiro (presté) con fiado=1: mueve la caja y la deuda, y no es venta ni gasto.
"""

import csv
import difflib
import io
import json
import logging
import re
import threading
import time
import unicodedata
from datetime import date, datetime, timedelta

ESQUEMA = """
CREATE TABLE IF NOT EXISTS neg_contactos(id INTEGER PRIMARY KEY AUTOINCREMENT, nombre TEXT NOT NULL, telefono TEXT DEFAULT '',
  nota TEXT DEFAULT '', creado REAL, cobrar TEXT DEFAULT '', cumple TEXT DEFAULT '', mensual TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS neg_productos(id INTEGER PRIMARY KEY AUTOINCREMENT, nombre TEXT NOT NULL, precio INTEGER DEFAULT 0,
  stock REAL, minimo REAL, creado REAL, costo INTEGER DEFAULT 0, receta TEXT DEFAULT '', unidad TEXT DEFAULT '', promo_n INTEGER DEFAULT 0, promo_precio INTEGER DEFAULT 0, antes INTEGER DEFAULT 0, hasta TEXT DEFAULT '', prox TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS neg_insumos(id INTEGER PRIMARY KEY AUTOINCREMENT, nombre TEXT NOT NULL, precio INTEGER DEFAULT 0, trae REAL NOT NULL, unidad TEXT NOT NULL, creado REAL);
CREATE TABLE IF NOT EXISTS neg_cuotas(id INTEGER PRIMARY KEY AUTOINCREMENT, movimiento_id INTEGER NOT NULL, n INTEGER NOT NULL, cada TEXT NOT NULL, primera TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS neg_arqueos(id INTEGER PRIMARY KEY AUTOINCREMENT, monto INTEGER NOT NULL, debia INTEGER, creado REAL NOT NULL);
CREATE TABLE IF NOT EXISTS neg_traidos(id INTEGER PRIMARY KEY AUTOINCREMENT, clave TEXT NOT NULL, movimiento_id INTEGER NOT NULL, lote INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS neg_movimientos(id INTEGER PRIMARY KEY AUTOINCREMENT, tipo TEXT NOT NULL, monto INTEGER NOT NULL,
  que TEXT DEFAULT '', cantidad REAL, unidades REAL DEFAULT 0, contacto_id INTEGER, producto_id INTEGER, fiado INTEGER DEFAULT 0,
  fecha TEXT NOT NULL, creado REAL, medio TEXT DEFAULT '');
CREATE INDEX IF NOT EXISTS i_neg_mov ON neg_movimientos(fecha);
CREATE TABLE IF NOT EXISTS neg_notas(id INTEGER PRIMARY KEY AUTOINCREMENT, texto TEXT NOT NULL, hecha INTEGER DEFAULT 0, creado REAL, para TEXT DEFAULT '', hora TEXT DEFAULT '', repite TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS neg_fijos(id INTEGER PRIMARY KEY AUTOINCREMENT, que TEXT NOT NULL, monto INTEGER NOT NULL, dia INTEGER DEFAULT 0, creado REAL, cuotas INTEGER DEFAULT 0, van INTEGER DEFAULT 0, desde TEXT DEFAULT '');
"""
log = logging.getLogger("timai.negocio")
# Retiro y aporte mueven plata de la caja pero no son ganancia ni pérdida. La devolución resta de las ventas; sus unidades van en negativo (vuelven).
TIPOS = ("venta", "gasto", "cobro", "pago", "retiro", "aporte", "devolucion")
_LA = {"venta": "la venta", "devolucion": "la devolución"}
NETO = "CASE tipo WHEN 'venta' THEN monto WHEN 'devolucion' THEN -monto ELSE 0 END"
MONEDAS = ("$", "US$", "€", "R$", "₲", "S/", "Bs")
# Lo que va en una copia de seguridad: tabla → columnas y de qué clase es cada una.
TABLAS = {
    "neg_contactos": {"id": int, "nombre": str, "telefono": str, "nota": str, "creado": float, "cobrar": str, "cumple": str, "mensual": str},
    "neg_productos": {"id": int, "nombre": str, "precio": int, "stock": float, "minimo": float, "creado": float, "costo": int, "receta": str, "unidad": str, "promo_n": int, "promo_precio": int, "antes": int, "hasta": str, "prox": str},
    "neg_cuotas": {"id": int, "movimiento_id": int, "n": int, "cada": str, "primera": str},
    "neg_arqueos": {"id": int, "monto": int, "debia": int, "creado": float},
    "neg_traidos": {"id": int, "clave": str, "movimiento_id": int, "lote": int},
    "neg_insumos": {"id": int, "nombre": str, "precio": int, "trae": float, "unidad": str, "creado": float},
    "neg_movimientos": {"id": int, "tipo": str, "monto": int, "que": str, "cantidad": float, "unidades": float, "contacto_id": int, "producto_id": int, "fiado": int, "fecha": str, "creado": float, "medio": str},
    "neg_notas": {"id": int, "texto": str, "hecha": int, "creado": float, "para": str, "hora": str, "repite": str},
    "neg_fijos": {"id": int, "que": str, "monto": int, "dia": int, "creado": float, "cuotas": int, "van": int, "desde": str},
}
# Unidad → de qué clase es y cuánto vale en la más chica de su clase.
UNIDADES = {"g": ("peso", 1), "kg": ("peso", 1000), "ml": ("liquido", 1), "l": ("liquido", 1000), "u": ("unidad", 1), "docena": ("unidad", 12), "cm": ("largo", 1), "m": ("largo", 100)}
COPIA = re.compile(r"Negocio \d{4}-\d\d-\d\d\.json")
GUARDAR_COPIAS = 30
MEDIOS = {"efectivo": "en efectivo", "transferencia": "por transferencia", "tarjeta": "con tarjeta", "mercado pago": "por Mercado Pago", "otro": "de otra forma"}
TOPE = 10 ** 13   # centésimos: cien mil millones


class ErrorNegocio(Exception):
    pass


# ---------------------------------------------------------------- textos y números
def llano(texto):
    """Minúsculas y sin tildes, letra por letra: cada posición es la misma que en el original."""
    return "".join((unicodedata.normalize("NFD", c)[0].lower() or c)[0] for c in texto)


def plata(centesimos, moneda="$"):
    n = abs(int(centesimos))
    entero = f"{n // 100:,}".replace(",", ".")
    return f"{'-' if centesimos < 0 else ''}{moneda}{'' if moneda == '$' else ' '}{entero}{f',{n % 100:02d}' if n % 100 else ''}"


def numero(texto):
    """«1.500» y «1,500» son mil quinientos; «12,5» y «12.5», doce y medio."""
    t = str(texto).strip()
    if re.fullmatch(r"[1-9]\d{0,2}(?:[.,]\d{3})+", t):   # «0,125» no es ciento veinticinco
        return float(re.sub(r"[.,]", "", t))
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+,\d{1,2}", t):
        return float(t.replace(".", "").replace(",", "."))
    if re.fullmatch(r"\d+(?:[.,]\d{1,3})?", t):
        return float(t.replace(",", "."))
    raise ErrorNegocio(f"No entiendo el número «{t[:20]}».")


def corto(n):
    """3.0 → 3, 2.5 → 2,5"""
    return "" if n is None else f"{n:g}".replace(".", ",") if n < 1e6 else str(int(n))


def a_centesimos(valor):
    """Lo que manda la ventana: un número, o el texto que escribió la persona."""
    try:
        n = float(valor) if isinstance(valor, (int, float)) and not isinstance(valor, bool) else numero(re.sub(r"[^\d.,]", "", str(valor or "")))
        c = round(n * 100)
    except (ErrorNegocio, ValueError, OverflowError):
        raise ErrorNegocio("Poné el monto en números, por ejemplo 1.350.")
    if not 0 < c <= TOPE:
        raise ErrorNegocio("El monto tiene que ser mayor que cero.")
    return c


def una_fecha(texto):
    try:
        return date.fromisoformat(str(texto)).isoformat() if texto else date.today().isoformat()
    except ValueError:
        raise ErrorNegocio("Esa fecha no existe.")


_DIAS = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]
_MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "setiembre", "octubre", "noviembre", "diciembre"]
_MES = rf"(?P<{{0}}>{'|'.join(_MESES)}|septiembre)"
_PARA = re.compile(rf"\b(?P<antes>(?:para|entregar|entrega|entregarle|entregarlo|entregarla)(?::| es)? )?(?:(?:el |este |la entrega del )?(?:proximo )?(?P<dia>{'|'.join(_DIAS)})\b(?! pasado)(?:,? (?P<n1>\d{{1,2}})(?: de {_MES.format('m1')})?(?=$|[\s,.;:)]))?"
                   rf"|(?:el )?(?P<d>\d{{1,2}})/(?P<m>\d{{1,2}})(?:/(?P<a>20\d\d|\d\d))?(?![\d/])|el (?P<n2>\d{{1,2}})(?: de {_MES.format('m2')}\b|(?=$|[,.;:)]|\s+(?:a|al|para|de la|de tarde|de manana|y|que|en|con)\b))"
                   r"|(?P<pm>pasado manana)|(?<!la )(?<!de )(?P<ma>manana)\b|(?P<hoy>hoy)\b)")
_ESPERA = re.compile(r"^(?:recordame |recordarme |acordate |avisame |no (?:me )?olvidar(?:me)? )?(?:de |que |para )?(?:hay que |tengo que |acordarme de )?\w+(?:ar|er|ir)(?:l[aeo]s?|se|me)?\b|\b(?:pedidos?|encargos?|encargo|encargaron|entregas?|entregar|turno|reunion|viene|vienen|retira|pasa a buscar)\b")




def para_cuando(texto, hoy=None):
    """El día de entrega que se nombra en una anotación («2 tortas para el sábado»), como AAAA-MM-DD, o "". Siempre hoy o después."""
    hoy, p = hoy or date.today(), llano(str(texto or ""))
    todos = list(_PARA.finditer(p))
    m = next((x for x in todos if x["antes"]), None) or next((x for x in todos if x["ma"] or x["pm"] or x["m1"] or x["m2"] or _ESPERA.search(p)), None)
    if not m and (f := _EN_UNOS.search(p)) and (f[0].startswith("dentro") or _ESPERA.search(p) or _FALTA_PARA.search(p)):   # «control en 15 días», «en un año»
        n = CANT.get(f["n"]) or int(f["n"])
        return (hoy + timedelta(days=n * (7 if f["u"][0] == "s" else 1)) if f["u"][0] in "ds" else _pasos(hoy, "mes", n * (12 if f["u"][0] == "a" else 1))).isoformat() if 0 < n < 400 else ""
    if not m:
        return ""
    if m["hoy"] or m["ma"] or m["pm"]:
        return (hoy + timedelta(days=0 if m["hoy"] else 1 if m["ma"] else 2)).isoformat()
    n, mes, anio = int(m["n1"] or m["n2"] or m["d"] or 0), m["m1"] or m["m2"], None
    if not n:
        return (hoy + timedelta(days=(_DIAS.index(m["dia"]) - hoy.weekday() - 1) % 7 + 1)).isoformat()
    mes = _MESES.index("setiembre" if mes == "septiembre" else mes) + 1 if mes else int(m["m"] or 0)
    if m["a"]:
        anio = int(m["a"]) + (2000 if len(m["a"]) == 2 else 0)
    for k in range(13):   # el primer día con ese número (y ese mes) que todavía no pasó
        a, x = hoy.year + (hoy.month - 1 + k) // 12, (hoy.month - 1 + k) % 12 + 1
        if mes in (0, x) and anio in (None, a):
            try:
                if (f := date(a, x, n)) >= hoy:
                    return f.isoformat()
            except ValueError:
                pass
    return ""


_HORA = re.compile(r"(?:\b(?:a|para|tipo|desde) las? (?P<h>\d{1,2})(?:[:.](?P<m>[0-5]\d)| y (?P<f>media|cuarto))?(?: ?(?:hs?|horas)\b)?|\b(?P<h2>\d{1,2}):(?P<m2>[0-5]\d)(?: ?hs?\b)?|\b(?P<h3>\d{1,2}) ?hs\b)(?P<parte> (?:de|por) la (?:manana|tarde|noche)| ?[ap]\.?m\b\.?)?")


def una_hora(texto):
    """La hora que se nombra («a las 4 de la tarde», «10:30»), como HH:MM, o "". De la 1 a las 7 sin aclarar es la tarde: nadie da turno a las 4 de la mañana."""
    if not (m := _HORA.search(llano(str(texto or "")))):
        return ""
    h, minutos, parte = int(m["h"] or m["h2"] or m["h3"]), int(m["m"] or m["m2"] or {"media": 30, "cuarto": 15}.get(m["f"], 0)), m["parte"] or ""
    if h < 12 and (re.search(r"tarde|noche|p", parte) or (not parte and h < 8 and h)):
        h += 12
    return f"{h:02d}:{minutos:02d}" if h < 24 else ""


CADA = {"mes": "por mes", "quincena": "cada 15 días", "semana": "por semana"}


def _pasos(primera, cada, k):
    """La fecha de la cuota k (desde 0). El 31 pasa al último día de los meses más cortos."""
    if cada != "mes":
        return primera + timedelta(days=k * (7 if cada == "semana" else 15))
    a, m = divmod(primera.month - 1 + k, 12)
    ultimo = ((date(primera.year + a, m + 1, 1) + timedelta(days=31)).replace(day=1) - timedelta(days=1)).day
    return date(primera.year + a, m + 1, min(primera.day, ultimo))


def dia_dicho(f, hoy=None):
    hoy, d = hoy or date.today(), date.fromisoformat(f)
    if 0 <= (d - hoy).days <= 1:
        return ("hoy", "mañana")[(d - hoy).days]
    return f"el {['lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo'][d.weekday()]} {d.day}/{d.month}" + (f"/{d.year}" if (d - hoy).days > 300 else "")


# ---------------------------------------------------------------- entender
_N = r"(?:\$u?\s*)?(?P<{0}>\d{{1,3}}(?:[.,]\d{{3}})+(?:,\d{{1,2}})?|\d+(?:[.,]\d{{1,2}})?)(?![\d]|[.,]\d)(?:\s*(?P<{0}m>mil|lucas?|k)\b)?(?:\s*(?:pesos?|mangos)\b)?"
CANT = {"un": 1, "una": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12}
_EN_UNOS = re.compile(rf"\b(?:en|dentro de) (?P<n>\d{{1,3}}|{'|'.join(CANT)}) (?P<u>dias?|semanas?|mes(?:es)?|anos?)\b")
_FALTA_PARA = re.compile(r"^(?:recordame|acordate|avisame|vacuna|control|revision|refuerzo|service|consulta|llamar|volver|vence|cita|visita)\b|\b(?:vuelve|toca|vence)\b")
_CANT = re.compile(rf"(?P<n>\d+(?:[.,]\d{{1,3}})?|{'|'.join(CANT)})\s+(?P<que>\S.*)")
_FIADO = re.compile(r"[,;]?\s*\b(?:(?:de |al )?fiad[oa]s?|a cuenta corriente|a cuenta|sin pagar|y (?:me |lo |la |los |las |me lo |me la |me los |me las )?(?:queda |quedo )?deb(?:e|iendo)|(?:y )?(?:todavia )?no me pago|(?:y )?(?:me )?lo[s]? paga(?: despues| luego)?)\b")
_CUANDO = re.compile(r"(?:^|[,\s]+)(hoy|ayer|anteayer|antes de ayer)(?=$|[\s,])")
_SEMANA = ["lun", "mar", "mie", "jue", "vie", "sab", "dom"]
_DIA = re.compile(r"(?:^|(?<=\s))(?<!para )(?<!con )el (?!\d+ por ciento)(?:(?P<dia>lunes|martes|miercoles|jueves|viernes|sabado|domingo)(?: pasado)?|(?P<n>\d{1,2}))(?=$|,|\s+(?:a|por|en|x) \$?\d|\s+(?:de|en|con) [^\W\d]|\s+(?:le |les |me |nos )?(?:vendi|gaste|compre|pague|cobre|\w+ me pago))")
_PRECIO = re.compile(rf"(?:^|\s)(?:(?P<prep>a|por|en|x|son|total)\s+)?{_N.format('v')}(?:\s*(?P<modo>cada un[oa]|c/u|la unidad|el kilo|la docena|en total|total|(?:por )?tod[oa]s?))?(?=$|[\s,])")
_TIEMPO = re.compile(r"\s*(?:horas?|minutos?|dias?|semanas?|mes(?:es)?|anos?|veces|vez|kilometros|km|puntos|por ciento|%)\b")
_DOLAR = re.compile(r"\b(?:dolares?|usd|euros?|reales)\b|u\$s|us\$|€")
# Una fecha escrita: siempre con «el», porque «1/2 kilo» no es el primero de febrero.
_FECHA = re.compile(rf"(?:^|(?<=\s))(?<!para )el (?P<n>\d{{1,2}})(?:/(?P<mes>\d{{1,2}})(?:/(?P<a>(?:20)?\d\d))?| de {_MES.format('m')})(?=$|[\s,])")
_VENDIO = re.compile(r"\b(?:vendi|gaste|compre|pague|cobre|pago|vendimos|gastamos|compramos|pagamos|cobramos)\b")
_PERIODO = r"(?P<per>(?:entre el|desde el|del) \d{1,2}(?: de (?:%s|septiembre))? (?:y el|al|hasta el) \d{1,2}(?: de (?:%s|septiembre))?|hoy|ayer|anteayer|(?:en )?la semana pasada|el (?:lunes|martes|miercoles|jueves|viernes|sabado|domingo)(?: pasado)?|el \d{1,2}(?: de (?:%s|septiembre))?|(?:en )?(?:esta|la) semana|(?:en )?(?:este|el) mes|(?:en )?el mes pasado|(?:en )?(?:este|el) ano|(?:en )?(?:%s|septiembre))" % (("|".join(_MESES),) * 4)


# «…, me paga el viernes»: cuándo prometió pagar. «… por transferencia»: cómo se pagó.
_DIA_PAGO = rf"(?:(?:para )?(?:el |este |el proximo )?(?:{'|'.join(_DIAS)})(?: que viene| proximo)?|(?:para )?(?:pasado )?manana|hoy|(?:para )?el \d{{1,2}}(?: de (?:{'|'.join(_MESES)}|septiembre))?|(?:para )?(?:el )?\d{{1,2}}/\d{{1,2}}|(?:a|para) fin de mes)"
_PROMETE = r"(?:(?:el resto |lo demas )?(?:me|nos) (?:l[oa]s? )?(?:pagan?|abona|va a pagar|tiene que pagar)|(?:el resto |lo demas )?(?:va a|tiene que|quedo en|quedo de) pagar(?:me|nos)?(?:l[oa]s?)?|dijo que (?:me |nos )?(?:l[oa]s? )?paga)(?: (?:todo|el resto|la deuda|lo que (?:me )?debe))?"
_PROMESA = re.compile(rf"(?:\s*[,;]\s*(?:y |pero |que )?|\s+(?:(?:y|pero|que) )?){_PROMETE} (?P<dia>{_DIA_PAGO})$")
_PROMESA_AL_REVES = re.compile(rf"{_PROMETE} (?P<dia>{_DIA_PAGO}),? (?P<c>[^\d$,]{{2,40}})")
_COMO = r"(?:en (?P<ef>efectivo)|(?:al|de) (?P<co>contado)|(?:por|con|x|mediante) (?:una |la |mi )?(?P<medio>transferencia|mercado ?pago|tarjeta(?: de (?:debito|credito))?|debito|credito))"
_PAGO_CON = re.compile(rf"(?:\s*,|\s+y)\s+(?:me |nos )?pago(?= {_COMO}(?:$|[\s,]))")
_MEDIO = re.compile(rf"[\s,]+{_COMO}(?=$|[\s,])")
# «…, me pagó 500 y debe el resto»: una venta fiada y un pago, no dos ventas.
_PARTE = re.compile(rf"(?:\s*[,;]\s*(?:y |pero )?|\s+(?:y|pero) )(?:me |nos )?(?:pago|dio|dejo|entrego|adelanto|seno) {_N.format('v')}(?: de sena| a cuenta| de adelanto)?(?: {_COMO})?"
                    rf"(?:\s*,?\s*(?:y )?(?:(?:me |nos )?(?:debe|queda debiendo|quedo debiendo) (?:el resto|lo demas|lo que falta)|(?:el resto|lo demas|lo que falta) (?:(?:me )?l[oa] (?:paga|debe) ?)?(?P<dia>{_DIA_PAGO})?))?$")
_DEBE_PARTE = re.compile(rf"(?:\s*[,;]\s*(?:y |pero )?|\s+(?:y|pero) )(?:me |nos )?(?:debe|queda debiendo|quedo debiendo) {_N.format('v')}$")


def _cual_medio(m):
    return "efectivo" if m["ef"] or m["co"] else "tarjeta" if re.match(r"tarj|deb|cred", m["medio"]) else "mercado pago" if m["medio"].startswith("merc") else "transferencia"


def _dia_promesa(dicho, hoy):
    if "fin de mes" in dicho:
        return ((hoy.replace(day=1) + timedelta(days=31)).replace(day=1) - timedelta(days=1)).isoformat()
    return para_cuando("para " + re.sub(r"^para ", "", dicho), hoy)


def _periodo_dicho(per, si_no="mes"):
    per, hoy = (per or "").replace("septiembre", "setiembre"), date.today()
    if len(dias := re.findall(r"(\d{1,2})(?: de (\w+))?", per)) == 2:   # «del 20 al 24»: el último que hubo
        (a, ma), (b, mb) = [(int(n), _MESES.index(x) + 1 if x in _MESES else 0) for n, x in dias]
        atras = [hoy - timedelta(days=k) for k in range(730)]
        fin = next((d for d in atras if d.day == b and mb in (0, d.month)), None)
        ini = next((d for d in atras if fin and d <= fin and d.day == a and (ma or mb and a <= b and mb or 0) in (0, d.month)), None)
        return f"entre{ini}_{fin}" if ini else si_no
    if per.endswith("semana pasada"):
        return "semana_pasada"
    if per == "anteayer":
        return f"dia{hoy - timedelta(days=2)}"
    if m := re.match(r"el (\w+)", per):
        if m[1] in _DIAS:   # el último que pasó
            return f"dia{hoy - timedelta(days=(hoy.weekday() - _DIAS.index(m[1])) % 7 or 7)}"
        if m[1].isdigit():
            n, mes = int(m[1]), next((i for i, x in enumerate(_MESES, 1) if per.endswith(x)), 0)
            d = next((d for d in (hoy - timedelta(days=k) for k in range(366)) if d.day == n and mes in (0, d.month)), None)
            return f"dia{d}" if d else si_no
    if mes := next((i for i, x in enumerate(_MESES, 1) if per.endswith(x)), 0):
        return f"mes{mes}"
    return next((k for k, x in (("ayer", "ayer"), ("semana", "semana"), ("pasado", "pasado"), ("ano", "ano"), ("hoy", "hoy"), ("mes", "mes")) if x in per), si_no)


def _valor(m, g="v"):
    return numero(m[g]) * (1000 if m[f"{g}m"] else 1)


def _limpiar(t):
    return re.sub(r"\s+", " ", t).strip(" ,.;:-")


def _nombre(t):
    t = _limpiar(re.sub(r"^(?:a |de |al |del )?(?:la |el |lo de )?", "", t, count=1, flags=re.I) if re.match(r"(?i)(?:a|de|al|del)\s", t) else t)
    return " ".join(p[:1].upper() + p[1:] for p in t.split())[:60]


# ---- el pedido que arma el cliente en la página del negocio (web/pagina.js) y llega por WhatsApp
VENDIDO = "Venta anotada."
SIN_LISTA = "No está en Productos: "
_DIAS_LARGOS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
_RENGLON = re.compile(r"(?P<n>\d{1,3}) ?[×x] ?(?P<que>\S.*?)(?:: ?(?:\$|US\$|€|R\$|₲|S/|Bs) ?(?P<v>\d[\d.]*(?:,\d\d)?))?", re.S)
_TOTAL = re.compile(r"Total(?: sin contar lo que no tiene precio)?: ?(?:\$|US\$|€|R\$|₲|S/|Bs) ?(?P<v>\d{1,3}(?:\.\d{3})+(?:,\d\d)?|\d+(?:,\d\d)?)")
_FIRMA = re.compile(r"\b(?:[Ss]oy|[Hh]abla|[Dd]e parte de|[Aa] nombre de) (?P<q>[A-ZÁÉÍÓÚÑ][\wáéíóúñü]+(?: [A-ZÁÉÍÓÚÑ][\wáéíóúñü]+)?)")


def _renglones(texto):
    """[(cantidad, qué, monto o None)] de los «• 2 × Budín», y lo que sobró. None si alguno no se entiende."""
    antes, *partes = texto.split("•")
    lista, sobra = [], ""
    for i, x in enumerate(partes):
        if i == len(partes) - 1:   # el último puede venir con más cosas abajo (o pegadas, si se perdieron los renglones)
            t = list(_TOTAL.finditer(x))
            corte = t[0].start() if t else x.find("\n") if "\n" in x.strip() else len(x)
            if not t and "\n" in x.strip():
                x = x.strip()
                corte = x.find("\n")
            x, sobra = x[:corte], x[corte:]
        m = _RENGLON.fullmatch(re.sub(r"\s+", " ", x).strip())
        if not m or not int(m["n"]):
            return None
        lista.append((int(m["n"]), m["que"][:80], round(numero(m["v"]) * 100) if m["v"] else None))
    return (lista, antes, sobra) if lista else None


def leer_pedido(texto):
    """«Hola, quiero pedir: • 2 × Budín de limón … Total: $640». None si no es uno de esos mensajes."""
    t = re.sub(r"[\u200b-\u200f\u202a-\u202e\ufeff]", "", str(texto or "")).replace("\xa0", " ").replace("\r", "").strip()
    if len(t) > 6000 or "•" not in t or not re.search(r"(?i)\bquiero pedir\b", t.split("•")[0]):
        return None
    if not (r := _renglones(t)):
        return None
    lista, antes, sobra = r
    m, total = _TOTAL.match(sobra), None
    if m:
        total, sobra = round(numero(m["v"]) * 100), sobra[m.end():]
    quien = re.search(r"(?:^|\n)\[[^\]\n]{4,40}\] ?(?P<q>[^:\n]{1,60}):", antes)   # así lo copia WhatsApp Web cuando son varios mensajes
    dicho = re.sub(r"(?i)hola,? quiero pedir:?", "", antes[quien.end():] if quien else antes)
    dicho = re.sub(r"\s+", " ", f"{dicho} {sobra}").strip(" .,;:-")
    quien = quien["q"].strip() if quien and len(re.sub(r"\D", "", quien["q"])) < 6 else ""
    if f := _FIRMA.search(dicho):
        quien = f["q"]
    return {"que": "pedido_wa", "lista": lista, "total": total, "contacto": _limpiar(quien)[:60], "dicho": dicho[:400]}


# ---- el pedido escrito a mano: «hola! me guardás 2 tortas y una docena de empanadas para el sábado?»
_QUIERE = re.compile(r"(?<!\bno )(?<!\w)(?:quiero|quisiera|queria|querria|necesito|te encargo|encargo|encargarte|encargarle|pedirte|(?:me |nos )?(?:guardas|guardarias|reservas|anotas|apartas|preparas|separas|haces|harias|mandas|traes)|haceme|guardame|reservame|anotame|mandame|preparame|separame)"
                     r"(?: (?:pedir(?:te|les?)?|encargar(?:te|les?)?|reservar(?:te)?|comprar(?:te)?|que me (?:guardes|hagas|reserves|prepares|mandes)))?:?\s+(?=(?:\d|(?:media|un|una|unos|unas|" + "|".join(CANT) + r")\b))")
_NO_ES_PEDIDO = re.compile(r"\b(?:posts?|afiches?|carteles?|imagen(?:es)?|dibujos?|logos?|videos?|paginas?|textos?|ideas|historias?|guion|slogans?|eslogan|folletos?|presupuestos?|vend\w+|gast[eo]|cobre|me deben?)\b")
_CADA_COSA = re.compile(r"(?:[;,\n]|\s+(?:y|e|mas|tambien)\s)\s*(?:y\s|e\s|tambien\s)?|\.\s+|[?!]+|\s\+\s")


def cosas_pedidas(texto, neg, suelto=False):
    """([(cantidad, qué, None)], [lo que tiene cantidad y no está en Productos]). Con `suelto`, «torta» solo es una torta."""
    lista, dudas, p, ini = [], [], llano(texto), 0
    for parte in [*(p[ini:(ini := m.end())][:-(m.end() - m.start())] for m in _CADA_COSA.finditer(p)), None]:
        parte = re.sub(r"\s+", " ", p[ini:] if parte is None else parte).strip(" .:-")
        c = re.match(r"(?:(?P<n>\d{1,3})(?![\d.,/:%])|(?P<c>" + "|".join(CANT) + r")\b)\s+(?P<q>.+)", parte)
        media = re.match(r"(?:una )?(media docena de .+)", parte)
        n, q = (1, media[1]) if media else (int(c["n"] or CANT[c["c"]]), c["q"]) if c else (1, parte) if suelto else (0, "")
        if not n or not q or re.match(r"(?:de|y|sin|con) ", q):   # «2 tortas, una sin azúcar» son 2
            continue
        palabras = q.split()[:9]
        for k in range(len(palabras), 0, -1):   # del nombre más largo al más corto: «torta de chocolate para el sábado»
            nombre = " ".join(palabras[:k]).strip(" ,.;")
            if palabras[k - 1] in ("de", "con", "sin", "para", "el", "la"):
                continue
            prod, por = neg.del_pedido(nombre)
            if prod:
                lista.append((n, prod["nombre"] if por == 1 else re.match(r"(?:media )?docenas? de ", nombre)[0] + prod["nombre"], None))
                break
        else:
            if (c or media) and not re.match(r"(?:a|hs|horas?|dias?|personas?|minutos?|semanas?|vez|veces|cuadras?)\b", q):
                dudas.append(f"{n} {re.split(r' (?:para|por|que|si|gracias|a|con) ', q)[0][:40]}")
    return lista, dudas


def pedido_a_mano(texto, neg):
    t = re.sub(r"[\u200b-\u200f\u202a-\u202e\ufeff]", "", str(texto or "")).replace("\xa0", " ").replace("\r", "").strip()
    if not t or len(t) > 1500:
        return None
    prefijo = re.compile(r"(?m)^\[[^\]\n]{4,40}\] ?(?P<q>[^:\n]{1,60}): ?")
    quien = prefijo.search(t)
    quien = quien["q"].strip() if quien and len(re.sub(r"\D", "", quien["q"])) < 6 else ""
    t = _a_cifras(prefijo.sub("", t))
    m = _QUIERE.search(llano(t))
    if not m or _NO_ES_PEDIDO.search(llano(t)):
        return None
    lista, dudas = cosas_pedidas(t[m.end():], neg)
    if not lista:
        return None
    if f := _FIRMA.search(t):
        quien = f["q"]
    return {"que": "pedido_wa", "lista": lista, "total": None, "contacto": _limpiar(quien)[:60], "dicho": re.sub(r"\s+", " ", t)[:600], "dudas": dudas}


def entender(texto, negocio, hoy=None):
    """Devuelve lo que hay que hacer, o None si no es una cuenta clara. `falta` avisa que hay que preguntar algo."""
    texto = dictado.limpio(texto)
    de_otro = senas.encarga(texto)   # «Ana me encargó 2 tortas» lo escribe quien vende, no el cliente
    if r := leer_pedido(texto) or (None if de_otro else pedido_a_mano(texto, negocio)):
        return r
    o = re.sub(r"\s+", " ", texto or "").strip()
    pregunta = "?" in o or "¿" in o
    o = o.strip(" ¿?¡!.")
    o = re.sub(r"(?i)^(?:timai\s*,?\s*)?(?:anot(?:á|a|ame|alo|ar|á que|a que|ame que)\s*:?\s+)(?=(?:que\s+)?(?:hoy|ayer|le |les |vend|gast|compr|pagu|cobr|\S+ (?:me )?debe |\S+ me pag|me pag|(?:le )?debo|venta|gasto))(?:que\s+)?", "", o)
    if not o or len(o) > 300:
        return None
    o = _a_cifras(re.sub(rf"(?i)(?:\b({'|'.join(CANT)}))? ?\bpor ciento\b", lambda m: (corto(CANT[m[1].lower()]) if m[1] else "") + "%", o))   # si no, «ciento» se lee 100
    if not pregunta and (r := _de_caja(llano(o), negocio)):
        return r
    if (r := dichos.entender(llano(o), o, negocio, hoy or date.today(), pregunta)) and isinstance(r, dict):
        return r
    o = r or o
    if r := promos.entender(llano(o), o, negocio, pregunta):
        return r
    if not pregunta and (r := repartidos.entender(llano(o), o, negocio, hoy or date.today())):
        return r
    if r := senas.entender(llano(o), o, negocio, pregunta) or (pedido_a_mano(texto, negocio) if de_otro else None):
        return r
    dia = date.today().isoformat()   # el total del día, cuando ya hay ventas anotadas, las contaría dos veces
    if re.match(r"(?:hoy )?(?:hice|hicimos|facture) \$?\d[\d.,]*(?: ?mil| lucas?| pesos)?$|(?:(?:la )?caja (?:de hoy )?(?:fue|son|dio|cerro)|(?:hoy )?cerre (?:el dia|la caja|hoy) (?:con|en)|ventas? (?:del dia|de hoy|total(?:es)?)(?: de)? \$?\d|hoy (?:vendi|vendimos) \$?\d[\d.,]*(?: ?mil| lucas?| pesos)? (?:en total|en todo el dia)$)", llano(o)) and (ya := negocio.totales(dia, dia)["ventas"]) > 0:
        return {"que": "falta", "texto": f"Hoy ya tenés ventas anotadas por {negocio.plata(ya)}. Para no sumarlas dos veces, anotá solo lo que falta: «vendí 500»."}
    o = re.sub(r"(?i)^(cu[aá]ndo) (?:vino|estuvo) (?=.+ [uú]ltima vez$)", r"\1 compró ", o)
    o = re.sub(r"(?i)^(cu[aá]nt[oa]s .+?) (?:hice|hicimos|di|dimos)\b", r"\1 vendí", o) if pregunta or llano(o).startswith("cuant") else oficios.acomodar(o, negocio)
    o = re.sub(r"(?i)^((?:hoy|ayer|anteayer),? )?(?:me|nos) (?=compr(?:[eé]|amos) )", r"\1", o)
    for a, b in _IGUALES:
        o = a.sub(b, o)
    o = re.sub(r"(?i)^(vendí \S+) de el ", r"\1 del ", o)
    if re.match(rf"(?:\d+(?:[.,]\d+)?|{'|'.join(CANT)}) [^\d$]+? a \$?\d[\d.,]*(?: (?:cada un[oa]|c/u|pesos))?$", llano(o)):   # «3 tortas a 450», sin verbo, es una venta
        o = "vendí " + o
    if not pregunta:
        o = medidas.acomodar(o, negocio)
        if isinstance(o, dict):
            return o
    o = _seguidas(o)
    p = llano(o)
    r = cumples.entender(p, o, negocio, pregunta) or cuotas.entender(p, o, negocio, pregunta) or _mostrador(p, o, negocio, pregunta) or _pago_cuota(p, o, negocio, pregunta) or _consulta(p, o, negocio)
    if r:
        return r
    if not pregunta and (r := _ya_no_debe(p, o, negocio)):
        return r
    if not pregunta and _VERBO.search(p) and (m := _CUOTAS.search(p)):
        antes = re.match(r"(?:hoy|ayer|anteayer|antes de ayer),? ", p)
        if not antes:
            return _en_cuotas(o, m, negocio)
        resto, atras = o[antes.end():], 0 if p.startswith("hoy") else 1 if p.startswith("ayer") else 2
        r = _en_cuotas(resto, _CUOTAS.search(llano(resto)), negocio)
        return {**r, **({"fecha": (date.today() - timedelta(days=atras)).isoformat()} if atras and r["que"] in ("movimiento", "fijo") else {}), **({"opciones": [{**x, "frase": o[:antes.end()] + x["frase"]} for x in r["opciones"]]} if r.get("opciones") else {})}
    if not pregunta and re.match(r"(?:le |les )?vend(?:i|imos) ", p):
        o = _sin_comas(o, negocio)
        if (m := re.fullmatch(rf"(?P<a>(?:le |les )?vend(?:i|imos) (?P<n>\d{{1,3}}|{'|'.join(CANT)}) (?P<que>[^\d$,]{{3,40}}?)) de {_N.format('v')}", llano(o))) and _total_o_cada(float(CANT.get(m["n"]) or m["n"]), m["que"], _valor(m), negocio) == "a":   # «2 tortas de 900»
            o = o[:m.end("a")] + " a " + o[m.start("v"):]
        p = llano(o)
    if not pregunta and (m := _SIN_A.fullmatch(p)) and not _SEPARA.search(m["que"]):   # «vendí 2 tortas 1780»: ¿en total o cada una?
        como = _total_o_cada(numero(m["n"]) if m["n"][0].isdigit() else CANT[m["n"]], m["que"], _valor(m), negocio)
        antes, cual, cuanto = o[:m.start("n")], o[m.start("n"):m.end("que")], o[m.start("v"):m.end("v")] + (" mil" if m["vm"] else "")
        resto = o[m.start("resto"):m.end("resto")] if m["resto"] else ""
        if not como:
            return {"que": "falta", "texto": f"¿{negocio.plata(round(_valor(m) * 100))} es por todo o por cada uno?", "opciones": [{"texto": "Por todo", "frase": f"{antes}{cual} por {cuanto}{resto}"}, {"texto": "Cada uno", "frase": f"{antes}{cual} a {cuanto}{resto}"}]}
        o = f"{antes}{cual} {como} {cuanto}{resto}"
        p = llano(o)
    if pregunta:
        return None
    hoy = hoy or date.today()
    fecha, cobrar, medio = hoy, "", ""
    if r := _turno(p, o) or _presupuesto(p, o, negocio) or _fijo(p, o):
        return r
    if (m := _PROMESA_AL_REVES.fullmatch(p)) and (c := negocio.contacto(o[m.start("c"):m.end("c")])) and (d := _dia_promesa(m["dia"], hoy)):
        return {"que": "promesa", "contacto": c["id"], "dia": d}
    if (m := _PROMESA.search(p)) and (cobrar := _dia_promesa(m["dia"], hoy)):
        o, p = _sacar(o, p, m)
        if not re.search(r"\d", p) and (c := negocio.contacto(o)):
            return {"que": "promesa", "contacto": c["id"], "dia": cobrar}
    parte = None
    vende = _VERBO.match(re.sub(r"^(?:hoy|ayer|anteayer|el [^,]{1,20}?),? (?=(?:le |les )?vendi)", "", p))
    vende = bool(vende and vende["venta"] or _TRABAJO.match(re.sub(r"^(?:hoy|ayer|anteayer|el [^,]{1,20}?),? (?=trabaj|hice|di|le )", "", p)))
    if not vende and (m := re.search(r",? (?:y |pero )?(?:me |nos )?(?:debe|queda debiendo|quedo debiendo) (?:el resto|lo demas|lo que falta)$", p)):   # «Pedro pagó 300 y debe el resto»
        o, p = _sacar(o, p, m)
    if vende and (m := _PARTE.search(p) or _DEBE_PARTE.search(p)):
        pagada = m.re is _PARTE
        parte = {"monto": round(_valor(m) * 100), "pagada": pagada, "medio": _cual_medio(m) if pagada and (m["ef"] or m["co"] or m["medio"]) else ""}
        if pagada and m["dia"]:
            cobrar = _dia_promesa(m["dia"], hoy) or ""
        o, p = _sacar(o, p, m)
    o = re.sub(r"\s+", " ", _aca(_PAGO_CON, o, " "))   # «…, me pagó con tarjeta» es parte de esa venta, no otra cuenta
    p = llano(o)
    if (m := _HORA.search(p)) and m["h"] and _VERBO.match(re.sub(r"^(?:hoy|ayer) ", "", p)):   # a qué hora la vendió no cambia la cuenta
        o, p = _sacar(o, p, m)
    if re.search(r"\b(?:transfirio|transfirieron|deposito|depositaron|giro)\b", llano(texto)):
        medio = "transferencia"
    if (m := _FECHA.search(p)) and _VENDIO.search(p):
        mes = int(m["mes"]) if m["mes"] else _MESES.index("setiembre" if m["m"] == "septiembre" else m["m"]) + 1
        try:
            fecha = date(int(m["a"][-2:]) + 2000 if m["a"] else hoy.year, mes, int(m["n"]))
            if fecha > hoy and not m["a"]:   # el último que pasó
                fecha = fecha.replace(year=hoy.year - 1)
        except ValueError:
            return {"que": "falta", "texto": f"No entiendo la fecha «{m[0].strip()}». Escribila así: «vendí 3 tortas el 20/12»."}
        if fecha > hoy:
            return {"que": "falta", "texto": "Esa fecha todavía no llegó. Fijate el día y escribilo de nuevo."}
        o, p = _sacar(o, p, m)
    m = _CUANDO.search(p)
    if m and (m.start() == 0 or m.end() == len(p) or p[:m.start()].split()[-1:] != ["de"]):
        fecha = hoy - timedelta(days={"hoy": 0, "ayer": 1}.get(m[1], 2))
        o, p = _sacar(o, p, m)
    elif (m := _DIA.search(p)) and re.search(r"\b(?:vendi|gaste|compre|pague|cobre|pago|vendimos|gastamos|compramos|pagamos)\b", p):
        if m["dia"]:   # el último que pasó
            fecha = hoy - timedelta(days=(hoy.weekday() - _SEMANA.index(m["dia"][:3])) % 7 or 7)
        elif 1 <= int(m["n"]) <= 31:
            while fecha.day != int(m["n"]):
                fecha -= timedelta(days=1)
        o, p = _sacar(o, p, m)
    r = _una(o, negocio) if not _SEPARA.search(p) else _varios(o, negocio)
    if _DOLAR.search(p) and negocio.moneda == "$" and (r or re.search(r"\d", p) and re.search(r"\b(?:vend[ií]|cobr[eé]|gast[eé]|(?:me|nos) (?:pago|debe|dio))\b", p)):
        return {"que": "falta", "texto": "Llevo todo en una sola moneda. Pasalo a pesos y lo anoto."}
    if parte and (not r or r["que"] in ("movimiento", "varios")):
        ventas = [] if not r else r["lista"] if r["que"] == "varios" else [r]
        if not ventas or any(x["tipo"] != "venta" for x in ventas):
            return None
        if len({x.get("contacto") for x in ventas}) > 1:   # ¿quién de los dos pagó una parte?
            return DE_A_UNA
        total, quien = sum(x["monto"] for x in ventas), next((x["contacto"] for x in ventas if x.get("contacto")), "")
        pago = parte["monto"] if parte["pagada"] else total - parte["monto"]
        if pago < 0 or pago > total:
            return {"que": "falta", "texto": f"No me dan los números: la venta es de {negocio.plata(total)}. Decímelo de nuevo."}
        if pago < total:
            if not quien:
                return {"que": "falta", "texto": "¿A nombre de quién lo dejo? Decime, por ejemplo: «le vendí a Ana 2 tortas por 900, me pagó 500»."}
            for x in ventas:
                x["fiado"] = 1
            r = {"que": "varios", "lista": ventas + ([{"que": "movimiento", "tipo": "cobro", "monto": pago, "contacto": quien, "detalle": "", **({"medio": parte["medio"]} if parte["medio"] else {})}] if pago else [])}
        elif parte["medio"]:
            for x in ventas:
                x.setdefault("medio", parte["medio"])
    if cobrar and r and r["que"] == "varios" and len({x.get("contacto") for x in r["lista"]}) > 1:
        return DE_A_UNA
    for x in r["lista"] if r and r["que"] == "varios" else [r] if r else []:
        x.setdefault("fecha", fecha.isoformat())
        if medio and x["que"] == "movimiento":
            x.setdefault("medio", medio)
        if cobrar and x["que"] == "movimiento":   # si va a pagar, todavía lo debe
            if x["tipo"] not in ("venta", "cobro") and not (x["tipo"] == "retiro" and x.get("fiado")):
                return None
            x.update(cobrar=cobrar, **({"fiado": 1} if x["tipo"] == "venta" else {}))
    return r


# ---- números en palabras: así los escribe a veces el micrófono
_SUELTOS = {**CANT, "un": 1, "trece": 13, "catorce": 14, "quince": 15, "dieciseis": 16, "diecisiete": 17, "dieciocho": 18, "diecinueve": 19, "veinte": 20, "veintiun": 21, "veintiuno": 21, "veintiuna": 21, "veintidos": 22,
            "veintitres": 23, "veinticuatro": 24, "veinticinco": 25, "veintiseis": 26, "veintisiete": 27, "veintiocho": 28, "veintinueve": 29}
_DECENAS = {"treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60, "setenta": 70, "ochenta": 80, "noventa": 90}
_CIENTOS = {"cien": 100, "ciento": 100, **{p + "cient" + g: n for p, n in (("dos", 200), ("tres", 300), ("cuatro", 400), ("sete", 700), ("ocho", 800), ("nove", 900)) for g in ("os", "as")},
            "quinientos": 500, "quinientas": 500, "seiscientos": 600, "seiscientas": 600}
_TODAS = {**_SUELTOS, **_DECENAS, **_CIENTOS}
_CHICOS = "un|uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve"
_PIEZA = "(?:(?:" + "|".join(_DECENAS) + rf")\s+y\s+(?:{_CHICOS})\b|(?:" + "|".join(sorted([*_TODAS, "mil"], key=len, reverse=True)) + r")\b)"   # la «y» solo une «treinta y cinco»: «por cien y dos remeras» son dos cosas
_PALABRAS = re.compile(rf"(?<!\w){_PIEZA}(?:\s+{_PIEZA})*")


def _a_cifras(o):
    """«Cuatrocientos cincuenta» → 450. Los chiquitos («tres tortas») quedan como están. Si las palabras no arman un número, no toca nada."""
    def cambiar(m):
        ws, total, parte, antes = m[0].split(), 0, 0, 10 ** 6
        if len(ws) == 1 and ws[0] in CANT:
            return None
        for w in ws:
            if w == "y":
                if antes not in _DECENAS.values():
                    return None
            elif w == "mil":
                if total:
                    return None
                total, parte, antes = (parte or 1) * 1000, 0, 10 ** 6
            else:
                n = _TODAS[w]
                if (100 if antes >= 1000 else 30 if antes >= 100 else 10) and not (antes >= 1000 or (antes >= 100 and n < 100) or (antes in _DECENAS.values() and n < 10)):
                    return None
                parte, antes = parte + n, n
        return str(total + parte)
    p, fin, salida = llano(o), 0, []
    for m in _PALABRAS.finditer(p):
        if re.search(r"\d\s*$", p[:m.start()]) or (c := cambiar(m)) is None:   # «2 mil» ya se entiende
            continue
        salida += [o[fin:m.start()], c]
        fin = m.end()
    return "".join(salida) + o[fin:]


# Otras formas de decir lo mismo.
# Cómo se dice cada medida al comprar → la de la receta.
_MEDIDAS = {**dict.fromkeys(("kilo", "kilos", "kg", "kgs", "k"), "kg"), **dict.fromkeys(("gramo", "gramos", "gr", "grs", "g"), "g"), **dict.fromkeys(("litro", "litros", "lt", "lts", "l"), "l"), **dict.fromkeys(("ml", "mililitros"), "ml"), **dict.fromkeys(("docena", "docenas"), "docena"), **dict.fromkeys(("metro", "metros", "m"), "m"), "cm": "cm"}
_U = "|".join(sorted(_MEDIDAS, key=len, reverse=True))
_IGUALES = [(re.compile(a, re.I), b) for a, b in (
    (r"^ventas? (?:del d[ií]a|de hoy|total(?:es)?)(?: de)? (?=\$?\d)", "vendí "), (r"^(vend[ií]\b.+?),? en (?:vez|lugar) de \$?\d[\d.,]*$", r"\1"), (r"^vendid[oa]s?:? (?=\d|un)", "vendí "),
    (r"^entr[oó] (?:plata |guita )?(?=\$?\d[\d.,]*(?: ?mil| lucas?)?(?: pesos)?(?: (?:por|de) |$))", "cobré "), (r"^(.{2,40}?) me dej[oó] (\$?\d[\d.,]*(?: ?mil| lucas?)?)(?: pesos)?$", r"\1 me dio \2"),
    (r"^(.{2,40}?) (?:me )?debe (\$?\d[\d.,]*(?: ?mil| lucas?)?)(?: pesos)? m[aá]s$", r"\1 me debe \2"), (r"^me com[ií] (?=\d|un)", "regalé "), (r"^(?!me |le |se )([^\d$,]{2,40}?) (?:me )?cancel[oó] (?:el|su) (pedido|encargo|turno)$", r"cancelá el \2 de \1"), (r"^(cu[aá]nto) le (?:gano|saco) a(?: cada| el| la| los| las|l)* (.+)$", r"\1 gano con cada \2"), (r"^(?:le )?vend[ií] (.+ \$?\d[\d.,]*(?: ?mil| lucas?)?),? ([^\W\d]{2,20}) (?:me )?(?:l[ao]s? )?debe$", r"le vendí a \2 \1 fiado"), (r"^nos comimos (?=\d|un)", "regalamos "), (r"^((?:le |les )?(?:vend|gast|compr|pagu|cobr)\w+ .*?)(?<! el)(?<! del) (\d{1,2}/\d{1,2})(?=$|,| (?:a|por|en) )", r"\1 el \2"),
    (r"^(gast(?:é|e|amos) \$?\d{2}[\d.,]*(?: ?mil| lucas?)?)(?: pesos)? (?!(?:en|de|por|a|al|con|para|y|hoy|ayer|pesos|mil|lucas?|kilos?|kg|litros?|metros?|horas?|minutos?|d[ií]as?|semanas?|m[aá]s|menos|cada|el|la|los|las|anteayer)\b)(?=[^\W\d]{3})([^\d,;]{3,40})$", r"\1 en \2"),
    (r"\b(\d+) (?:lucas?|mil) y media\b", r"\1,5 mil"), (r"\b(?:una )?luca y media\b", "1500"),
    (r"^(?:le |les )(?:di|dej[eé]|llev[eé]|entregu[eé]) fiad[oa]s? (.+)$", r"le vendí \1 fiado"), (r"^((?:le |les )?(?:pagu[eé]|cobr[eé]|di) \$?\d[\d.,]*(?: ?mil| lucas?| pesos)?) a cuenta(?= (?:a|al|de)\b)", r"\1"),
    (r"^(?:me|nos) robaron (\$?\d[\d.,]*(?: ?mil| lucas?| pesos)?)$", r"gasté \1 en robo"),
    (r"^(?:el|la|los|las) ([^\d$,]{2,40}?) (?:me|nos) (?:cobr[oó]|cobraron|descont[oó]|descontaron) (\$?\d[\d.,]*(?: ?mil| lucas?)?)(?: pesos)?(?: (?:de|por) ([^\d$,]{2,60}))$", r"gasté \2 en \3 (\1)"),
    (r"^(?:el|la|los|las) ([^\d$,]{2,40}?) (?:me|nos) (?:cobr[oó]|cobraron|descont[oó]|descontaron) (\$?\d[\d.,]*(?: ?mil| lucas?)?)(?: pesos)?$", r"gasté \2 en \1"),
    (r"^(pagu[eé] \$?\d[\d.,]*(?: ?mil| lucas?)?)(?: pesos)? (?=(?:el|la|los|las) )(?!el (?:\d|lunes|martes|mi[eé]rcoles|jueves|viernes|s[aá]bado|domingo))", r"\1 de "), (r"^(?:le )?adelant[eé] (\$?\d[\d.,]*(?: ?mil| lucas?)?)(?: pesos)? (?:a|al) ([^\d$,]{2,40})$", r"le pagué \1 a \2 por adelanto"),
    (r"^cobr[eé] (?:el |la |los |las )([^\d$,]{2,40}?) (?:de |por )?(\$?\d[\d.,]*(?: ?mil| lucas?)?)(?: pesos)?$", r"cobré \2 de \1"),
    (r"^(\S+(?: \S+)?) (?:me )?(?:dice|dijo|qued[oó]|avis[oó]) (?:que |en )?(?:me |nos )?pag(?:a|ar|arme) ", r"\1 me paga "),
    (r"^me (?=gast[eé]\b)", ""), (r"^ventas?\s*:\s*", "vendí "), (r"^gastos?\s*:\s*", "gasté en "), (r"^(?:me|nos) pagaron (?=[$\d])", "cobré "),
    (r"^(?:me |nos )?(?:entraron|ingresaron|depositaron|transfirieron) (?=\$?\d[\d.,]*(?: ?mil| lucas?| ?k)?(?: pesos)?(?: (?:por|de) |$))", "cobré "),
    (r"^(?:le |les )?fi[eé] (?=(?:\$?\d|un|a ))(.+)$", r"le vendí \1 fiado"), (r"\b(me|nos) (?:qued[oó] (?:debiendo|a deber)|est[aá] debiendo)\b", r"\1 debe"),
    (r"\bya (?=(?:me|nos) pag[oó]\b)", ""), (r"(\b(?:me|nos) pag[oó]) l[oa]s (?=\$?\d)", r"\1 "),
    (r"^(?:b|v)end(i|í)(?=\s)", "vendí"), (r"^(?:(?:hoy )?(?:hice|hicimos|facturé|facture)|(?:la )?caja (?:de hoy )?(?:fue|son|dio|cerró en)(?: de)?|(?:hoy )?cerr[eé] (?:el día|la caja|hoy) (?:con|en)) (?=\$?\d[\d.,]*(?: ?mil| lucas?| pesos)?$)", "vendí "),
    (r"^(?:le |les )?(?:hice|hicimos) (?!(?:l[ao]s? |unas? |mis? )?compras?\b|(?:un |una )?(?:pago|gasto|transferencia|pedido|dep[oó]sito)\b)(.+? (?:por|a) \$?\d[\d.,]*(?: pesos)?)$", r"vendí \1"),
    (r"^(?:le |les )?(?:arregl[eé]|repar[eé]) (.+? por \$?\d.*)$", r"vendí arreglo de \1"), (r"^(?:le |les )?instal[eé] (.+? por \$?\d.*)$", r"vendí instalación de \1"),
    (r"^(?:anotale|anótale|sumale|cargale|agregale) (\$?\d[\d.,]*)((?: (?:de|por) .+?)?) (?:a|al) ([^\d$,]{2,40})$", r"\3 me debe \1\2"), (r"^(.{2,40}?) (?:cancel[oó]|sald[oó]) (?:(?:la |su |toda la )?(?:deuda|cuenta)|todo)$", r"\1 me pagó todo"),
    (r"^(\S+(?: \S+)?) se llev[oó] (.+?),? (?:y |pero )?no (?:me |nos )?(?:l[oa]s? )?pag[oó]$", r"le vendí a \1 \2, fiado"),
    (r"^(\S+(?: \S+)?) se llev[oó] (.+)$", r"le vendí a \1 \2"),
    (r"^(?:pagu[eé]|gast[eé]|pagamos|gastamos) (\$?\d[\d.,]*(?: ?mil| lucas?)?)(?: pesos)? (?:por|en) ((?:\d{1,4}(?:[.,]\d{1,3})?|un[oa]?|dos|tres|media|medio) (?!pesos|mil\b|lucas?\b|cuotas?\b)[^\W\d][^\d$,]*)$", r"compré \2 por \1"),
    (r"^((?:le |les )?(?:vend|compr)\w+ .+) de (\$?\d[\d.,]*) (cada un[oa]|c/u)$", r"\1 a \2 \3"),   # «gasté 500 en 2 pizzas»: el monto va primero
    (rf"^(compr[eé]|compramos) ((?!un|dos|tres)[^\W\d][^\d$,]{{2,40}}?),? (\d+(?:[.,]\d+)?) ?({_U}) (a|por) (\$?\d[\d.,]*(?: el (?:kilo|litro|metro))?)$", r"\1 \3 \4 de \2 \5 \6"), (rf"^(compr[eé]|compramos) ((?!un|dos|tres)[^\W\d][^\d$,]{{2,40}}?),? (\d+(?:[.,]\d+)?) ?({_U}) (\$?\d[\d.,]*)$", r"\1 \3 \4 de \2 por \5"))]
_SEPARA = re.compile(r"\s*[;,]\s+(?:y\s+)?|\s+[ye]\s+(?:tambien\s+)?|\.\s+")
_PEGADO = re.compile(r"\b(?:a|por|en|x)\s+\$?\s*\d|\b(?:vendi|gaste|compre|pague|cobre|vendimos|gastamos|compramos|pagamos)\b")
DE_A_UNA = {"que": "falta", "texto": "Ahí hay varias cuentas juntas y no quiero anotarlas mal. Decímelas de a una."}


_CITA = r"(?P<cita>turno|cita|reunion|visita|clase)"
_TURNOS = [re.compile(x) for x in (
    rf"(?:(?:agend[ae]|anot[ae]|pone|reserv[ae]|da)(?:me|le|r)? |nuevo |nueva )?(?:un |una |el |la )?{_CITA}:? (?P<resto>.+)", r"(?:agend[ae]|reserv[ae])(?:me|lo|la|r)? (?P<resto>(?:a|al) .+)",
    rf"(?P<c>[^\d$,]{{2,40}}?) (?:tiene|reservo|pidio|quiere|saco) (?:un |una )?{_CITA} (?P<resto>.+)")]
_MOVER = re.compile(rf"(?:pasa|pasar|pase|cambia|cambiar|cambie|move|mover|movi|corre|correr|corri)(?:me|le)? (?:el |la )?{_CITA} (?:de |con |a )(?P<c>[^\d$,]{{2,40}}?)(?: del (?P<del>\d{{1,2}}/\d{{1,2}}))? (?P<resto>(?:para |al |a las? |el |manana|pasado|hoy).*)")


def _cuando_turno(p):
    """(día, hora) de un turno. Sin día, la próxima vez que sea esa hora."""
    ahora, hora = datetime.now(), una_hora(p)
    dia = para_cuando("turno " + re.sub(r"\bal (?=\d|" + "|".join(_DIAS) + ")", "el ", p))
    if hora and not dia:
        dia = (ahora.date() + timedelta(days=hora <= ahora.strftime("%H:%M"))).isoformat()
    return dia, hora


def _turno(p, o):
    if m := _MOVER.fullmatch(p):
        dia, hora = _cuando_turno(m["resto"])
        solo_hora = hora and not para_cuando("turno " + re.sub(r"\bal (?=\d|" + "|".join(_DIAS) + ")", "el ", m["resto"]))
        return {"que": "mover_turno", "de": _nombre(o[m.start("c"):m.end("c")]), "dia": "" if solo_hora else dia, "hora": hora, "del": "{1:02d}-{0:02d}".format(*map(int, m["del"].split("/"))) if m["del"] else ""} if dia else None
    m = next((x for r in _TURNOS if (x := r.fullmatch(p))), None)
    if not m:
        return None
    dia, hora = _cuando_turno(m["resto"])
    if not dia:
        return None
    if re.match(r"(?:es|va a ser|seria) ", m["resto"]):   # «la reunión es a las 10»
        o = o[:m.start("resto")] + re.sub(r"(?i)^(?:es|va a ser|sería) ", lambda x: " " * len(x[0]), o[m.start("resto"):])
    resto, q = o[m.start("resto"):].rstrip(), llano(o[m.start("resto"):]).rstrip()
    if h := _HORA.search(q):
        resto, q = resto[:h.start()] + " " + resto[h.end():], q[:h.start()] + " " + q[h.end():]
        resto, q = resto.rstrip(), q.rstrip()
    q = re.sub(r"\bal (?=\d|" + "|".join(_DIAS) + ")", "el ", q)
    for d in reversed([x for x in _PARA.finditer(q)]):   # el día y la hora van aparte: si el turno se cambia, el texto sigue bien
        if para_cuando("turno " + d[0]) == dia:
            resto = resto[:d.start()] + " " + resto[d.end():]
    g = m.groupdict()
    cita = {"reunion": "Reunión"}.get(g.get("cita"), (g.get("cita") or "turno").capitalize())
    quien = _nombre(o[m.start("c"):m.end("c")]) if g.get("c") else ""
    resto = _limpiar(re.sub(r"^\s*(?:a|al) ", " de ", resto) if not g.get("cita") else resto)
    if resto[:1].isupper() and not quien:
        resto = "de " + resto
    dos = ":" if quien and re.match(r"\s*(?!(?:para|de|con|por|en|a|al|y|que|porque)\b)[a-zñáéíóú]{3}", resto) else ""   # «Turno de Ana: corte»
    junto = f"{cita}{f' de {quien}' if quien else ''}{dos} {resto}"
    junto = re.sub(r"^(Visita|Cita|Reunión) (a|con) ((?:[A-ZÁÉÍÓÚÑ][\wáéíóúñ]+ ?)+?) (?:a |para )?(?=[a-zñ]{2,}[aei]r\b)", r"\1 \2 \3: ", _limpiar(junto))   # «Visita a Marta: arreglar la canilla»
    return {"que": "turno", "texto": junto[:200], "dia": dia, "hora": hora}


_CADA_MES = r"(?:por mes|al mes|mensual(?:es)?|cada mes|todos los meses|(?:el |los )?(?:dia )?(?P<dia>\d{1,2}) de cada mes|(?:cada mes|todos los meses|por mes),? (?:el |los )(?:dia )?(?P<dia2>\d{1,2}))"


def _fijo(p, o):
    """«El alquiler son 12000 por mes», «pago 1500 de internet el 10 de cada mes»."""
    q, n, vence = r"(?P<que>[^\d$]{2,60}?)", _N.format("v"), r"(?:,? (?:y )?(?:(?:vence|se paga|lo pago|la pago) )?(?:el |los )?(?:dia )?(?P<dia3>\d{1,2})(?: de cada mes)?)?"
    m = next((m for f in (rf"(?:(?:todos los meses|cada mes) )?(?:pago|pagamos|tengo que pagar) {n} (?:de |del |por (?:el |la )?|en ){q},? {_CADA_MES}{vence}", rf"(?:todos los meses|cada mes),? (?:pago|pagamos|tengo que pagar) {n} (?:de |del |por (?:el |la )?|en ){q}{vence}",
                          rf"(?:pago|pagamos) (?:el |la |los |las )?{q},? {n} {_CADA_MES}{vence}", rf"(?:el |la |los |las )?{q},? (?:son|es|sale|salen|cuesta|cuestan|me sale|me cuesta|me salen|me cuestan) (?:de )?{n} {_CADA_MES}{vence}",
                          rf"(?:nuevo )?gasto fijo:? (?:de )?(?:el |la |los |las )?{q},? {n}(?: {_CADA_MES})?{vence}") if (m := re.fullmatch(f, p))), None)
    if not m or re.search(r"\b(?:me|nos|les?) (?:deben?|pagan?)\b", m["que"]):
        return None
    dia = next((int(v) for k, v in m.groupdict().items() if k.startswith("dia") and v), 0)
    return {"que": "fijo", "nombre": _limpiar(o[m.start("que"):m.end("que")]), "monto": _valor(m), "dia": dia} if dia <= 31 else None


def _presupuesto(p, o, neg):
    """«Presupuesto para Ana: 2 tortas y 3 budines a 300»: los precios salen de Productos."""
    m = re.fullmatch(r"(?P<v>(?:hace|haceme|hacele|arma|armame|prepara|preparame|pasame) )?(?:un |el )?presupuesto(?: (?:para|a) (?P<c>[^\d$,:]{2,40}?))?(?:(?::| de| por| con) ?(?P<que>\S.*))?", p)
    if not m or not (m["que"] or m["v"]) or (m["c"] and para_cuando("para " + m["c"])):
        return None
    items, n = [], rf"\d+(?:[.,]\d{{1,3}})?|{'|'.join(CANT)}"
    resto = o[m.start("que"):m.end("que")] if m["que"] else ""
    if not m["v"] and not m["c"] and not re.match(rf"(?:{n}|media) ", llano(resto)):
        return None
    for t in re.split(rf"(?i)\s*[,;]\s*(?:y\s+)?|\s+(?:y|más)\s+(?=(?:{n}|media)\s)|(?<=\d)\s+(?:y|más)\s+", resto):
        x = re.fullmatch(rf"(?:(?P<n>{n}) )?(?P<que>\S.*?)(?:(?: (?P<prep>a|por))? {_N.format('v')}(?: (?:cada un[oa]|c/u|pesos))?)?", llano(t := t.strip()))
        if not x:
            continue
        cant = CANT.get(x["n"]) or numero(x["n"]) if x["n"] else 1
        prod, por = neg.producto(x["que"])
        precio = round(_valor(x) * 100 / (cant if x["prep"] == "por" else 1)) if x["v"] else round(prod["precio"] * por) if prod else 0
        if prod and por == 1 and not x["v"] and promos.usa(prod, cant):
            items += promos.filas(prod, cant, neg)
            continue
        nombre = prod["nombre"] if prod and por == 1 else _limpiar(t[x.start("que"):x.end("que")])
        items.append({"que": nombre[:1].upper() + nombre[1:120], "n": cant, "precio": precio})
    return {"que": "presupuesto", "para": re.sub(r"^(El|La|Los|Las) ", lambda x: x[0].lower(), _nombre(o[m.start("c"):m.end("c")])) if m["c"] else "", "items": items[:30]}


def _aca(patron, o, por):
    """re.sub sobre el texto con tildes, buscando en el llano (miden lo mismo)."""
    p, salida, fin = llano(o), "", 0
    for m in patron.finditer(p):
        salida, fin = salida + o[fin:m.start()] + por, m.end()
    return salida + o[fin:]


_CADA = r"(?:sin interes(?:es)?|fijas|iguales|(?P<{0}s>semanales|por semana|cada semana)|(?P<{0}q>quincenales|por quincena|cada (?:15|quince) dias)|mensuales|por mes|cada mes)"
_CUOTAS = re.compile(rf",? (?:en|a) (?P<n>\d{{1,2}}) cuotas?(?: {_CADA.format('a')})*(?: de {_N.format('v')})?(?: {_CADA.format('b')})?(?=$|[\s,])")
_CUOTA_YA = re.compile(r",? (?:y )?(?:(?:ya )?(?:me |nos )?(?:pago|dio|dejo) la primera(?: cuota)?|la primera(?: cuota)? (?:ya )?(?:me |nos )?(?:la )?pago)(?=$|[\s,])")
_CUOTA_DESDE = re.compile(rf",? (?:y )?(?:(?:arranca|empieza|empezando|desde|la primera(?: cuota)?(?: es| vence)?)(?: a pagar)?) (?P<dia>{_DIA_PAGO})(?=$|[\s,])")


def _en_cuotas(o, m, neg):
    """«Un horno en 12 cuotas de 1500»: no se adivina si es todo o la primera; se pregunta."""
    n, sin = int(m["n"]), _limpiar(o[:m.start()] + o[m.end():])
    cada, ya, desde = "semana" if m["as"] or m["bs"] else "quincena" if m["aq"] or m["bq"] else "mes", False, ""
    if x := _CUOTA_DESDE.search(llano(sin)):
        desde, sin = _dia_promesa(x["dia"], date.today()) or "", _limpiar(sin[:x.start()] + sin[x.end():])
    if x := _CUOTA_YA.search(llano(sin)):
        ya, sin = True, _limpiar(sin[:x.start()] + sin[x.end():])
    if (r := cuotas.comprar(o, m, sin, n, cada, desde, neg)):
        return r
    r = _una(sin, neg)
    if m["v"] and not (r and r["que"] == "movimiento" and not r.get("de_lista")):
        sin = f"{sin} por {corto(n * _valor(m))}"
        r = _una(sin, neg)
    if not n or not r or r["que"] != "movimiento" or r["tipo"] not in ("venta", "gasto"):
        return DE_A_UNA
    total, una, S = r["monto"], round(_valor(m) * 100) if m["v"] else (r["monto"] // n // 100 * 100 or r["monto"] // n) if r["tipo"] == "venta" else round(r["monto"] / n), neg.plata
    if r["tipo"] == "venta":
        quien = r.get("contacto")
        if quien and n > 1 and (r.get("fiado") or ya or desde):
            return {**r, "fiado": 1, "cuotas": {"n": n, "cada": cada, "desde": desde, "ya": ya}}
        if quien and n > 1:
            en = f", fiado, en {n} cuotas {CADA[cada].replace('í', 'i')}"
            return {"que": "falta", "texto": f"Son {S(total)} en {n} cuotas de {S(una)}. ¿Cómo te paga?", "opciones": [{"texto": f"Una {CADA[cada]}, desde {'el mes' if cada == 'mes' else 'la semana' if cada == 'semana' else 'la quincena'} que viene", "frase": sin + en}, {"texto": "La primera ya la pagó", "frase": sin + en + ", ya pago la primera"}, {"texto": "Ya lo cobré todo", "frase": sin}]}
        return {"que": "falta", "texto": f"Son {S(total)} en {n} cuotas. ¿Cómo lo anoto?" + ("" if quien else " Si te lo deben, decime a quién se lo vendiste."), "opciones": ([{"texto": f"{quien} me debe todo", "frase": sin + ("" if r.get("fiado") else ", fiado")}] if quien else []) + [{"texto": "Ya lo cobré todo", "frase": _limpiar(_FIADO.sub("", llano(sin)) if r.get("fiado") else sin)}]}
    cosa = " ".join(x for x in (corto(r["cantidad"]) if r.get("cantidad") else "", r["detalle"]) if x)
    return {"que": "falta", "texto": f"Son {S(total)} en {n} cuotas. ¿Qué anoto?", "opciones": [{"texto": f"Solo una cuota: {S(una)}", "frase": f"gasté {corto(una / 100)} en " + (f"cuota de {cosa}" if cosa else "una cuota")}, {"texto": f"Todo junto: {S(total)}", "frase": sin}]}


def _sin_comas(o, neg):
    """Dictado no lleva comas: «vendí 2 tortas 3 budines y un alfajor»."""
    def coma(m):
        antes = llano(o[:m.start()])
        previo = re.search(r"(?:\d+|\buna?|\bmedia) ([^\d$,]{3,})$", antes)
        if not previo or re.search(r"\b(?:a|al|por|en|de|x|con|y|e|el|la|son|total|mil|menos|cada)$", antes) or not neg.producto(m["q"])[0] or not neg.producto(re.split(r" (?:a|al|para) ", previo[1])[0])[0]:
            return m[0]
        return "," + m[0]
    return re.sub(r"(?i)(?<=[^\W\d]) (?:\d{1,3}|una?) (?P<q>[^\W\d]{3,})", coma, o)


_EN_CAJA = r"(?:en (?:la )?caja(?: chica)?|en efectivo|de caja|de cambio|de fondo)"
_CONTE = re.compile("|".join((
    rf"(?:hoy )?(?:ya )?(?:conte|contamos|hay|tengo|tenemos|quedan?|quedaron|quedo|me quedan?) {_N.format('v')} {_EN_CAJA}(?: ahora| hoy)?",
    rf"(?:hoy )?(?:arranque|arrancamos|arranco|empece|empezamos|empiezo|abri|abrimos|abro) (?:el dia |la caja |hoy )?con {_N.format('w')}(?: {_EN_CAJA})?",
    rf"(?:ahora )?en (?:la )?caja (?:hay|tengo|tenemos|quedan?|quedaron|quedo|conte) {_N.format('x')}(?: ahora| hoy)?",
    rf"(?:conte|contamos) (?:la )?caja(?:,|:| y)? (?:hay |tengo |son |da |dio )?{_N.format('y')}")))
_CERRE_CAJA = re.compile(rf"(?:hoy )?(?:ya )?(?:cerre|cerramos) (?:la )?caja (?:con|en) {_N.format('v')}")
_FALTA_CAJA = re.compile(rf"(?:me |nos )?(?:faltan?|sobran?|sobraron|faltaron) (?:{_N.format('v')}|plata) (?:en|de) (?:la )?caja")


def _de_caja(p, neg):
    """Contar la plata que hay: «conté 5400 en la caja»."""
    if m := _CONTE.fullmatch(p):
        return {"que": "conte", "monto": round(_valor(m, next(g for g in "vwxy" if m[g])) * 100)}
    if (m := _CERRE_CAJA.fullmatch(p)) and neg.efectivo():   # puede ser lo que vendió o lo que contó: se pregunta
        n = corto(_valor(m))
        return {"que": "falta", "texto": f"¿{neg.plata(round(_valor(m) * 100))} es lo que contaste en la caja o lo que vendiste hoy?", "opciones": [{"texto": "Lo que conté", "frase": f"conté {n} en la caja"}, {"texto": "Lo que vendí", "frase": f"hoy hice {n}"}]}
    if p == "ajustar la caja":
        return {"que": "ajustar_caja"}
    if _FALTA_CAJA.fullmatch(p) or re.fullmatch(r"(?:quiero |voy a |hacer (?:el )?)?(?:cerrar|cierre de|arqueo de|arqueo|contar|abrir)(?: la)?(?: caja)?", p) and ("caja" in p or "arqueo" in p):
        return {"que": "falta", "texto": "Contá la plata que hay y decime, por ejemplo: «conté 5400 en la caja»."}
    return None


def _una(o, neg):
    p, medio = llano(o), ""
    if m := _MEDIO.search(p):
        medio = _cual_medio(m)
        o, p = _sacar(o, p, m)
    for a, b in _IGUALES:   # otra vez: ya sin «ayer» ni «en efectivo», la frase puede tener la forma que se buscaba
        o = a.sub(b, o)
    p = llano(o)
    if re.search(r"\bdeb(?:e|en|o) (?:la mitad|una parte|un poco|algo|el resto)\b", p) and _VERBO.match(p):
        return {"que": "falta", "texto": "Decímelo en dos pasos, así no me equivoco: «le vendí 2 tortas a Ana por 900, fiado» y después «Ana me pagó 450»."}
    if (m := re.fullmatch(r"(?:ya )?pag(?:ue|amos) (?:el |la |los |las )?(?P<que>[^\d$,]{2,60}?)(?: del mes| de este mes)?", p)) and (f := neg.fijo(m["que"])):
        if f["pagado"]:
            return {"que": "falta", "texto": f"«{f['que']}» ya está pago este mes. Si es otro pago, decime cuánto: «pagué 500 de {f['que'].lower()}»."}
        return {"que": "movimiento", "tipo": "gasto", "monto": f["monto"], "contacto": "", "detalle": f["que"][:1].lower() + f["que"][1:], **({"medio": medio} if medio else {})}
    r = _prestamo(p, o, neg) or _horas(p, o, neg) or _otros(p, o, neg) or _producto(p, o, neg) or _insumo(p, o, neg) or _deuda(p, o, neg) or _movimiento(p, o, neg)
    if r and r["que"] == "movimiento":
        d = llano(r["detalle"])
        if _PEGADO.search(d) or (r.get("unitario") and re.search(r"\by (?:\d|una? )", d)) or re.search(r" y (?:a|una?|media) ", llano(r.get("contacto") or "")):
            return DE_A_UNA
        if medio:
            r["medio"] = medio
    return r


def _varios(o, neg):
    """«Vendí 3 tortas a 450 y 2 budines a 250» son dos cuentas; «harina y huevos por 800», una sola."""
    p, partes, ini = llano(o), [], 0
    for m in _SEPARA.finditer(p):
        partes.append((o[ini:m.start()], o[m.start():m.end()]))
        ini = m.end()
    partes.append((o[ini:], ""))
    lista, junto, verbo, grupo, grupos = [], "", "", 0, []
    for i, (parte, sep) in enumerate(partes):
        v = _VERBO.match(llano(parte)) if not junto else None
        if not junto and not v and re.search(r"\b(?:(?:me|nos) (?:debe|pago)|debo)\b|^(?:saque|retire|me pague|puse|(?:me )?devolvieron)\b", llano(parte)):   # «…, Juan me debe 300» no cuelga del «vendí» de antes
            verbo, grupo = "", grupo + 1
        if v:
            verbo, grupo = parte[:v.end()], grupo + 1
        junto += parte if junto or v or not verbo else verbo + parte
        sigue = llano(partes[i + 1][0]) if i + 1 < len(partes) else None
        if sigue is not None and not (re.search(r"\d", sigue) or _VERBO.match(sigue) or re.match(r"(?:una?|media) .+ a \w|a \w+ (?:una?|media) ", sigue) or ("vend" in llano(verbo) and re.match(rf"(?:{'|'.join(CANT)}) ", sigue) and neg.producto(_MEDIO.sub("", _FIADO.sub("", sigue)).partition(" ")[2].strip(" ,"))[0])):
            junto += sep
            continue
        r = _una(junto, neg)
        if r and r["que"] == "movimiento":
            lista.append(r)
            grupos.append(grupo)
            junto = ""
        elif sigue is None:
            break
        else:
            junto += sep
    if junto or len(lista) < 2 or any(re.search("10", "".join(str(int(bool(x.get("de_lista")))) for x, y in zip(lista, grupos) if y == g)) for g in set(grupos)):   # no son varias, o no quedó claro dónde se cortan
        entera = _una(o, neg)
        if entera and entera["que"] == "movimiento" and re.search(r"\by \d", llano(entera["detalle"])) and entera.get("cantidad"):   # «3 tortas y 2 budines por 1600»
            entera.update(detalle=f"{corto(entera['cantidad'])} {entera['detalle']}", cantidad=None, producto=None, unidades=0)
        return entera if entera or len(lista) < 1 else DE_A_UNA
    # Lo que se dijo una vez vale para todo lo que cuelga del mismo verbo: «le vendí a Ana esto y esto otro, fiado».
    for g in set(grupos):
        del_grupo = [x for x, y in zip(lista, grupos) if y == g and x["tipo"] in ("venta", "gasto")]
        quien = {x["contacto"] for x in del_grupo if x.get("contacto")}
        if len(quien) > 1:   # «2 tortas a Ana y 3 budines a Bruno»: cada uno lo suyo, si no falta de quién ni queda en duda qué se fió
            if any(not x.get("contacto") for x in del_grupo) or len({(x.get("fiado", 0), x.get("medio", "")) for x in del_grupo}) > 1:
                return DE_A_UNA
            continue
        medios = [x.get("medio") for x in del_grupo]
        if medios and medios[-1] and not any(medios[:-1]):   # «vendí 2 tortas y 3 budines con tarjeta»: todo con tarjeta
            for x in del_grupo:
                x["medio"] = medios[-1]
        for x in del_grupo:
            x["contacto"], x["fiado"] = next(iter(quien), ""), max(y.get("fiado", 0) for y in del_grupo)
    return {"que": "varios", "lista": lista}


def _sacar(o, p, m):
    """Saca del texto lo que ya se entendió, en el original y en el llano a la vez."""
    o = o[:m.start()] + " " + o[m.end():]
    o = re.sub(r"\s+", " ", o).strip(" ,;")
    return o, llano(o)


def _no_esta(quien):
    return {"que": "falta", "texto": f"No tengo a «{_nombre(quien)}» en Clientes. Fijate si lo anotaste con otro nombre."}


SIGUEN = {"resumen": "periodo", "sumar": "periodo", "por_medio": "periodo", "gane_con": "periodo", "saldo": "contacto", "compras": "contacto", "telefono": "contacto"}


_VENDI = r"(?:llevo vendido|he vendido|vendi|vendimos|estoy vendiendo|vendo|hice|facture)"


def _historia(p, o, neg):
    """Preguntas que miran para atrás: quién dejó de comprar, el mejor mes, un tiempo contra otro."""
    if m := (re.fullmatch(r"(?:que |cuales? |los )?(?:quien(?:es)?|clientes?)(?: que| son los que)? (?:(?:hace (?:mucho|rato|tiempo|un tiempo|bastante)(?: tiempo)?|hace (?P<n>\d{1,3}) dias|hace (?P<u>un|dos|tres) mes(?:es)?) que )?(?:ya )?no (?:me |nos )?(?:compran?|compraron|compro|vuelven?|volvieron|volvio|vienen?|vinieron|vino|aparecen?)(?: mas)?(?: hace (?:mucho|rato|tiempo|un tiempo|bastante)(?: tiempo)?| hace (?P<n2>\d{1,3}) dias| hace (?P<u2>un|dos|tres) mes(?:es)?)?", p)
              or re.fullmatch(r"a quien(?:es)? (?:hace (?:mucho|rato|tiempo) que )?no (?:le|les) (?:vendo|vendi|vendimos)(?: nada)?(?: hace (?:(?:mucho|rato|tiempo)|(?P<n>\d{1,3}) dias|(?P<u>un|dos|tres) mes(?:es)?))?(?P<n2>)(?P<u2>)", p)):
        n, u = m["n"] or m["n2"], m["u"] or m["u2"]
        return {"que": "no_vuelven", "dias": max(int(n), 1) if n else {"un": 30, "dos": 60, "tres": 90}.get(u, 30)}
    if m := (re.fullmatch(r"(?:cuando|que dia) (?:fue )?(?:la )?ultima (?:vez|compra)(?: que)? (?:me |nos |le |les )?(?:compro |vino |vendi |vendimos |de )?(?:a |al )?(?P<c>[^\d$,]{2,40})", p) or re.fullmatch(r"(?:cuando|que dia|hace cuanto(?: que)?) (?:fue que )?(?:no )?(?:me |nos )?(?:compro|compra)(?: por ultima vez)? (?P<c>[^\d$,]{2,40}?)(?: por ultima vez)?", p)):
        c = neg.contacto(o[m.start("c"):m.end("c")])
        return {"que": "ultima_compra", "contacto": c["id"]} if c else _no_esta(o[m.start("c"):m.end("c")])
    if m := re.fullmatch(r"que (?:es lo que )?(?:(?:me |nos )?(?:compra|lleva|pide) (?:siempre|mas|seguido|casi siempre|normalmente)|(?:siempre|casi siempre|normalmente) (?:me |nos )?(?:compra|lleva|pide)|suele (?:comprar|llevar|pedir)) (?P<c>[^\d$,]{2,40})", p):
        c = neg.contacto(o[m.start("c"):m.end("c")])
        return {"que": "habitual", "contacto": c["id"]} if c else _no_esta(o[m.start("c"):m.end("c")])
    if re.fullmatch(r"(?:cual (?:es|fue) )?(?:mi|el) mejor mes(?: de ventas| del ano)?|(?:cual (?:es|fue) (?:el )?|en que |que )mes (?:en )?(?:el )?(?:que )?(?:mas (?:vendi|vendimos)|(?:vendi|vendimos) mas)", p):
        return {"que": "mejor_mes"}
    if re.fullmatch(r"(?:que|cuales?|cual) (?:es |son )?(?:los |el |lo que )?(?:productos? )?(?:que )?(?:(?:casi )?no (?:se venden?|vendo|vendi|estoy vendiendo|sale|salen)(?: nunca| nada)?|(?:menos (?:se venden?|vendo|vendi)|(?:se venden?|vendo|vendi) menos))", p) and neg.productos():
        return {"que": "no_se_vende"}
    if m := re.fullmatch(rf"en que (?:es lo que )?(?:mas (?:gasto|gaste|gastamos|se (?:me )?va la plata)|(?:gasto|gaste|gastamos|se (?:me )?va) (?:mas|(?:mas )?la plata|mas plata))(?: {_PERIODO})?", p):
        return {"que": "gasto_mas", "periodo": _periodo_dicho(m["per"])}
    if m := re.fullmatch(rf"cuanto {_VENDI}(?: {_PERIODO})? (?:en promedio(?: por dia)?|(?:por dia|por dia en promedio)|de promedio(?: por dia)?)|cual es mi promedio(?: de ventas)?(?: por dia)?|(?:cuanto vendo|promedio de ventas) por dia", p):
        return {"que": "promedio", "periodo": _periodo_dicho(m["per"])}
    if m := re.fullmatch(rf"(?:estoy vendiendo|{_VENDI}|vengo|vamos|voy) (?:mas|menos|mejor|peor)(?: o (?:menos|mas|peor|mejor))?(?: (?:este mes|esta semana|hoy))? que (?P<con>ayer|(?:en |la )?(?:semana pasada|pasada)|(?:en )?el (?:mes )?pasado)", p):
        c = "ayer" if m["con"] == "ayer" else "semana" if "pasada" in m["con"] else "mes"
        return {"que": "comparar", "con": "semana" if "esta semana" in p else c}
    if m := re.fullmatch(rf"cuanto (?P<v>vendi|vendimos|gaste|gastamos) (?:entre )?(?P<l>.+ y .+)", p):
        partes = [x.strip() for x in m["l"].split(" y ")]
        partes = [("la semana pasada" if x in ("la pasada", "la anterior") else "el mes pasado" if x in ("el pasado", "el anterior") else x) for x in partes]
        if 2 <= len(partes) <= 4 and all(re.fullmatch(_PERIODO, x) for x in partes):
            return {"que": "juntos", "campo": "ventas" if m["v"][0] == "v" else "gastos", "periodos": [_periodo_dicho(x) for x in partes]}
    if m := (re.fullmatch(r"(?:cuantas|que) cuotas (?:le |me )?(?:quedan?|faltan?|debe)(?: pagar)?(?: a)? (?P<c>[^\d$,]{2,40})", p) or re.fullmatch(r"cuando (?:vence|me paga|paga|es) (?:la )?(?:proxima )?cuota (?:de |a )?(?P<c>[^\d$,]{2,40})", p) or re.fullmatch(r"cuando (?P<c>[^\d$,]{2,40}?) (?:me )?paga la (?:proxima )?cuota", p)):
        c = neg.contacto(o[m.start("c"):m.end("c")])
        return {"que": "cuotas", "contacto": c["id"]} if c else _no_esta(o[m.start("c"):m.end("c")])
    if re.fullmatch(r"(?:(?:que|cuales|cuantas) (?:son las )?cuotas (?:tengo (?:para|por|que) cobrar|me deben|faltan(?: cobrar)?|vencen|hay)|quien(?:es)? (?:me )?(?:debe|deben|paga|pagan|tiene|tienen|compro|compraron) (?:en )?cuotas|(?:las )?cuotas (?:para|por|a) cobrar)(?: (?:hoy|esta semana|este mes))?", p):
        return {"que": "cuotas", "contacto": None}
    return None


def _pago_cuota(p, o, neg, pregunta):
    """«Ana me pagó la cuota»: se sabe de cuánto es."""
    m = re.fullmatch(r"(?P<c>[^\d$,]{2,40}?) (?:ya )?(?:me |nos )?pago (?:(?P<n>\d|dos|tres|cuatro|cinco|seis) cuotas|(?:una|la|otra|su|la primera|la segunda|la tercera|la ultima|la proxima) cuota(?: \d{1,2})?(?: de (?:hoy|este mes|esta semana))?)(?: (?:en )?(?P<medio>efectivo|transferencia|por transferencia|con tarjeta|por mercado pago))?", p)
    if not m:
        return None
    quien = o[m.start("c"):m.end("c")]
    c = neg.contacto(quien)
    if pregunta:
        return {"que": "cuotas", "contacto": c["id"]} if c else _no_esta(quien)
    if not c or not c["cuotas"]:
        return {"que": "falta", "texto": f"¿De cuánto fue la cuota? Decime, por ejemplo: «{_nombre(quien)} me pagó 500»."}
    k, medio = int(CANT.get(m["n"] or "una") or m["n"]), m["medio"] or ""
    return {"que": "movimiento", "tipo": "cobro", "monto": sum(x["monto"] for x in c["cuotas"][:k]), "contacto": c["nombre"], "detalle": "", "medio": next((v for v in ("efectivo", "transferencia", "tarjeta", "mercado pago") if v in medio), "")}


_BILLETE = rf"(?:un billete de |uno de )?{_N.format('v')}"
_PAGO_BILLETE = re.compile(rf"(?P<que>.+?),? (?:y |si )?(?:me |nos )?(?:pago|pagaron|pagan|paga|dio|dieron|dan|da) con {_BILLETE}(?:[,.]? (?:y )?(?P<p>cuanto .*vuelto.*|cuanto (?:le |les )?(?:doy|devuelvo)))?")
_VUELTO = re.compile(rf"(?:(?:cuanto|cual) )?(?:(?:es|doy|seria|tengo que dar|le doy|le devuelvo|devuelvo) )?(?:el |de )?vuelto(?: (?:le |les )?(?:doy|es|seria|devuelvo|tengo que dar))?,? (?:de |por |para |si (?:son |es ))(?P<que>.+?),? (?:si |y )?(?:(?:me |nos )?(?:pago|pagaron|pagan|paga|dio|dieron|dan|da) )?con {_BILLETE}")


def _precio_de(texto, neg):
    """Lo que suman las cosas dichas, con los precios de la lista: (total en centésimos, renglones, lo que no está), o None si no hay ninguna."""
    lista, dudas = cosas_pedidas(texto, neg)
    filas = [(n * por, x) for n, nombre, _ in lista for x, por in [neg.del_pedido(nombre)]]
    if not filas or any(not x or not x["precio"] for _, x in filas):
        return None
    return sum(round(promos.vale(x, n)) for n, x in filas), [f"• {corto(n)} × {x['nombre']}: {neg.plata(round(promos.vale(x, n)))}" + (f" ({promos.dicha(x, neg)})" if promos.usa(x, n) else "") for n, x in filas], dudas


def _mostrador(p, o, neg, pregunta):
    """Lo que se dice atendiendo: el vuelto, cuánto es todo, «Ana llevó 2 tortas»."""
    limpio = re.sub(r"\s+", " ", re.sub(r"[¿?]", " ", p)).strip(" ,.")
    if m := _VUELTO.fullmatch(limpio):
        n = re.fullmatch(_N.format("x"), m["que"])
        total = round(_valor(n, "x") * 100) if n else next((r[0] for r in [_precio_de(m["que"], neg)] if r and not r[2]), 0)
        if total:
            return {"que": "vuelto", "total": total, "con": round(_valor(m, "v") * 100)}
    if len(limpio) == len(p) and (m := _PAGO_BILLETE.fullmatch(limpio)) and re.search(r"\b(?:vend|llev|compr)", m["que"]):
        r = entender(o[:m.end("que")], neg)
        lista = r["lista"] if r and r["que"] == "varios" else [r] if r and r["que"] == "movimiento" else []
        if r and r["que"] == "falta":
            return r
        if lista and all(x["tipo"] == "venta" and not x.get("fiado") for x in lista):
            total, con = sum(x["monto"] for x in lista), round(_valor(m, "v") * 100)
            if con < total:
                return {"que": "falta", "texto": f"Son {neg.plata(total)} y con {neg.plata(con)} no alcanza: faltan {neg.plata(total - con)}. No lo anoté. Si el resto te lo debe, decime: «le vendí 2 tortas a Ana, me pagó 500»."}
            for x in lista:
                x["medio"] = "efectivo"
            return {**r, "vuelto": con - total}
    if m := re.fullmatch(r"(?:cuanto|que) (?:es|son|sale|salen|vale|valen|seria|serian|sumarian|suman|cobro|le cobro|tengo que cobrar)(?: en total)?(?: por)? (?P<l>.+?)(?: en total)?", limpio):
        if re.match(rf"(?:\d|(?:{'|'.join(CANT)}|media|docena)\b)", m["l"]) and (r := _precio_de(m["l"], neg)):
            return {"que": "falta", "texto": (f"Son {neg.plata(r[0])}." if len(r[1]) == 1 else f"Son {neg.plata(r[0])}:\n" + "\n".join(r[1])) + (f"\nSin contar {' ni '.join(r[2])}: no {'está' if len(r[2]) == 1 else 'están'} en Productos." if r[2] else "")}
    if pregunta and (m := re.fullmatch(r"(?:me )?(?:tengo|hay|quedan?|tenemos)(?: (?:mas|algo|stock|todavia|disponible))*(?: de)? (?:el |la |los |las )?(?P<que>[^\d]{2,60}?)(?: en stock| todavia)?", limpio)) and (prod := neg.producto(m["que"])[0]):
        return {"que": "stock", "producto": prod["id"]}
    if pregunta:
        return None
    if m := re.fullmatch(rf"(?P<que>(?:le |les )?vend(?:i|imos) .+?),? (?:con|mas|y) (?:el |un )?envio (?:de |a |por )?{_N.format('v')}(?P<f>,? fiad[oa]s?)?", p):
        r = entender(o[:m.end("que")] + (m["f"] or ""), neg)
        lista = r["lista"] if r and r["que"] == "varios" else [r] if r and r["que"] == "movimiento" else []
        if lista:
            return {"que": "varios", "lista": lista + [{"que": "movimiento", "tipo": "venta", "monto": round(_valor(m, "v") * 100), "detalle": "envío", **{k: lista[0][k] for k in ("contacto", "fiado", "fecha", "medio") if lista[0].get(k)}}]}
    if m := re.fullmatch(rf"vend(?:i|imos) (?P<n>\d{{1,3}}) a {_N.format('v')}", p):
        return {"que": "falta", "texto": f"¿{m['n']} de qué? Decime, por ejemplo: «vendí {m['n']} tortas a {corto(_valor(m, 'v'))}»."}
    if m := re.fullmatch(rf"(?P<c>[^\d$,]{{2,40}}?) (?:me |nos )debe {_N.format('v')}(?P<mas>(?:(?:,| y|, y) [^\d$,]{{2,40}}? (?:(?:me |nos )debe )?\$?\d[\d.,]*\d(?: pesos)?)+)", p):
        partes = [o[:m.start("mas")]] + re.split(r"\s*,\s*y\s+|\s*,\s+|\s+y\s+", o[m.start("mas"):].strip(" ,"))
        partes = [re.sub(r"^y\s+", "", x) for x in partes if x.strip()]
        l = [entender(x if re.search(r"\bdebe\b", llano(x)) else re.sub(r"\s+(?=\$?\d)", " me debe ", x, count=1), neg) for x in partes]
        if all(x and x["que"] == "movimiento" and x.get("fiado") for x in l):
            return {"que": "varios", "lista": l}
    if m := re.fullmatch(rf"(?P<c>[^\d$,]{{2,40}}?) (?:se |me |nos )?(?:llevo|compro) (?P<l>(?:\d|(?:{'|'.join(CANT)}|media)\b).+?)(?:(?P<f>,? (?:y |pero )?(?:no (?:me |nos )?(?:l[oa]s? )?pago|(?:me |nos )?(?:l[oa]s? )?(?:quedo )?deb(?:e|iendo)|fiad[oa]s?|(?:me |nos )?paga despues))|(?P<y>,? (?:y )?(?:ya )?(?:me |nos )?(?:l[oa]s? )?pago))?", p):
        quien, cosas = o[m.start("c"):m.end("c")], o[m.start("l"):m.end("l")]
        c = neg.contacto(quien)
        if (c or re.fullmatch(r"[^\W\d]{3,20}(?: [^\W\d]{3,20})?", quien) and not re.match(r"(?:mi|mis|el|la|yo|quien|que|se|ya|hoy|ayer|nadie|alguien|un|una|si|no)\b", llano(quien))):
            frase = f"le vendí a {c['nombre'] if c else _nombre(quien)} {cosas}"
            r = entender(frase, neg)
            lista = r["lista"] if r and r["que"] == "varios" else [r] if r and r["que"] == "movimiento" else []
            if lista and (c or all(x.get("producto") for x in lista)):
                if m["f"]:
                    return entender(frase + ", fiado", neg)
                if m["y"]:
                    return r
                return {"que": "falta", "texto": f"Son {neg.plata(sum(x['monto'] for x in lista))}. ¿Ya te lo pagó?", "opciones": [{"texto": "Sí, ya pagó", "frase": frase}, {"texto": "No, me lo debe", "frase": frase + ", fiado"}]}
    return None


def _consulta(p, o, neg):
    if r := sabe.entender(p, o, neg, "?" in o or "¿" in o) or _historia(p, o, neg) or planes.entender(p, o, neg) or medidas.entender(p, o, neg) or oficios.entender(p, o, neg):
        return r
    antes, cuando = neg.ultima
    if p.startswith("y ") and time.time() - cuando < 600 and (clave := SIGUEN.get(antes.get("que"))):   # «¿y ayer?», «¿y Bruno?»: la misma pregunta de recién
        if clave == "periodo" and (m := re.fullmatch(rf"y {_PERIODO}", p)):
            return {**antes, "periodo": _periodo_dicho(m["per"])}
        if clave == "contacto" and (m := re.fullmatch(r"y (?:a |de |el de |la de )?(?P<c>[^\d$,]{2,40})", p)) and (c := neg.contacto(o[m.start("c"):m.end("c")])):
            return {**{k: v for k, v in antes.items() if k != "poner"}, "contacto": c["id"]}
    if m := re.fullmatch(rf"cuant[oa] (?:plata )?(?:me |nos )?(?:entro|vendi|vendimos|cobre|cobramos|pagaron|tengo) (?:{_COMO}(?: {_PERIODO})?|{_PERIODO.replace("?P<per>", "?P<per2>")} {_COMO.replace("?P<ef>", "?P<ef2>").replace("?P<co>", "?P<co2>").replace("?P<medio>", "?P<medio2>")})", p):
        if m["per2"]:   # «¿cuánto vendí hoy en efectivo?»
            m = {"ef": m["ef2"], "co": m["co2"], "medio": m["medio2"], "per": m["per2"]}
        elif m["ef"] and not m["per"] and " tengo " in p:   # «¿cuánto tengo en efectivo?» es lo que hay
            return {"que": "caja"}
        return {"que": "por_medio", "medio": _cual_medio(m), "periodo": _periodo_dicho(m["per"])}
    if re.fullmatch(r"(?:quien(?:es)?) (?:es |son )?(?:el que |la que |los que )?(?:mas )?(?:me|nos) (?:deben?|pagan?|tienen? que pagar)(?: mas| hoy| manana| (?:en )?esta semana)?|cuanto (?:me|nos) deben? (?:en total|todos|entre todos)|cuanto tengo (?:para|por|que) cobrar", p):
        return {"que": "deben"}
    if re.fullmatch(rf"(?:quien(?:es)? (?:es|son) )?(?:mi|mis|el|los) mejor(?:es)? clientes?|quien(?:es)? (?:me |nos )?compran? mas|cual(?:es)? (?:es|son) mis? mejor(?:es)? clientes?", p):
        return {"que": "mejores"}
    if m := (re.fullmatch(r"que (?:me |nos )?(?:compro|compra|llevo|se llevo) (?P<c>[^\d$,]{2,40})", p) or re.fullmatch(r"que le (?:vendi|vendimos) (?:a |al )(?P<c>[^\d$,]{2,40})", p)):
        c = neg.contacto(o[m.start("c"):m.end("c")])
        return {"que": "compras", "contacto": c["id"]} if c else _no_esta(o[m.start("c"):m.end("c")])
    if m := re.fullmatch(r"(?:cual es )?(?:el |su )?(?:telefono|celular|numero|whatsapp|cel|tel) (?:de |del )(?P<c>[^\d$,]{2,40})", p):
        c = neg.contacto(o[m.start("c"):m.end("c")])
        return {"que": "telefono", "contacto": c["id"]} if c else _no_esta(o[m.start("c"):m.end("c")])
    if (m := re.fullmatch(r"(?:el )?(?:telefono|celular|numero|whatsapp|cel|tel) (?:de |del )(?P<c>[^\d$,:+]{2,40}?)(?: es(?: el)?)?:? (?P<t>\+?\d[\d ()-]{6,20})", p)) and (c := neg.contacto(o[m.start("c"):m.end("c")])):
        return {"que": "telefono", "contacto": c["id"], "poner": m["t"].strip()}
    if (m := re.fullmatch(r"(?:a cuanto|cuanto) (?:vendo|vendemos|sale|salen|vale|valen|esta|estan|cobro) (?:el |la |los |las )?(?P<que>.+)|(?:(?:que|cual es el|el) )?precio (?:de |del |tiene |tienen )(?:el |la |los |las )?(?P<que2>.+)", p)) and (prod := neg.producto(m["que"] or m["que2"])[0]) and prod["precio"]:
        return {"que": "precio", "producto": prod["id"]}
    if (m := re.fullmatch(rf"cuanto (?:llevo |he )?(?:gane|ganamos|ganado|me dejo|me dejaron) (?:con |por |de )?(?:el |la |los |las )?(?P<que>.+?)(?: {_PERIODO})?", p)) and (prod := neg.producto(m["que"])[0]):
        return {"que": "gane_con", "producto": prod["id"], "periodo": _periodo_dicho(m["per"])}
    if re.fullmatch(r"(?:(?:decime |a ver )?(?:como|que tal) (?:vengo|venimos|voy|vamos|va el negocio|viene el negocio|viene el mes|va el mes)(?: (?:este|el) mes)?|(?:haceme |dame )?(?:el |un )?resumen(?: del mes| de este mes)?)", p):
        return {"que": "vengo"}
    if m := re.fullmatch(r"(?:agrega(?:me|r)? (?:a |al |el |la )?|anota(?:me|r)? (?:a |al |el |la )?|nuev[oa] )(?:client[ea])(?: nuev[oa])?:? (?P<c>[^\d$,:+]{2,40}?)(?:[,:]? (?:(?:tel(?:efono)?|cel(?:ular)?|whatsapp):? )?(?P<t>\+?\d[\d ()-]{6,20}))?", p):
        c, tel = neg.contacto(quien := o[m.start("c"):m.end("c")]), (m["t"] or "").strip()
        if c:
            return {"que": "telefono", "contacto": c["id"], "poner": tel} if tel else {"que": "falta", "texto": f"Ya tenés a «{c['nombre']}» en Clientes."}
        return {"que": "cliente_nuevo", "nombre": _nombre(quien), "telefono": tel}
    if re.fullmatch(r"cuanto (?:me |nos )?falta para (?:llegar a )?(?:la |mi )?meta|(?:como (?:vengo|voy|viene|va) (?:con )?|llego a |cual es |ver )(?:la |mi )meta", p):
        return {"que": "ver_meta"}
    if m := re.fullmatch(rf"(?:pone(?:me)?|cambia(?:me)?|subi|baja) (?:la |mi )?meta (?:en|a|de) {_N.format('v')}|quiero vender {_N.format('w')} (?:este mes|por mes|al mes|cada mes)", p):
        return {"que": "meta", "monto": _valor(m) if m["v"] else numero(m["w"]) * (1000 if m["wm"] else 1)}
    if m := re.fullmatch(rf"(?:quiero (?:que )?)?(?:mi |la )?meta(?: (?:de ventas|del mes|mensual|por mes))*(?: (?:es|son|sea|de|vender)|:)* {_N.format('v')}(?: (?:pesos|por mes|al mes|este mes|cada mes))*", p):
        return {"que": "meta", "monto": _valor(m)}
    if re.fullmatch(r"(?:saca|borra|quita)(?:me)? (?:la |mi )?meta(?: del mes)?", p):
        return {"que": "meta", "monto": ""}
    if re.fullmatch(rf"(?:decime )?cuanto (?:(?:llevo |he )?vendi(?:do|mos)?|gaste|gastamos|gane|ganamos|facture|facturamos|entro|me queda)(?: {_PERIODO})?", p):
        m = re.search(_PERIODO + "$", p)
        return {"que": "resumen", "periodo": _periodo_dicho(m["per"] if m else "")}
    if m := (re.fullmatch(rf"cuanto (?:le |les )(?P<tipo>vendi|vendimos) (?:a |al )(?P<c>.+?)(?: {_PERIODO})?", p) or re.fullmatch(rf"cuanto (?:me |nos )(?P<tipo>compro) (?P<c>.+?)(?: {_PERIODO})?", p)):
        c = neg.contacto(o[m.start("c"):m.end("c")])
        return {"que": "sumar", "tipo": "venta", "cosa": "", "contacto": c["id"], "periodo": _periodo_dicho(m["per"], "")} if c else _no_esta(o[m.start("c"):m.end("c")])
    if m := (re.fullmatch(rf"cuanto (?:llevo |he )?(?P<tipo>vendi|vendido|vendimos|gaste|gastado|gastamos) (?:de |en )(?P<cosa>.+?)(?: {_PERIODO})?", p) or re.fullmatch(rf"cuant[oa]s (?P<cosa>.+?) (?P<tipo>vendi|vendimos)(?: {_PERIODO})?", p)):
        if re.search(r"\b(?:ultim[oa]s?|desde|hasta|entre|hace|antes|despues)\b", m["cosa"]) and not neg.producto(m["cosa"])[0]:   # una fecha que no entendió no es «no hay nada»
            return {"que": "falta", "texto": "No entendí de qué fechas. Probá, por ejemplo: «cuánto vendí del 1 al 15», «en los últimos 7 días» o «en noviembre»."}
        return {"que": "sumar", "tipo": "venta" if m["tipo"][0] == "v" else "gasto", "cosa": m["cosa"], "contacto": None, "periodo": _periodo_dicho(m["per"])}
    if m := re.fullmatch(rf"cuantas horas (?:llevo |he )?(?:trabaje|trabajado|trabajadas|trabajamos|hice|hicimos|cobre|vendi)(?: (?:para|a|en lo de|con) (?P<c>[^\d$,]{{2,40}}?))?(?: {_PERIODO})?", p):
        c = neg.contacto(o[m.start("c"):m.end("c")]) if m["c"] else None
        return _no_esta(o[m.start("c"):m.end("c")]) if m["c"] and not c else {"que": "sumar", "tipo": "venta", "cosa": "horas", "contacto": c["id"] if c else None, "periodo": _periodo_dicho(m["per"])}
    if re.fullmatch(r"(?:que|cual) (?:es lo que |es el producto que |producto )?(?:mas (?:vendo|vendi|se vende)|(?:vendo|vendi|se vende) mas)", p):
        return {"que": "mas_vendido"}
    if m := re.fullmatch(r"cuanto (?:le )?debo (?:a |al )(.+)", p):
        c = neg.contacto(o[m.start(1):m.end(1)])
        return {"que": "saldo", "contacto": c["id"], "yo": True} if c else _no_esta(o[m.start(1):m.end(1)])
    dia = rf"(?:para )?(?P<per>hoy|manana|pasado manana|(?:en )?(?:esta |la )semana|(?:el |este )(?:{'|'.join(_DIAS)})|el \d{{1,2}}(?: de (?:{'|'.join(_MESES)}))?)"
    if m := (re.fullmatch(rf"(?:(?:decime |mostrame )?(?:que |cuantos |cuantas |cuales |los |mis )?(?P<t>turnos|citas|reuniones|visitas)(?: que)?(?: son)?(?: (?:tengo|hay|quedan|me quedan))?(?: anotad[oa]s)?|(?:mi |la )?agenda(?: de)?)(?: {dia})?", p)
             or re.fullmatch(rf"(?:que (?:tengo|hay)(?: que hacer| para hacer| anotado| agendado)?|(?:tengo|hay) (?:algo|algun turno|turnos?|turno)(?: agendado| anotado)?) {dia}", p)):
        return {"que": "agenda", "per": m["per"] or ""}
    if m := re.fullmatch(rf"quien(?:es)? (?:viene|vienen|tiene turno|tienen turno)(?: {dia})?|que (?:tengo|hay|me queda) (?:pendiente|por hacer)", p):
        return {"que": "agenda", "per": m["per"] or ""}
    if m := re.fullmatch(rf"(?:cuando|a que hora|que dia) (?:es |tiene |viene |le toca (?:a )?)(?:el |la )?(?:{_CITA} )?(?:de |a )?(?P<c>[^\d$,]{{2,40}}?)(?: (?:el )?(?:turno|cita))?", p):
        return {"que": "agenda", "de": _nombre(o[m.start("c"):m.end("c")]), "per": ""}
    if m := re.fullmatch(rf"(?:ya )?(?:cancela|cancelar|cancele|cancelo|borra|borrar|saca|sacar)(?:le|me)? (?:el |la )?{_CITA} (?:de |con |a )(?P<c>[^\d$]{{2,40}})", p):
        return {"que": "cerrar_pedido", "de": _nombre(o[m.start("c"):m.end("c")]), "entregado": False, "turno": True}
    if re.fullmatch(r"(?:(?:cual(?:es)? (?:son|es) |cuanto (?:son|tengo de|pago de|suman) |que )?(?:mis |los |tengo de )?gastos fijos(?: tengo)?|cuanto (?:pago|gasto) (?:fijo )?(?:por mes|todos los meses|cada mes)|que (?:me falta|tengo que|hay que|me queda por) pagar(?: este mes)?)", p):
        return {"que": "fijos"}
    if re.fullmatch(r"cual (?:es|fue) (?:mi|el) (?:mejor dia|dia que mas vend[io])|que dias? (?:vendi|vendo|se vende) mas", p):
        return {"que": "mejor_dia"}
    if re.fullmatch(r"cuant[oa] (?:plata |efectivo )?(?:me queda|tengo|hay|(?:tendria|deberia|tiene|tenia) (?:que )?(?:haber|tener))(?: (?:en (?:la )?caja|en efectivo))?(?: ahora)?|como (?:esta|viene) la caja", p):
        return {"que": "caja"}
    if m := re.fullmatch(r"(?:ya )?(?P<v>entregue|entregamos|cancela|cancelar|cancele|cancelo|borra|borrar)(?:le)? (?:lo|el pedido|el encargo|los pedidos) (?:de |del |a )(?:la |el )?(?P<c>[^\d]{2,40})", p):
        return {"que": "cerrar_pedido", "de": _nombre(o[m.start("c"):m.end("c")]), "entregado": m["v"].startswith("entreg")}
    if m := re.fullmatch(r"(?P<v>subi|subir|subime|aumenta|aumentar|aumente|baja|bajar|bajame|baje) (?:todos )?(?:los |mis )?precios (?:en )?(?:un )?(?P<n>\d{1,2}(?:[.,]\d)?) ?(?:%|por ciento)", p):
        return {"que": "precios", "por": numero(m["n"]) * (-1 if m["v"].startswith("baj") else 1)} if neg.productos() else None
    if re.fullmatch(r"(?:volve|volver|deja|devolve|deshace) (?:a )?(?:los )?precios(?: como estaban| de antes| anteriores)?", p):
        return {"que": "precios", "por": None}
    if (m := re.fullmatch(rf"(?:(?:no,|no no,?|perdon,?|uy,?|ay,?) )?(?:me (?:equivoque|confundi)[,.]? )?(?:(?:en realidad|corregi(?:r|me)?(?: lo ultimo)?|corregilo|corrige)[,:]? )?(?:eran?|son|fue|fueron) {_N.format('v')}(?P<cu> cada un[oa]| c/u)?(?:,? (?:y )?no (?:de )?\$?\d[\d.,]*)?", p)) and not re.match(r"(?:era|son|fue)\b", p) or (
            m := re.fullmatch(rf"(?:cambia|cambiar|cambiame|corregi|corregir|corregime|pone|deja) (?:lo ultimo|el ultimo(?: gasto| cobro| pago| movimiento)?|la ultima(?: venta| compra| cuenta)?)(?: a| en| por|:)? {_N.format('v')}(?P<cu> cada un[oa]| c/u)?", p)):
        return {"que": "corregir", "monto": round(_valor(m) * 100), "cada": bool(m["cu"]), "claro": bool(re.search(r"\$|pesos|mil\b|lucas?\b", m[0]))}
    if re.match(r"(?:no, )?me (?:equivoque|confundi)\b", p):
        return {"que": "falta", "texto": "No pasa nada. Si fue el monto, escribí «eran 600» con lo que era: «me equivoqué, eran 600». Si no, «borrá lo último» y anotalo de nuevo, o tocá los tres puntitos de esa cuenta y cambiala."}
    if re.fullmatch(r"(?:borra|borrar|deshace|deshacer|saca|anula|anular|elimina|eliminar) (?:lo ultimo|eso ultimo|lo ultimo que anote)", p):
        return {"que": "deshacer", "tipo": "", "notas": True}
    if re.fullmatch(r"(?:quien(?:es)?|cuanto) (?:me|nos) (?:debe|deben)", p):
        return {"que": "deben"}
    if re.fullmatch(r"(?:cuanto debo|a quien(?:es)? (?:le |les )?debo)", p):
        return {"que": "debo"}
    if m := re.fullmatch(r"cuanto (?:me|nos) debe (.+)", p):
        c = neg.contacto(o[m.start(1):m.end(1)])
        return {"que": "saldo", "contacto": c["id"]} if c else _no_esta(o[m.start(1):m.end(1)])
    if m := re.fullmatch(r"(?:(?:decime |mostrame )?(?:que|cuales|cuantos|cuantas|los|las) (?:son )?(?:los |las |mis )?(?:pedidos|encargos|entregas)(?: pendientes)?(?: (?:tengo|hay|quedan|me quedan|faltan|me faltan))?(?: pendientes?| por entregar)?|que (?:tengo|hay|me falta) (?:que |para |por )?entregar)(?: (?:para )?(?P<per>hoy|manana|(?:en )?(?:esta|la) semana))?", p):
        return {"que": "pedidos", "periodo": (m["per"] or "").split(" ")[-1]}
    if m := re.fullmatch(r"cuant[oa]s? (.+?) (?:me |nos )?(?:queda|quedan|hay|tengo)(?: en stock)?", p):
        prod, _ = neg.producto(m[1])
        return {"que": "stock", "producto": prod["id"]} if prod else None
    if (m := re.fullmatch(r"cuanto (?:gano|ganamos|me deja|me queda|me dejan|me quedan) (?:con |por |de )?(?:cada |el |la |los |las |un |una )?(.+)", p)) and (prod := neg.producto(m[1])[0]):
        return {"que": "ganancia", "producto": prod["id"]}
    if (m := re.fullmatch(r"cuanto (?:me |nos )?(?:sale|cuesta|salen|cuestan)(?: hacer)? (?:cada |el |la |los |las |un |una |mis? )?(.+)", p)) and (prod := neg.producto(m[1])[0]):
        return {"que": "cuanto_cuesta", "producto": prod["id"]}
    if re.fullmatch(r"(?:que|cual) (?:es lo que )?(?:producto )?(?:me |nos )?(?:(?:deja|da|conviene)(?: vender)? mas|conviene (?:mas )?vender)(?: plata| ganancia)?|(?:con que|con cual) (?:producto )?gano mas(?: plata)?", p) and neg.productos():
        return {"que": "ganancia", "producto": None}
    if re.fullmatch(r"(?:que (?:me |nos )?falta(?: reponer| comprar)?|que tengo que reponer)", p) and neg.productos():
        return {"que": "reponer"}
    if m := re.fullmatch(rf"(?:que|cuant[oa]s?(?: cosas)?) (?:necesito|necesitamos|preciso|precisamos|tengo que comprar|me hace falta|me hacen falta|llevan?)(?: comprar)?(?: para)?(?: hacer)?(?: (?P<n>\d{{1,5}}|{'|'.join(CANT)}))? (?:el |la |los |las )?(?P<que>[^\d$,]{{2,60}})", p):
        prod, por = neg.producto(o[m.start("que"):m.end("que")])
        if prod:
            return {"que": "que_lleva", "producto": prod["id"], "cuantas": (float(CANT.get(m["n"]) or numero(m["n"])) if m["n"] else 1.0) * por, "dicho": bool(m["n"])}
    if re.fullmatch(r"(?:borra|borrar|deshace|deshacer|saca|anula|anular|elimina|eliminar) (?:el ultimo movimiento|la ultima (?:venta|compra|cuenta)|el ultimo (?:gasto|cobro|pago))", p):
        return {"que": "deshacer", "tipo": next((t for t in TIPOS if t in p), "gasto" if "compra" in p else "")}
    return None


_DE_QUIEN = r"(?P<c>[^\d$,]{2,40}?)"
_PARA_QUE = r"(?:,? (?P<que>(?:para|por) .+))?"
_ME_PRESTAN = [re.compile(x) for x in (
    rf"{_DE_QUIEN} (?:me|nos) (?:presto|prestaron) {_N.format('v')}{_PARA_QUE}", rf"(?:me|nos) (?:presto|prestaron) {_N.format('v')}(?: (?P<c>(?!para |por |de |en |sin |con |hasta )[^\d$,]{{2,40}}?))?{_PARA_QUE}", rf"(?:me|nos) (?:presto|prestaron) {_DE_QUIEN} {_N.format('v')}{_PARA_QUE}",
    rf"(?:le )?(?:pedi|pedimos) (?:prestad[oa]s? {_N.format('v')}|{_N.format('w')} prestad[oa]s?) (?:a|al) {_DE_QUIEN}{_PARA_QUE}",
    rf"(?:saque|sacamos|pedi|pedimos|tome|me dieron|nos dieron) (?:un )?(?:prestamo|credito) (?:de |por ){_N.format('v')}(?: (?:al|a la|a|en el|en la|en|del|de la|de|con el|con la|con) {_DE_QUIEN})?{_PARA_QUE}")]
_PRESTO_YO = [re.compile(x) for x in (
    rf"(?:le |les )?(?:preste|prestamos) {_N.format('v')}(?: (?:a|al) {_DE_QUIEN})?{_PARA_QUE}", rf"(?:le |les )?(?:preste|prestamos) (?:a|al) {_DE_QUIEN} {_N.format('v')}{_PARA_QUE}",
    rf"{_DE_QUIEN} (?:me|nos) pidio (?:prestad[oa]s? {_N.format('v')}|{_N.format('w')} prestad[oa]s?){_PARA_QUE}")]


def _prestamo(p, o, neg):
    """Plata que va y vuelve: mueve la caja y la deuda, pero no es una venta ni un gasto."""
    for tipo, formas in (("aporte", _ME_PRESTAN), ("retiro", _PRESTO_YO)):
        if m := next((m for f in formas if (m := f.fullmatch(p))), None):
            g = "v" if m["v"] else "w"
            c = _nombre(re.sub(r"(?i)^(?:el|la|mi) (?=banco|\S+$)", lambda x: "" if x[0].lower() != "mi " else x[0], o[m.start("c"):m.end("c")])) if m["c"] else ""
            if "pid" in m[0] and "prestad" in m[0] and "prestamo" not in m[0] or "pedi" in m[0] and "prestad" in m[0]:   # pedir no es dar
                q, v = c or "Ana", neg.plata(round(_valor(m, g) * 100))
                return {"que": "falta", "texto": f"¿Se los diste? Si es así, escribí: «le presté {v} a {q}»." if tipo == "retiro" else f"¿Te los dio? Si es así, escribí: «{q} me prestó {v}»."}
            if llano(c) in ("", "el", "ella", "alguien", "nadie", "ya", "un amigo", "una amiga"):
                return {"que": "falta", "texto": "¿Quién te prestó? Decime, por ejemplo: «Pedro me prestó 10000» o «el banco me prestó 10000»." if tipo == "aporte" else "¿A quién le prestaste? Decime, por ejemplo: «le presté 2000 a Ana»."}
            if re.match(r"(?:que|cuando|si|como|no|ya no|nunca)(?: |$)", llano(c)) or _valor(m, g) <= 0:
                return None
            return {"que": "movimiento", "tipo": tipo, "fiado": 1, "monto": round(_valor(m, g) * 100), "contacto": c, "detalle": _limpiar(o[m.start("que"):m.end("que")])[:120] if m["que"] else ""}
    return None


_TRABAJO = re.compile(rf"(?P<le>les? )?(?:trabaje|trabajamos|hice|hicimos|cobre|cobramos|vendi|vendimos|di|dimos) (?P<n>\d+(?:[.,]\d+)?|{'|'.join(CANT)}|media) (?:horas?|hs|h)\b(?P<media> y media\b)?")
_POR_HORA = re.compile(rf"(?:^|\s)(?P<prep>a|por|x) {_N.format('v')}(?: ?(?P<modo>(?:por|x|cada|la|/) ?(?:hora|h)\b|cada una|c/u)| (?P<tot>en total|total|tod[oa]s?))?(?=$|[\s,])")
_HORAS_DE = re.compile(r"(?:^|,?\s)(?:para|a|al|en lo de|con) (?P<c>[^\d$,]{2,40}?)(?=$|,| (?:de|por) )")


def _horas(p, o, neg):
    """«Trabajé 4 horas a 500», «di 2 horas de clase a Ana por 1200»."""
    m = _TRABAJO.match(p)
    if not m:
        return None
    n, le = (CANT.get(m["n"]) or (0.5 if m["n"] == "media" else numero(m["n"]))) + (0.5 if m["media"] else 0), bool(m["le"])
    trabajo, o = p.startswith("trabaj"), o[m.end():]
    p, fiado, contacto, valor, por_hora = llano(o), 0, "", None, True
    if f := _FIADO.search(p):
        fiado = 1
        o, p = _sacar(o, p, f)
    if v := _POR_HORA.search(p):
        valor, por_hora = _valor(v), bool(v["modo"]) or v["prep"] == "a" and not v["tot"]
        o, p = _sacar(o, p, v)
    if re.search(r"\d", p) or n <= 0:
        return None
    if (c := _HORAS_DE.search(p)) and (le or neg.contacto(o[c.start("c"):c.end("c")]) or o[c.start("c")].isupper()):
        contacto = _nombre(o[c.start("c"):c.end("c")])
        o, p = _sacar(o, p, c)
    resto = _limpiar(o)
    detalle = ("hora" if n <= 1 else "horas") + (f" {resto}" if resto else "")
    prod = neg.producto(detalle)[0]
    if prod and "hora" not in llano(prod["nombre"]):
        prod = None
    if valor is None and prod and prod["precio"] and not trabajo:
        valor = prod["precio"] / 100
    if valor is None:   # «trabajé 4 horas en el jardín» es una anotación
        return {"que": "falta", "texto": f"¿A cuánto la hora? Decime, por ejemplo: «trabajé {corto(n)} {'hora' if n <= 1 else 'horas'} a 500»."} if not resto and (contacto or fiado or trabajo) else None
    if valor <= 0 or len(detalle) > 120:
        return None
    monto = round(valor * 100 * (n if por_hora else 1))
    return {"que": "movimiento", "tipo": "venta", "horas": True, "monto": monto, "detalle": detalle, "cantidad": float(n), "unitario": round(valor * 100) if por_hora and n != 1 else 0, "contacto": contacto, "fiado": fiado,
            "producto": prod["id"] if prod else None, "unidades": n if prod else 0}


def _otros(p, o, neg):
    """Plata que el dueño saca o pone, y cosas que devuelven."""
    base = {"que": "movimiento", "contacto": "", "detalle": ""}
    if (m := re.fullmatch(rf"(?:me )?(?P<acc>saque|sacamos|retire|retiramos|lleve) {_N.format('v')}(?: (?P<que>(?:para|de la caja|del negocio|de mi sueldo)\b.*))?", p)) and (m["acc"] != "lleve" or m["que"]):
        return {**base, "tipo": "retiro", "monto": round(_valor(m) * 100), "detalle": _limpiar(re.sub(r"(?i)^(?:de la caja|del negocio)\s*", "", o[m.start("que"):] if m["que"] else ""))[:120]}
    if m := re.fullmatch(rf"me pague (?:(?:el |mi )?sueldo (?:de )?)?{_N.format('v')}(?: de(?:l)? sueldo)?", p):
        return {**base, "tipo": "retiro", "monto": round(_valor(m) * 100), "detalle": "Mi sueldo"}
    if m := re.fullmatch(rf"(?:puse|pusimos|agregue|meti|aporte) {_N.format('v')} (?P<que>(?:mios |de mi bolsillo )?(?:en|a) (?:la caja|el negocio)|al negocio|de mi bolsillo|mios|de cambio)(?: de mi bolsillo)?", p):
        return {**base, "tipo": "aporte", "monto": round(_valor(m) * 100)}
    if m := re.fullmatch(rf"(?:(?P<c>[^\d$,]{{2,40}}?) )??(?:(?:me|nos) )?(?:devolvio|devolvieron) (?P<n>\d+(?:[.,]\d{{1,3}})?|{'|'.join(CANT)}) (?P<que>[^\d$]+?)(?: (?:a|de|por) {_N.format('v')})?", p):
        prod, por = neg.producto(m["que"])
        if not prod:
            return None
        n, c = CANT.get(m["n"]) or numero(m["n"]), neg.contacto(o[m.start("c"):m.end("c")]) if m["c"] else None
        if m["v"]:
            monto = round(_valor(m) * 100 * (n if re.search(r" a \S+$", p) else 1))
        else:   # lo que pagó la última vez; si no se sabe, el precio de la lista
            u = next((x for x in neg.movimientos(contacto=c["id"] if c else None) if x["tipo"] == "venta" and x["producto_id"] == prod["id"] and x["unidades"]), None)
            monto = round((u["monto"] / u["unidades"] if u else prod["precio"]) * n * por)
        if monto <= 0:
            return {"que": "falta", "texto": f"¿Cuánta plata le devolviste? Decime, por ejemplo: «devolvieron 1 {prod['nombre'].lower()} por 450»."}
        return {**base, "tipo": "devolucion", "monto": monto, "detalle": _limpiar(o[m.start("que"):m.end("que")])[:120], "cantidad": float(n), "contacto": c["nombre"] if c else "", "producto": prod["id"], "unidades": -n * por}
    if m := re.fullmatch(rf"(?:le )?(?:devolvi|devolvimos|reintegre) (?:la plata )?{_N.format('v')} (?:a|al) (?P<c>[^\d$,]+?)(?: (?:de|por) (?P<que>.+))?", p):
        c = neg.contacto(o[m.start("c"):m.end("c")])
        if c:
            return {**base, "tipo": "pago" if c["le_debo"] > 0 else "devolucion", "monto": round(_valor(m) * 100), "contacto": c["nombre"], "detalle": _que_deuda(o, m), "en_mano": True}
    return None


def _producto(p, o, neg):
    """«Me quedan 5 tortas», «la torta sale 450»: solo con productos que ya están en la lista."""
    if m := (re.fullmatch(rf"(?:nuevo producto|producto nuevo|agrega(?:me|r)? (?:el |un |otro )?producto):? (?P<que>.+?)(?: a| por| sale| vale|,|:)? {_N.format('v')}", p) or re.fullmatch(rf"(?:agrega|agregame|agregar) (?:el |la |los |las )?(?P<que>[^\d$]+?) a {_N.format('v')}(?: a (?:los |mis )?productos| a la lista)?", p)):
        return {"que": "producto_nuevo", "nombre": _limpiar(o[m.start("que"):m.end("que")])[:80], "precio": round(_valor(m) * 100)}
    if (m := re.fullmatch(r"(?:saca|sacar|sacame|borra|borrar|borrame|elimina|eliminar|quita|quitar) (?:el producto |el |la |los |las )?(?P<que>[^\d$]+?)(?P<l> de (?:la lista|los productos|mis productos|productos))?", p)) and (m["l"] or p.split()[1:3] == ["el", "producto"]):
        prod, por = neg.producto(m["que"])
        return {"que": "sacar_producto", "producto": prod["id"]} if prod and por == 1 else {"que": "falta", "texto": f"No encontré «{_limpiar(o[m.start('que'):m.end('que')])}» en Productos."}
    if m := re.fullmatch(r"(?:me |nos )?(?P<v>quedan?|hay|tengo|entraron|llegaron|hice|hicimos|hornee|repuse|repusimos|amase|cocine|prepare|cosi|teji|arme) (?P<n>\d+(?:[.,]\d{1,3})?|" + "|".join(CANT) + r") (?P<que>.+?)(?: en stock| mas)?", p):
        prod, por = neg.producto(m["que"])
        if prod and (prod["stock"] is not None or m["v"] in ("queda", "quedan")):
            n = (CANT.get(m["n"]) or numero(m["n"])) * por
            return {"que": "poner_stock", "producto": prod["id"], "stock": n, "sumar": m["v"] not in ("queda", "quedan", "hay", "tengo")}
    if m := re.fullmatch(r"(?:le |les )?(?:regale|regalamos|perdi|perdimos|tire|tiramos|se (?:me |nos )?(?:rompio|rompieron|cayo|cayeron|quemo|quemaron|vencio|vencieron|echo a perder|echaron a perder|pudrio|pudrieron)) (?P<n>\d+(?:[.,]\d{1,3})?|" + "|".join(CANT) + r") (?P<que>.+?)(?:,? (?:que|porque) .+| a [^\d]+| (?:vencid|rot|pasad|quemad)[oa]s?)?", p):
        prod, por = neg.producto(m["que"])
        if prod and prod["stock"] is not None:
            return {"que": "poner_stock", "producto": prod["id"], "stock": -(CANT.get(m["n"]) or numero(m["n"])) * por, "sumar": True}
    if m := re.fullmatch(rf"(?:subi|subime|baje|baja|bajame|puse|pone|poneme|cambie|cambia|cambiame|aumente|aumenta|aumentame|subir|bajar|subimos|bajamos) (?:el precio (?:de |del ))?(?:el |la |los |las )?(?P<que>.+?) a {_N.format('v')}", p):
        prod, por = neg.producto(m["que"])
        if prod and por == 1:
            return {"que": "poner_precio", "producto": prod["id"], "precio": round(_valor(m) * 100)}
    if m := re.fullmatch(r"(?:se (?:me |nos )?(?:termino|terminaron|acabo|acabaron|agoto|agotaron)|(?:me |nos )?quede sin|nos quedamos sin|(?:ya )?no (?:me |nos )?quedan?(?: mas)?|no (?:tengo|hay) mas) (?:el |la |los |las )?(?P<que>[^\d$,]+)", p):
        prod, por = neg.producto(m["que"])
        if prod and por == 1:
            return {"que": "poner_stock", "producto": prod["id"], "stock": 0, "sumar": False}
    verbo = r"(?P<acc>subi|subir|subimos|aumenta|aumente|aumentar|aumentamos|baja|baje|bajar|bajamos)(?:le|me)?"
    if m := (re.fullmatch(rf"{verbo} (?:el precio (?:de |del ))?(?:a |al )?(?:el |la |los |las )?(?P<que>[^\d$]+?) (?:en )?(?:un |unos )?{_N.format('v')} ?(?P<pc>%|por ciento)?", p)
             or re.fullmatch(rf"{verbo} (?:un |unos )?{_N.format('v')} ?(?P<pc>%|por ciento)? (?:a |al )(?:el |la |los |las )?(?P<que>[^\d$]+?)", p)):
        prod, por = neg.producto(m["que"])
        if prod and por == 1 and prod["precio"]:
            v, signo = _valor(m), -1 if m["acc"].startswith("baj") else 1
            nuevo = round(prod["precio"] * (100 + signo * v) / 10000) * 100 if m["pc"] else prod["precio"] + signo * round(v * 100)
            if not m["pc"] and v * 100 > prod["precio"] / 2 or nuevo <= 0:   # «subí la torta 950»: seguro es el precio nuevo
                return {"que": "falta", "texto": f"¿Ese es el precio nuevo? Decímelo así: «{prod['nombre'].lower()} sale {corto(v)}»."}
            return {"que": "poner_precio", "producto": prod["id"], "precio": nuevo}
    art = r"(?:el |la |los |las |un |una |cada )?"
    for forma in (rf"(?:hacer |producir |preparar |comprar )?{art}(?P<que>.+?) (?:ahora )?(?:me|nos) (?:sale|salen|cuesta|cuestan)(?: hacerl[ao]s?| producirl[ao]s?)? {_N.format('v')}",
                  rf"(?:me|nos) (?:sale|cuesta) {_N.format('v')} (?:hacer|producir|preparar|comprar) {art}(?P<que>.+?)", rf"(?:el )?costo (?:de |del )?{art}(?P<que>.+?)(?: es)?(?: de)? {_N.format('v')}"):
        if m := re.fullmatch(forma, p):
            prod, por = neg.producto(m["que"])
            if prod and por == 1:
                return {"que": "poner_costo", "producto": prod["id"], "costo": round(_valor(m) * 100)}
    if m := re.fullmatch(rf"(?:el |la |los |las )?(?P<que>.+?) (?:ahora )?(?:sale|salen|vale|valen|cuesta|cuestan) {_N.format('v')}", p):
        prod, por = neg.producto(m["que"])
        if prod and por == 1:
            return {"que": "poner_precio", "producto": prod["id"], "precio": round(_valor(m) * 100)}
    return None


def comprado(n, que, neg):
    """2, «kg de harina» → (el insumo, cuánto en la medida más chica, la medida en que se dice el precio, cuánto es esa). None si no está en ninguna receta."""
    m = re.fullmatch(rf"(?:(?P<u>{_U}) (?:de )?)?(?:la |el )?(?P<x>.{{2,60}})", llano(que))
    x = m and n and neg.insumo(que[m.start("x"):])
    if not x:
        return None
    u = _MEDIDAS[m["u"]] if m["u"] else "u"
    clase, f = UNIDADES[u]
    if clase != UNIDADES[x["unidad"]][0]:
        return None
    grande = {"peso": "kg", "liquido": "l", "largo": "m", "unidad": "docena" if u == "docena" or x["unidad"] == "docena" else "u"}[clase]
    return x, n * f, grande, UNIDADES[grande][1]


_POR_UNA = {"kg": "el kilo", "l": "el litro", "m": "el metro", "docena": "la docena", "u": "la unidad"}


def _insumo(p, o, neg):
    """«La harina ahora sale 75», «el kilo de azúcar sale 60»: algo que está en una receta."""
    if v := re.match(r"(?:me |nos )?(?P<v>subio|subieron|aumento|aumentaron|bajo|bajaron) (?=(?:el |la |los |las )[^\d$]+ a \$?\d)", p):   # «subió la harina a 90»
        k = p.rindex(" a ")
        o = f"{o[v.end():k]} {v['v']}{o[k:]}"
        p = llano(o)
    m = re.fullmatch(rf"(?:el |la |los |las )?(?:(?P<paq>kilo|litro|docena|metro) de (?:la |el )?)?(?P<que>[^\d$,]{{2,60}}?) (?:ahora |hoy |ya )?(?:sale|salen|vale|valen|cuesta|cuestan|(?:subio|subieron|aumento|aumentaron|bajo|bajaron|esta|estan|quedo|se fue) a) {_N.format('v')}(?: (?:el|la|cada) (?P<paq2>kilo|litro|docena|metro|unidad))?", p)
    x = m and neg.insumo(o[m.start("que"):m.end("que")])
    if not x:
        return None
    trae, unidad = x["trae"], x["unidad"]
    if paq := m["paq"] or m["paq2"]:
        u = {"kilo": "kg", "litro": "l", "docena": "docena", "metro": "m", "unidad": "u"}[paq]
        if UNIDADES[u][0] != UNIDADES[unidad][0]:
            return {"que": "falta", "texto": f"A «{x['nombre']}» la tengo por {_medida(trae, unidad)}. Cambiala en Productos."}
        trae, unidad = 1.0, u
    return {"que": "poner_insumo", "insumo": x["id"], "precio": round(_valor(m) * 100), "trae": trae, "unidad": unidad}


def _medida(n, u):
    """1500 g → «1,5 kg»."""
    clase, f = UNIDADES[u]
    n *= f
    for grande, chica in (("kg", "g"), ("l", "ml"), ("m", "cm")):
        if chica in UNIDADES and UNIDADES[chica][0] == clase:
            v, q = (n / UNIDADES[grande][1], grande) if n >= UNIDADES[grande][1] else (n, chica)
            return f"{corto(round(v, 2 if q == grande else 1))} {q}"
    return corto(round(n, 2))


def _que_deuda(o, m):
    return _limpiar(o[m.start("que"):m.end("que")])[:120] if m["que"] else ""


def _deuda(p, o, neg):
    fin = r"(?:\s+(?:de|por)\s+(?P<que>.+))?"
    quien = r"(?P<c>[^\d$,]{2,40}?)"
    base = None
    if m := re.fullmatch(r"(?:le )?(?:perdona|perdonar|perdonale|perdone|perdono|borra|borrar|borrale|saca|sacale|cancela|cancelale|olvida) (?:toda )?(?:la|su) deuda (?:a|de|que tiene|al) (?P<c>[^\d$,]{2,40})", p):
        c = neg.contacto(o[m.start("c"):m.end("c")])
        if not c or c["me_debe"] <= 0:
            return {"que": "falta", "texto": f"{c['nombre'] if c else _nombre(o[m.start('c'):m.end('c')])} no te debe nada."}
        return {"que": "movimiento", "tipo": "devolucion", "monto": c["me_debe"], "contacto": c["nombre"], "detalle": "Deuda perdonada"}
    if (m := re.fullmatch(r"(?P<c>[^\d$,]{2,40}?) (?:(?:me|nos) )?pago(?P<cuanto> todo| lo que (?:me )?debia| la mitad)?", p)) and (c := neg.contacto(o[m.start("c"):m.end("c")])) and c["me_debe"] > 0:
        return {"que": "movimiento", "tipo": "cobro", "monto": c["me_debe"] if m["cuanto"] != " la mitad" else (c["me_debe"] + 1) // 2, "contacto": c["nombre"], "detalle": ""}
    if (m := re.fullmatch(r"(?P<c>[^\d$,]{2,40}?) (?:me|nos) devolvio (?:todo|(?:toda )?la plata|el prestamo|lo que le (?:habia prestado|preste))", p)) and (c := neg.contacto(o[m.start("c"):m.end("c")])) and c["me_debe"] > 0:
        return {"que": "movimiento", "tipo": "cobro", "monto": c["me_debe"], "contacto": c["nombre"], "detalle": ""}
    if (m := re.fullmatch(r"(?:le )?(?:devolvi|devolvimos) (?:todo|(?:toda )?la plata|el prestamo|lo que me (?:habia prestado|presto))(?: que me presto)? (?:a|al) (?P<c>[^\d$,]{2,40})", p)) and (c := neg.contacto(o[m.start("c"):m.end("c")])) and c["le_debo"] > 0:
        return {"que": "movimiento", "tipo": "pago", "monto": c["le_debo"], "contacto": c["nombre"], "detalle": ""}
    if (m := re.fullmatch(rf"(?P<c>[^\d$,]{{2,40}}?) pago {_N.format('v')}", p)) and (c := neg.contacto(o[m.start("c"):m.end("c")])) and c["me_debe"] > 0:
        return {"que": "movimiento", "tipo": "cobro", "monto": round(_valor(m) * 100), "contacto": c["nombre"], "detalle": ""}
    if (m := re.fullmatch(r"(?:le )?pag(?:ue|amos) (?:todo )?(?:a|al) (?P<c>[^\d$,]{2,40}?)(?: todo| lo que (?:le )?debia)?", p)) and (c := neg.contacto(o[m.start("c"):m.end("c")])) and c["le_debo"] > 0:
        return {"que": "movimiento", "tipo": "pago", "monto": c["le_debo"], "contacto": c["nombre"], "detalle": ""}
    if (m := re.fullmatch(rf"{quien} debe {_N.format('v')}{fin}", p)) and neg.contacto(o[m.start("c"):m.end("c")]):
        base = {"tipo": "venta", "fiado": 1}
    elif m := re.fullmatch(rf"{quien} (?:me|nos) debe {_N.format('v')}{fin}", p):
        base = {"tipo": "venta", "fiado": 1}
    elif m := re.fullmatch(rf"(?:le )?(?:debo|debemos) {_N.format('v')} (?:a|al) (?P<c>[^\d$,]+?)(?:\s+(?:de|por)\s+(?P<que>.+))?", p) or re.fullmatch(rf"(?:le )?(?:debo|debemos) (?:a|al) {quien} {_N.format('v')}{fin}", p):
        base = {"tipo": "gasto", "fiado": 1}
    elif (m := re.fullmatch(rf"{quien} (?:me|nos) (?:pago|dio|trajo|transfirio|deposito|devolvio|giro) {_N.format('v')}{fin}", p)
          or re.fullmatch(rf"(?:me|nos) (?:pago|transfirio|deposito|devolvio|giro) {quien} {_N.format('v')}{fin}", p)
          or re.fullmatch(rf"(?:me|nos) (?:pago|transfirio|deposito|devolvio|giro) {_N.format('v')} (?P<c>[^\d$,]+?)(?: por (?P<que>.+))?", p)):
        base = {"tipo": "cobro"}
    elif m := re.fullmatch(rf"(?:le )?cobr(?:e|amos)(?:le)? {_N.format('v')} (?:a|al|de) (?P<c>[^\d$,]+?)(?: por (?P<que>.+))?", p) or re.fullmatch(rf"(?:le )?cobr(?:e|amos) (?:a|al) {quien} {_N.format('v')}{fin}", p):
        if neg.contacto(o[m.start("c"):m.end("c")]) or o[m.start("c")].isupper() or p.startswith("le "):
            base = {"tipo": "cobro"}
    elif m := re.fullmatch(rf"(?P<le>le )?pag(?:ue|amos) {_N.format('v')} (?:a|al) (?P<c>[^\d$,]+?)(?:\s+(?:de|por)\s+(?P<que>.+))?", p) or re.fullmatch(rf"(?P<le>le )?pag(?:ue|amos) (?:a|al) {quien} {_N.format('v')}{fin}", p):
        base = {"tipo": "pago"}
    if not base or _TIEMPO.match(p[m.end("v"):]):
        return None
    c = _nombre(o[m.start("c"):m.end("c")])
    if llano(c) in ("", "el", "ella", "alguien", "nadie", "la vida", "eso", "no", "que", "todo") or re.match(r"(?:que|cuando|si|como|no|ya no) ", llano(c)):
        return None
    return {"que": "movimiento", **base, "monto": round(_valor(m) * 100), "contacto": c, "detalle": _que_deuda(o, m)}


_VERBO = re.compile(r"(?P<le>les? )?(?:(?P<venta>vendi(?:mos)?|venta(?: de)?)|(?P<gasto>gast(?:e|amos)(?: en)?|compr(?:e|amos)|pag(?:ue|amos)|gasto(?: de)?))\s+(?=\S)")

_VARIANTE = re.compile(r" (?:(?:en |de )?talle \w{1,4}|(?:del? )?numero \d{1,3}|(?:de )?color \w+|(?:en )?(?:negr|blanc|roj|amarill|violet|rosad)[oa]s?|(?:en )?(?:azul|gris|verde|celeste|naranja|beige|bordo|marron|lila|fucsia)(?:es|s)?)(?= |$)")


def docena_dicha(q):
    return re.match(r"(?:media )?docenas? de ", llano(q))


# «vendí 2 tortas 1780», sin «a» ni «por»
_SIN_A = re.compile(rf"(?:le |les )?(?:vendi|vendimos|compre|compramos) (?:al? [^\d$,]{{2,40}}? )?(?P<n>\d{{1,3}}|{'|'.join(CANT)}) (?!(?:de|por|a|al|en|con|y|mil|lucas?|pesos)\b)(?P<que>[^\d$,;]{{3,50}}?)(?<! a)(?<! por)(?<! en)(?<! de)(?<! x)(?<! con)(?<! menos)(?<! el)(?<! las)(?<! total)(?<! envio) {_N.format('v')}(?P<resto>,? (?:fiad[oa]s?|en efectivo|con tarjeta|por transferencia))?")


def _total_o_cada(n, que, valor, neg):
    """«por» si es el total, «a» si es cada uno, None si no hay cómo saberlo."""
    if n <= 1:
        return "por"
    prod, docena = neg.producto(que)
    if not (prod and prod["precio"]):
        return None
    uno = prod["precio"] * docena / 100
    return "a" if 0.7 * uno <= valor <= 1.4 * uno else "por" if 0.6 * uno * n <= valor <= 1.4 * uno * n else None


def _seguidas(o):
    """«compré harina 500 azúcar 200» son dos gastos."""
    m = re.fullmatch(r"(?i)(gast[eé]|gastamos|compr[eé]|compramos|pagu[eé]|pagamos)(?: en)?((?:,? (?:y |en )?(?!(?:a|por|en|x|de|cada|son|total)\b)[^\W\d][^\d,;$]{1,30} \$?\d[\d.]*){2,6})", o)
    if not m:
        return o
    l = [(q.strip(), v) for q, v in re.findall(r"(?i),? (?:y |en )?([^\W\d][^\d,;$]{1,30}) (\$?\d[\d.]*)", m[2])]
    if any(re.search(r"(?i)(?:^| )(?:a|por|en|x|de|cada|son|total|el|con)$", q) or numero(v.lstrip("$")) < 10 for q, v in l):
        return o
    return "gasté " + " y ".join(f"{v} en {q}" for q, v in l)


def _ya_no_debe(p, o, neg):
    m = re.fullmatch(r"(?P<c>[^\d$,]{2,40}?) (?:ya )?no (?:me|nos) debe (?:nada|mas|mas nada|plata)", p)
    c = m and neg.contacto(o[m.start("c"):m.end("c")])
    if not c:
        return None
    if c["me_debe"] <= 0:
        return {"que": "falta", "texto": f"{c['nombre']} no te debe nada."}
    return {"que": "falta", "texto": f"Tengo anotado que {c['nombre']} te debe {neg.plata(c['me_debe'])}. ¿Qué pasó?", "opciones": [{"texto": "Me pagó todo", "frase": f"{c['nombre']} me pagó todo"}, {"texto": "Se lo perdoné", "frase": f"perdonale la deuda a {c['nombre']}"}]}


_NO_CUENTA = re.compile(r"\d{7,}|\d ?[x×/:°] ?\d|\b(?:clave|codigo|contrasena|mesa|talle|numero|nro|piso|apto|casa|calle|ruta|tel|cel|medidas?|mide|pagina|hoja|capitulo|sala|puerta|km|cm|mm|hs|kg|kilos?|litros?|gramos?|gr|ml|metros?|personas?|grados|faltan?|quedan?|hay|sobran?)\b")


def suelta(texto, neg):
    """«2 tortas 900», «nafta 300», «Ana 500»: parece una cuenta pero no dice cuál. Devuelve los botones para elegir, o []."""
    o = _a_cifras(re.sub(r"\s+", " ", texto).strip(" .!¡"))
    p = llano(o)
    if "\n" in texto.strip() or len(o) > 60 or len(o.split()) > 8 or re.search(r"[?¿:;]", o) or _ESPERA.search(p) or _NO_CUENTA.search(p) or _DOLAR.search(p) or re.match(r"(?:no|me|se|hoy|tengo|ya|si|ver|que|el)\b", p) or re.search(r"\b(?:cumplen?|tiene|son|es|cerramos|abrimos|cierro|abro|del \d+ al \d+|me sale|subio|bajo)\b", p) or re.match(r"\w+[éí]\b", o):
        return []
    contacto, resto = None, o
    w = o.split()
    for k in (3, 2, 1):
        if len(w) > k and (c := neg.contacto(" ".join(w[:k]))) and llano(w[0]) not in CANT:
            contacto, resto = c["nombre"], " ".join(w[k:])
            break
        if len(w) > k and (c := neg.contacto(" ".join(w[-k:]))) and not re.search(r"\d", w[-1]):
            contacto, resto = c["nombre"], re.sub(r"(?i),? (?:para|a|al)$|,$", "", " ".join(w[:-k]))
            break
    if contacto and (f := re.search(r"(?i),? (?:para |a )?" + re.escape(contacto.split()[0]) + r"\b", resto)):
        resto = resto[:f.start()] + resto[f.end():]
    fiado = _FIADO.search(llano(resto))
    if fiado:
        resto = _aca(_FIADO, resto, "")
    if not contacto and (m := re.search(r"(?i) para ([^\W\d][^\d,]{1,30})$", resto)) and fiado:
        contacto, resto = _nombre(m[1]), resto[:m.start()]
    resto = resto.strip(" ,")
    r = llano(resto)
    solo = re.fullmatch(_N.format("v"), r)
    if contacto and not fiado and (m := re.fullmatch(rf"({_N.format('v')}),? (?:por |con |en )?(transferencia|efectivo|tarjeta|mercado ?pago)", r)) and _valor(m) >= 10:
        return [{"texto": f"{contacto} me pagó", "frase": f"{contacto} me pagó {resto[:m.end(1)]} {'en' if m[4] == 'efectivo' else 'con' if m[4] == 'tarjeta' else 'por'} {m[4]}"}]
    if solo and _valor(solo) < 10 or not resto or re.match(r"[ye] ", r):
        return []
    if contacto and solo:
        return [{"texto": f"{contacto} me debe", "frase": f"{contacto} me debe {resto}"}, *([] if fiado else [{"texto": f"{contacto} me pagó", "frase": f"{contacto} me pagó {resto}"}])]
    fin = re.fullmatch(rf"(?P<q>\D.*?|(?:\d{{1,3}}|{'|'.join(CANT)}) \D+?) {_N.format('v')}", r)
    ventas, gasto = [], ""
    if not contacto and _seguidas("gasté " + resto) != "gasté " + resto:   # «leche 90, pan 60»
        return [{"texto": "Lo gasté", "frase": _seguidas("gasté " + resto)}]
    c = _CANT.fullmatch(llano(resto[:fin.end("q")]) if fin else r)
    conocido = neg.producto((resto[c.start("que"):c.end("que")] if c else resto[:fin.end("q")] if fin else resto))[0]
    if fin:
        que, cuanto = resto[:fin.end("q")], resto[fin.start("v"):]
        como = _total_o_cada(float(CANT.get(c["n"]) or numero(c["n"])), c["que"], _valor(fin), neg) if c else "por"
        ventas = [("", f"{que} {como} {cuanto}")] if como else [(" por todo", f"{que} por {cuanto}"), (" cada uno", f"{que} a {cuanto}")]
        gasto = f"gasté {cuanto} en {que}" if not re.match(r"\d", que) else ""
        if _valor(fin) < 10:
            return []
    elif conocido:
        ventas = [("", resto)]
    elif m := re.match(rf"{_N.format('v')} (?:de|en|por) \D+$", r):
        ventas, gasto = [("", resto)], "gasté " + resto
        if _valor(m) < 10:
            return []
    elif _SEPARA.search(r) and re.match(rf"(?:\d{{1,3}}|{'|'.join(CANT)}) ", r):
        ventas = [("", resto)]
    else:
        return []
    verbo, boton = (f"le vendí a {contacto} ", "Se lo fié" if fiado else "Se lo vendí") if contacto else ("vendí ", "Lo vendí")
    if fiado and not contacto:
        return []
    l = [{"texto": boton + t, "frase": verbo + v + (" fiado" if fiado else "")} for t, v in ventas]
    if contacto and not fiado and len(l) == 1:
        l.append({"texto": "Se lo fié", "frase": l[0]["frase"] + " fiado"})
    if gasto and not contacto and not conocido:
        l = [{"texto": "Lo gasté", "frase": gasto}, *l]
    return [x for x in l if (y := entender(x["frase"], neg)) and y["que"] in ("movimiento", "varios")]


def _movimiento(p, o, neg):
    m = _VERBO.match(p)
    if not m:
        if m := re.fullmatch(rf"cobr(?:e|amos) {_N.format('v')}(?: (?:de|por) (?P<que>.+))?", p):
            c = _CANT.fullmatch(llano(m["que"] or ""))
            prod, docena = neg.producto(o[m.start("que") + c.start("que"):m.end("que")]) if c else (None, 1)
            if prod:   # «cobré 900 por 2 tortas»: baja de lo que queda
                n = float(CANT.get(c["n"]) or numero(c["n"]))
                return {"que": "movimiento", "tipo": "venta", "monto": round(_valor(m) * 100), "detalle": o[m.start("que") + c.start("que"):m.end("que")], "cantidad": n, "producto": prod["id"], "unidades": n * docena}
            return {"que": "movimiento", "tipo": "venta", "monto": round(_valor(m) * 100), "detalle": ("con " if re.fullmatch(r"mercado ?pago|transferencia|tarjeta|debito|credito|qr", llano(_que_deuda(o, m))) else "") + _que_deuda(o, m)}
        return None
    tipo, le = "venta" if m["venta"] else "gasto", bool(m["le"])
    o, p = o[m.end():], p[m.end():]
    descuento, rebaja = 0, 0
    if tipo == "venta" and (d := re.search(rf"[,\s]*\b(?:con|menos) (?:un descuento de {_N.format('v')}|{_N.format('w')} de (?:descuento|rebaja))(?!\s*(?:%|por ciento))", p)):
        rebaja = round((_valor(d) if d["v"] else numero(d["w"]) * (1000 if d["wm"] else 1)) * 100)
        o, p = _sacar(o, p, d)
    if tipo == "venta" and (d := re.search(r"[,\s]*\b(?:(?:con|menos) (?:un |el )?(\d{1,2}) ?(?:%|por ciento)(?: de)?(?: descuento| rebaja| off)?|(\d{1,2}) ?(?:%|por ciento) (?:de descuento|de rebaja|off|menos))(?!\w)", p)):
        descuento = int(d[1] or d[2])
        o, p = _sacar(o, p, d)
    fiado = 0
    if f := _FIADO.search(p):
        fiado = 1
        o, p = _sacar(o, p, f)
    if (m := re.fullmatch(rf"{_N.format('v')} (?:en|por) (?P<q>(?P<n>\d{{1,4}}(?:[.,]\d{{1,3}})?|una?|media) (?!pesos|mil\b|lucas?\b)[^\W\d].*)", p)) and not _TIEMPO.match(p[m.end("n"):]) and not any(x["prep"] and x.start() > 0 for x in _PRECIO.finditer(m["q"])):   # «vendí 900 en 2 tortas»: la plata va primero
        o = f"{o[m.start('q'):]} por {o[:m.end('v')]}{' mil' if m['vm'] else ''}"
        p = llano(o)
    # El monto: el último número con «a», «por», «en»…; si no hay, uno que esté solo.
    todos = list(_PRECIO.finditer(p))
    con = [x for x in todos if x["prep"] and not _TIEMPO.match(p[x.end("v"):])]
    if con:
        pr = con[-1]
    else:
        sueltos = [x for x in todos if (x.start() == 0 and (re.match(r"\s*(?:$|,|de\b|en\b|por\b|a\b)", p[x.end():]) or p[x.start():x.end()].lstrip().startswith("$") or x["vm"])) or (x.end() == len(p) and len(todos) == 1 and x.start() > 0)]
        sueltos = [x for x in sueltos if not _TIEMPO.match(p[x.end("v"):])]
        pr = sueltos[-1] if sueltos else None
    valor, por_unidad = None, False
    if pr and pr["prep"] == "en" and "$" not in pr[0] and re.fullmatch(r"(?:19|20)\d\d", pr["v"]):   # «gasté mucho en 2025» es un año
        pr = None
    if pr:
        valor, modo = _valor(pr), pr["modo"] or ""
        por_unidad = (pr["prep"] in ("a", "x") or bool(re.match(r"cada|c/u|la unidad|el kilo|la docena", modo))) and not re.search(r"tot|tod", modo)
        o, p = _sacar(o, p, pr)
    # A quién: «le vendí a María 2 tortas», «vendí 2 tortas a María»
    contacto = ""
    antes = re.match(r"(?:a|al)\s+(?P<c>[^\d$,]+?)(?=\s+(?:\d+(?:[.,]\d+)?|" + "|".join(CANT) + r")\b|\s*,|$)", p)
    al_final = re.search(r"\s(?:a|al)\s+(?P<c>[^\d$,]{2,40})$", p)
    for x in (antes, al_final):
        if x and not re.search(r"\b(?:envio|entrega|entregad[oa]s?|viaje|flete|mandad[oa]s?)$", p[:x.start()]) and (le or neg.contacto(o[x.start("c"):x.end("c")]) or o[x.start("c")].isupper()):
            contacto = _nombre(o[x.start("c"):x.end("c")])
            o, p = _sacar(o, p, x)
            break
    if tipo == "venta" and p.startswith("en ") and not neg.producto(p[3:])[0]:   # «vendí 2000 en la feria»: dónde, no qué
        o = o + "\n"
    o = _limpiar(re.sub(r"(?i)^(?:de|por)\s+(?=\S)|\s+(?:de|en|por)$" if o.endswith("\n") else r"(?i)^(?:de|en|por)\s+(?=\S)|\s+(?:de|en|por)$", "", o))
    p = llano(o)
    n, q = 1.0, o
    if c := _CANT.fullmatch(p):
        n, q = float(CANT.get(c["n"]) or numero(c["n"])), o[c.start("que"):c.end("que")]
    prod, docena = neg.producto(q) if q else (None, 1)
    media = llano(q).startswith("media docena")
    # «Media docena a 50 cada uno» son seis de 50. «2 docenas a 600 cada una» son dos de 600, salvo que ese sea el precio de una sola.
    if por_unidad and docena_dicha(q) and pr and (m := re.match(r"cada un[oa]|c/u|la unidad", pr["modo"] or "")) and (
            media or m[0] in ("cada uno", "la unidad") or (prod and prod["precio"] and valor * 100 < prod["precio"] * 3)):
        por_cada = 6 if media else 12
    else:
        por_cada = 1
    de_lista, promo = False, ""
    if valor is None:
        if tipo == "venta" and prod and prod["precio"]:
            valor, por_unidad, de_lista = prod["precio"] * docena / 100, True, True
            if promos.usa(prod, n * docena):
                valor, por_unidad, promo = promos.vale(prod, n * docena) / 100, False, promos.dicha(prod, neg)
        elif q and (_CANT.fullmatch(p) or prod) and len(q) < 60 and not _TIEMPO.match(p[len(p) - len(q):]) and not re.search(r"\b(?:que|porque|pero|cuando|ayudame|como)\b", p):
            if tipo == "venta" and len(cuales := neg.parecidos(q)) > 1:
                return {"que": "falta", "texto": "¿Cuál? Tenés " + ", ".join(f"«{x['nombre']}»" for x in cuales[:6]) + ". Escribilo con el nombre completo."}
            if tipo == "venta" and (cual := medidas.preguntar(q, "vendí " + corto(n) + " " + q, neg)):
                return cual
            if tipo == "venta" and (cerca := difflib.get_close_matches(neg._raiz(q), list(raices := {r: x["nombre"] for x in neg.productos() for r in (neg._raiz(x["nombre"]), neg._raiz(x["nombre"].split()[0]))}), 1, 0.75)):
                return {"que": "falta", "texto": f"No tengo «{q}» en Productos. ¿Quisiste decir «{raices[cerca[0]]}»? Escribilo de nuevo, o decime por cuánta plata."}
            return {"que": "falta", "texto": "¿Por cuánta plata? Decime, por ejemplo: " + ("«vendí 3 tortas a 450»." if tipo == "venta" else "«gasté 800 en harina».")}
        else:
            return None
    if len(q) > 120 or valor <= 0:
        return None
    if tipo == "gasto" and pr and por_unidad and pr["prep"] == "a" and not pr["modo"] and n > 1 and (b := comprado(n, q, neg)) and b[0]["precio"]:   # «5 kilos de harina a 450»: si el kilo sale 90, eso es por todo
        x, son, _, _ = b
        antes = x["precio"] * son / (x["trae"] * UNIDADES[x["unidad"]][1]) / 100
        if valor > 1.8 * antes / n and 0.5 * antes <= valor <= 1.8 * antes:
            cosa = f"{corto(n)} {q}"
            return {"que": "falta", "texto": f"¿{neg.plata(round(valor * 100))} es por todo o por cada uno?", "opciones": [{"texto": "Por todo", "frase": f"compré {cosa} por {corto(valor)}"}, {"texto": "Cada uno", "frase": f"compré {cosa} a {corto(valor)} cada uno"}]}
    if rebaja and rebaja >= round(valor * (100 - descuento) * (n * por_cada if por_unidad else 1)):
        return {"que": "falta", "texto": "El descuento es más grande que la venta. Decímelo de nuevo."}
    descuento_dicho = descuento or rebaja
    return {"que": "movimiento", "tipo": tipo, "monto": round(valor * (100 - descuento) * (n * por_cada if por_unidad else 1)) - rebaja, "descuento": descuento, "detalle": q, "cantidad": n if _CANT.fullmatch(p) else None,
            "unitario": round(valor * 100) if por_unidad and n * por_cada != 1 and docena >= 1 and not descuento_dicho else 0, "contacto": contacto, "fiado": fiado, "de_lista": de_lista, **({"promo": promo} if promo else {}),
            "producto": prod["id"] if prod and tipo == "venta" else None, "unidades": n * docena if prod and tipo == "venta" and _CANT.fullmatch(p) else 0}


# ---------------------------------------------------------------- guardar y contestar
# ---------------------------------------------------------------- lo que se le explica a la IA
_REGLAS = ("El usuario está en el modo Empresa: habla de su negocio. Usá estos datos solo si vienen al caso y no los repitas porque sí. No inventes nada del negocio: ni envíos, ni medios de pago, ni premios, ni años de trabajo. "
           "Si falta un dato (dirección, teléfono, horario), dejá un hueco entre corchetes. No le pongas precio ni costo a algo que no está en la lista, tampoco a una versión más chica, ni digas que cuesta la mitad: si te lo pregunta, decile que lo saca en «Crear → Poner un precio». "
           "Lo que le cuesta, lo que gana y lo que vende es privado: nunca lo pongas en algo que vayan a ver otros (una página, una lista de precios, un post, un mensaje). "
           "Si pregunta por un solo producto que abajo dice «le cuesta», podés hacer esa cuenta. De los que no lo dicen, no hables de margen ni asegures ganancia. "
           "Vos no podés anotar ventas, gastos ni deudas: nunca digas que lo anotaste. Si te lo pide, decile en una frase que lo escriba así: «vendí 3 tortas a 450».")
_SEGUN = (
    (re.compile(r"\b(?:pagina|web|sitio|landing|tienda)\b"),
     "La página es para los clientes: el nombre y qué hace, cada producto con su precio, y un botón para escribirle por WhatsApp a https://wa.me/[tu número]. El título grande es el nombre del negocio. Toda la página habla de vos: elegí, pedí, escribinos; nunca elige, pide ni escríbenos. Nada de dibujos hechos con rayas o cajas vacías: si no hay foto, usá color y letra grande. Sin costos, sin comparaciones y sin explicar la idea del diseño. Escribí ese enlace tal cual, con el hueco: el número lo completa el programa."),
    (re.compile(r"\b(?:mini|minis|mas chic[oa]s?|a cuanto (?:lo|la|los|las)? ?vend\w+|que precio)\b"),
     "Sobre el precio de algo nuevo o más chico: no escribas ningún número de costo ni de precio, tampoco la mitad (la caja, la luz y el trabajo no bajan a la mitad). Explicá qué tiene que sumar (ingredientes, envase, tiempo) y que el precio lo saca en «Crear → Poner un precio»."),
    (re.compile(r"\b(?:promos?|promociones|promocion|combos?|descuentos?|ofertas?|packs?|\dx\d|vender mas)\b"),
     "Promos, combos y descuentos: contá la idea, qué lleva y por qué va a gustar, usando los productos de la lista, pero sin precios, sin porcentajes, sin «más por menos» y sin decir cuánto gana, porque ahí te equivocás. "
     "Solo si propusiste una promo o un combo, cerrá la respuesta entera, una sola vez y no en cada idea, con esta línea: «Para ponerle precio y ver cuánto te queda: Crear → Armar una promo»."),
    (re.compile(r"\b(?:me dijo|me dice|me escribio|me puso|se quejo|queja|reclamo|enojad[oa]|contestarle|responderle)\b"),
     "Para contestarle a un cliente: el que decide es el usuario, no vos. No prometas devolver plata, reponer, descontar ni un plazo que no te haya dicho. Escribí dos respuestas cortas, en primera persona y sin tono de empresa grande: "
     "una por si le devuelve la plata y otra por si le ofrece otra solución."),
    (re.compile(r"\b(?:posts?|posteos?|video|reel|historias?|eslogan(?:es)?|instagram|tiktok|redes|afiche|publicar)\b"),
     "Para mostrar el negocio: que cada texto diga algo que solo pueda decir este negocio, con una situación concreta (para quién es, en qué momento, qué se nota al probarlo o usarlo), dicha como invitación o pregunta. No cuentes como cierto un cliente, un pedido o una opinión que no te dieron. Prohibido: «hecho con amor», «el sabor que conquista», «calidad artesanal», «ideal para», "
     "«perfecto para», «sorprendé», «momentos especiales», «no te lo pierdas». Palabras de Uruguay: manteca, no mantequilla; porciones, no rebanadas. En los videos, poné precio solo si te lo piden."),
)
# Los costos y las ventas son del dueño. Solo se le cuentan a la IA cuando la pregunta es de cuentas; si es algo para mostrar, nunca.
_MOSTRAR = re.compile(r"\b(?:paginas?|webs?|sitio|landing|tienda|catalogos?|listas?|menu|carta|cartas|carteles|cartel|afiches?|folletos?|volantes?|flyers?|tarjetas?|tarjetitas?|etiquetas?|notitas?|imagen|imagenes|dibuj\w+|logos?|placas?|banner"
                      r"|posts?|posteos?|publica\w+|historias?|reels?|video|videos|guion|eslogan(?:es)?|instagram|tiktok|facebook|redes|whatsapp|mensajes?|mails?|correo|presupuestos?|clientes?)\b")
_CUENTAS = re.compile(r"\b(?:costos?|cuestan?|gan[ao]r?|ganamos|ganando|ganancias?|margen(?:es)?|rinden?|rentab\w+|convienen?|deja|dejan|queda|numeros|cuentas|vend[ioe]|vendimos|vendiendo|ventas?|vender|gast\w+|plata|precios?|subir|subo|aument\w+|como (?:voy|vengo|viene|va))\b")


def _de_cuentas(texto):
    """¿Lo que pide es sacar cuentas del negocio? `texto`: los últimos pedidos, el de ahora al final, separados por el carácter nulo."""
    *antes, ahora = llano(texto).split("\0")
    if _MOSTRAR.search(ahora):
        return False
    antes = " ".join(antes)
    return bool(_CUENTAS.search(ahora) or (_CUENTAS.search(antes) and not _MOSTRAR.search(antes)))


# El WhatsApp del negocio no se le manda a la IA: ella deja un hueco y acá se completa cuando la respuesta ya está hecha.
HUECO = "[tu número]"
_ENLACE_WA = re.compile(r"((?:wa\.me/|whatsapp\.com/send/?\?phone=)\+?)(?:\[[^\]\n]{0,40}\]|%5B.{0,60}?%5D|(?:598)?(?:0{6,}|X{4,}|x{4,}))")
_HUECO_WA = re.compile(r"\[(?:tu|su|el) (?:n[uú]mero|whats ?app|tel[eé]fono|celular)[^\]\n]{0,25}\]", re.I)


def numero_wa(texto):
    """El número como lo pide wa.me (solo cifras, con país), o «» si no es un teléfono. Sin país, se toma de Uruguay: 099 123 456."""
    n = re.sub(r"\D", "", str(texto or ""))
    n = n[2:] if n.startswith("00") else n
    if re.fullmatch(r"0?9\d{7}", n):
        n = "598" + n.lstrip("0")
    return n if 10 <= len(n) <= 15 and n[0] != "0" else ""


def con_numero(texto, numero):
    n = numero_wa(numero)
    if not n or not texto:
        return texto
    return _HUECO_WA.sub(lambda m: str(numero).strip(), _ENLACE_WA.sub(lambda m: m[1].rstrip("+") + n, texto))


def sin_numero(texto, numero):
    n = numero_wa(numero)
    if not n or not texto:
        return texto
    corto = n[3:] if n.startswith("598") else n
    return re.sub(r"\+?(?:598[\s.-]*)?0?" + r"[\s.-]*".join(corto) + r"(?!\d)", HUECO, texto)


_FECHAS = re.compile(r"\bfechas?\b|\bdias? (?:especial|festivo|de la madre|del padre|del nino)|\btemporada\b|\bque (?:festejo|fiesta)s?\b")


def fechas_del_ano(hoy=None):
    """Las próximas fechas para vender, en Uruguay: [(cuál, día)]. Lo que cambia de día cada año se calcula acá, no lo adivina la IA."""
    hoy, l = hoy or date.today(), []
    for a in (hoy.year, hoy.year + 1):
        b, c = a // 100, a % 100   # domingo de Pascua (Meeus)
        h = (19 * (a % 19) + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
        k = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
        x = h + k - 7 * ((a % 19 + 11 * h + 22 * k) // 451) + 114
        pascua, mayo = date(a, x // 31, x % 31 + 1), date(a, 5, 1)
        madre = mayo + timedelta(days=(6 - mayo.weekday()) % 7 + 7)
        l += [("Año Nuevo", date(a, 1, 1)), ("Reyes", date(a, 1, 6)), ("Día de los Enamorados", date(a, 2, 14)), ("Carnaval", pascua - timedelta(days=48)), ("Día de la Mujer", date(a, 3, 8)),
              ("Pascua y Semana de Turismo", pascua), ("Día de la Madre", madre), ("Día del Abuelo", date(a, 6, 19)), ("Día del Padre, en julio, a confirmar el domingo", date(a, 7, 20)),
              ("Día del Niño, en agosto, a confirmar el domingo", date(a, 8, 20)), ("Noche de la Nostalgia", date(a, 8, 24)), ("Primavera", date(a, 9, 21)), ("Halloween", date(a, 10, 31)), ("Navidad", date(a, 12, 25))]
    return sorted((x for x in l if x[1] >= hoy), key=lambda x: x[1])


def fechas_que_vienen(hoy=None, cuantas=6):
    l = fechas_del_ano(hoy)[:cuantas]
    return [(q, f"{_MESES[d.month - 1]} de {d.year}" if "a confirmar" in q else f"{d.day} de {_MESES[d.month - 1]} de {d.year}") for q, d in l]


class Negocio:
    def __init__(self, almacen, config, eventos=None):
        self.a, self.config, self.eventos = almacen, config, eventos
        self._copia, self.error_copia, self._parar, self._precios_mem = None, "", threading.Event(), None
        self._avisados, self.ultima, self.pregunta = set(), ({}, 0), ("", 0)
        self.veces, self.vuelta, self.volviendo = 0, [], False   # lo último que se hizo escribiendo, para «deshacer» (quitar.py)
        with almacen._lock:
            almacen._db.executescript(ESQUEMA)
            if not any(c[1] == "costo" for c in almacen._db.execute("PRAGMA table_info(neg_productos)")):   # venía de la 0.7.3 o antes
                almacen._db.execute("ALTER TABLE neg_productos ADD COLUMN costo INTEGER DEFAULT 0")
            for tabla, col in (("neg_contactos", "cobrar"), ("neg_contactos", "cumple"), ("neg_contactos", "mensual"), ("neg_movimientos", "medio"), ("neg_notas", "hora"), ("neg_notas", "repite"), ("neg_productos", "receta"), ("neg_productos", "unidad"), ("neg_productos", "hasta"), ("neg_productos", "prox")):   # venía de una versión de antes
                if not any(c[1] == col for c in almacen._db.execute(f"PRAGMA table_info({tabla})")):
                    almacen._db.execute(f"ALTER TABLE {tabla} ADD COLUMN {col} TEXT DEFAULT ''")
            for col in ("promo_n", "promo_precio", "antes"):   # venía de la 0.9.37 o antes
                if not any(c[1] == col for c in almacen._db.execute("PRAGMA table_info(neg_productos)")):
                    almacen._db.execute(f"ALTER TABLE neg_productos ADD COLUMN {col} INTEGER DEFAULT 0")
            for col, clase in (("cuotas", "INTEGER DEFAULT 0"), ("van", "INTEGER DEFAULT 0"), ("desde", "TEXT DEFAULT ''")):   # venía de la 0.9.34 o antes
                if not any(c[1] == col for c in almacen._db.execute("PRAGMA table_info(neg_fijos)")):
                    almacen._db.execute(f"ALTER TABLE neg_fijos ADD COLUMN {col} {clase}")
            if not any(c[1] == "para" for c in almacen._db.execute("PRAGMA table_info(neg_notas)")):   # venía de la 0.7.7 o antes
                almacen._db.execute("ALTER TABLE neg_notas ADD COLUMN para TEXT DEFAULT ''")

    # ---- el aviso de la mañana
    def arrancar(self):
        threading.Thread(target=self._reloj, daemon=True, name="entregas").start()

    def detener(self):
        self._parar.set()
        self.pendiente()

    def _reloj(self):
        while not self._parar.wait(60):
            try:
                repetir.renovar(self)
                self.avisar_entregas()
                self.avisar_turnos()
            except Exception:   # un error puntual no puede dejar mudo el aviso de mañana
                log.exception("No pude revisar las entregas")

    def avisar_turnos(self, ahora=None):
        """Media hora antes de lo que tiene hora. Devuelve los textos."""
        ahora, salen = ahora or datetime.now(), []
        if not self.config.get("negocio").get("avisar", "9"):
            return salen
        for x in self.a._leer("SELECT * FROM neg_notas WHERE hecha=0 AND para=? AND COALESCE(hora,'')<>''", ahora.date().isoformat()):
            faltan, clave = int(x["hora"][:2]) * 60 + int(x["hora"][3:]) - ahora.hour * 60 - ahora.minute, (x["id"], x["para"], x["hora"])
            if 0 <= faltan <= 30 and clave not in self._avisados:
                self._avisados.add(clave)
                texto = f"A las {x['hora']}: {x['texto'].split(chr(10))[0][:120]}."
                salen.append(texto)
                if self.eventos:
                    self.eventos.publicar("recordatorio", {"id": f"turno-{x['id']}-{x['para']}-{x['hora']}", "texto": texto, "tipo": "recordatorio", "cuando": ahora.timestamp(), "tarde": "", "dicho": True, "solo_pc": True})
                    self.eventos.publicar("aviso", {"nivel": "alerta", "texto": "⏰ " + texto, "solo_pc": True})
        return salen

    def avisar_entregas(self, ahora=None):
        """Una vez por día, desde la hora elegida: qué hay que entregar hoy y qué quedó atrasado. Devuelve el texto, o "" si no avisó."""
        ahora, c = ahora or datetime.now(), self.config.get("negocio")
        hoy, hora = ahora.date().isoformat(), str(c.get("avisar", "9"))
        if not hora.isdigit() or ahora.hour < int(hora) or c.get("avisado") == hoy:
            return ""
        l = [x for x in self.notas() if not x["hecha"] and x["para"] and x["para"] <= hoy]
        ayer = {(ahora.date() - timedelta(days=n)).isoformat() for n in (1, 7)}   # lo que no pagó se recuerda al otro día y a la semana, no todos los días
        pagan = [x for x in self.contactos() if x["me_debe"] > 0 and x["cobrar"] and (x["cobrar"] == hoy or x["cobrar"] in ayer)]
        vencen = [f for f in self.fijos(ahora.date()) if f["vence"] and not f["pagado"] and (f["vence"] == hoy or f["vence"] in ayer)]
        cumplen, del_mes = cumples.de_hoy(self, ahora.date()), mensual.para_avisar(self, ahora.date())
        arrancan = [p for p in self.productos() if p["antes"] and (p["prox"] or "")[:10] == hoy]
        clave, fecha = fechas.para_avisar(self, ahora.date(), c.get("fecha_avisada", ""))
        if not l and not pagan and not vencen and not cumplen and not del_mes and not arrancan and not fecha and not self.a._uno("SELECT 1 AS x FROM neg_notas WHERE para<>'' LIMIT 1"):
            return ""   # nunca anotó un pedido con fecha: ni se toca la configuración
        self.config.actualizar({"negocio": {"avisado": hoy, **({"fecha_avisada": clave} if clave else {})}})
        if not l and not pagan and not vencen and not cumplen and not del_mes and not arrancan and not fecha:
            return ""
        de_hoy, tarde = [x for x in l if x["para"] == hoy], [x for x in l if x["para"] < hoy]
        corta = lambda x: (x["texto"].replace("\n• ", ", ").replace(", ", ": ", 1) if "\n• " in x["texto"] else x["texto"]).split("\n")[0][:90]
        partes = ["Para hoy: " + "; ".join(map(corta, de_hoy[:4])) + (f" y {len(de_hoy) - 4} más" if len(de_hoy) > 4 else "") + "."] if de_hoy else []
        if arrancan:
            partes.append("Hoy arranca la oferta: " + ", ".join(f"{p['nombre']} a {self.plata(p['precio'])}" for p in arrancan[:4]) + ".")
        if tarde:
            partes.append(f"Quedó atrasado: {corta(tarde[0])}." if len(tarde) == 1 else f"Hay {len(tarde)} pedidos atrasados.")
        for lista, frase in (([x for x in pagan if x["cobrar"] == hoy], "Hoy quedó en pagarte"), ([x for x in pagan if x["cobrar"] < hoy], "Todavía no te pagó")):
            if lista:
                partes.append(f"{frase if len(lista) == 1 else frase.replace('quedó', 'quedaron').replace('pagó', 'pagaron')} " + ", ".join(f"{x['nombre']} ({self.plata(x['toca'])})" for x in lista[:4]) + (f" y {len(lista) - 4} más" if len(lista) > 4 else "") + ".")
        for lista, frase in (([f for f in vencen if f["vence"] == hoy], "Hoy vence"), ([f for f in vencen if f["vence"] < hoy], "Falta pagar")):
            if lista:
                partes.append(f"{frase}: " + ", ".join(f"{f['que'].lower()} ({self.plata(f['monto'])})" for f in lista[:4]) + ".")
        partes += del_mes
        if cumplen:
            partes.append(f"Hoy {'cumple' if len(cumplen) == 1 else 'cumplen'} años " + ", ".join(c["nombre"] for c in cumplen[:4]) + (f" y {len(cumplen) - 4} más" if len(cumplen) > 4 else "") + ": tenés el saludo listo en Inicio.")
        if fecha:
            partes.append(fecha)
        texto = " ".join(partes)
        if self.eventos:
            self.eventos.publicar("recordatorio", {"id": f"entregas-{hoy}", "texto": texto, "tipo": "recordatorio", "cuando": ahora.timestamp(), "tarde": "", "dicho": True, "solo_pc": True})
            self.eventos.publicar("aviso", {"nivel": "alerta", "texto": "⏰ " + texto, "solo_pc": True})
        return texto

    @property
    def activo(self):
        return self.config.get("negocio").get("modo") == "empresa"

    @property
    def moneda(self):
        m = self.config.get("negocio").get("moneda")
        return m if m in MONEDAS else "$"

    def plata(self, c):
        return plata(c, self.moneda)

    def _cambio(self):
        self.veces += 1
        if self.eventos:
            self.eventos.publicar("negocio", {})
            if not self._copia:   # una sola copia por tanda de cambios
                self._copia = threading.Timer(60, self.copiar)
                self._copia.daemon = True
                self._copia.start()

    # ---- copias de seguridad
    @staticmethod
    def carpeta():
        from . import taller
        return taller.carpeta_base() / "Copias"

    def copiar(self):
        """Una copia por día en Documentos\\Timai\\Copias, con lo último. Quedan las 30 más nuevas. Devuelve la ruta, o "" si no se pudo."""
        t, self._copia = self._copia, None
        if t:
            t.cancel()
        try:
            c = self.carpeta()
            c.mkdir(parents=True, exist_ok=True)
            destino = c / f"Negocio {date.today().isoformat()}.json"
            self._escribir_copia(destino)
            for vieja in sorted(p for p in c.iterdir() if COPIA.fullmatch(p.name))[:-GUARDAR_COPIAS]:
                vieja.unlink()
            self.error_copia = ""
            return str(destino)
        except OSError as e:
            log.warning("No pude guardar la copia del negocio: %s", e)
            self.error_copia = f"Windows no me dejó guardar la copia: {e.strerror or e}"
            return ""

    def _escribir_copia(self, destino):
        with self.a._lock:
            datos = {t: self.a._leer(f"SELECT {', '.join(cols)} FROM {t} ORDER BY id") for t, cols in TABLAS.items()}
        cfg = self.config.get("negocio")
        tmp = destino.with_suffix(".tmp")   # si se corta la luz en el medio, la copia anterior sigue entera
        tmp.write_text(json.dumps({"timai": "negocio", "version": 1, "negocio": {k: cfg.get(k, "") for k in ("nombre", "rubro", "moneda", "whatsapp", "meta")}, "datos": datos}, ensure_ascii=False), encoding="utf-8")
        tmp.replace(destino)

    def pendiente(self):
        """Al cerrar Timai: si quedó algo sin copiar, se copia ahora."""
        if self._copia:
            self.copiar()

    def copias(self):
        try:
            l = sorted((p for p in self.carpeta().iterdir() if COPIA.fullmatch(p.name)), reverse=True)
        except OSError:
            l = []
        return {"carpeta": str(self.carpeta()), "copias": [p.stem[8:] for p in l], "error": self.error_copia}

    def recuperar(self, texto):
        """Cambia todo lo del negocio por lo de la copia. Antes guarda lo que había, al lado de las copias. O entra entera o no cambia nada."""
        mala = ErrorNegocio("Ese archivo no es una copia del negocio de Timai, o está dañado. No cambié nada.")
        try:
            d = json.loads(texto)
            if d["timai"] != "negocio" or d["version"] != 1:
                raise mala
            filas = {t: [tuple(None if f.get(c) is None else clase(f[c]) for c, clase in cols.items()) for f in (d["datos"].get(t, []) if t in ("neg_fijos", "neg_insumos", "neg_arqueos", "neg_cuotas", "neg_traidos") else d["datos"][t])] for t, cols in TABLAS.items()}   # las copias viejas no traen los gastos fijos ni las recetas
            hay = {int(x["id"]) for x in d["datos"].get("neg_insumos", [])}
            for x in d["datos"].get("neg_insumos", []):
                if not str(x["nombre"]).strip() or not 0 <= int(x["precio"] or 0) <= TOPE or not 0 < float(x["trae"]) < 1e9 or x["unidad"] not in UNIDADES:
                    raise mala
            for x in d["datos"]["neg_productos"]:
                if x.get("unidad") and x["unidad"] not in medidas.NOMBRES:
                    raise mala
                if x.get("promo_n") and not (2 <= int(x["promo_n"]) <= 99 and 0 < int(x["promo_precio"]) <= TOPE):
                    raise mala
                if x.get("antes"):   # en oferta: a qué precio vuelve y cuándo
                    if not 0 < int(x["antes"]) <= TOPE:
                        raise mala
                    date.fromisoformat(x["hasta"])
                if x.get("prox"):
                    d1, h1, v1 = x["prox"].split("/")
                    if date.fromisoformat(d1) > date.fromisoformat(h1) or not 0 < int(v1) <= TOPE:
                        raise mala
                if x.get("receta"):
                    r = json.loads(x["receta"])
                    if not float(r["salen"]) > 0 or any(i not in hay or not float(c) > 0 or u not in UNIDADES for i, c, u in r["partes"]) or any(not 0 <= float(r[k]) < TOPE for k in ("horas", "hora", "otros")):
                        raise mala
            for m in d["datos"]["neg_movimientos"]:
                if m["tipo"] not in TIPOS or not 0 < int(m["monto"]) <= TOPE:
                    raise mala
                date.fromisoformat(m["fecha"])
            for m in d["datos"]["neg_notas"]:
                if m.get("para"):
                    date.fromisoformat(m["para"])
                if m.get("hora") and not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", str(m["hora"])) or m.get("repite") and not repetir.vale(m["repite"]):
                    raise mala
            for m in d["datos"].get("neg_fijos", []):
                if not str(m["que"]).strip() or not 0 < int(m["monto"]) <= TOPE or not 0 <= int(m["dia"] or 0) <= 31 or not 0 <= int(m.get("van") or 0) <= int(m.get("cuotas") or 0) <= 99:
                    raise mala
                if m.get("desde"):
                    date.fromisoformat(m["desde"])
            for m in d["datos"].get("neg_cuotas", []):
                if not 2 <= int(m["n"]) <= 99 or m["cada"] not in CADA:
                    raise mala
                date.fromisoformat(m["primera"])
            for m in d["datos"].get("neg_arqueos", []):
                if not 0 <= int(m["monto"]) <= TOPE or not 0 < float(m["creado"]) < 1e11:
                    raise mala
            for m in d["datos"]["neg_contactos"]:
                if m.get("cobrar"):
                    date.fromisoformat(m["cobrar"])
                if m.get("cumple") and not cumples.vale(str(m["cumple"])) or m.get("mensual") and not mensual.vale(m["mensual"]):
                    raise mala
            nuevo = {k: str(d["negocio"].get(k) or "")[:160] for k in ("nombre", "rubro", "moneda", "whatsapp") if k != "whatsapp" or d["negocio"].get(k)}   # las copias viejas no lo traen
            if (meta := d["negocio"].get("meta")) and isinstance(meta, int) and not isinstance(meta, bool) and 0 < meta <= TOPE:
                nuevo["meta"] = meta
        except (ValueError, KeyError, TypeError, AttributeError, OverflowError):
            raise mala
        with self.a._lock:
            if any(self.a._uno(f"SELECT 1 AS x FROM {t} LIMIT 1") for t in TABLAS):
                c = self.carpeta()
                c.mkdir(parents=True, exist_ok=True)
                self._escribir_copia(c / f"Antes de recuperar {time.strftime('%Y-%m-%d %H%M%S')}.json")
            try:
                with self.a._db:
                    for t, cols in TABLAS.items():
                        self.a._db.execute(f"DELETE FROM {t}")
                        self.a._db.executemany(f"INSERT INTO {t}({', '.join(cols)}) VALUES({', '.join('?' * len(cols))})", filas[t])
            except (self.a._db.Error, OverflowError):
                raise mala
        self.config.actualizar({"negocio": nuevo})
        self._cambio()
        return sum(len(f) for f in filas.values())

    # ---- personas
    def contactos(self):
        return self._con_cuotas(self.a._leer("""SELECT c.*, COALESCE(m.me_debe,0) AS me_debe, COALESCE(m.le_debo,0) AS le_debo, m.ultima
            FROM neg_contactos c LEFT JOIN (SELECT contacto_id,
                SUM(CASE WHEN tipo IN ('venta','retiro') AND fiado=1 THEN monto WHEN tipo='cobro' OR (tipo='devolucion' AND fiado=1) THEN -monto ELSE 0 END) AS me_debe,
                SUM(CASE WHEN tipo IN ('gasto','aporte') AND fiado=1 THEN monto WHEN tipo='pago' THEN -monto ELSE 0 END) AS le_debo,
                MAX(fecha) AS ultima FROM neg_movimientos WHERE contacto_id IS NOT NULL GROUP BY contacto_id) m ON m.contacto_id=c.id
            ORDER BY limpio(c.nombre)"""))

    def _con_cuotas(self, l):
        """Suma a cada persona las cuotas que le faltan. No se guarda cuáles pagó: sale de lo que debe, así borrar o corregir una cuenta no descuadra nada."""
        planes = {}
        for q in self.a._leer("SELECT q.*, m.contacto_id AS c, m.monto FROM neg_cuotas q JOIN neg_movimientos m ON m.id=q.movimiento_id WHERE m.tipo='venta' AND m.fiado=1"):
            planes.setdefault(q["c"], {})[q["movimiento_id"]] = q
        hoy = date.today().isoformat()
        for c in l:
            c["cobrar_dicho"], c["cuotas"], c["toca"] = c["cobrar"], [], max(c["me_debe"], 0)
            if c["id"] not in planes or c["me_debe"] <= 0:
                continue
            faltan = []
            def paga(v):   # siempre primero la más vieja
                while v > 0 and faltan:
                    usa = min(v, faltan[0]["monto"])
                    faltan[0]["monto"] -= usa
                    v -= usa
                    if not faltan[0]["monto"]:
                        faltan.pop(0)
            for m in self.a._leer("SELECT id, tipo, monto, fiado FROM neg_movimientos WHERE contacto_id=? ORDER BY id", c["id"]):
                if q := planes[c["id"]].get(m["id"]):
                    una = m["monto"] // q["n"] // 100 * 100 or m["monto"] // q["n"]
                    faltan += [{"n": k + 1, "de": q["n"], "fecha": _pasos(date.fromisoformat(q["primera"]), q["cada"], k).isoformat(), "monto": una if k < q["n"] - 1 else m["monto"] - una * (q["n"] - 1)} for k in range(q["n"])]
                    faltan.sort(key=lambda x: x["fecha"])
                elif m["tipo"] == "cobro" or m["tipo"] == "devolucion" and m["fiado"]:
                    paga(m["monto"])
            paga(sum(x["monto"] for x in faltan) - c["me_debe"])
            c["cuotas"] = faltan
            if faltan and not c["cobrar"]:
                c["cobrar"] = max((x["fecha"] for x in faltan if x["fecha"] <= hoy), default=faltan[0]["fecha"])
                c["toca"] = sum(x["monto"] for x in faltan if x["fecha"] <= c["cobrar"])
        return l

    def contacto(self, nombre):
        """El que se llama así. «María» encuentra a «María Pérez» solo si no hay otra María."""
        b, todos = llano(_nombre(nombre)), self.contactos()
        if not b:
            return None
        if iguales := [c for c in todos if llano(c["nombre"]) == b]:
            return iguales[0]
        parecidos = [c for c in todos if llano(c["nombre"]).startswith(b + " ")]
        return parecidos[0] if len(parecidos) == 1 else None

    def _persona(self, nombre):
        c = self.contacto(nombre)
        return c["id"] if c else self.a._hacer("INSERT INTO neg_contactos(nombre, creado) VALUES(?,?)", _nombre(nombre), time.time())

    def poner_cobrar(self, id, dia=""):
        """El día que quedó en pagar. Vacío, se saca."""
        self.a._hacer("UPDATE neg_contactos SET cobrar=? WHERE id=?", una_fecha(dia) if dia else "", int(id))
        self._cambio()

    def guardar_contacto(self, id=None, nombre="", telefono="", nota="", cobrar=None, cumple=None):
        nombre = _limpiar(str(nombre))[:60]
        if not nombre:
            raise ErrorNegocio("Falta el nombre.")
        if any(llano(c["nombre"]) == llano(nombre) and c["id"] != id for c in self.contactos()):
            raise ErrorNegocio(f"Ya tenés a «{nombre}» en la lista.")
        cumple = None if cumple is None else cumples.leer(cumple)
        tel, nota = re.sub(r"[^\d+ ()-]", "", str(telefono))[:30], str(nota).strip()[:500]
        if id:
            self.a._hacer("UPDATE neg_contactos SET nombre=?, telefono=?, nota=? WHERE id=?", nombre, tel, nota, int(id))
            if cobrar is not None:
                self.poner_cobrar(id, cobrar)
        else:
            id = self.a._hacer("INSERT INTO neg_contactos(nombre, telefono, nota, creado) VALUES(?,?,?,?)", nombre, tel, nota, time.time())
        if cumple is not None:
            self.a._hacer("UPDATE neg_contactos SET cumple=? WHERE id=?", cumple, int(id))
        self._cambio()

    def borrar_contacto(self, id):
        c = next((c for c in self.contactos() if c["id"] == int(id)), None)
        if c and (c["me_debe"] or c["le_debo"]):
            raise ErrorNegocio(f"Con {c['nombre']} hay una cuenta sin cerrar. Primero anotá el pago.")
        self.a._hacer("UPDATE neg_movimientos SET contacto_id=NULL WHERE contacto_id=?", int(id))
        self.a._hacer("DELETE FROM neg_contactos WHERE id=?", int(id))
        self._cambio()

    # ---- productos
    def productos(self):
        ofertas.al_dia(self)
        return self.a._leer("SELECT * FROM neg_productos ORDER BY limpio(nombre)")

    @staticmethod
    def _raiz(t):
        """«Tortas» y «torta» son lo mismo."""
        return " ".join(re.sub(r"(?<=[aeiou])s$|(?<=[lrnd])es$", "", w) for w in llano(t).split() if w not in ("de", "la", "el", "los", "las", "del"))

    def producto(self, texto):
        """(producto, cuántas unidades vale cada una). «Docenas de empanadas» son 12 empanadas."""
        t, por = llano(_limpiar(texto)), 1
        if m := re.match(r"(media )?docenas? de ", t):
            if x := next((p for p in self.productos() if self._raiz(p["nombre"]) == self._raiz("docena de " + t[m.end():])), None):   # la vende por docena: «Docena de empanadas»
                return x, .5 if m[1] else 1
            t, por = t[m.end():], 6 if m[1] else 12
        r, todos = self._raiz(t), self.productos()
        if igual := next((p for p in todos if r and self._raiz(p["nombre"]) == r), None):
            return igual, por
        if (x := medidas.de_que(t)) and (p := self.producto(x[2])[0]) and p["unidad"] == x[0]:   # «250 gramos de queso», si el queso se vende por kilo
            return p, x[1]
        if (sin := _VARIANTE.sub("", t)) != t and sin.strip() and (x := self.producto(sin))[0]:   # «remera talle M negra» es la remera, si no hay una cargada así
            return x[0], por * x[1]
        l = self.parecidos(t, todos)   # «torta» es «Torta de chocolate» si no hay otra torta
        return (l[0] if len(l) == 1 else None), por

    def parecidos(self, texto, todos=None):
        r = self._raiz(_limpiar(texto))
        return [p for p in (self.productos() if todos is None else todos) if r and self._raiz(p["nombre"]).startswith(r + " ")]

    def guardar_producto(self, id=None, nombre="", precio=0, stock=None, minimo=None, costo=None, unidad=None, promo=None):
        nombre = _limpiar(str(nombre))[:80]
        if not nombre:
            raise ErrorNegocio("Falta el nombre del producto.")
        if any(self._raiz(p["nombre"]) == self._raiz(nombre) and p["id"] != id for p in self.productos()):
            raise ErrorNegocio(f"Ya tenés «{nombre}» en la lista.")

        def cuantos(v):
            return None if v is None or str(v).strip() == "" else numero(v)
        fila = (nombre, a_centesimos(precio) if str(precio or "").strip() not in ("", "0") else 0, cuantos(stock), cuantos(minimo))
        trato = None if promo is None else promos.leer(promo, fila[1])
        costo = None if costo is None else a_centesimos(costo) if str(costo).strip() not in ("", "0") else 0
        if id and (ya := self.a._uno("SELECT receta FROM neg_productos WHERE id=?", int(id))) and ya["receta"]:   # el costo sale de la receta
            costo = None
        if id:
            if (x := self.a._uno("SELECT precio FROM neg_productos WHERE id=?", int(id))) and x["precio"] != fila[1]:   # le puso otro precio: ese queda
                ofertas.cortar(self, id)
            self.a._hacer("UPDATE neg_productos SET nombre=?, precio=?, stock=?, minimo=?, costo=COALESCE(?, costo) WHERE id=?", *fila, costo, int(id))
        else:
            id = self.a._hacer("INSERT INTO neg_productos(nombre, precio, stock, minimo, costo, creado) VALUES(?,?,?,?,?,?)", *fila, costo or 0, time.time())
        if unidad is not None:
            self.a._hacer("UPDATE neg_productos SET unidad=? WHERE id=?", unidad if unidad in medidas.NOMBRES else "", int(id))
        if trato is not None:
            self.a._hacer("UPDATE neg_productos SET promo_n=?, promo_precio=? WHERE id=?", *trato, int(id))
        promos.al_cambiar_precio(self, int(id))
        self._cambio()

    # ---- qué lleva cada producto
    def insumos(self):
        return self.a._leer("SELECT * FROM neg_insumos ORDER BY limpio(nombre)")

    def insumo(self, nombre):
        r = self._raiz(_limpiar(nombre))
        return next((x for x in self.insumos() if r and self._raiz(x["nombre"]) == r), None)

    @staticmethod
    def _parte(x, cuanto, unidad):
        """Lo que vale esa cantidad de ese insumo, en centésimos (con decimales)."""
        return x["precio"] * cuanto * UNIDADES[unidad][1] / (x["trae"] * UNIDADES[x["unidad"]][1])

    def _recalcular(self):
        """Vuelve a sacar el costo de todo lo que tiene receta. Devuelve, en frases, lo que cambió."""
        xs, cambios = {x["id"]: x for x in self.insumos()}, []
        for p in self.productos():
            if not p["receta"]:
                continue
            r = json.loads(p["receta"])
            costo = round((sum(self._parte(xs[i], c, u) for i, c, u in r["partes"]) + r["horas"] * r["hora"] + r["otros"]) / r["salen"])
            if costo != p["costo"]:
                self.a._hacer("UPDATE neg_productos SET costo=? WHERE id=?", costo, p["id"])
                cambios.append(f"{p['nombre']}: te cuesta {self.plata(costo)}" + (f", antes {self.plata(p['costo'])}" if p["costo"] else "") + ("" if not p["precio"] else f". Te deja {self.plata(p['precio'] - costo)}" if p["precio"] > costo else f". Ojo: lo vendés a {self.plata(p['precio'])} y perdés plata" if p["precio"] < costo else ". No te deja nada") + ".")
        return cambios

    @staticmethod
    def _cuanto(v):
        """Una cantidad: «0,500» es medio, no quinientos."""
        t = str(v if v is not None else "").strip()
        return float(t.replace(",", ".")) if re.fullmatch(r"0[.,]\d+", t) else float(v) if isinstance(v, (int, float)) else numero(t) if t else 0.0

    def _de_insumo(self, nombre, precio, trae, unidad):
        nombre, trae = _limpiar(str(nombre or ""))[:60], self._cuanto(trae)
        if not nombre:
            raise ErrorNegocio("Falta el nombre de lo que lleva.")
        if unidad not in UNIDADES or not 0 < trae < 1e9:
            raise ErrorNegocio(f"¿Cuánto trae lo que comprás de «{nombre}»?")
        return nombre[:1].upper() + nombre[1:], a_centesimos(precio) if str(precio or "").strip() not in ("", "0", "0.0") else 0, trae, unidad

    def _chocan(self, id, unidad):
        """Un insumo que se usa en gramos no puede pasar a litros."""
        return any(i == id and UNIDADES[u][0] != UNIDADES[unidad][0] for p in self.productos() if p["receta"] for i, _, u in json.loads(p["receta"])["partes"])

    def guardar_insumo(self, id=None, nombre="", precio="", trae=1, unidad="u", recalcular=True):
        nombre, precio, trae, unidad = self._de_insumo(nombre, precio, trae, unidad)
        with self.a._lock:
            ya = self.insumo(nombre)
            if ya and ya["id"] != id:
                raise ErrorNegocio(f"Ya tenés «{ya['nombre']}» en la lista.")
            if id and self._chocan(int(id), unidad):
                raise ErrorNegocio(f"«{nombre}» ya se usa con otra medida en una receta.")
            if id:
                self.a._hacer("UPDATE neg_insumos SET nombre=?, precio=?, trae=?, unidad=? WHERE id=?", nombre, precio, trae, unidad, int(id))
            else:
                self.a._hacer("INSERT INTO neg_insumos(nombre, precio, trae, unidad, creado) VALUES(?,?,?,?,?)", nombre, precio, trae, unidad, time.time())
            cambios = self._recalcular() if recalcular else []
        self._cambio()
        return {"cambios": cambios}

    def guardar_insumos(self, lista):
        """Varios de una vez: los productos se recalculan al final, una sola vez."""
        with self.a._lock:
            try:
                for x in lista:
                    self.guardar_insumo(**{k: x[k] for k in ("id", "nombre", "precio", "trae", "unidad")}, recalcular=False)
            finally:
                cambios = self._recalcular()
        self._cambio()
        return {"cambios": cambios}

    def borrar_insumo(self, id):
        usan = [p["nombre"] for p in self.productos() if p["receta"] and any(i == int(id) for i, _, _ in json.loads(p["receta"])["partes"])]
        if usan:
            raise ErrorNegocio(f"Lo lleva «{usan[0]}»{f' y {len(usan) - 1} más' if len(usan) > 1 else ''}. Sacalo primero de ahí.")
        self.a._hacer("DELETE FROM neg_insumos WHERE id=?", int(id))
        self._cambio()

    def guardar_receta(self, producto, partes=(), salen=1, horas=0, hora=0, otros=0, precio=None):
        """partes: [{nombre, usa, unidad, precio, trae, unidad_trae}]. Todo o nada. Sin partes ni gastos, el producto deja de tener receta."""
        p = next((p for p in self.productos() if p["id"] == int(producto)), None)
        if not p:
            raise ErrorNegocio("Ese producto ya no está.")
        num = self._cuanto
        plata = lambda v: a_centesimos(v) if str(v or "").strip() not in ("", "0") else 0
        salen, horas, hora, otros, listas, vistos = num(salen), num(horas), plata(hora), plata(otros), [], set()
        if not 0 < salen < 1e6:
            raise ErrorNegocio("¿Cuántas salen con eso?")
        if not 0 <= horas < 1e4 or len(partes) > 60:
            raise ErrorNegocio("Fijate las horas: ese número no puede ser.")
        for x in partes:
            nombre, cuesta, trae, u_trae = self._de_insumo(x.get("nombre"), x.get("precio"), x.get("trae"), x.get("unidad_trae"))
            usa, unidad, raiz = num(x.get("usa")), x.get("unidad"), self._raiz(nombre)
            if unidad not in UNIDADES or not 0 < usa < 1e9:
                raise ErrorNegocio(f"¿Cuánto usás de «{nombre}»?")
            if UNIDADES[unidad][0] != UNIDADES[u_trae][0]:
                raise ErrorNegocio(f"«{nombre}»: usás una medida y comprás en otra que no se puede comparar.")
            if raiz in vistos:
                raise ErrorNegocio(f"«{nombre}» está dos veces.")
            vistos.add(raiz)
            listas.append((nombre, cuesta, trae, u_trae, usa, unidad))
        with self.a._lock:
            for nombre, _, _, u_trae, _, _ in listas:
                ya = self.insumo(nombre)
                if ya and any(q["id"] != p["id"] and q["receta"] and any(i == ya["id"] and UNIDADES[u][0] != UNIDADES[u_trae][0] for i, _, u in json.loads(q["receta"])["partes"]) for q in self.productos()):
                    raise ErrorNegocio(f"«{nombre}» ya se usa con otra medida en otro producto.")
            ids = []
            for nombre, cuesta, trae, u_trae, usa, unidad in listas:
                if ya := self.insumo(nombre):
                    self.a._hacer("UPDATE neg_insumos SET precio=?, trae=?, unidad=? WHERE id=?", cuesta, trae, u_trae, ya["id"])
                    ids.append([ya["id"], usa, unidad])
                else:
                    ids.append([self.a._hacer("INSERT INTO neg_insumos(nombre, precio, trae, unidad, creado) VALUES(?,?,?,?,?)", nombre, cuesta, trae, u_trae, time.time()), usa, unidad])
            receta = json.dumps({"salen": salen, "horas": horas, "hora": hora, "otros": otros, "partes": ids}) if ids or otros or horas * hora else ""
            self.a._hacer("UPDATE neg_productos SET receta=? WHERE id=?", receta, p["id"])
            if precio is not None and (nuevo := plata(precio)):
                ofertas.cortar(self, p["id"])
                self.a._hacer("UPDATE neg_productos SET precio=? WHERE id=?", nuevo, p["id"])
            cambios = self._recalcular()
        self._cambio()
        return {"cambios": cambios}

    def borrar_producto(self, id):
        self.a._hacer("UPDATE neg_movimientos SET producto_id=NULL, unidades=0 WHERE producto_id=?", int(id))
        self.a._hacer("DELETE FROM neg_productos WHERE id=?", int(id))
        self._cambio()

    def _mover_stock(self, producto, unidades):
        if producto and unidades:
            self.a._hacer("UPDATE neg_productos SET stock=ROUND(stock+?,3) WHERE id=? AND stock IS NOT NULL", unidades, producto)

    # ---- movimientos
    def movimientos(self, desde="", hasta="9999", contacto=None, limite=None):
        limite = limite or (10 ** 6 if desde or contacto else 2000)   # para sumar un año entero hacen falta todas
        return self.a._leer("""SELECT m.*, c.nombre AS contacto FROM neg_movimientos m LEFT JOIN neg_contactos c ON c.id=m.contacto_id
            WHERE m.fecha>=? AND m.fecha<=? AND (? IS NULL OR m.contacto_id=?) ORDER BY m.fecha DESC, m.id DESC LIMIT ?""", desde, hasta, contacto, contacto, limite)

    def anotar(self, tipo, monto, detalle="", cantidad=None, contacto="", fiado=0, fecha="", producto=None, unidades=0, medio=""):
        """Guarda un movimiento con el monto en centésimos. Devuelve su id."""
        if tipo not in TIPOS:
            raise ErrorNegocio("No sé qué clase de cuenta es.")
        if not 0 < int(monto) <= TOPE:
            raise ErrorNegocio("El monto tiene que ser mayor que cero.")
        contacto, fiado = str(contacto or "").strip(), int(bool(fiado) and tipo not in ("cobro", "pago"))
        if (fiado or tipo in ("cobro", "pago")) and not contacto:
            raise ErrorNegocio("¿De quién es la cuenta? Falta el nombre.")
        fecha = una_fecha(fecha)
        with self.a._lock:
            quien = self._persona(contacto) if contacto else None
            if fiado and tipo in ("venta", "retiro"):   # estaba al día: lo que prometió por la deuda anterior ya no corre
                if not any(c["id"] == quien and c["me_debe"] > 0 for c in self.contactos()):
                    self.a._hacer("UPDATE neg_contactos SET cobrar='' WHERE id=?", quien)
            mid = self.a._hacer("INSERT INTO neg_movimientos(tipo, monto, que, cantidad, unidades, contacto_id, producto_id, fiado, fecha, creado, medio) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                                tipo, int(monto), str(detalle or "").strip()[:120], cantidad, unidades or 0, quien, producto, fiado, fecha, time.time(), medio if medio in MEDIOS and not fiado else "")
            self._mover_stock(producto, -(unidades or 0))
        self._cambio()
        return mid

    def anotar_ficha(self, tipo="", monto="", detalle="", contacto="", fiado=0, fecha="", medio=""):
        """Lo que se carga en el formulario. «3 tortas» en el detalle también descuenta de lo que queda."""
        detalle, n, prod, unidades = self._de_ficha(tipo, detalle)
        return self.anotar(tipo, a_centesimos(monto), detalle, n, contacto, fiado, fecha, prod, unidades, medio)

    def _de_ficha(self, tipo, detalle):
        """«3 tortas» → ("tortas", 3, el producto, las unidades que se descuentan)."""
        detalle, n, prod, por = _limpiar(str(detalle or "")), None, None, 1
        if c := _CANT.fullmatch(llano(detalle)):
            n, detalle = float(CANT.get(c["n"]) or numero(c["n"])), detalle[c.start("que"):]
        if tipo in ("venta", "devolucion") and detalle:
            prod, por = self.producto(detalle)
        return detalle, n, prod["id"] if prod else None, (n or 1) * por * (-1 if tipo == "devolucion" else 1) if prod else 0

    def borrar(self, id):
        with self.a._lock:   # leer adentro: con dos toques seguidos, la cantidad volvía dos veces
            m = self.a._uno("SELECT * FROM neg_movimientos WHERE id=?", int(id))
            if not m:
                raise ErrorNegocio("Eso ya no está.")
            self.a._hacer("DELETE FROM neg_movimientos WHERE id=?", m["id"])
            self.a._hacer("DELETE FROM neg_cuotas WHERE movimiento_id=?", m["id"])
            self._mover_stock(m["producto_id"], m["unidades"])
        self._cambio()
        return m

    def cambiar(self, id, monto, detalle="", fecha="", contacto="", fiado=0, medio=None):
        with self.a._lock:
            m = self.a._uno("SELECT * FROM neg_movimientos WHERE id=?", int(id))
            if not m:
                raise ErrorNegocio("Eso ya no está.")
            contacto, fiado = str(contacto or "").strip(), int(bool(fiado) and m["tipo"] in ("venta", "gasto"))
            if m["tipo"] in ("retiro", "aporte") or m["tipo"] == "devolucion" and contacto:   # un préstamo sigue siéndolo; lo descontado de lo que debía, también
                fiado = m["fiado"]
            if (fiado or m["tipo"] in ("cobro", "pago")) and not contacto:
                raise ErrorNegocio("¿De quién es la cuenta? Falta el nombre.")
            monto, fecha, detalle = a_centesimos(monto), una_fecha(fecha or m["fecha"]), _limpiar(str(detalle or ""))
            que, n, prod, unidades = m["que"], m["cantidad"], m["producto_id"], m["unidades"]
            if detalle != _limpiar(f"{corto(n)} {que}" if n else que):   # cambió lo que se vendió: vuelve lo de antes y se descuenta lo nuevo
                que, n, prod, unidades = self._de_ficha(m["tipo"], detalle)
                self._mover_stock(m["producto_id"], m["unidades"])
                self._mover_stock(prod, -unidades)
            self.a._hacer("UPDATE neg_movimientos SET monto=?, que=?, cantidad=?, producto_id=?, unidades=?, fecha=?, contacto_id=?, fiado=?, medio=? WHERE id=?", monto, que[:120], n, prod, unidades,
                          fecha, self._persona(contacto) if contacto else None, fiado, "" if fiado else m["medio"] if medio is None else medio if medio in MEDIOS else "", m["id"])
        self._cambio()

    # ---- notas
    def notas(self):
        """Primero lo que falta hacer, y de eso lo que vence antes."""
        return self.a._leer("SELECT * FROM neg_notas ORDER BY hecha, CASE WHEN hecha=1 OR COALESCE(para,'')='' THEN '9999' ELSE para END, CASE WHEN COALESCE(hora,'')='' THEN '99' ELSE hora END, id DESC LIMIT 500")

    def guardar_nota(self, texto="", id=None, hecha=None, para=None, hora=None):
        """«para» es el día de entrega. Si no viene, se busca en lo escrito: «2 tortas para el sábado»."""
        texto = str(texto or "").strip()[:2000]
        para = para_cuando(texto) if para is None else una_fecha(para) if para else ""
        if para == "" and hora is None and una_hora(texto) and not re.search(r"\n", texto):   # con hora: «clase el lunes a las 8», «llamar a Pedro a las 5»
            para = para_cuando("turno " + texto) or (_cuando_turno(llano(texto))[0] if _ESPERA.search(llano(texto)) else "")
        hora = "" if not para else una_hora(texto) if hora is None else hora if re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", str(hora)) else ""
        if id and hecha is not None:
            self.a._hacer("UPDATE neg_notas SET hecha=? WHERE id=?", int(bool(hecha)), int(id))
            repetir.renovar(self) if hecha else repetir.desmarcar(self, id)
        elif not texto:
            raise ErrorNegocio("La anotación está vacía.")
        elif id:
            if re.match(r"Pedido[^\n]*\n• ", texto) and (r := _renglones(texto)) and (suma := sum(v or 0 for _, _, v in r[0])):   # si cambió un renglón, el total lo sigue
                texto = re.sub(r"(?m)^Total: .*$", lambda _: f"Total: {self.plata(suma)}", texto, count=1)
            self.a._hacer("UPDATE neg_notas SET texto=?, para=?, hora=? WHERE id=?", texto, para, hora, int(id))
        else:
            id = self.a._hacer("INSERT INTO neg_notas(texto, creado, para, hora) VALUES(?,?,?,?)", texto, time.time(), para, hora)
        self._cambio()
        return id

    def no_repetir(self, id):
        repetir.basta(self, id)

    def borrar_nota(self, id):
        self.a._hacer("DELETE FROM neg_notas WHERE id=?", int(id))
        self._cambio()

    # ---- cuentas
    # ---- la plata que hay en la caja
    def efectivo(self):
        """Lo que tendría que haber: el último conteo más lo que se movió en efectivo desde ahí. None si nunca contó."""
        q = self.a._uno("SELECT * FROM neg_arqueos ORDER BY creado DESC, id DESC LIMIT 1")
        if not q:
            return None
        dia = date.fromtimestamp(q["creado"]).isoformat()
        # Lo que se anota después pero es de un día anterior ya estaba (o ya faltaba) cuando contó.
        f = self.a._uno("""SELECT COALESCE(SUM(CASE WHEN tipo IN ('venta','cobro','aporte') THEN monto END),0) AS entro, COALESCE(SUM(CASE WHEN tipo IN ('gasto','pago','retiro','devolucion') THEN monto END),0) AS salio,
            COALESCE(SUM(COALESCE(medio,'')='' AND tipo IN ('venta','cobro','gasto','pago')),0) AS sin FROM neg_movimientos
            WHERE creado>? AND fecha>=? AND fecha<=? AND COALESCE(medio,'') IN ('','efectivo') AND NOT (fiado=1 AND tipo IN ('venta','gasto','devolucion'))""", q["creado"], dia, date.today().isoformat())
        return {"hay": q["monto"] + f["entro"] - f["salio"], "contado": q["monto"], "dia": dia, "entro": f["entro"], "salio": f["salio"], "sin": f["sin"]}

    def contar_caja(self, monto, ajustar=False):
        monto = int(monto)
        if not 0 <= monto <= TOPE:
            raise ErrorNegocio("Ese monto no me cierra. Revisalo.")
        S = self.plata
        with self.a._lock:
            antes = self.efectivo()
            self.a._hacer("INSERT INTO neg_arqueos(monto, debia, creado) VALUES(?,?,?)", monto, antes["hay"] if antes else None, time.time())
        self._cambio()
        if not antes:
            return {"texto": f"Anotado: hay {S(monto)} en la caja. Desde acá te llevo la cuenta con lo que anotes en efectivo.", "falta": 0}
        falta = antes["hay"] - monto
        if not falta:
            return {"texto": f"Anotado: hay {S(monto)} en la caja. Da justo.", "falta": 0}
        t = f"Anotado: hay {S(monto)} en la caja. Tenía que haber {S(antes['hay'])}: {'faltan' if falta > 0 else 'sobran'} {S(abs(falta))}."
        if ajustar:
            return {"texto": f"{t} {self.ajustar_caja()}", "falta": falta}
        return {"texto": t, "falta": falta, "opciones": [{"texto": f"Anotar {S(abs(falta))} como {'gasto' if falta > 0 else 'venta'}", "frase": "ajustar la caja"}]}

    def ajustar_caja(self):
        """La diferencia del último conteo queda como gasto o como venta. Lleva la hora de antes del conteo, así no se descuenta dos veces."""
        with self.a._lock:
            q = self.a._uno("SELECT * FROM neg_arqueos ORDER BY creado DESC, id DESC LIMIT 1")
            falta = q["debia"] - q["monto"] if q and q["debia"] is not None else 0
            if not falta:
                return "No hay ninguna diferencia para anotar."
            mid = self.anotar("gasto" if falta > 0 else "venta", abs(falta), "faltante de caja" if falta > 0 else "sobrante de caja", medio="efectivo")
            self.a._hacer("UPDATE neg_movimientos SET creado=? WHERE id=?", q["creado"] - 0.001, mid)
            self.a._hacer("UPDATE neg_arqueos SET debia=monto WHERE id=?", q["id"])
        self._cambio()
        return f"La diferencia quedó como {'gasto' if falta > 0 else 'venta'}."

    def totales(self, desde, hasta):
        f = self.a._uno("""SELECT COALESCE(SUM(CASE tipo WHEN 'venta' THEN monto WHEN 'devolucion' THEN -monto END),0) AS ventas, COALESCE(SUM(CASE WHEN tipo='gasto' THEN monto END),0) AS gastos,
            COALESCE(SUM(CASE WHEN (tipo='venta' AND fiado=0) OR tipo IN ('cobro','aporte') THEN monto END),0) AS entro,
            COALESCE(SUM(CASE WHEN (tipo IN ('gasto','devolucion') AND fiado=0) OR tipo IN ('pago','retiro') THEN monto END),0) AS salio,
            COALESCE(SUM(CASE WHEN fiado=1 OR que IN ('Al banco','Del banco') THEN 0 WHEN tipo='retiro' THEN monto WHEN tipo='aporte' THEN -monto END),0) AS retiros, COUNT(*) AS cuantos
            FROM neg_movimientos WHERE fecha>=? AND fecha<=?""", desde, hasta)
        return {**f, "queda": f["ventas"] - f["gastos"]}

    @staticmethod
    def periodo(cual, hoy=None):
        h = hoy or date.today()
        primero = h.replace(day=1)
        if cual == "hoy":
            return h, h, "Hoy"
        if cual == "ayer":
            return h - timedelta(days=1), h - timedelta(days=1), "Ayer"
        if cual == "semana_pasada":
            return h - timedelta(days=h.weekday() + 7), h - timedelta(days=h.weekday() + 1), "La semana pasada"
        if cual.startswith("entre"):
            d, f = map(date.fromisoformat, cual[5:].split("_"))
            return d, f, f"Del {d.day}/{d.month} al {f.day}/{f.month}"
        if cual.startswith("dia"):
            d = date.fromisoformat(cual[3:])
            return d, d, f"El {_DIAS_LARGOS[d.weekday()]} {d.day}/{d.month}"
        if cual == "semana":
            return h - timedelta(days=h.weekday()), h, "Esta semana"
        if m := re.fullmatch(r"mes(\d+)", cual):   # un mes por su nombre: el último que hubo
            n = int(m[1])
            d = date(h.year - (n > h.month), n, 1)
            return d, (d + timedelta(days=31)).replace(day=1) - timedelta(days=1), f"En {_MESES[n - 1]}{'' if d.year == h.year else f' de {d.year}'}"
        if cual == "pasado":
            fin = primero - timedelta(days=1)
            return fin.replace(day=1), fin, "El mes pasado"
        if cual == "ano":
            return h.replace(month=1, day=1), h, "Este año"
        return primero, h, "Este mes"

    @property
    def meta(self):
        m = self.config.get("negocio").get("meta")
        return m if isinstance(m, int) and not isinstance(m, bool) and 0 < m <= TOPE else 0

    @property
    def _precios_antes(self):
        """Los precios de antes de cambiarlos todos. Van guardados: una liquidación dura días y la app se cierra."""
        if self._precios_mem:
            return self._precios_mem
        try:
            return {int(i): tuple(v) for i, v in json.loads(self.config.datos["negocio"]["precios_antes"]).items()}
        except (ValueError, KeyError, TypeError, AttributeError):
            return None

    @_precios_antes.setter
    def _precios_antes(self, v):
        self._precios_mem = v or None
        self.config.actualizar({"negocio": {"precios_antes": json.dumps(v) if v else ""}})

    def presupuesto_hecho(self, para, items):
        """El que se copió o se imprimió, con los últimos cambios: queda esperando que lo acepten."""
        trabajos.guardar(self, para, items)
        return {"ok": True}

    def poner_meta(self, monto):
        """La meta de ventas de cada mes, escrita como un precio. Vacía o cero, se saca."""
        v = a_centesimos(monto) if str(monto or "").strip() else 0
        if not 0 <= v <= TOPE:
            raise ErrorNegocio("Esa meta no parece un monto.")
        self.config.actualizar({"negocio": {"meta": v}})
        self._cambio()
        return {"texto": f"Listo: tu meta es vender {self.plata(v)} por mes." if v else "Saqué la meta.", "meta": v}

    def analisis(self, mes="", hoy=None):
        """Lo que dicen los números del mes, en frases y sin IA. Solo se dice lo que tiene datos atrás."""
        hoy, S = hoy or date.today(), self.plata
        d = date(int(mes[:4]), int(mes[5:]), 1) if mes else hoy.replace(day=1)
        fin = (d + timedelta(days=31)).replace(day=1) - timedelta(days=1)
        corre = d <= hoy <= fin
        h, nombre = hoy if corre else fin, _MESES[d.month - 1]
        ventas, r = self.totales(d.isoformat(), h.isoformat())["ventas"], []
        antes = d - timedelta(days=1)
        tope = antes if not corre or h == fin else antes.replace(day=min(h.day, antes.day))
        previo = self.totales(antes.replace(day=1).isoformat(), tope.isoformat())["ventas"]
        if previo > 0 and ventas > 0:
            dif, cual = round((ventas - previo) * 100 / previo), _MESES[antes.month - 1]
            igual = f"en {cual}" + (" a esta altura" if tope != antes else "")
            r.append(["grafico", f"Vendiste casi lo mismo que {igual}." if abs(dif) < 3 else f"Vendiste más del doble que {igual}." if dif > 100 else f"Vendiste {abs(dif)}% {'más' if dif > 0 else 'menos'} que {igual}."])
        if corre and 7 <= h.day <= fin.day - 2 and ventas > 0:
            r.append(["reloj", f"Si seguís a este ritmo, cerrás {nombre} cerca de {S(round(ventas / h.day * fin.day / 10000) * 10000)}."])
        # El mejor día de la semana: en promedio y con ocho semanas, para que un solo pedido grande no engañe
        dias = {date.fromisoformat(f["fecha"]): f["v"] for f in self.a._leer(f"SELECT fecha, SUM({NETO}) AS v FROM neg_movimientos WHERE tipo IN ('venta','devolucion') AND fecha>=? AND fecha<=? GROUP BY fecha", (h - timedelta(days=55)).isoformat(), h.isoformat())}
        if len(dias) >= 8 and (h - min(dias)).days >= 20:
            todos = [min(dias) + timedelta(days=n) for n in range((h - min(dias)).days + 1)]
            prom = sorted(((sum(max(dias.get(x, 0), 0) for x in todos if x.weekday() == k) / len([1 for x in todos if x.weekday() == k]), len([1 for x in dias if x.weekday() == k]), k) for k in range(7)), reverse=True)
            if prom[0][1] >= 3 and prom[0][0] > prom[1][0] * 1.1:
                r.append(["estrella", f"Tu mejor día es el {_DIAS_LARGOS[prom[0][2]]}: vendés {S(round(prom[0][0] / 100) * 100)} en promedio."])
        ps = self.a._leer(f"""SELECT p.nombre, p.costo, SUM({NETO}) AS v, SUM(m.unidades) AS n FROM neg_movimientos m JOIN neg_productos p ON p.id=m.producto_id
            WHERE m.tipo IN ('venta','devolucion') AND m.fecha>=? AND m.fecha<=? GROUP BY p.id HAVING v>0 ORDER BY v DESC""", d.isoformat(), h.isoformat())
        if len(ps) > 1:
            deja = sorted((x for x in ps if x["costo"]), key=lambda x: x["v"] - x["costo"] * (x["n"] or 0), reverse=True)
            g = deja[0]["v"] - deja[0]["costo"] * (deja[0]["n"] or 0) if deja else 0
            if g > 0 and len(deja) == len(ps):
                r.append(["capas", f"Lo que más te dejó: {deja[0]['nombre']}, {S(g)} después del costo." if deja[0]["nombre"] == ps[0]["nombre"] else f"Lo que más vendiste fue {ps[0]['nombre']}, pero lo que más te dejó fue {deja[0]['nombre']}: {S(g)}."])
            else:
                r.append(["capas", f"Lo que más vendiste: {ps[0]['nombre']}, {S(ps[0]['v'])}." + ("" if deja and len(deja) == len(ps) else " Cargá lo que te cuesta cada producto y te digo cuál te deja más.")])
        medios = [x for x in self._por_medio(d.isoformat(), h.isoformat()) if x["medio"]]
        if len(medios) > 1:
            r.append(["tabla", "Te entró " + ", ".join(f"{S(x['v'])} {MEDIOS[x['medio']]}" for x in medios) + "."])
        gasto = self.a._leer("SELECT que, SUM(monto) AS v, COUNT(*) AS n FROM neg_movimientos WHERE tipo='gasto' AND que<>'' AND fecha>=? AND fecha<=? GROUP BY limpio(que) ORDER BY v DESC LIMIT 2", d.isoformat(), h.isoformat())
        if len(gasto) > 1:
            r.append(["menos", f"En lo que más gastaste: {gasto[0]['que']}, {S(gasto[0]['v'])}."])
        meta = None
        if self.meta and (corre or ventas):
            falta, quedan = self.meta - ventas, (fin - h).days + 1
            meta = {"meta": self.meta, "va": ventas, "texto": ("¡Llegaste a la meta!" + (f" La pasaste por {S(-falta)}." if falta < 0 else "") if falta <= 0 else
                    f"Te faltan {S(falta)}" + (f": son {S(-(-falta // quedan // 100) * 100)} por día hasta fin de mes." if quedan > 1 else " y es el último día del mes.") if corre else f"Faltaron {S(falta)} para la meta.")}
        # Compró por lo menos dos días distintos y hace de uno a seis meses que no vuelve
        return {"dice": r, "meta": meta, "quietos": self.quietos(hoy, 2, 183, 4) if corre else []}

    def quietos(self, hoy=None, veces=1, hasta=730, limite=40):
        """Los que hace un mes o más que no compran, con lo que más llevaban. Primero el más reciente: es el más fácil de traer."""
        hoy, debe = hoy or date.today(), {c["id"]: c["me_debe"] for c in self.contactos()}
        l = self.a._leer("""SELECT c.id, c.nombre, c.telefono, MAX(m.fecha) AS ultima FROM neg_movimientos m JOIN neg_contactos c ON c.id=m.contacto_id WHERE m.tipo='venta'
            GROUP BY c.id HAVING COUNT(DISTINCT m.fecha)>=? AND ultima<=? AND ultima>=? ORDER BY ultima DESC LIMIT ?""", veces, (hoy - timedelta(days=30)).isoformat(), (hoy - timedelta(days=hasta)).isoformat(), limite)
        for q in l:
            q.update(dias=(hoy - date.fromisoformat(q["ultima"])).days, me_debe=debe.get(q["id"], 0), que=next((n for n, _ in self.suele(q["id"])), ""))
        return l

    def suele(self, contacto):
        """[(qué, en cuántos días)], de lo que más lleva a lo que menos."""
        suma, nombres = {}, {p["id"]: p["nombre"] for p in self.productos()}
        for m in self.a._leer("SELECT producto_id, que, fecha FROM neg_movimientos WHERE tipo='venta' AND contacto_id=? ORDER BY fecha DESC, id DESC", contacto):
            if nom := nombres.get(m["producto_id"]) or m["que"]:
                suma.setdefault(self._raiz(nom), [nom, set()])[1].add(m["fecha"])
        return [(n, len(v)) for n, v in sorted(suma.values(), key=lambda x: -len(x[1]))]

    def poner_cuotas(self, id, n, cada="mes", desde="", ya=False):
        """El plan de una venta que quedó debiendo. Devuelve los cobros que anotó: la primera, si ya la pagó."""
        n = int(n)
        if not 2 <= n <= 99 or cada not in CADA:
            raise ErrorNegocio("Las cuotas van de 2 a 99.")
        m = self.a._uno("SELECT m.*, c.nombre FROM neg_movimientos m JOIN neg_contactos c ON c.id=m.contacto_id WHERE m.id=? AND m.tipo='venta' AND m.fiado=1", int(id))
        if not m:
            raise ErrorNegocio("Para ponerla en cuotas tiene que ser una venta que te deben.")
        dia = date.fromisoformat(m["fecha"])
        primera = una_fecha(desde) if desde else (dia if ya else _pasos(dia, cada, 1)).isoformat()
        with self.a._lock:
            self.a._hacer("DELETE FROM neg_cuotas WHERE movimiento_id=?", m["id"])
            self.a._hacer("INSERT INTO neg_cuotas(movimiento_id, n, cada, primera) VALUES(?,?,?,?)", m["id"], n, cada, primera)
            self.a._hacer("UPDATE neg_contactos SET cobrar='' WHERE id=?", m["contacto_id"])
        self._cambio()
        if not ya:
            return []
        suya = next((k["monto"] for k in self.contacto(m["nombre"])["cuotas"] if k["fecha"] == primera and k["de"] == n), 0)
        return [(self.anotar("cobro", suya, "", None, m["nombre"], 0, m["fecha"]), suya)] if suya else []

    def _por_medio(self, desde, hasta):
        return self.a._leer("""SELECT COALESCE(medio,'') AS medio, SUM(monto) AS v FROM neg_movimientos WHERE ((tipo='venta' AND fiado=0) OR tipo='cobro') AND fecha>=? AND fecha<=?
            GROUP BY COALESCE(medio,'') ORDER BY v DESC""", desde, hasta)

    def foto(self, mes=""):
        """Todo lo que muestra la ventana, de una vez."""
        hoy = date.today()
        mes = mes if re.fullmatch(r"\d{4}-(?:0[1-9]|1[0-2])", mes or "") else hoy.isoformat()[:7]
        repetir.renovar(self, hoy)
        cs = self.contactos()
        dias = {f["fecha"]: max(f["v"], 0) for f in self.a._leer(f"SELECT fecha, SUM({NETO}) AS v FROM neg_movimientos WHERE tipo IN ('venta','devolucion') AND fecha>=? GROUP BY fecha", (hoy - timedelta(days=13)).isoformat())}
        return {"config": {**self.config.get("negocio"), "moneda": self.moneda}, "mes": mes, "ano": anual.de_la_imagen(self, hoy), "analisis": self.analisis(mes), "hoy": hoy.isoformat(), "fechas": [(q.split(" y ")[0], f.isoformat()) for q, f in fechas_del_ano(hoy)[:6] if "a confirmar" not in q and "Mujer" not in q], "total_hoy": self.totales(hoy.isoformat(), hoy.isoformat()),
                "total_mes": self.totales(f"{mes}-01", f"{mes}-31"), "movimientos": self.movimientos(f"{mes}-01", f"{mes}-31"), "contactos": cs, "mensuales": mensual.para_ver(self), "productos": self.productos(), "insumos": self.insumos(), "notas": self.notas(), "fijos": self.fijos(hoy), "efectivo": self.efectivo(),
                "me_deben": sum(max(c["me_debe"], 0) for c in cs), "senas": sum(max(-c["me_debe"], 0) for c in cs), "debo": sum(max(c["le_debo"], 0) for c in cs), "hay_algo": bool(self.a._uno("SELECT 1 AS x WHERE EXISTS(SELECT 1 FROM neg_movimientos) OR EXISTS(SELECT 1 FROM neg_notas) OR EXISTS(SELECT 1 FROM neg_fijos)")),
                "dias": [[d.isoformat(), dias.get(d.isoformat(), 0)] for d in (hoy - timedelta(days=n) for n in range(13, -1, -1))]}

    def planilla(self):
        """Todos los movimientos en CSV, como lo abre un Excel en español."""
        def seguro(t):   # que Excel no tome un texto como fórmula
            return "'" + t if t[:1] in "=+-@\t\r" and t else t
        s = io.StringIO()
        w = csv.writer(s, delimiter=";", lineterminator="\r\n")
        w.writerow(["Fecha", "Tipo", "Detalle", "Cantidad", "Persona", "Fiado", "Cómo se pagó", f"Monto ({self.moneda})"])
        for m in reversed(self.movimientos(limite=1_000_000)):
            w.writerow([m["fecha"], "Devolución" if m["tipo"] == "devolucion" else "Préstamo que di" if m["tipo"] == "retiro" and m["fiado"] else "Préstamo que me dieron" if m["tipo"] == "aporte" and m["fiado"] else m["tipo"].capitalize(), seguro(m["que"] or ""), corto(m["cantidad"]), seguro(m["contacto"] or ""), "Sí" if m["fiado"] else "", (m["medio"] or "").capitalize(), f"{m['monto'] / 100:.2f}".replace(".", ",")])
        return "\ufeff" + s.getvalue()

    def para_ia(self, texto=""):
        """Lo que se le cuenta a la IA para que las ideas sean de este negocio. Nunca van nombres ni teléfonos de clientes.
        «texto» es lo último que pidió: según eso van unas reglas u otras, porque todas juntas se mezclaban."""
        n = self.config.get("negocio")
        d, h, _ = self.periodo("mes")
        t, privado = self.totales(d.isoformat(), h.isoformat()), _de_cuentas(texto)
        ps = self.productos()[:40]
        mas = self.a._leer(f"SELECT que, SUM({NETO}) AS v FROM neg_movimientos WHERE tipo IN ('venta','devolucion') AND que<>'' AND contacto_id IS NULL AND fecha>=? GROUP BY limpio(que) ORDER BY v DESC LIMIT 5", (date.today() - timedelta(days=60)).isoformat())
        r = [_REGLAS] + [regla for patron, regla in _SEGUN if patron.search(llano(texto))]
        if _FECHAS.search(llano(texto)):
            r.append("Fechas que vienen en Uruguay, desde hoy. Usá solo estas, en este orden: " + "; ".join(f"{q} ({c})" for q, c in fechas_que_vienen()) + ".")
        if n.get("nombre"):
            r.append(f"Negocio: {n['nombre']}.")
        if re.search(r"\b(?:pagina|web|sitio|landing|tienda)\b", llano(texto)):
            r.append("El número ya está cargado: no digas que falta." if numero_wa(n.get("whatsapp")) else "Después de la página, decile en una línea que ponga su WhatsApp en «Mi negocio → Datos del negocio», así el botón sale con su número.")
        if n.get("rubro"):
            r.append(f"Qué hace: {n['rubro']}.")
        if ps:
            r.append("Productos: " + "; ".join(f"{p['nombre']}{' ' + self.plata(p['precio']) + medidas.por_cual(p) + (', en promo ' + promos.dicha(p, self) if promos.tiene(p) else '') if p['precio'] else ''}{' (le cuesta ' + self.plata(p['costo']) + ')' if p['costo'] and privado else ''}" for p in ps) + ".")
        if t["cuantos"] and privado:
            r.append(f"Este mes: vendió {self.plata(t['ventas'])}, gastó {self.plata(t['gastos'])}.")
        if mas:
            r.append("Lo que más vendió en 60 días: " + ", ".join(f"{m['que']} ({self.plata(m['v'])})" if privado else m["que"] for m in mas) + ".")
        return "\n".join(r)[:4000]

    def _deja(self, p):
        """Cuánto queda de cada venta de este producto, en una frase."""
        S, g = self.plata, p["precio"] - (p["costo"] or 0)
        if not p["costo"]:
            return f"No sé cuánto te cuesta «{p['nombre']}». Decime, por ejemplo: «{p['nombre'].lower()} me cuesta 200»."
        if not p["precio"]:
            return f"Falta el precio de «{p['nombre']}» para saber cuánto te deja."
        if g <= 0:
            return f"Ojo: lo vendés a {S(p['precio'])}, " + ("así que no te deja nada." if g == 0 else f"así que perdés {S(-g)} en cada venta.")
        return f"Lo vendés a {S(p['precio'])}, así que cada venta te deja {S(g)}, el {round(g * 100 / p['precio'])}% del precio."

    # ---- hablado o escrito
    def hacer(self, pedido):
        """Cumple lo que devolvió entender(). Contesta un texto y, si guardó algo, el id para deshacerlo."""
        if pedido["que"] in SIGUEN:
            self.ultima = (pedido, time.time())
        que, S = pedido["que"], self.plata
        if que == "falta":
            return {"texto": pedido["texto"], "falta": True, **({"opciones": pedido["opciones"]} if pedido.get("opciones") else {})}
        de = lambda: next(c for c in self.contactos() if c["id"] == pedido["contacto"])
        if que == "oferta":
            return ofertas.hacer(self, pedido)
        if que == "cambio":
            return ventas.hacer(self, pedido)
        if que in ("ano", "ano_total", "mejor_cliente"):
            return anual.hacer(self, pedido)
        if que == "compra_devuelta":
            return vueltas.hacer(self, pedido)
        if que == "hice_y_vendi":
            self.hacer(pedido["hice"])
            venta = self.hacer(pedido["vendi"])
            quedan = next(x["stock"] for x in self.productos() if x["id"] == pedido["hice"]["producto"])
            return {**venta, "texto": f"{venta['texto']} Sumé las {corto(pedido['hice']['stock'])} que hiciste y te quedan {corto(quedan)}."}
        if que == "pedido":
            return pedidos.hacer(self, pedido)
        if que == "aprender":
            return {"texto": sabe.aprender(self, pedido["contacto"], pedido["dato"])}
        if que == "cliente_nuevo":
            self.guardar_contacto(None, pedido["nombre"], pedido["telefono"])
            return {"texto": f"Agregué a {pedido['nombre']} a Clientes{', con su teléfono' if pedido['telefono'] else ''}."}
        if que == "unidad":
            return medidas.guardar(self, pedido)
        if que == "senas":
            return senas.hacer(self, pedido)
        if que in dichos.QUE:
            return dichos.hacer(self, pedido)
        if que in ("poner_promo", "promos"):
            return promos.hacer(self, pedido)
        if que == "repartido":
            return repartidos.hacer(self, pedido)
        if que == "cumple":
            return cumples.anotar(self, pedido)
        if que == "mensual":
            return mensual.hacer(self, pedido)
        if que == "repetir":
            return repetir.hacer(self, pedido)
        if que == "mensaje":
            return avisale.hacer(self, pedido)
        if que == "conversa":
            return conversa.hacer(self, pedido)
        if que == "ver_meta":
            return {"texto": x["texto"] if (x := self.analisis()["meta"]) else "Todavía no pusiste una meta. Decime, por ejemplo: «mi meta es vender 50000 por mes»."}
        if que == "promesa":
            c = de()
            if c["me_debe"] <= 0:
                return {"texto": f"{c['nombre']} no te debe nada. Si le fiaste algo, decime: «le vendí 2 tortas a {c['nombre']} por 900, me paga el viernes».", "falta": True}
            self.poner_cobrar(c["id"], pedido["dia"])
            return {"texto": f"Anotado: {c['nombre']} te paga {S(c['me_debe'])} {dia_dicho(pedido['dia'])}. " + ("Lo ves en Clientes." if pedido["dia"] == date.today().isoformat() else "Ese día te aviso." if self.config.get("negocio").get("avisar", "9") else "Lo ves en Clientes.")}
        if que == "por_medio":
            d, h, titulo = self.periodo(pedido["periodo"])
            x = {f["medio"]: f["v"] for f in self._por_medio(d.isoformat(), h.isoformat())}
            return {"texto": f"{titulo} te entró {S(x.get(pedido['medio'], 0))} {MEDIOS[pedido['medio']]}." + (f" Hay {S(x[''])} sin anotar cómo te pagaron." if x.get("") else "")}
        if que == "mejores":
            l = self.a._leer(f"SELECT c.nombre, SUM({NETO}) AS v, COUNT(DISTINCT fecha) AS n FROM neg_movimientos m JOIN neg_contactos c ON c.id=m.contacto_id WHERE tipo IN ('venta','devolucion') GROUP BY c.id HAVING v>0 ORDER BY v DESC LIMIT 5")
            return {"texto": "Los que más te compraron:\n" + "\n".join(f"• {x['nombre']}: {S(x['v'])}" + (f", en {x['n']} días" if x["n"] > 1 else "") for x in l) if l else "Todavía no anotaste a quién le vendés. Decime, por ejemplo: «le vendí 2 tortas a Ana»."}
        if que == "compras":
            c, l = de(), [m for m in self.movimientos(contacto=pedido["contacto"]) if m["tipo"] in ("venta", "devolucion")]
            if not l:
                return {"texto": f"{c['nombre']} todavía no te compró nada."}
            return {"texto": f"{c['nombre']} te compró {S(sum(m['monto'] * (1 if m['tipo'] == 'venta' else -1) for m in l))}:\n" + "\n".join(f"• {int(m['fecha'][8:])}/{int(m['fecha'][5:7])}: {'devolvió ' if m['tipo'] == 'devolucion' else ''}{' '.join(t for t in (corto(m['cantidad']) if m['cantidad'] else '', m['que'] or ('' if m['cantidad'] else 'sin detalle')) if t)}, {S(m['monto'])}" for m in l[:8]) + (f"\nY {len(l) - 8} más, en Clientes." if len(l) > 8 else "")}
        if que == "telefono":
            c = de()
            if pedido.get("poner"):
                self.guardar_contacto(c["id"], c["nombre"], pedido["poner"], c["nota"] or "")
                return {"texto": f"Anotado: el teléfono de {c['nombre']} es {pedido['poner']}."}
            return {"texto": f"El teléfono de {c['nombre']} es {c['telefono']}." if c["telefono"] else f"No tengo el teléfono de {c['nombre']}. Decime, por ejemplo: «el teléfono de {c['nombre']} es 099 123 456»."}
        if que == "precio":
            p = next(p for p in self.productos() if p["id"] == pedido["producto"])
            return {"texto": f"«{p['nombre']}» vale {S(p['precio'])}{medidas.por_cual(p)}." + (f" En promo, {t}." if (t := promos.dicha(p, self)) else "")}
        if que == "gane_con":
            p = next(p for p in self.productos() if p["id"] == pedido["producto"])
            d, h, titulo = self.periodo(pedido["periodo"])
            f = self.a._uno(f"SELECT COALESCE(SUM({NETO}),0) AS v, COALESCE(SUM(unidades),0) AS n FROM neg_movimientos WHERE producto_id=? AND tipo IN ('venta','devolucion') AND fecha>=? AND fecha<=?", p["id"], d.isoformat(), h.isoformat())
            if not f["v"]:
                return {"texto": f"{titulo} no vendiste «{p['nombre']}»."}
            if not p["costo"]:
                return {"texto": f"{titulo} vendiste {S(f['v'])} de «{p['nombre']}». " + self._deja(p)}
            g = f["v"] - round(p["costo"] * f["n"])
            return {"texto": f"{titulo} «{p['nombre']}» te {'dejó' if g >= 0 else 'hizo perder'} {S(abs(g))}: vendiste {S(f['v'])} y hacerlo costó {S(f['v'] - g)}."}
        if que == "meta":
            return self.poner_meta(pedido["monto"])
        if que == "vengo":
            t, x = self.hacer({"que": "resumen", "periodo": "mes"})["texto"], self.analisis()
            return {"texto": " ".join([t, *([x["meta"]["texto"]] if x["meta"] else []), *(f for _, f in x["dice"][:4])])}
        if que == "resumen":
            d, h, titulo = self.periodo(pedido["periodo"])
            t = self.totales(d.isoformat(), h.isoformat())
            return {"texto": f"{titulo} vendiste {S(t['ventas'])} y gastaste {S(t['gastos'])}. " + (f"Te quedan {S(t['queda'])}." if t["queda"] >= 0 else f"Vas {S(-t['queda'])} abajo.")
                    if t["cuantos"] else f"{titulo} {'todavía ' if h == date.today() else ''}no hay nada anotado."}
        if que == "sumar":
            d, h, titulo = self.periodo(pedido["periodo"]) if pedido["periodo"] else (date.min, date.max, "En total")
            busca = set(self._raiz(pedido["cosa"]).split())
            nombres = {p["id"]: p["nombre"] for p in self.productos()}
            l = [m for m in self.movimientos(d.isoformat(), h.isoformat(), pedido["contacto"], 1_000_000) if (m["tipo"] == pedido["tipo"] or (m["tipo"], pedido["tipo"]) == ("devolucion", "venta")) and busca <= set(self._raiz(f"{m['que'] or ''} {nombres.get(m['producto_id'], '')}").split())]
            verbo, quien = ("vendiste", "gastaste")[pedido["tipo"] == "gasto"], next((f" a {c['nombre']}" for c in self.contactos() if c["id"] == pedido["contacto"]), "")
            cosa = f" {'en' if pedido['tipo'] == 'gasto' else 'de'} {pedido['cosa']}" if busca else ""
            if not l and " y " in pedido["cosa"]:   # «¿cuánto vendí de tortas y alfajores?»: cada cosa por separado
                return {"texto": " ".join(self.hacer({**pedido, "cosa": x.strip()})["texto"] for x in pedido["cosa"].split(" y ")[:4] if x.strip())}
            if not l:
                return {"texto": f"{titulo} no hay nada anotado{cosa}{quien}."}
            signo = lambda m: -1 if m["tipo"] == "devolucion" else 1
            n = sum((m["cantidad"] or 1) * signo(m) for m in l) if busca and pedido["tipo"] == "venta" and not any("docena" in llano(m["que"] or "") for m in l) else 0
            if pedido["cosa"] == "horas" and n > 0:
                return {"texto": f"{titulo} hiciste {corto(n)} {'hora' if n == 1 else 'horas'}{quien.replace(' a ', ' para ', 1)}: {S(sum(m['monto'] * signo(m) for m in l))}."}
            return {"texto": f"{titulo} {verbo} {S(sum(m['monto'] * signo(m) for m in l))}{cosa}{quien}" + (f" ({corto(n)} en total)" if n else "") + (f", en {len(l)} veces." if len(l) > 1 else ".")}
        if que == "mas_vendido":
            suma, nombres = {}, {p["id"]: p["nombre"] for p in self.productos()}
            d, h, titulo = self.periodo(pedido["periodo"]) if pedido.get("periodo") else (date.today() - timedelta(days=60), date.max, "")
            for m in self.movimientos(d.isoformat(), h.isoformat(), limite=1_000_000):
                if m["tipo"] in ("venta", "devolucion") and (nom := nombres.get(m["producto_id"]) or m["que"]):
                    k = self._raiz(nom)
                    suma[k] = (suma.get(k, (nom, 0))[0], suma.get(k, (nom, 0))[1] + (m["monto"] if m["tipo"] == "venta" else -m["monto"]))
            l = sorted((x for x in suma.values() if x[1] > 0), key=lambda x: -x[1])[:5]
            return {"texto": (f"Lo que más vendiste ({titulo[:1].lower() + titulo[1:]}):\n" if titulo else "Lo que más vendiste en 60 días:\n") + "\n".join(f"• {n[:1].upper() + n[1:]}: {S(v)}" for n, v in l) if l else f"{titulo} no hay ventas anotadas con el nombre de lo que vendiste." if titulo else "Todavía no hay ventas con el nombre de lo que vendiste."}
        if que == "fijo":
            estaba = self.fijo(pedido["nombre"])
            fid = self.guardar_fijo(**{k: pedido[k] for k in ("monto", "dia", "cuotas", "van", "desde") if k in pedido}, que=pedido["nombre"])
            f = next(f for f in self.fijos() if f["id"] == fid)
            if f["cuotas"] and "cuotas" in pedido:
                nombre, cada = f["que"][:1].lower() + f["que"][1:], f"{f['cuotas']} cuotas de {S(f['monto'])}"
                r = {} if estaba else {"fijo": fid}
                if pedido["ya"]:
                    r["ids"] = [self.anotar("gasto", f["monto"], nombre, **{k: pedido[k] for k in ("medio", "fecha") if pedido.get(k)})]
                    return {"texto": f"Anotado: pagaste la primera de {cada}. Te aviso el {f['dia']} de cada mes; cuando pagues escribí «pagué la {nombre}».", **r}
                return {"texto": f"Anotado: {nombre}, {cada}" + (f". {cuotas.van(f)[:1].upper() + cuotas.van(f)[1:]}" if pedido["van"] else f". La primera, el {int(f['desde'][8:])}/{int(f['desde'][5:7])}") + f". Cuando pagues escribí «pagué la {nombre}».", **r}
            return {"texto": f"Gasto fijo: {f['que']}, {S(f['monto'])} por mes{f', el {f_dia}' if (f_dia := f['dia']) else ''}. Todavía no lo sumé como pago: cuando lo pagues escribí «pagué {f['que'][:1].lower() + f['que'][1:]}».", **({} if estaba else {"fijo": fid})}   # si ya estaba, deshacer lo borraría
        if que == "fijos":
            l = self.fijos()
            if not l:
                return {"texto": "No tenés gastos fijos anotados. Decime, por ejemplo: «el alquiler son 12000 por mes, el 10»."}
            faltan = [f for f in l if not f["pagado"] and not f["espera"]]
            return {"texto": f"Tenés {S(sum(f['monto'] for f in l))} de gastos fijos por mes.\n" + "\n".join(f"• {f['que']}: {S(f['monto'])}" + (f", {cuotas.van(f)} cuotas" if f["cuotas"] else "") + (", pago." if f["pagado"] else f", empieza el {int(f['desde'][8:])}/{int(f['desde'][5:7])}." if f["espera"] else f", vence el {f['dia']}." if f["dia"] else ".") for f in l[:20]) + (f"\nEste mes te falta pagar {S(sum(f['monto'] for f in faltan))}." if faltan else "\nEste mes no te queda nada por pagar." if any(f["espera"] for f in l) else "\nEste mes ya pagaste todo.")}
        if que == "trabajo":
            return trabajos.hacer(self, pedido)
        if que == "presupuesto":
            trabajos.guardar(self, pedido["para"], pedido["items"])
            sin = [x["que"] for x in pedido["items"] if not x["precio"]]
            return {"texto": f"Abrí el presupuesto{' para ' + pedido['para'] if pedido['para'] else ''}. " + (f"Falta el precio de {', '.join(sin)}." if sin else "Miralo antes de mandarlo." if pedido["items"] else "Poné qué lleva y se suma solo."), "presupuesto": {"para": pedido["para"], "items": pedido["items"]}}
        if que == "sacar_producto":
            p = next(p for p in self.productos() if p["id"] == pedido["producto"])
            return {"texto": f"¿Saco «{p['nombre']}» de Productos? Lo que ya vendiste queda anotado.", "sacar": p["id"], "falta": True}
        if que == "producto_nuevo":
            self.guardar_producto(nombre=pedido["nombre"][:1].upper() + pedido["nombre"][1:], precio=pedido["precio"] / 100)
            return {"texto": f"Listo, sumé «{pedido['nombre'][:1].upper() + pedido['nombre'][1:]}» a Productos, a {S(pedido['precio'])}."}
        if que == "turno":
            mid = self.guardar_nota(pedido["texto"], para=pedido["dia"], hora=pedido["hora"])
            return {"texto": f"Anotado: {pedido['texto']}, {dia_dicho(pedido['dia'])}{f' a las ' + pedido['hora'] if pedido['hora'] else ''}." + (" Te aviso media hora antes." if pedido["hora"] and self.config.get("negocio").get("avisar", "9") else "") + self._choca(mid), "nota": mid}
        if que == "mover_turno":
            l = self._turnos_de(pedido["de"])
            if pedido.get("del"):
                l = [x for x in l if x["para"][5:] == pedido["del"]]
            if len(l) > 1 and all(x["para"] for x in l):
                corta = lambda x: f"{int(x['para'][8:])}/{int(x['para'][5:7])}"
                a = (f" al {dia_dicho(pedido['dia']).split(' ')[-1] if '/' in dia_dicho(pedido['dia']) else dia_dicho(pedido['dia'])}" if pedido["dia"] else "") + (f" a las {pedido['hora']}" if pedido["hora"] else "")
                return {"texto": f"{pedido['de']} tiene {len(l)} turnos. ¿Cuál cambio?", "falta": True, "opciones": [{"texto": f"El {dia_dicho(x['para']).removeprefix('el ')}", "frase": f"pasá el turno de {pedido['de']} del {corta(x)}{a}"} for x in l[:4]]}
            if len(l) != 1:
                return {"texto": f"No encontré un turno de {pedido['de']}." if not l else f"{pedido['de']} tiene {len(l)} turnos. Cambiá el que va en Anotaciones.", "falta": True}
            dia, hora = pedido["dia"] or l[0]["para"], pedido["hora"] or l[0]["hora"] or ""
            self.guardar_nota(l[0]["texto"], l[0]["id"], para=dia, hora=hora)
            return {"texto": f"Listo: {l[0]['texto']}, ahora es {dia_dicho(dia)}{' a las ' + hora if hora else ''}." + self._choca(l[0]["id"])}
        if que == "agenda":
            hoy, per = date.today(), re.sub(r"^(?:en |este )", "", pedido["per"])
            if pedido.get("de"):
                l = self._turnos_de(pedido["de"], todo=True)
                return {"texto": "\n".join(f"{x['texto']}: {dia_dicho(x['para']) if x['para'] else 'sin día puesto'}{' a las ' + x['hora'] if x['hora'] else ''}." for x in l[:5])} if l else {"texto": f"No encontré un turno de {pedido['de']}.", "falta": True}
            d, h = (hoy, hoy + timedelta(days=6 - hoy.weekday())) if "semana" in per else (hoy, date.max) if not per else (date.fromisoformat(para_cuando("para " + ("el " if per in _DIAS else "") + per) or hoy.isoformat()),) * 2
            l = [x for x in self.notas() if not x["hecha"] and x["para"] and d.isoformat() <= x["para"] <= h.isoformat()]
            cual = "" if not per else " esta semana" if "semana" in per else " " + dia_dicho(d.isoformat())
            if not l:
                return {"texto": f"No tenés nada anotado{cual}."}
            return {"texto": (f"{cual.strip()[:1].upper()}{cual.strip()[1:]}:" if cual else "Lo que viene:") + "\n" + "\n".join("• " + (f"{dia_dicho(x['para']).capitalize()}" + (" " if x["hora"] else ": ") if d != h else "") + (f"{x['hora']}: " if x["hora"] else "") + x["texto"].replace("\n• ", ", ").split("\n")[0][:140] for x in l[:15]) + (f"\nY {len(l) - 15} más, en Anotaciones." if len(l) > 15 else "")}
        if que == "mejor_dia":
            f = self.a._uno(f"SELECT fecha, SUM({NETO}) AS v FROM neg_movimientos WHERE tipo IN ('venta','devolucion') GROUP BY fecha ORDER BY v DESC LIMIT 1")
            return {"texto": f"El día que más vendiste fue {dia_dicho(f['fecha'])}: {S(f['v'])}." + next((" " + t for _, t in self.analisis()["dice"] if t.startswith("Tu mejor día")), "") if f and f["v"] > 0 else "Todavía no hay ventas anotadas."}
        if que == "no_vuelven":
            hoy = date.today()
            l = self.a._leer("SELECT c.nombre, c.telefono, MAX(m.fecha) AS u FROM neg_movimientos m JOIN neg_contactos c ON c.id=m.contacto_id WHERE m.tipo='venta' GROUP BY c.id ORDER BY u")
            if not l:
                return {"texto": "Todavía no anotaste a quién le vendés. Decime, por ejemplo: «le vendí 2 tortas a Ana»."}
            viejos = [(x["nombre"], (hoy - date.fromisoformat(x["u"])).days) for x in l if (hoy - date.fromisoformat(x["u"])).days >= pedido["dias"]]
            if not viejos:
                return {"texto": f"Todos tus clientes te compraron en los últimos {pedido['dias']} días."}
            return {"texto": f"Hace {pedido['dias']} días o más que no te {'compra' if len(viejos) == 1 else 'compran'}:\n" + "\n".join(f"• {n}: {d} días" for n, d in sorted(viejos, key=lambda x: x[1])[:10]) + (f"\nY {len(viejos) - 10} más." if len(viejos) > 10 else "") + "\nPodés escribirles: te armo el mensaje.", "volver": True}
        if que in ("ultima_compra", "habitual"):
            c, l = de(), [m for m in self.movimientos(contacto=pedido["contacto"], limite=1_000_000) if m["tipo"] == "venta"]
            if not l:
                return {"texto": f"{c['nombre']} todavía no te compró nada."}
            cosa = lambda m: " ".join(t for t in (corto(m["cantidad"]) if m["cantidad"] else "", m["que"] or "") if t)
            if que == "ultima_compra":
                m, dias = l[0], (date.today() - date.fromisoformat(l[0]["fecha"])).days
                return {"texto": f"La última vez que te compró {c['nombre']} fue {dia_dicho(m['fecha'])}{f', hace {dias} días' if dias > 1 else ''}: {cosa(m) + ', ' if m['que'] else ''}{S(m['monto'])}."}
            orden = self.suele(c["id"])[:4]
            if not orden:
                return {"texto": f"{c['nombre']} te compró {len(l)} {'vez' if len(l) == 1 else 'veces'}, pero sin anotar qué."}
            return {"texto": f"Lo que más te compra {c['nombre']}:\n" + "\n".join(f"• {n[:1].upper() + n[1:]}: {v} {'día' if v == 1 else 'días'}" for n, v in orden)}
        if que == "mejor_mes":
            l = self.a._leer(f"SELECT substr(fecha,1,7) AS mes, SUM({NETO}) AS v FROM neg_movimientos WHERE tipo IN ('venta','devolucion') GROUP BY mes HAVING v>0 ORDER BY v DESC LIMIT 4")
            if not l:
                return {"texto": "Todavía no hay ventas anotadas."}
            ahora = date.today().isoformat()[:7]
            nom = lambda x: _MESES[int(x["mes"][5:]) - 1] + ("" if x["mes"][:4] == ahora[:4] else f" de {x['mes'][:4]}")
            va = " y todavía no terminó" if l[0]["mes"] == ahora else ""
            if len(l) == 1:
                return {"texto": f"Por ahora solo hay ventas en {nom(l[0])}: {S(l[0]['v'])}{va}."}
            return {"texto": f"Tu mejor mes fue {nom(l[0])}: vendiste {S(l[0]['v'])}{va}.\nLe siguen:\n" + "\n".join(f"• {nom(x).capitalize()}: {S(x['v'])}" for x in l[1:])}
        if que == "no_se_vende":
            desde = (date.today() - timedelta(days=30)).isoformat()
            v = {f["p"]: f["u"] for f in self.a._leer("SELECT producto_id AS p, MAX(fecha) AS u FROM neg_movimientos WHERE tipo='venta' AND producto_id IS NOT NULL GROUP BY producto_id")}
            l = sorted((p for p in self.productos() if v.get(p["id"], "") < desde), key=lambda p: v.get(p["id"], ""))
            if not l:
                return {"texto": "Todos tus productos se vendieron en los últimos 30 días."}
            return {"texto": "Lo que no se vendió en los últimos 30 días:\n" + "\n".join(f"• {p['nombre']}: " + (f"la última fue {dia_dicho(v[p['id']])}" if p["id"] in v else "sin ventas anotadas") for p in l[:10]) + (f"\nY {len(l) - 10} más." if len(l) > 10 else "")}
        if que == "gasto_mas":
            d, h, titulo = self.periodo(pedido["periodo"])
            l = self.a._leer("SELECT que, SUM(monto) AS v FROM neg_movimientos WHERE tipo='gasto' AND fecha>=? AND fecha<=? GROUP BY limpio(que) ORDER BY v DESC", d.isoformat(), h.isoformat())
            if not l:
                return {"texto": f"{titulo} no hay gastos anotados."}
            todo = sum(x["v"] for x in l)
            return {"texto": f"{titulo} gastaste {S(todo)}:\n" + "\n".join(f"• {(x['que'] or 'sin detalle')[:1].upper()}{(x['que'] or 'sin detalle')[1:]}: {S(x['v'])}" + (f" ({round(x['v'] * 100 / todo)}%)" if len(l) > 1 else "") for x in l[:5]) + (f"\nY {len(l) - 5} más." if len(l) > 5 else "")}
        if que == "promedio":
            d, h, titulo = self.periodo(pedido["periodo"])
            f = self.a._uno(f"SELECT COALESCE(SUM({NETO}),0) AS v, COUNT(DISTINCT CASE WHEN tipo='venta' THEN fecha END) AS dias, MIN(fecha) AS primero FROM neg_movimientos WHERE tipo IN ('venta','devolucion') AND fecha>=? AND fecha<=?", d.isoformat(), h.isoformat())
            if f["v"] <= 0 or not f["dias"]:
                return {"texto": f"{titulo} todavía no hay ventas anotadas."}
            arranco = self.a._uno("SELECT MIN(fecha) AS f FROM neg_movimientos")["f"]   # antes de empezar a anotar no son días sin vender
            n, de_corrido = f["dias"], (min(h, date.today()) - max(d, date.fromisoformat(arranco))).days + 1
            return {"texto": f"{titulo} vendiste {S(f['v'])} en {n} {'día' if n == 1 else 'días'} con ventas: {S(round(f['v'] / n / 100) * 100)} por día." + (f" Contando todos los días, {S(round(f['v'] / de_corrido / 100) * 100)}." if de_corrido > n else "")}
        if que == "comparar":
            hoy = date.today()
            if pedido["con"] == "ayer":
                a, b, ti, tj = (hoy, hoy), (hoy - timedelta(days=1),) * 2, "Hoy", "ayer"
            elif pedido["con"] == "semana":
                lunes = hoy - timedelta(days=hoy.weekday())
                a, b, ti, tj = (lunes, hoy), (lunes - timedelta(days=7), hoy - timedelta(days=7)), "Esta semana", "la semana pasada a esta altura"
            else:
                fin = hoy.replace(day=1) - timedelta(days=1)
                b = (fin.replace(day=1), fin.replace(day=min(hoy.day, fin.day)))
                a, ti, tj = (hoy.replace(day=1), hoy), "Este mes", "el mes pasado" + (" a esta altura" if b[1] != fin else "")
            x, y = (self.totales(d.isoformat(), h.isoformat())["ventas"] for d, h in (a, b))
            if x <= 0 and y <= 0:
                return {"texto": f"No hay ventas anotadas ni {ti.lower()} ni {tj}."}
            if y <= 0 or x <= 0:
                return {"texto": f"{ti} vendiste {S(x)}. {tj[:1].upper()}{tj[1:]}, {S(y)}."}
            dif = round((x - y) * 100 / y)
            return {"texto": f"{'Casi lo mismo' if abs(dif) < 3 else 'Sí, vendiste más' if x > y else 'No, vendiste menos'}. {ti} van {S(x)} y {tj} eran {S(y)}" + ("." if abs(dif) < 3 else f": {S(abs(x - y))} {'más' if x > y else 'menos'}.")}
        if que == "juntos":
            ts, campo = [self.periodo(x) for x in pedido["periodos"]], pedido["campo"]
            ts = [(d, h, t, self.totales(d.isoformat(), h.isoformat())[campo]) for d, h, t in ts]
            orden = sorted(ts, key=lambda x: x[0])
            pisan = any(a[1] >= b[0] for a, b in zip(orden, orden[1:]))
            verbo = "vendiste" if campo == "ventas" else "gastaste"
            return {"texto": ("" if pisan else f"En total {verbo} {S(sum(x[3] for x in ts))}. ") + ". ".join(f"{t} {S(v)}" if not pisan else f"{t} {verbo} {S(v)}" for _, _, t, v in ts) + "."}
        if que == "dice":
            return {k: pedido[k] for k in ("texto", "recibo") if k in pedido}
        if que == "vuelto":
            v = pedido["con"] - pedido["total"]
            return {"texto": f"Le das {S(v)} de vuelto." if v > 0 else "Es justo, no hay vuelto." if not v else f"No alcanza: son {S(pedido['total'])}, faltan {S(-v)}."}
        if que == "cuotas":
            l = [c for c in self.contactos() if c["cuotas"] and pedido["contacto"] in (None, c["id"])]
            if not l:
                if pedido["contacto"] and (c := de())["me_debe"] > 0:
                    return {"texto": f"{c['nombre']} te debe {S(c['me_debe'])}, pero no en cuotas."}
                return {"texto": f"{de()['nombre']} no te debe ninguna cuota." if pedido["contacto"] else "Nadie te debe cuotas. Para anotarlas: «le vendí a Ana una torta por 900 en 3 cuotas»."}
            hoy = date.today().isoformat()
            if pedido["contacto"]:
                c = l[0]
                return {"texto": f"{c['nombre']} te debe {len(c['cuotas'])} {'cuota' if len(c['cuotas']) == 1 else 'cuotas'}:\n" + "\n".join(f"• La {x['n']} de {x['de']}: {S(x['monto'])}, {'vencida, era ' if x['fecha'] < hoy else ''}{'para ' if x['fecha'] < hoy else ''}{dia_dicho(x['fecha'])}" for x in c["cuotas"][:12]) + (f"\nY {len(c['cuotas']) - 12} más." if len(c["cuotas"]) > 12 else "")}
            l = sorted(((c, c["cuotas"][0]) for c in l), key=lambda x: x[1]["fecha"])
            return {"texto": "Cuotas para cobrar:\n" + "\n".join(f"• {c['nombre']}: {S(x['monto'])}, {'vencida, era para ' if x['fecha'] < hoy else ''}{dia_dicho(x['fecha'])} (la {x['n']} de {x['de']})" for c, x in l[:15]) + f"\nEn total faltan {S(sum(x['monto'] for c, _ in l for x in c['cuotas']))}."}
        if que == "caja":
            if e := self.efectivo():
                pasa = " y ".join(x for x in (f"entró {S(e['entro'])}" if e["entro"] else "", f"salió {S(e['salio'])}" if e["salio"] else "") if x)
                return {"texto": f"En la caja tendría que haber {S(e['hay'])}. Contaste {S(e['contado'])} {dia_dicho(e['dia'])}" + (f" y desde entonces {pasa} en efectivo." if pasa else " y desde entonces no se movió.") + (" Cuento como efectivo lo que no dice cómo se pagó." if e["sin"] else "")}
            d, h, _ = self.periodo("mes")
            t = self.totales(d.isoformat(), h.isoformat())
            return {"texto": f"Este mes entró {S(t['entro'])} y salió {S(t['salio'])}: {S(t['entro'] - t['salio'])} de diferencia. No sé cuánta plata tenías de antes. Contala y decime «conté 5400 en la caja»: desde ahí te llevo la cuenta."}
        if que == "conte":
            r = self.contar_caja(pedido["monto"])
            return {k: v for k, v in r.items() if k in ("texto", "opciones")}
        if que == "ajustar_caja":
            return {"texto": self.ajustar_caja()}
        if que == "cerrar_pedido":
            de = llano(pedido["de"])
            l = self._turnos_de(pedido["de"]) if pedido.get("turno") else [x for x in self.notas() if not x["hecha"] and re.search(rf"(?<!\w){re.escape(de)}(?!\w)", llano(x["texto"]))]
            if len(l) != 1:
                return {"texto": f"No encontré un turno de {pedido['de']}." if not l and pedido.get("turno") else f"No encontré un pedido de {pedido['de']} sin entregar." if not l else f"Hay {len(l)} anotaciones con {pedido['de']}. Marcá la que va en Anotaciones.", "falta": True}
            self.guardar_nota(id=l[0]["id"], hecha=True)
            if pedido.get("turno") and pedido["entregado"]:
                return {"texto": f"Listo, taché: «{l[0]['texto'][:120]}». Si te pagó, decime cuánto: «le cobré a {pedido['de']} 1500»."}
            quien, sena = senas.de_la_nota(self, l[0]["texto"]) if pedido["entregado"] and VENDIDO not in l[0]["texto"] else ("", 0)
            if sena and (falta := senas._total(l[0]["texto"]) - sena) > 0:
                return {"texto": f"Listo, taché el pedido de {quien}. Dejó {S(sena)} de seña y falta cobrar {S(falta)}. ¿Te lo pagó?", "opciones": [{"texto": "Sí, ya pagó", "frase": f"{quien} me pagó el resto"}, {"texto": "Me lo debe", "frase": f"{quien} me debe el resto"}]}
            return {"texto": f"Listo, taché: «{l[0]['texto'][:120]}»." + (" Si falta anotar la plata, escribila como una venta." if pedido["entregado"] and "\n• " not in l[0]["texto"] else " Para sumar la plata: Anotaciones, los tres puntos del pedido y «Anotar la venta»." if pedido["entregado"] and VENDIDO not in l[0]["texto"] else "")}
        if que == "pedido_wa":
            return self._pedido_wa(pedido)
        if que == "precios":
            en = ", ".join(f"«{p['nombre']}»" for p in self.productos() if p["antes"])
            ofertas.cortar(self, volver=True)   # el aumento va sobre el precio de siempre
            antes = {p["id"]: p for p in self.productos() if p["precio"]}
            if pedido["por"] is None:
                if not self._precios_antes:
                    return {"texto": "No tengo guardados los precios de antes. Cambialos en Productos."}
                nuevos, tratos, self._precios_antes = {i: v[0] for i, v in self._precios_antes.items() if i in antes}, {i: v[1] for i, v in self._precios_antes.items() if i in antes}, None
            else:
                r = pedido.get("redondo")
                nuevo = (lambda v: min(TOPE, dinero.redondo(v, r or dinero.paso_para(v)))) if r is not None else lambda v: min(TOPE, max(100, int(v * (100 + pedido["por"]) / 10000 + 0.5) * 100))
                nuevos = {i: nuevo(p["precio"]) for i, p in antes.items()}
                tratos = {i: nuevo(p["promo_precio"]) for i, p in antes.items() if promos.tiene(p)}   # la promo se mueve con el precio
                if r is not None:
                    nuevos = {i: v for i, v in nuevos.items() if v != antes[i]["precio"]}
                    tratos = {i: v for i, v in tratos.items() if i in nuevos and v < nuevos[i] * antes[i]["promo_n"]}
                    if antes and not nuevos:
                        return {"texto": "Tus precios ya están redondos."}
                self._precios_antes = {i: (p["precio"], p["promo_precio"] or 0) for i, p in antes.items()}
            if not nuevos:
                return {"texto": "Tus productos todavía no tienen precio."}
            for i, v in nuevos.items():
                self.a._hacer("UPDATE neg_productos SET precio=? WHERE id=?", v, i)
                if tratos.get(i):
                    self.a._hacer("UPDATE neg_productos SET promo_precio=? WHERE id=?", tratos[i], i)
            self._cambio()
            lista = "\n".join(f"• {antes[i]['nombre']}: {S(antes[i]['precio'])} → {S(v)}" for i, v in list(nuevos.items())[:12]) + (f"\nY {len(nuevos) - 12} más." if len(nuevos) > 12 else "")
            return {"texto": f"Listo, cambié los precios:\n{lista}" + ("" if pedido["por"] is None else "\nSi no era eso, escribí «volvé los precios».") + (f"\nTerminé la oferta de {en}, para partir del precio de siempre." if en else "")}
        if que in ("deben", "debo"):
            k = "me_debe" if que == "deben" else "le_debo"
            l = sorted((c for c in self.contactos() if c[k] > 0), key=lambda c: -c[k])
            if not l:
                return {"texto": "No te debe nadie." if que == "deben" else "No debés nada."}
            return {"texto": ("Te deben " if que == "deben" else "Debés ") + S(sum(c[k] for c in l)) + ":\n" + "\n".join(f"• {c['nombre']}: {S(c[k])}" + ("" if que == "debo" or not c["cobrar"] else f", en cuotas: {S(c['toca'])} {dia_dicho(c['cobrar'])}{' (vencida)' if c['cobrar'] < date.today().isoformat() else ''}" if c["cuotas"] and not c["cobrar_dicho"] else f", te paga {dia_dicho(c['cobrar'])}" if c["cobrar"] >= date.today().isoformat() else f", te iba a pagar {dia_dicho(c['cobrar'])}") for c in l[:20])}
        if que == "saldo":
            c = next(c for c in self.contactos() if c["id"] == pedido["contacto"])
            if pedido.get("yo"):
                return {"texto": f"Le debés {S(c['le_debo'])} a {c['nombre']}." if c["le_debo"] > 0 else f"No le debés nada a {c['nombre']}." if c["me_debe"] >= 0 else f"{c['nombre']} tiene {S(-c['me_debe'])} a favor: pagó de más."}
            return {"texto": f"{c['nombre']} te debe {S(c['me_debe'])}." + self._que_cuotas(c) if c["me_debe"] > 0 else f"{c['nombre']} no te debe nada."}
        if que == "stock":
            p = next(p for p in self.productos() if p["id"] == pedido["producto"])
            return {"texto": f"De «{p['nombre']}» te quedan {corto(p['stock'])}." if p["stock"] is not None else f"Todavía no sé cuántas tenés. Decime, por ejemplo: «stock: {p['nombre'].lower()} 10»."}
        if que == "pedidos":
            hoy, per = date.today(), pedido["periodo"]
            tope = {"hoy": hoy, "manana": hoy + timedelta(days=1), "semana": hoy + timedelta(days=6 - hoy.weekday())}.get(per, date.max).isoformat()
            l = [x for x in self.notas() if not x["hecha"] and x["para"] and x["para"] <= tope]
            sin_dia = [] if per in ("hoy", "manana", "semana") else [x for x in pedidos.abiertos(self) if not x["para"]]
            if sin_dia:   # un arreglo casi nunca tiene día: también falta entregarlo
                renglones = [x["texto"].split("\n") for x in sin_dia[:15]]
                cola = "Sin día:\n" + "\n".join("• " + r[0].removeprefix("Pedido de ") + ": " + "; ".join(y[2:].removeprefix("1 × ") for y in r if y.startswith("• ")) for r in renglones)
                if not l:
                    return {"texto": cola}
            if not l:
                return {"texto": "No tenés nada para entregar" + {"hoy": " hoy", "manana": " hasta mañana", "semana": " esta semana"}.get(per, "") + "."}
            return {"texto": "Para entregar:\n" + "\n".join(f"• {'Atrasado, era para ' if x['para'] < hoy.isoformat() else ''}{dia_dicho(x['para']) if x['para'] < hoy.isoformat() else dia_dicho(x['para']).capitalize()}: {x['texto'][:160]}" for x in l[:15]) + (f"\nY {len(l) - 15} más, en Anotaciones." if len(l) > 15 else "") + ("\n" + cola if sin_dia else "")}
        if que == "reponer":
            l = [p for p in self.productos() if p["stock"] is not None and p["stock"] <= (p["minimo"] or 0)]
            return {"texto": "Te falta reponer:\n" + "\n".join(f"• {p['nombre']}: quedan {corto(p['stock'])}" for p in l) if l else "Por ahora no te falta nada de lo que tiene cantidad anotada."}
        if que == "poner_stock":
            p = next(p for p in self.productos() if p["id"] == pedido["producto"])
            n = round(pedido["stock"] + ((p["stock"] or 0) if pedido["sumar"] else 0), 3)
            self.a._hacer("UPDATE neg_productos SET stock=? WHERE id=?", n, p["id"])
            self._cambio()
            return {"texto": f"Anotado: de «{p['nombre']}» quedan {corto(n)}."}
        if que == "poner_precio":
            ofertas.cortar(self, pedido["producto"])
            self.a._hacer("UPDATE neg_productos SET precio=? WHERE id=?", pedido["precio"], pedido["producto"])
            sigue = promos.al_cambiar_precio(self, pedido["producto"])
            self._cambio()
            p = next(p for p in self.productos() if p["id"] == pedido["producto"])
            return {"texto": f"Listo: «{p['nombre']}» ahora vale {S(p['precio'])}." + sigue}
        if que == "poner_insumo":
            x = next(x for x in self.insumos() if x["id"] == pedido["insumo"])
            r = self.guardar_insumo(x["id"], x["nombre"], pedido["precio"] / 100, pedido["trae"], pedido["unidad"])
            return {"texto": f"Listo: «{x['nombre']}» ahora sale {S(pedido['precio'])} ({_medida(pedido['trae'], pedido['unidad'])})." + ("\n" + "\n".join("• " + t for t in r["cambios"]) if r["cambios"] else "")}
        if que == "que_lleva":
            p = next(p for p in self.productos() if p["id"] == pedido["producto"])
            if not p["receta"]:
                return {"texto": f"Todavía no sé qué lleva «{p['nombre']}». Cargalo en Productos, en los puntitos, «Qué lleva».", "falta": True}
            r, xs = json.loads(p["receta"]), {x["id"]: x for x in self.insumos()}
            veces = pedido["cuantas"] / r["salen"]
            total = sum(self._parte(xs[i], c, u) * veces for i, c, u in r["partes"])
            return {"texto": f"Para {corto(pedido['cuantas'])} de «{p['nombre']}» necesitás:\n" + "\n".join(f"• {xs[i]['nombre']}: {_medida(c * veces, u)}" for i, c, u in r["partes"]) + (f"\nSon {S(round(total))} de materiales." if round(total) else ""), "opciones": [{"texto": "Sumar a mi lista de compras", "frase": "agregá " + ", ".join(f"{_medida(c * veces, u)} de {xs[i]['nombre']}" if u != "u" else f"{_medida(c * veces, u)} {xs[i]['nombre']}" for i, c, u in r["partes"]) + " a la lista de compras"}]}
        if que == "poner_costo":
            if next(p for p in self.productos() if p["id"] == pedido["producto"])["receta"]:
                return {"texto": "Ese costo sale de lo que lleva. Cambialo en Productos, en los puntitos, «Qué lleva».", "falta": True}
            self.a._hacer("UPDATE neg_productos SET costo=? WHERE id=?", pedido["costo"], pedido["producto"])
            self._cambio()
            p = next(p for p in self.productos() if p["id"] == pedido["producto"])
            return {"texto": f"Anotado: «{p['nombre']}» te cuesta {S(p['costo'])}. " + self._deja(p)}
        if que == "cuanto_cuesta":
            p = next(p for p in self.productos() if p["id"] == pedido["producto"])
            return {"texto": (f"Hacer «{p['nombre']}» te cuesta {S(p['costo'])}. " if p["costo"] else "") + self._deja(p)}
        if que == "ganancia":
            ps = self.productos()
            if pedido["producto"]:
                return {"texto": self._deja(next(p for p in ps if p["id"] == pedido["producto"]))}
            l = sorted((p for p in ps if p["costo"] and p["precio"]), key=lambda p: p["costo"] - p["precio"])
            faltan = [p["nombre"] for p in ps if not (p["costo"] and p["precio"])]
            if not l:
                return {"texto": "Todavía no sé cuánto te cuesta hacer cada cosa. Decime, por ejemplo: «la torta me cuesta 200»."}
            return {"texto": "Lo que te deja cada uno:\n" + "\n".join(f"• {p['nombre']}: {S(p['precio'] - p['costo'])}" for p in l[:10]) + (f"\nMe falta el costo o el precio de {len(faltan)}." if faltan else "")}
        if que == "corregir":
            u = self.a._uno("SELECT * FROM neg_movimientos ORDER BY id DESC LIMIT 1")
            nota = self.a._uno("SELECT MAX(creado) AS c FROM neg_notas")
            if not u or time.time() - (u["creado"] or 0) > 43200 or ((nota or {}).get("c") or 0) > (u["creado"] or 0):
                return {"texto": "No sé cuál corregir. Tocá los tres puntitos de esa cuenta, en Caja, y cambiala.", "falta": True}
            otro = self.a._uno("SELECT creado, tipo FROM neg_movimientos WHERE id<? ORDER BY id DESC LIMIT 1", u["id"])
            if otro and (u["creado"] or 0) - (otro["creado"] or 0) < 0.5:
                return {"texto": "Lo último fueron varias cuentas juntas. Tocá los tres puntitos de la que está mal y cambiala.", "falta": True}
            n, monto = u["cantidad"] or 1, pedido["monto"]
            una = u["monto"] / n
            if u["cantidad"] and u["que"] and not pedido["cada"] and not pedido["claro"] and not monto % 100 and not una % 100 and monto < una / 15:   # «un corte» y «no, eran 2»: nadie cobra $2
                return self.escribir(f"eran {monto // 100} {mezclas._suelto(mezclas._varios(u['que'], monto // 100), monto // 100)}")
            if n != 1 and monto < u["monto"] / 5 and not pedido["cada"] and not pedido["claro"]:   # «eran 3»: ¿tres tortas o tres pesos?
                return {"texto": "¿Cambió la cantidad o la plata? Si es la plata, decime el total: «eran 600 pesos». Si es la cantidad, escribí «borrá lo último» y anotalo de nuevo.", "falta": True, **({"opciones": [{"texto": f"Son {corto(monto / 100)} {u['que']}", "frase": f"eran {corto(monto / 100)} {u['que']}"}]} if u["que"] and monto % 100 == 0 else {})}
            monto = round(monto * n) if pedido["cada"] else monto
            if not 0 < monto <= TOPE:
                raise ErrorNegocio("El monto tiene que ser mayor que cero.")
            self.a._hacer("UPDATE neg_movimientos SET monto=? WHERE id=?", monto, u["id"])
            self._cambio()
            return {"texto": f"Corregido: {_LA.get(u['tipo'], 'el ' + u['tipo'])}{' de ' + u['que'] if u['que'] else ''} queda en {S(monto)}{' en total' if n != 1 else ''}. Antes decía {S(u['monto'])}."}
        if que == "existencias":
            return existencias.hacer(self, pedido)
        if que == "quitar":
            return quitar.hacer(self, pedido)
        if que == "deshacer":
            if pedido.get("notas"):
                if r := quitar.deshacer(self):
                    return r
                self.volviendo = True   # borrar lo último dos veces borra dos cosas, no la trae de vuelta
            u = self.a._uno("SELECT * FROM neg_movimientos WHERE ?='' OR tipo=? ORDER BY id DESC LIMIT 1", pedido["tipo"], pedido["tipo"])
            nota = self.a._uno("SELECT * FROM neg_notas ORDER BY id DESC LIMIT 1") if pedido.get("notas") else None
            q = self.a._uno("SELECT * FROM neg_arqueos ORDER BY creado DESC, id DESC LIMIT 1") if pedido.get("notas") else None
            if q and q["creado"] > max((x["creado"] or 0 for x in (u, nota) if x), default=0):
                self.a._hacer("DELETE FROM neg_arqueos WHERE id=?", q["id"])
                self._cambio()
                return {"texto": f"Borré el conteo de la caja ({S(q['monto'])})."}
            if nota and nota["creado"] and (not u or nota["creado"] > (u["creado"] or 0)):
                self.borrar_nota(nota["id"])
                return {"texto": f"Borré la anotación «{nota['texto'][:120]}»."}
            if not u:
                return {"texto": "No hay nada para borrar."}
            otros = repartidos.juntos(self, u)   # un pago mitad en efectivo y mitad por transferencia se borra entero
            for x in [*otros, u]:
                self.borrar(x["id"])
            return {"texto": f"Borré {_LA.get(u['tipo'], 'el ' + u['tipo'])} de {S(u['monto'] + sum(x['monto'] for x in otros))}{' («' + u['que'] + '»)' if u['que'] else ''}."}
        vuelto = "" if "vuelto" not in pedido else f" Vuelto: {S(pedido['vuelto'])}." if pedido["vuelto"] else " Pagó justo, no hay vuelto."
        if que == "varios":
            if any(x.get("fiado") and not x.get("contacto") for x in pedido["lista"]):
                return {"texto": "¿A nombre de quién lo dejo fiado?", "falta": True}
            r = [self._movimiento(x) for x in pedido["lista"]]
            vuelto += self._de_la_lista(pedido["lista"], r)
            return self._con_costos(pedido["lista"], {"texto": "Anotado:\n" + "\n".join("• " + (t := x["texto"].removeprefix("Anotado: "))[:1].upper() + t[1:] for x in r) + vuelto, "ids": [x["id"] for x in r]})
        r = self._movimiento(pedido)
        return self._con_costos([pedido], {**r, "texto": r["texto"] + vuelto + (cuotas.al_pagar(self, pedido["detalle"]) if pedido["tipo"] == "gasto" and not r.get("falta") else "") + self._de_la_lista([pedido], [r])})

    def _de_la_lista(self, pedidos, hechos):
        return "".join(lista.comprado(self, x.get("detalle", "")) for x, r in zip(pedidos, hechos) if x["tipo"] == "gasto" and not r.get("falta"))

    # ---- gastos fijos
    def fijos(self, hoy=None):
        """Los de todos los meses. Está pago si este mes hay un gasto que lo nombra: así, si se borra el gasto, vuelve a faltar."""
        hoy = hoy or date.today()
        l, mes = self.a._leer("SELECT * FROM neg_fijos ORDER BY CASE WHEN dia=0 THEN 99 ELSE dia END, id"), hoy.isoformat()[:7]
        if not l:
            return []
        for f in l:   # las compras en cuotas: cuántas van, contando lo pagado desde el mes en que se anotó; la que terminó otro mes ya no aparece
            f["cuotas"], f["van"], f["desde"], f["pagas"], antes = f["cuotas"] or 0, f["van"] or 0, f["desde"] or "", 0, 0
            if f["cuotas"]:
                raiz, f["pagas"] = set(self._raiz(f["que"]).split()), f["van"]
                antes = f["van"] if date.fromtimestamp(f["creado"] or 0).isoformat()[:7] < mes else 0
                for m in self.a._leer("SELECT que, monto, fecha FROM neg_movimientos WHERE tipo='gasto' AND fecha>=? AND fecha<=? AND que<>''", date.fromtimestamp(f["creado"] or 0).isoformat()[:7] + "-01", mes + "-31"):
                    if raiz <= set(self._raiz(m["que"]).split()):
                        k = max(1, round(m["monto"] / f["monto"]))
                        f["pagas"], antes = f["pagas"] + k, antes + (k if m["fecha"][:7] < mes else 0)
                f["pagas"] = min(f["pagas"], f["cuotas"])
            f["lista"], f["espera"] = bool(f["cuotas"]) and antes >= f["cuotas"], f["desde"][:7] > mes
        l = [f for f in l if not f.pop("lista")]
        partes = {f["id"]: set(self._raiz(f["que"]).split()) for f in l}
        pagos = set()
        for m in self.a._leer("SELECT DISTINCT que FROM neg_movimientos WHERE tipo='gasto' AND fecha>=? AND fecha<=? AND que<>''", mes + "-01", mes + "-31"):
            dicho = set(self._raiz(m["que"]).split())
            if va := max((f for f in l if partes[f["id"]] <= dicho), key=lambda f: len(partes[f["id"]]), default=None):   # «luz del local» no paga también «luz»
                pagos.add(va["id"])
        ultimo = ((hoy.replace(day=1) + timedelta(days=31)).replace(day=1) - timedelta(days=1)).day
        for f in l:
            vence = hoy.replace(day=min(f["dia"], ultimo)) if f["dia"] else None
            f["pagado"] = f["id"] in pagos or bool(f["cuotas"]) and f["pagas"] >= f["cuotas"]
            if vence and not f["pagado"] and (f["espera"] or vence < date.fromtimestamp(f["creado"] or 0)):   # lo anotó después de que venciera: corre desde el mes que viene
                vence = None
            f["vence"] = vence.isoformat() if vence else ""
        return l

    def fijo(self, nombre):
        r = self._raiz(nombre)
        return next((f for f in self.fijos() if r and self._raiz(f["que"]) == r), None)

    def guardar_fijo(self, id=None, que="", monto="", dia=0, cuotas=None, van=None, desde=None):
        que, v, dia = _limpiar(str(que or ""))[:60], a_centesimos(monto), int(numero(str(dia)) if str(dia or "").strip() else 0)
        if not que:
            raise ErrorNegocio("¿Qué gasto es? Falta el nombre.")
        if not 0 < v <= TOPE:
            raise ErrorNegocio("El monto tiene que ser mayor que cero.")
        if not 0 <= dia <= 31:
            raise ErrorNegocio("El día va del 1 al 31.")
        entero = lambda x: int(numero(str(x)) or 0) if str(x or "").strip() else 0
        nc, nv = None if cuotas is None else entero(cuotas), entero(van)
        if nc and not 2 <= nc <= 99:
            raise ErrorNegocio("Las cuotas van de 2 a 99.")
        if nc and not 0 <= nv < nc:
            raise ErrorNegocio(f"Si son {nc} cuotas, ya pagas pueden ir de 0 a {nc - 1}.")
        que = que[:1].upper() + que[1:]
        otro = self.fijo(que)
        if id or otro:
            id = int(id or otro["id"])
            self.a._hacer("UPDATE neg_fijos SET que=?, monto=?, dia=? WHERE id=?", que, v, dia, id)
        else:
            id = self.a._hacer("INSERT INTO neg_fijos(que, monto, dia, creado) VALUES(?,?,?,?)", que, v, dia, time.time())
        if nc is not None:
            self.a._hacer("UPDATE neg_fijos SET cuotas=?, van=?, desde=? WHERE id=?", nc, nv if nc else 0, date.fromisoformat(desde).isoformat() if desde else "", id)
        self._cambio()
        return id

    def borrar_fijo(self, id):
        self.a._hacer("DELETE FROM neg_fijos WHERE id=?", int(id))
        self._cambio()

    def pagar_fijo(self, id):
        f = next((f for f in self.fijos() if f["id"] == int(id)), None)
        if not f:
            raise ErrorNegocio("Ese gasto ya no está.")
        return {"id": self.anotar("gasto", f["monto"], f["que"]), "texto": f"Anotado: pagaste {self.plata(f['monto'])} de {f['que'].lower()}." + cuotas.al_pagar(self, f["que"])}

    def _turnos_de(self, nombre, todo=False):
        return [x for x in self.notas() if not x["hecha"] and (todo and x["para"] or (re.match(r"(?:turno|cita|reunion|visita|clase)\b", llano(x["texto"])) or x["hora"] and re.match(rf"{re.escape(llano(nombre))} (?:viene|vuelve|pasa)\b", llano(x["texto"])))) and re.search(rf"(?<!\w){re.escape(llano(nombre))}(?!\w)", llano(x["texto"]))]

    def _choca(self, id):
        """Avisa si a esa hora ya había otra cosa."""
        todas = self.notas()
        n, minutos = next(x for x in todas if x["id"] == id), lambda h: int(h[:2]) * 60 + int(h[3:])
        otro = next((x for x in todas if n["hora"] and x["hora"] and x["id"] != id and not x["hecha"] and x["para"] == n["para"] and abs(minutos(x["hora"]) - minutos(n["hora"])) < 30), None)
        return f" Ojo: a las {otro['hora']} ya tenés «{otro['texto'].split(chr(10))[0][:80]}»." if otro else ""

    def del_pedido(self, nombre):
        """El producto con ese nombre justo; si no, el que se le parezca."""
        igual = next((p for p in self.productos() if llano(p["nombre"]) == llano(nombre)), None)
        return (igual, 1) if igual else self.producto(nombre)

    def _pedido_wa(self, x):
        """Lo guarda en Anotaciones con los precios de la lista propia: el mensaje lo pudo cambiar el cliente."""
        S, filas, suma, raros, poco = self.plata, [], 0, [], []
        for n, nombre, _ in x["lista"]:
            p, por = self.del_pedido(nombre)
            monto = round(promos.vale(p, n * por)) if p else 0
            suma += monto
            filas.append(f"• {n} × {nombre}" + (f": {S(monto)}" if monto else ""))
            if not monto:
                raros.append(nombre)
            if p and p["stock"] is not None and p["stock"] < n * por:
                poco.append(f"{p['nombre']} (te quedan {corto(p['stock'])})")
        quien, para = x["contacto"], para_cuando(x["dicho"] and "Pedido " + x["dicho"])
        texto = "\n".join([f"Pedido de {quien}" if quien else "Pedido", *filas] + ([f"Total: {S(suma)}"] if suma else []) + ([f"{SIN_LISTA}{', '.join(x['dudas'][:8])}"] if x.get("dudas") else []) + ([f"Dice: {x['dicho']}"] if x["dicho"] else []))
        nid = self.guardar_nota(texto, para=para)
        t = f"Guardé el pedido{f' de {quien}' if quien else ''} en Anotaciones{f', para {dia_dicho(para)}' if para else ''}." + (f" Son {S(suma)}." if suma else "")
        if raros:
            t += f"\nOjo: no tengo precio para {', '.join(raros[:5])}."
        elif x["total"] is not None and x["total"] != suma:
            t += f"\nOjo: el mensaje dice {S(x['total'])} y con tus precios da {S(suma)}."
        if x.get("dudas"):
            t += f"\nEsto no está en Productos, así que no lo sumé: {', '.join(x['dudas'][:5])}."
        if poco:
            t += f"\nOjo, no te alcanza: {', '.join(poco[:5])}."
        return {"texto": t, "nota": nid, "pedido": {"contacto": quien, "para": para}}

    def anotar_pedido(self, texto):
        """Lo que se escribe en Anotaciones: si es el pedido de un cliente, con renglones y precios; si no, tal cual."""
        r = leer_pedido(texto) or pedido_a_mano(texto, self)
        return self._pedido_wa(r) if r else {"id": self.guardar_nota(texto)}

    def completar_pedido(self, id, contacto="", para=""):
        n, contacto = self.a._uno("SELECT * FROM neg_notas WHERE id=?", int(id)), _limpiar(str(contacto or ""))[:60]
        if not n or not re.match(r"Pedido(?: de [^\n]*)?\n• ", n["texto"]):
            raise ErrorNegocio("Ese pedido ya no está.")
        self.guardar_nota(re.sub(r"^[^\n]*", lambda _: f"Pedido de {contacto}" if contacto else "Pedido", n["texto"], count=1), int(id), para=para or "")

    def _ordenar(self, texto):
        """«Pedido de Ana: 2 tortas para el sábado» → el mismo pedido con renglones y precios. (texto, lo que no entendió)"""
        if _renglones(texto):
            return texto, []
        m = re.match(r"(?i)\s*(?:pedido|encargo)s?\b(?:\s+(?:de|para)\s+(?P<q>[^:,\n\d]{2,40}?))?\s*(?::|,|\n|(?=\d))", texto)
        lista, dudas = cosas_pedidas(_a_cifras(texto[m.end():]), self, True) if m else ([], [])
        if not lista:
            raise ErrorNegocio("No encontré qué productos son. Anotala desde Mi negocio, por ejemplo: «le vendí a Ana 2 tortas por 900».")
        filas, suma = [], 0
        for n, nombre, _ in lista:
            p, por = self.del_pedido(nombre)
            suma += (monto := round(promos.vale(p, n * por)))
            filas.append(f"• {n} × {nombre}" + (f": {self.plata(monto)}" if monto else ""))
        return "\n".join([f"Pedido de {_nombre(m['q'])}" if m["q"] else "Pedido", *filas, *([f"Total: {self.plata(suma)}"] if suma else []), "Dice: " + re.sub(r"\s+", " ", texto).replace("•", "-")[:600]]), dudas

    def mirar_pedido(self, id):
        """Lo que se va a anotar si se confirma la venta."""
        n = self.a._uno("SELECT * FROM neg_notas WHERE id=?", int(id))
        if not n:
            raise ErrorNegocio("Ese pedido ya no está.")
        texto, dudas = self._ordenar(n["texto"])
        quien = re.match(r"Pedido de ([^\n]+)", texto)
        filas = [x for x in texto.split("\n") if x.startswith(("•", "Total: "))]
        falta = ", ".join(dudas) or next((x[len(SIN_LISTA):] for x in texto.split("\n") if x.startswith(SIN_LISTA)), "")
        c = self.contacto(quien[1]) if quien else None
        sena, total = senas.de_la_nota(self, texto)[1], sum(v or 0 for _, _, v in _renglones(texto)[0])
        if sena:
            filas += [f"Seña: {self.plata(sena)}", f"Falta cobrar: {self.plata(max(0, total - sena))}"]
        return {"sena": sena, "texto": "\n".join(filas + ([f"No está en Productos y no se suma: {falta}."] if falta else [])), "contacto": quien[1] if quien else "", "telefono": c["telefono"] if c else "",
                "respuestas": self._respuestas(texto, quien[1] if quien else "", n["para"], falta, sena)}

    def _respuestas(self, texto, quien, para, falta, sena=0):
        """Lo que se le puede contestar al cliente: que se tomó el pedido y que está listo. Lo manda la persona, no Timai."""
        lista = _renglones(texto)[0]
        hola, suma, sin = f"¡Hola{' ' + quien.split()[0] if quien else ''}! ", sum(v or 0 for _, _, v in lista), any(not v for _, _, v in lista)
        dia = date.fromisoformat(para) if para and para >= date.today().isoformat() else None
        cuando = f"Para el {_DIAS_LARGOS[dia.weekday()]} {dia.day}/{dia.month}." if dia else ""
        tomado = [hola + "Te confirmo el pedido:", *(f"• {n} × {q}: " + (self.plata(v) if v else "te paso el precio") for n, q, v in lista)]
        tomado += [f"Total{' sin contar eso' if sin else ''}: {self.plata(suma)}"] if suma else []
        queda = f"Dejaste {self.plata(sena)} de seña" + (f", quedan {self.plata(suma - sena)}." if suma > sena and not sin else ".") if sena else ""
        tomado += [x for x in (queda, cuando, f"Esto no lo tengo: {falta}." if falta else "", "¡Gracias!") if x]
        listo = [hola + "Ya está listo tu pedido:", *(f"• {n} × {q}" for n, q, _ in lista), *([f"Son {self.plata(suma)}."] if suma and not sin else []), *([queda] if queda else []), "Avisame y coordinamos la entrega."]
        return {"tomado": "\n".join(tomado), "listo": "\n".join(listo)}

    def vender_pedido(self, id, contacto="", fiado=0, medio=""):
        """Pasa a la caja lo que se entregó: una venta por renglón, con el precio que quedó en el pedido."""
        with self.a._lock:   # dos toques seguidos no pueden anotarlo dos veces
            n = self.a._uno("SELECT * FROM neg_notas WHERE id=?", int(id))
            if not n:
                raise ErrorNegocio("Ese pedido ya no está.")
            if VENDIDO in n["texto"]:
                raise ErrorNegocio("La venta de ese pedido ya está anotada.")
            n["texto"] = self._ordenar(n["texto"])[0]
            r = _renglones(n["texto"])
            sin = next((q for _, q, v in r[0] if not v), None)
            if sin:
                raise ErrorNegocio(f"Falta el precio de «{sin}». Tocá Cambiar y ponelo así: «• 1 × {sin}: $900».")
            de, sena = senas.de_la_nota(self, n["texto"])
            contacto = str(contacto or "").strip() or de
            if fiado and not contacto:
                raise ErrorNegocio("¿A nombre de quién lo dejo fiado?")
            ids = []
            sena = sena if llano(contacto) == llano(de) else 0   # la seña es de quien hizo el pedido
            for cuantos, que, v in r[0]:
                p, por = self.del_pedido(que)
                ids.append(self.anotar("venta", v, que, cuantos, contacto, 1 if sena else fiado, "", p["id"] if p else None, cuantos * por if p else 0, medio))
            falta = max(0, sum(v for _, _, v in r[0]) - sena)
            if sena and falta and not fiado:   # la venta entera menos la seña: lo que falta entra ahora
                ids.append(self.anotar("cobro", falta, "", None, contacto, medio=medio))
            self.a._hacer("UPDATE neg_notas SET texto=?, hecha=1 WHERE id=?", f"{n['texto'][:1980]}\n{VENDIDO}", n["id"])
        self._cambio()
        if sena:
            return {"texto": f"Anotado: vendiste {self.plata(sum(v for _, _, v in r[0]))} a {contacto}. Ya había dejado {self.plata(sena)} de seña" + ("." if not falta else f" y te debe {self.plata(falta)}." if fiado else f" y ahora te pagó {self.plata(falta)}."), "ids": ids}
        return {"texto": f"Anotado: {self.plata(sum(v for _, _, v in r[0]))}" + (f", fiado a {contacto}." if fiado else " en la caja."), "ids": ids}

    def _movimiento(self, x):
        S, tipo, extra = self.plata, x["tipo"], ""
        c = self.contacto(x["contacto"]) if x.get("contacto") else None
        # Un pago sin deuda anotada es una venta (o un gasto) de contado: si no, la plata no contaría como ganada.
        if tipo == "cobro" and not (c and c["me_debe"] > 0):
            tipo, extra = "venta", " No tenía deuda anotada, así que quedó como venta."
        if tipo == "pago" and not (c and c["le_debo"] > 0):
            tipo = "gasto"
        if x.get("fiado") and not x.get("contacto"):
            return {"texto": "¿A quién se lo fiaste? Decime, por ejemplo: «le vendí 2 tortas a María por 900, fiado»." if tipo == "venta" else "¿A quién se lo debés? Decime, por ejemplo: «le debo 900 a Pedro por harina».", "falta": True}
        fecha = x.get("fecha") or date.today().isoformat()
        if tipo == "gasto" and (repuso := self._para_revender(x)):   # compró lo mismo que vende: suma a lo que tiene
            x = {**x, "producto": repuso[0]["id"], "unidades": -repuso[1]}
        else:
            repuso = None
        if tipo == "devolucion" and c and c["me_debe"] > 0 and not x.get("en_mano"):   # lo tenía fiado: baja lo que debe, no sale plata
            x = {**x, "fiado": 1}
        mid = self.anotar(tipo, x["monto"], x.get("detalle", ""), x.get("cantidad"), x.get("contacto", ""), x.get("fiado", 0), fecha, x.get("producto"), x.get("unidades", 0), x.get("medio", ""))
        c = self.contacto(x["contacto"]) if x.get("contacto") else None
        q, n = x.get("detalle", ""), x.get("cantidad")
        cosa = " ".join(t for t in (enredos.cantidad(n, q) if n else "", q) if t)
        monto = S(x["monto"])
        if x.get("unitario"):
            u = medidas.de_que(llano(x.get("detalle") or ""))
            monto = f"{S(x['unitario'])} {'el ' + medidas.NOMBRES[u[0]][0] if u else 'c/u'}, {monto} en total"
        if tipo == "cobro":
            t = f"Anotado: {c['nombre']} te pagó {monto}. " + (f"Todavía te debe {S(c['me_debe'])}." + self._que_cuotas(c) if c["me_debe"] > 0 else f"Le quedan {S(-c['me_debe'])} a favor." if c["me_debe"] < 0 else "Ya no te debe nada.")
        elif tipo == "pago":
            t = f"Anotado: le pagaste {monto} a {c['nombre']}. " + (f"Todavía le debés {S(c['le_debo'])}." if c["le_debo"] > 0 else f"Te quedan {S(-c['le_debo'])} a favor." if c["le_debo"] < 0 else "Ya no le debés nada.")
        elif tipo == "devolucion" and q == "Descuento":
            t = f"Listo: le descontaste {monto} a {c['nombre']}. " + (f"Todavía te debe {S(c['me_debe'])}." if c["me_debe"] > 0 else "Ya no te debe nada.") + " Lo resté de tus ventas."
        elif tipo == "devolucion" and q == "Deuda perdonada":
            t = f"Listo: {c['nombre']} ya no te debe {monto}. Lo resté de tus ventas, porque esa plata no va a entrar."
        elif tipo == "devolucion":
            t = f"Anotado: devolución{f' de {cosa}' if cosa else ''}{f' ({n_c})' if (n_c := c['nombre'] if c else '') else ''}. Resté {monto} de tus ventas" + (f" y de lo que te debe. " + (f"Te debe {S(c['me_debe'])}." if c["me_debe"] > 0 else f"Le quedan {S(-c['me_debe'])} a favor." if c["me_debe"] < 0 else "Ya no te debe nada.") if x.get("fiado") else ".")
        elif tipo == "retiro" and x.get("fiado"):
            t = f"Anotado: le prestaste {monto} a {c['nombre']}{f' ({q})' if q else ''}. Te debe {S(c['me_debe'])}. Sale de la caja, pero no cuenta como gasto."
        elif tipo == "aporte" and x.get("fiado"):
            t = f"Anotado: {c['nombre']} te prestó {monto}{f' ({q})' if q else ''}. Le debés {S(c['le_debo'])}. Entra a la caja, pero no cuenta como venta."
        elif t := dinero.dicho(tipo, q, monto):
            pass
        elif tipo in ("retiro", "aporte"):
            t = f"Anotado: {'sacaste' if tipo == 'retiro' else 'pusiste'} {monto}{f' ({q})' if q else ''}. " + ("No cuenta como gasto del negocio." if tipo == "retiro" else "No cuenta como venta.")
        elif x.get("fiado"):
            t = (f"Anotado: {c['nombre']} te debe {S(c['me_debe'])}" if tipo == "venta" else f"Anotado: le debés {S(c['le_debo'])} a {c['nombre']}") + (f" ({cosa}, {monto})." if cosa else ".")
        else:
            t = f"Anotado: {'cobraste' if x.get('horas') else 'vendiste' if tipo == 'venta' else 'gastaste'} {(cosa + (', ' if x.get('unitario') else ' por ')) if cosa and tipo == 'venta' else ''}{monto}{f' en {cosa}' if cosa and tipo == 'gasto' else ''}{f' ({c_n})' if (c_n := c['nombre'] if c else '') else ''}."
        t += f" Fue {MEDIOS[x['medio']]}." if x.get("medio") and not x.get("fiado") and tipo in ("venta", "cobro", "gasto", "pago") else ""
        t = t.replace("vendiste propina por", "propina de") if q == "propina" else t
        ids = [mid]
        if (plan := x.get("cuotas")) and c and x.get("fiado") and tipo == "venta":
            cobros = self.poner_cuotas(mid, plan["n"], plan["cada"], plan["desde"], plan["ya"])
            c = self.contacto(x["contacto"])
            for otro, suya in cobros:
                ids.append(otro)
                t = f"Anotado: {c['nombre']} te compró {cosa + ' por ' if cosa else ''}{monto} y ya pagó la primera cuota, {S(suya)}. Te debe {S(c['me_debe'])}."
            t += self._que_cuotas(c)
        if x.get("cobrar") and c and c["me_debe"] > 0:
            self.poner_cobrar(c["id"], x["cobrar"])
            t += f" Te paga {dia_dicho(x['cobrar'])}."
        t += f" Con la promo {x['promo']}." if x.get("promo") else ""
        t += extra + (f" Con el {x['descuento']}% de descuento." if x.get("descuento") else "")
        if fecha != date.today().isoformat():
            d = date.fromisoformat(fecha)
            t += f" Con fecha {d.day}/{d.month}."
        if repuso:
            p, n = repuso
            cada = round(x["monto"] / n / 100) * 100 or round(x["monto"] / n)
            t += f" De «{p['nombre']}» ahora te quedan {corto(p['stock'] + n)}."
            if abs(cada - p["costo"]) >= max(1, p["costo"] * 0.01):
                t += f" Te salió {S(cada)} cada uno" + (f" y tenías anotado {S(p['costo'])}." if p["costo"] else ".")
                return {"texto": t, "id": mid, "opciones": [{"texto": f"Poner {S(cada)} de costo", "frase": f"{p['nombre']} me cuesta {corto(cada / 100)}"}]}
        elif x.get("producto"):
            p = next((p for p in self.productos() if p["id"] == x["producto"]), None)
            if p and self._raiz(re.sub(r"(?i)^(media )?docenas? de ", "", q)) != self._raiz(p["nombre"]):   # dijo «tortas»: que vea cuál tomé
                t += f" Usé el precio de «{p['nombre']}»." if x.get("de_lista") else f" {'Volvió a' if tipo == 'devolucion' else 'Lo desconté de'} «{p['nombre']}»." if p["stock"] is not None and x.get("unidades") else ""
            if p and p["stock"] is not None and p["stock"] <= (p["minimo"] or 0):
                t += f" Ojo: te quedan {corto(p['stock'])}." if p["stock"] >= 0 else " Ojo: vendiste más de lo que tenías anotado."
        return {"texto": t, "id": mid} if len(ids) == 1 else {"texto": t, "ids": ids[::-1]}

    def _que_cuotas(self, c):
        """ Son 2 cuotas más: la próxima, $300, el lunes 27/1."""
        if not (l := c["cuotas"]):
            return ""
        x, hoy = l[0], date.today().isoformat()
        return f" {'Queda 1 cuota' if len(l) == 1 else f'Quedan {len(l)} cuotas'}: la {x['n']} de {x['de']} es de {self.plata(x['monto'])}, {'vencida, era para ' if x['fecha'] < hoy else 'para '}{dia_dicho(x['fecha'])}."

    def _para_revender(self, x):
        """«Compré 20 alfajores» cuando los alfajores están en Productos y lleva la cuenta: (el producto, cuántas). Si es de una receta, no."""
        if not x.get("cantidad") or x.get("producto") or not x.get("detalle") or comprado(x["cantidad"], x["detalle"], self):
            return None
        p, por = self.producto(x["detalle"])
        dicho = self._raiz(re.sub(r"(?i)^(?:media )?docenas? de ", "", x["detalle"])).split()
        nombre = self._raiz(p["nombre"]).split() if p else []
        return (p, x["cantidad"] * por) if p and p["stock"] is not None and not p.get("unidad") and dicho and dicho[0] == nombre[0] and set(dicho) <= set(nombre) else None

    def _con_costos(self, lista, r):
        """Compró algo que está en una receta y le salió distinto: ofrece actualizar los costos."""
        lineas, nuevos = [], {}
        for x in lista if "id" in r or "ids" in r else []:
            if x["tipo"] != "gasto" or not (b := comprado(x.get("cantidad"), x.get("detalle", ""), self)):
                continue
            i, son, u, f = b
            ahora, antes = round(x["monto"] * f / son), i["precio"] * f / (i["trae"] * UNIDADES[i["unidad"]][1])
            if ahora <= 0 or abs(ahora - antes) < max(1, antes * 0.005):
                continue
            nuevos[i["id"]] = {"id": i["id"], "nombre": i["nombre"], "precio": ahora / 100, "trae": 1, "unidad": u}
            lineas.append(f"{i['nombre']}: te salió {self.plata(ahora)} {_POR_UNA[u]}" + (f" y en tus costos está a {self.plata(round(antes))}." if i["precio"] else " y en tus costos no tiene precio."))
        return {**r, "texto": r["texto"] + "\n" + "\n".join(lineas), "opciones": [{"texto": "Actualizar mis costos", "insumos": list(nuevos.values())}]} if nuevos else r

    def escribir(self, texto):
        r = quitar.recordando(self, texto, lambda: self._escribir(texto))
        if isinstance(r, dict) and not r.get("falta") and not r.get("chat"):   # «pedido de Ana»: lo que hay que saber de Ana
            if r.get("nota"):
                n = next((n["texto"] for n in self.notas() if n["id"] == r["nota"]), "")
                r["texto"] = str(r.get("texto") or "") + (sabe.recordatorio(self, n, True) if re.match(r"(?:pedido|encargo)\b", llano(n)) else "")
            elif r.get("id") and (m := self.a._uno("SELECT c.nombre FROM neg_movimientos m JOIN neg_contactos c ON c.id=m.contacto_id WHERE m.id=? AND m.tipo='venta'", r["id"])):
                r["texto"] += sabe.recordatorio(self, m["nombre"], False)
        return r

    def _escribir(self, texto):
        """El cuadro de arriba del modo Empresa: una cuenta, una pregunta de cuentas o, si no, una anotación."""
        texto = str(texto or "").strip()[:6000]
        if not texto:
            raise ErrorNegocio("Escribí qué querés anotar.")
        if not leer_pedido(texto):
            texto = dictado.limpio(texto[:2000]) or texto
        if (r := precios.contestar(self, texto)):
            return r
        if t := dictado.cortesia(texto):
            return {"texto": t}
        r = entender(texto, self)
        if not r and (otra := preguntas.repregunta(texto, self)) and (r := entender(otra + "?", self)):
            texto = otra
        if r:
            if preguntas._INICIO.match(llano(preguntas._pelada(texto))) or "?" in texto or texto.startswith("ya "):
                self.pregunta = (preguntas._pelada(texto), time.time())
            return precios.preguntar(self, texto, self.hacer(r))
        if l := precios.leer(texto, self):
            return precios.anotar(self, l)
        if x := precios.falta(texto):
            return x
        if "?" in texto or "¿" in texto or re.match(r"(?:quien|cuant[oa]s?|que|como|cual|donde|por que|ayudame|haceme|escribime|dame|decime|armame) ", llano(texto)):
            return {"chat": texto}
        if re.match(r"(?:.{2,40} )?(?:me |nos )?devolvi(?:o|eron) (?:\d|" + "|".join(CANT) + r")\b", llano(texto)) and len(texto) < 80:
            return {"texto": "Para anotar una devolución decime qué y cuántas: «Ana me devolvió 1 torta». Si no está en Productos, sumá la plata: «le devolví 900 a Ana».", "falta": True}
        if re.search(r"\d", texto) and re.search(r"^(?:le |les |me )?(?:vendi|gaste|compre|pague|cobre|fie|venta|gasto)\b|\b(?:me|nos) (?:debe|pago|pagaron)\b|^(?:le )?debo\b", llano(texto)) or re.match(r"(?:le |les )?(?:vendi|gaste|compre|pague|cobre)\b", llano(texto)):
            return {"texto": "No me quedó claro el monto. Probá así: «vendí 3 tortas a 450» o «gasté 800 en harina».", "falta": True}
        texto = re.sub(r"(?i)^(?:timai\s*,?\s*)?anot(?:á|a|ame|ar)\s*(?:que\s+)?:?\s*", "", texto) or texto
        sena = " La seña no la sumé a la caja: para eso escribí, por ejemplo, «cobré 500 de Carla»." if re.search(r"\b(?:de sena|sena de|sena:?|deja sena|dejo sena|seno)\b", llano(texto)) and re.search(r"\d", texto) else ""
        mid = self.guardar_nota(texto[:1].upper() + texto[1:])
        n = next(x for x in self.notas() if x["id"] == mid)
        if not n["para"] and not n["hora"] and not sena and (op := suelta(texto, self)):
            return {"texto": "Lo guardé en Anotaciones. ¿O es otra cosa?", "nota": mid, "opciones": op + ([{"texto": "Son mis precios" if len(l) > 1 else "Es el precio", "frase": "mis precios: " + texto}] if (l := precios.leer("mis precios: " + texto, self)) else [])}
        return {"texto": (f"Lo guardé en Anotaciones, para {dia_dicho(n['para'])}{' a las ' + n['hora'] if n['hora'] else ''}." if n["para"] else "Lo guardé en Anotaciones.") + (f" Son {self.plata(suma)}." if (suma := enredos.valor_del_encargo(self, texto)) else "") + sena, "nota": mid}


from . import quitar, existencias, preguntas, anual, atajos, avisale, conversa, repetir, sigue, cuotas, cumples, dichos, dictado, enredos, entregas, fechas, lista, medidas, mensual, mezclas, mostrador, dinero, ofertas, pedidos, precios, oficios, planes, promos, repartidos, rodeos, sabe, servicios, trabajos, ventas, vueltas, senas  # noqa: E402 — usa lo de arriba, por eso va al final
