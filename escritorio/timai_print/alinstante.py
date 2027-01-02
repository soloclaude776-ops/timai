"""Lo que tiene una sola respuesta exacta se contesta al instante, sin IA y sin gastar un mensaje: cuentas, porcentajes, IVA, cuotas, medidas, fechas y
sorteos. Lo usan la PC y el celular (herramientas/compartir.py lo copia al servidor).

`contestar()` solo mira frases enteras: «explicame cuánto es 15 x 12 paso a paso» sigue siendo para la IA.
"""

import ast
import math
import random
import re
import unicodedata
from datetime import date, datetime, timedelta
from fractions import Fraction
from math import factorial, gcd, isqrt, lcm

from . import chistes, cocina, feriados, repartir

DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")
FIESTAS = {"navidad": (25, 12), "nochebuena": (24, 12), "nochevieja": (31, 12), "ano nuevo": (1, 1), "fin de ano": (31, 12), "reyes": (6, 1), "san valentin": (14, 2), "halloween": (31, 10), "noche de la nostalgia": (24, 8), "dia del trabajador": (1, 5),
          # estas cambian de fecha cada año
          "carnaval": feriados.carnaval, "semana de turismo": feriados.turismo, "semana santa": feriados.turismo, "pascuas": feriados.pascua, "pascua": feriados.pascua, "dia de la madre": feriados.madre}
PALABRAS = {"un": 1, "una": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12,
            "trece": 13, "catorce": 14, "quince": 15, "veinte": 20, "treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60, "setenta": 70, "ochenta": 80, "noventa": 90,
            "cien": 100, "doscientos": 200, "trescientos": 300, "cuatrocientos": 400, "quinientos": 500, "seiscientos": 600, "setecientos": 700, "ochocientos": 800, "novecientos": 900, "mil": 1000, "medio": Fraction(1, 2), "media": Fraction(1, 2)}
_NUM = r"\d+(?:[.,]\d+)*"
_W = rf"(?:{_NUM}(?: ?mil(?:lon(?:es)?)?\b)?|{'|'.join(sorted(PALABRAS, key=len, reverse=True))})"
_PIDE = r"(?:(?:che|timai|por favor|me decis|decime|sabes|calcula(?:me)?|resolve(?:me)?|y)[, ]+)*"
_CUANTO = rf"{_PIDE}(?:(?:cuanto (?:es|son|da|dan|seria|hace|sale)|a cuanto equivalen?) )?"


def llano(t):
    return re.sub(r"\s+", " ", "".join(c for c in unicodedata.normalize("NFD", str(t or "").lower()) if unicodedata.category(c) != "Mn")).strip(" ¿?¡!.;:")


# ---------------------------------------------------------------- números
def numero(t):
    """«1.500» son mil quinientos; «1,5» y «1.5», uno y medio. None si no es un número."""
    t = t.strip()
    if t in PALABRAS:
        return Fraction(PALABRAS[t])
    por = 1
    if m := re.fullmatch(r"(.+?) ?(mil|millon|millones)", t):
        t, por = m[1], 1000 if m[2] == "mil" else 10 ** 6
        if t in PALABRAS:
            return Fraction(PALABRAS[t]) * por
    if re.fullmatch(r"[1-9]\d{0,2}(?:\.\d{3})+(?:,\d+)?", t):
        t = t.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"[1-9]\d{0,2}(?:,\d{3}){2,}(?:\.\d+)?|[1-9]\d{0,2}(?:,\d{3})+\.\d+", t):   # escrito a la inglesa
        t = t.replace(",", "")
    elif re.fullmatch(r"\d+[.,]\d+|\d+", t):
        t = t.replace(",", ".")
    else:
        return None
    return Fraction(t) * por if len(t) < 40 else None


def escrito(n, decimales=4):
    """Como se escribe acá: 1.234.567,5. Con «≈» no, eso lo pone quien llama si hace falta."""
    n = Fraction(n)
    r = round(n, decimales) if n.denominator != 1 else n
    if not r and n:   # muy chiquito: que no diga cero
        return f"{float(n):.3g}".replace(".", ",")
    entero, resto = divmod(abs(r), 1)
    dec = f"{int(resto * 10 ** decimales):0{decimales}d}".rstrip("0") if resto else ""
    return ("-" if r < 0 else "") + f"{int(entero):,}".replace(",", ".") + ("," + dec if dec else "")


def _igual(n, decimales=4):
    n = Fraction(n)
    return "≈" if round(n, decimales) != n else "="


# ---------------------------------------------------------------- cuentas
_PARTES = {"la mitad": Fraction(1, 2), "el doble": 2, "el triple": 3, "un tercio": Fraction(1, 3), "la tercera parte": Fraction(1, 3), "un cuarto": Fraction(1, 4), "la cuarta parte": Fraction(1, 4), "tres cuartos": Fraction(3, 4), "el cuadrado": "2", "el cubo": "3"}


def _signos(p):
    """«25 por 4 mas 10» → 25*4+10, con los números ya leídos. None si no es solo una cuenta."""
    p = re.sub(r"\$ ?", "", p)
    p = re.sub(rf"\braiz(?: cuadrada)? de ({_NUM})", lambda m: f"√{m[1]}", p)
    for forma, op in ((r"\bdividid[oa]s?(?: por| entre| en)?\b|\bentre\b|\bsobre\b|÷|(?<=[\d)]) ?: ?(?=[\d(])", "/"), (r"\bal cuadrado\b", "^2"), (r"\bal cubo\b", "^3"), (r"\belevad[oa] a(?: la)?\b", "^"),
                      (r"\bmultiplicad[oa] por\b|\bpor\b|×|·|(?<=[\d)]) ?x ?(?=[\d(])", "*"), (r"\bmas\b", "+"), (r"\bmenos\b|−|–", "-"), (r"\*\*", "^")):
        p = re.sub(forma, op, p)
    trozos = re.findall(rf"√|{_NUM}(?: ?mil(?:lon(?:es)?)?\b)?|[a-z]+|\S", p)
    salida = []
    for t in trozos:
        n = numero(t)
        if n is not None:
            if salida and salida[-1][0] == "n":
                return None   # «099 123 456» no es una cuenta
            salida.append(("n", n))
        elif t in "+-*/^()√":
            salida.append(("s", t))
        else:
            return None
    return salida if 1 < len(salida) < 60 else None


def _valor(trozos):
    """El resultado exacto. Levanta ZeroDivisionError si divide por cero y ValueError si no se puede."""
    nums, py = [], ""
    raiz = False
    for tipo, x in trozos:
        if tipo == "n":
            if raiz:
                a, b = isqrt(x.numerator), isqrt(x.denominator)
                x = Fraction(a, b) if a * a == x.numerator and b * b == x.denominator else Fraction(float(x) ** 0.5).limit_denominator(10 ** 9)
                raiz = False
            nums.append(x)
            py += f"n[{len(nums) - 1}]"
        elif x == "√":
            raiz = True
        else:
            py += "**" if x == "^" else x

    def ev(n):
        if isinstance(n, ast.Subscript):
            return nums[n.slice.value]
        if isinstance(n, ast.UnaryOp):
            return -ev(n.operand) if isinstance(n.op, ast.USub) else ev(n.operand)
        if isinstance(n, ast.BinOp):
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Pow):
                if abs(b) > 64 or abs(a) > 10 ** 6 or b.denominator != 1:
                    raise ValueError
                return Fraction(a) ** int(b)
            return a + b if isinstance(n.op, ast.Add) else a - b if isinstance(n.op, ast.Sub) else a * b if isinstance(n.op, ast.Mult) else a / b
        raise ValueError
    try:
        return Fraction(ev(ast.parse(py, mode="eval").body))
    except (SyntaxError, TypeError, OverflowError, IndexError, RecursionError):
        raise ValueError


def _dicha(trozos):
    t = ""
    for tipo, x in trozos:
        t += escrito(x, 6) if tipo == "n" else {"*": " × ", "/": " ÷ ", "+": " + ", "-": " − "}.get(x, x)
    return re.sub(r"(^|[(×÷+^−] ?)− ", r"\1-", re.sub(r"\s+", " ", t).strip())


def cuenta(texto):
    """«25 por 4», «1.500 + 200», «el 20% de 500» → el resultado, exacto. None si no es una cuenta."""
    p = llano(texto).rstrip(" =")
    if m := re.fullmatch(rf"(?:el )?({_NUM}) ?(?:%|por ?ciento) (?:de|del) \$?({_W})", p):
        return numero(m[1]) * numero(m[2]) / 100
    trozos = _signos(p)
    return _valor(trozos) if trozos else None


def _cuentas(p, texto):
    pide = re.match(rf"{_CUANTO}", p)
    q, suelta = p[pide.end():].rstrip(" ="), not pide[0] and not texto.rstrip(" ?").endswith("=")
    if not q or len(q) > 120:
        return None
    pct = r"({0}) ?(?:%|por ?ciento)".format(_NUM)
    if m := re.fullmatch(rf"(?:el )?{pct} (?:de|del) \$?({_W})", q):
        a, b = numero(m[1]), numero(m[2])
        return f"El {escrito(a)}% de {escrito(b)} es {escrito(a * b / 100)}."
    for forma, signo in ((rf"\$?({_W}) (?:menos|con(?: un)?) (?:el |un )?{pct}(?: de descuento| menos)?|\$?({_W}) - ?{pct}", -1), (rf"\$?({_W}) (?:mas|con) (?:el |un )?{pct}(?: de (?:recargo|aumento|iva|interes)| mas)?|\$?({_W}) \+ ?{pct}", 1)):
        if m := re.fullmatch(forma, q):
            if signo > 0 and " con " in q and not re.search(r"recargo|aumento|iva|interes|mas$", q):
                continue
            if signo < 0 and " con " in q and not re.search(r"descuento|menos$", q):
                continue
            a, b = numero(m[1] or m[3]), numero(m[2] or m[4])
            return f"{escrito(a)} {'más' if signo > 0 else 'menos'} el {escrito(b)}% es {escrito(a * (100 + signo * b) / 100)}. El {escrito(b)}% son {escrito(a * b / 100)}."
    if m := re.fullmatch(rf"que (?:porcentaje|por ?ciento) (?:es|son) ({_NUM}) (?:de|del) ({_NUM})", q):
        a, b = numero(m[1]), numero(m[2])
        return f"{escrito(a)} es el {escrito(a / b * 100, 2)}% de {escrito(b)}." if b else None
    if m := re.fullmatch(rf"({'|'.join(_PARTES)}) de \$?({_W})", q):
        k, n = _PARTES[m[1]], numero(m[2])
        r = n ** int(k) if isinstance(k, str) else n * k
        return f"{m[1].capitalize()} de {escrito(n)} {'≈' if _igual(r) == '≈' else 'es'} {escrito(r)}."
    trozos = _signos(q)
    if not trozos or not any(t == "s" and x in "+-*/^√" for t, x in trozos[1:]) and trozos[0] != ("s", "√"):
        return None
    if suelta and not re.search(r"[*x×+÷^√]|\b(?:por|mas|menos|entre|dividid|raiz|al cuadrado|al cubo|elevado)\b|\d [-/] \d", q):
        return None   # «15/12» solo es una fecha y «2026-2027», un año
    if suelta and re.match(r"\+", q):
        return None
    try:
        r = _valor(trozos)
    except ZeroDivisionError:
        return "No se puede dividir entre cero."
    except ValueError:
        return None
    if abs(r) >= 10 ** 24:
        return None
    t = f"{_dicha(trozos)} {_igual(r)} {escrito(r)}"
    if len(trozos) == 3 and trozos[1] == ("s", "/") and r.denominator != 1 and all(x[1].denominator == 1 and x[1] > 0 for x in (trozos[0], trozos[2])) and trozos[0][1] > trozos[2][1]:
        c, s = divmod(trozos[0][1], trozos[2][1])
        t += f" (entra {escrito(c)} {'vez' if c == 1 else 'veces'} y {'sobra' if s == 1 else 'sobran'} {escrito(s)})"
    return t + "."


# ---------------------------------------------------------------- plata: IVA, aguinaldo, cuotas, repartir y regla de tres
_PLATA = rf"(?:\$ ?|u\$s ?|usd ?)?({_W})(?: ?(?:pesos|dolares|\$))?"
_TASA = r"(?: (?:al|del|de)(?: el)? (10|22) ?(?:%|por ?ciento)?)?"
_DECI = r"(?:(?:calcula(?:me|r)?|decime|hace(?:me)?|saca(?:me)?|quiero (?:saber|calcular)|cuanto (?:es|seria|da|queda|sale|son)|(?:a )?cuanto (?:me )?(?:queda|sale)|como (?:queda|calculo)) )"


def _centavos(n):
    """La plata va con dos decimales o ninguno, y el medio centavo para arriba."""
    n = Fraction(int(abs(n) * 100 + Fraction(1, 2)), 100)
    e = escrito(n, 2)
    return e + "0" if re.search(r",\d$", e) else e


def _plata(p):
    p = re.sub(rf"^{_PIDE}", "", p) if not re.match(_DECI, p) else p
    sumar = (rf"{_DECI}?{_PLATA} (?:mas|\+) (?:el )?iva{_TASA}", rf"{_DECI}{_PLATA} con (?:el )?iva{_TASA}(?: incluido)?", rf"(?:sumale|agregale|ponele|sumar|agregar|sumarle|agregarle) (?:el )?iva{_TASA} a {_PLATA}")
    sacar = (rf"{_DECI}?{_PLATA} menos (?:el )?iva{_TASA}", rf"{_DECI}{_PLATA} sin (?:el )?iva{_TASA}", rf"(?:sacale|quitale|restale|descontale|sacar|quitar|sacarle|quitarle) (?:el )?iva{_TASA} a {_PLATA}", rf"{_DECI}?(?:el )?precio sin iva{_TASA} de {_PLATA}")
    for formas, suma in ((sumar, True), (sacar, False)):
        for i, forma in enumerate(formas):
            if m := re.fullmatch(forma, p):
                g = m.groups()
                tasa, n = (g[0], numero(g[1])) if i >= 2 else (g[1], numero(g[0]))
                t = int(tasa or 22)
                if not n:
                    return None
                iva = Fraction(int((n * t / 100 if suma else n - n * 100 / (100 + t)) * 100 + Fraction(1, 2)), 100)
                return f"{_centavos(n)} {'más' if suma else 'sin'} IVA {'es' if suma else 'queda en'} {_centavos(n + iva if suma else n - iva)}. El IVA ({t}%) es {_centavos(iva)}."
    if m := re.fullmatch(rf"{_DECI}?(?:(?:de |el )*(?:cuanto (?:es|seria) )?)?(?:el )?iva{_TASA} (?:de|a|para|sobre) {_PLATA}", p):
        t, n = int(m[1] or 22), numero(m[2])
        if not n:
            return None
        return f"Con IVA del {t}%: si {_centavos(n)} ya lo tiene incluido, son {_centavos(n - n * 100 / (100 + t))}. Si hay que sumárselo, son {_centavos(n * t / 100)} y el total queda en {_centavos(n * (100 + t) / 100)}."
    cobro = rf"(?:gano|cobro|ganando|cobrando|un sueldo de|sueldo de|mi sueldo es(?: de)?|un sueldo nominal de) {_PLATA}(?: (?:nominales?|por mes|al mes|mensuales?))*"
    meses = rf"(?:,? (?:y |si )?(?:trabaje|trabajando|hace|llevo|por) (?P<k>{_W}) mes(?:es)?(?: trabajados)?)?"
    if m := re.fullmatch(rf"(?:{_DECI}|(?:cuanto|que) (?:me (?:toca|corresponde|dan|pagan)|cobro|voy a cobrar|es|seria) )?(?:de |el |mi |un )*(?:medio )?aguinaldo(?: (?:me (?:toca|corresponde)))?(?:,? (?:si|con|para|de) (?:{cobro}|{_PLATA})){meses}", p):
        n, k = numero(m[1] or m[2]), numero(m["k"]) if m["k"] else Fraction(6)
        if not n or k is None or not 0 < k <= 6 or k.denominator != 1:
            return None
        return f"Medio aguinaldo: {_centavos(n * k / 12)}, antes de los descuentos. Es lo cobrado en {'el mes' if k == 1 else f'los {escrito(k)} meses'} ({_centavos(n * k)}) dividido 12, como se hace en Uruguay."
    if m := re.fullmatch(rf"{_DECI}?(?:de cuanto (?:son|es|queda|quedan) (?:cada cuota|las cuotas) (?:de|si son) )?{_PLATA} en ({_W}) (?:cuotas|pagos)(?: (?:sin (?:recargo|interes(?:es)?)|iguales|con (?:un )?({_NUM}) ?(?:%|por ?ciento)(?: de)? (?:recargo|interes)))*", p):
        n, k, r = numero(m[1]), numero(m[2]), numero(m[3]) if m[3] else Fraction(0)
        if not n or not k or k.denominator != 1 or k > 600:
            return None
        total = n * (100 + r) / 100
        return f"{escrito(k)} {'cuota' if k == 1 else 'cuotas'} de {_centavos(total / k)}" + (f". Con el {escrito(r)}% de recargo pagás {_centavos(total)} en total." if r else ", sin contar recargos.")
    junta = (rf"(?:cuanto (?:paga|pone|le toca a|toca a|es para|tiene que poner) cada uno|cuanto (?:ponemos|pagamos|nos toca)(?: cada uno)?),? si (?:somos|son|eramos) (?P<k>{_W}),? y (?:gastamos|salio|sale|la cuenta (?:es|fue|dio)(?: de)?|pagamos|gastaron|fueron|son) {_PLATA}",
             rf"(?:somos|son|eramos) (?P<k>{_W}) y (?:gastamos|la cuenta (?:es|fue|dio)(?: de)?|salio|pagamos) {_PLATA},? (?:cuanto (?:paga|pone|le toca a|es para) cada uno|cuanto (?:ponemos|pagamos|nos toca)(?: cada uno)?)",
             rf"(?:reparti(?:me|r)?|dividi(?:me|r)?|cuanto es|cuanto son) {_PLATA} (?:entre|en|dividido) (?P<k>{_W}) (?:personas|amigos|partes(?: iguales)?)")
    for i, forma in enumerate(junta):
        if m := re.fullmatch(forma, p):
            k, n = numero(m["k"]), numero(m[1 if i == 2 else 2])
            if not n or not k or k.denominator != 1 or k < 2:
                return None
            return f"{_centavos(n / k)} cada {'parte' if 'parte' in p else 'uno'}." + ("" if (n * 100 / k).denominator == 1 else " Está redondeado al centavo.")
    if m := re.fullmatch(rf"si ({_W}) (?P<u>[a-z]+)(?: de [a-z]+)? (?P<v>cuestan?|valen?|salen?) {_PLATA},? (?:cuanto|a cuanto) (?:me )?(?:cuestan?|valen?|salen?) ({_W})(?: (?P<w>[a-z]+)(?: de [a-z]+)?)?", p):
        a, precio, b = numero(m[1]), numero(m[4]), numero(m[5])
        raiz = lambda x: re.sub(r"(?:es|s)$", "", x)
        if not a or not precio or not b or m["w"] and raiz(m["w"]) != raiz(m["u"]):
            return None   # tres kilos contra cinco litros no se comparan
        return f"{_centavos(precio * b / a)}. Cada uno sale {_centavos(precio / a)}." if a != 1 else f"{_centavos(precio * b)}."
    return None


# ---------------------------------------------------------------- medidas
def _u(*l):
    return l


_MEDIDAS = {   # cuánto vale cada una en la primera de su grupo: (nombres, singular, plural, valor)
    "largo": [_u("m|metros?", "metro", "metros", 1), _u("cm|centimetros?", "cm", "cm", "0.01"), _u("mm|milimetros?", "mm", "mm", "0.001"), _u("km|kms|kilometros?", "km", "km", 1000), _u("pulgadas?|inch(?:es)?", "pulgada", "pulgadas", "0.0254"), _u("pies?|ft", "pie", "pies", "0.3048"), _u("yardas?", "yarda", "yardas", "0.9144"), _u("millas?", "milla", "millas", "1609.344"), _u("cuadras?", "cuadra", "cuadras", 100)],
    "peso": [_u("kg|kgs|kilos?|kilogramos?", "kilo", "kilos", 1), _u("g|gr|grs|gramos?", "gramo", "gramos", "0.001"), _u("mg|miligramos?", "mg", "mg", "0.000001"), _u("toneladas?", "tonelada", "toneladas", 1000), _u("libras?|lbs?", "libra", "libras", "0.45359237"), _u("onzas?|oz", "onza", "onzas", "0.028349523125")],
    "liquido": [_u("l|lts?|litros?", "litro", "litros", 1), _u("ml|mililitros?|cc", "ml", "ml", "0.001"), _u("galon(?:es)?", "galón", "galones", "3.785411784"), _u("tazas?", "taza", "tazas", "0.25"), _u("cucharadas?", "cucharada", "cucharadas", "0.015"), _u("cucharaditas?", "cucharadita", "cucharaditas", "0.005"), _u("cm3|centimetros? cubicos?", "cm³", "cm³", "0.001"), _u("m3|metros? cubicos?", "m³", "m³", 1000)],
    "tiempo": [_u("segundos?|seg", "segundo", "segundos", 1), _u("minutos?|min", "minuto", "minutos", 60), _u("horas?|hs?", "hora", "horas", 3600), _u("dias?", "día", "días", 86400), _u("semanas?", "semana", "semanas", 604800)],
    "terreno": [_u("m2|metros? cuadrados?", "m²", "m²", 1), _u("hectareas?|ha", "hectárea", "hectáreas", 10000), _u("km2|kilometros? cuadrados?", "km²", "km²", 10 ** 6), _u("acres?", "acre", "acres", "4046.8564224")],
    "memoria": [_u("mb|megas?|megabytes?", "MB", "MB", 1), _u("gb|gigas?|gigabytes?", "GB", "GB", 1024), _u("tb|teras?|terabytes?", "TB", "TB", 1048576), _u("kb|kilobytes?", "KB", "KB", Fraction(1, 1024))],
}
_TODAS = "|".join(sorted((n for g in _MEDIDAS.values() for n, *_ in g), key=len, reverse=True))
_GRADOS = r"(?:grados? )?(celsius|centigrados?|c|fahrenheit|f)"


def _medidas(p):
    p = p.replace("²", "2").replace("³", "3").replace("°", " grados ").replace("º", " grados ")
    p = re.sub(r"\s+", " ", p).strip()
    if m := re.fullmatch(rf"{_CUANTO}(?:cuantos )?(?:(?:pasa(?:me|r)?|converti(?:me|r)?) )?(-?{_NUM}) ?{_GRADOS} (?:a|en|son en|cuantos? son en) {_GRADOS}", p):
        n = -numero(m[1][1:]) if m[1][0] == "-" else numero(m[1])
        if m[2][0] == m[3][0]:
            return None
        r = (n - 32) * 5 / 9 if m[2][0] == "f" else n * 9 / 5 + 32
        return f"{escrito(n)} °{m[2][0].upper()} {_igual(r, 1)} {escrito(r, 1)} °{m[3][0].upper()}."
    formas = (rf"{_CUANTO}(?:(?:pasa(?:me|r)?|converti(?:me|r)?) )?(?P<n>{_W}) ?(?P<a>{_TODAS}) (?:cuant[oa]s? (?:son|es)(?: en)?|a|en|son en|cuant[oa]s?) (?P<b>{_TODAS})(?: son)?",
              rf"{_PIDE}(?:a )?cuant[oa]s? (?P<b>{_TODAS}) (?:son|es|hay en|tienen?|equivalen?(?: a)?|entran en|hacen) (?P<n>{_W}) ?(?P<a>{_TODAS})")
    m = next((m for f in formas if (m := re.fullmatch(f, p))), None)
    if not m or (n := numero(m["n"])) is None:
        return None
    busca = lambda t: next(((g, x) for g, l in _MEDIDAS.items() for x in l if re.fullmatch(x[0], t)), (None, None))
    (ga, a), (gb, b) = busca(m["a"]), busca(m["b"])
    if ga != gb or a is b:
        return None
    r = n * Fraction(a[3]) / Fraction(b[3])
    d = 2 if abs(r) >= 10 else 4
    if a[1] in ("minuto", "segundo") and b[1] in ("hora", "minuto") and r > 1 and r.denominator != 1 and n.denominator == 1:   # «200 minutos en horas»: 3 horas y 20 minutos
        t = int(n) if a[1] == "minuto" else None
        return f"{escrito(n)} minutos son {_duracion(t)}." if t else f"{escrito(n)} segundos son {int(n) // 60} minuto{'' if n < 120 else 's'} y {int(n) % 60} segundo{'' if n % 60 == 1 else 's'}." if b[1] == "minuto" else f"{escrito(n)} segundos ≈ {escrito(r, d)} horas."
    return f"{escrito(n)} {a[1] if n == 1 else a[2]} {_igual(r, d)} {escrito(r, d)} {b[1] if r == 1 else b[2]}." + (" Tomo una taza de 250 ml." if "taza" in a[1] + b[1] else " Tomo cuadras de 100 metros." if "cuadra" in a[1] + b[1] else "")


# ---------------------------------------------------------------- fechas
_MES = "|".join([llano(x) for x in MESES] + ["setiembre"])
_FECHA = rf"(?:(?P<d>\d{{1,2}}|1ro|primero) de (?P<m>{_MES})(?: (?:de |del )?(?P<y>\d{{4}}))?|(?P<f>{'|'.join(FIESTAS)}))"


def _la_fecha(m, hoy, adelante=True):
    if m["f"] and callable(FIESTAS[m["f"]]):
        l = [FIESTAS[m["f"]](a) for a in range(hoy.year - 1, hoy.year + 2)]
        return next(f for f in l if f >= hoy) if adelante else [f for f in l if f <= hoy][-1]
    if m["f"]:
        d, mes, y = *FIESTAS[m["f"]], None
    else:
        d, mes, y = 1 if not m["d"].isdigit() else int(m["d"]), [llano(x) for x in MESES].index(m["m"].replace("setiembre", "septiembre")) + 1, m["y"] and int(m["y"])
    for a in ([y] if y else range(hoy.year, hoy.year + 9) if adelante else range(hoy.year, hoy.year - 9, -1)):
        try:
            f = date(a, mes, d)
        except ValueError:
            continue
        if y or (f >= hoy if adelante else f <= hoy):
            return f
    return None


def _larga(f):
    return f"{DIAS[f.weekday()]} {f.day} de {MESES[f.month - 1]} de {f.year}"


def _fechas(p, hoy):
    dias = lambda n: f"{escrito(n)} día{'' if n == 1 else 's'}"
    if m := re.fullmatch(rf"{_PIDE}(?P<q>cuant[oa]s?(?: (?P<u>dias|semanas|meses))?) (?P<v>faltan?|quedan?|hay|pasaron|hace|van) (?:para |hasta |desde |de )?(?:que sea |el |la |los |que es |que fue )*(?:dia (?:de |del )?)?{_FECHA}", p):
        antes = m["v"] in ("pasaron", "hace", "van")
        f = _la_fecha(m, hoy, not antes)
        if not f or m["u"] == "meses":
            return None
        n = (f - hoy).days
        if not n:
            return f"Es hoy, {_larga(f)}."
        sem = f" ({escrito(abs(n) // 7)} semana{'s' if abs(n) // 7 != 1 else ''}" + (f" y {dias(abs(n) % 7)}" if abs(n) % 7 else "") + ")" if abs(n) >= 14 else ""
        return f"{'Falta' if n == 1 else 'Faltan'} {dias(n)}{sem}: cae {_larga(f)}." if n > 0 else f"{'Pasó' if n == -1 else 'Pasaron'} {dias(-n)}{sem}: fue {_larga(f)}."
    if (m := re.fullmatch(rf"{_PIDE}cuando (?:es|cae|empieza|sera|va a ser) (?:el |la |las |los )?(?:dia (?:de |del )?)?{_FECHA}(?: este ano)?", p)) and m["f"]:
        f = _la_fecha(m, hoy)
        n = (f - hoy).days
        return f"{'Es hoy, ' if not n else 'Empieza el ' if m['f'] in ('carnaval', 'semana de turismo', 'semana santa') else 'Es el '}{_larga(f)}." + (f" {'Falta' if n == 1 else 'Faltan'} {dias(n)}." if n else "")
    if m := re.fullmatch(rf"{_PIDE}(?:en |a )?que dia (?:de la semana )?(?P<v>cae|caera|cayo|es|fue|sera|va a ser|era) (?:el |la )?(?:dia (?:de |del )?)?{_FECHA}", p):
        f = _la_fecha(m, hoy, m["v"] not in ("cayo", "fue", "era"))
        return f"{'Es hoy' if f == hoy else 'Fue' if f < hoy else 'Cae'}{',' if f == hoy else ''} {_larga(f)}." if f else None
    if m := re.fullmatch(rf"{_PIDE}que (?:dia|fecha) (?:es|sera|va a ser|cae|fue|era) (?P<v>en|dentro de|hace) (?P<n>{_W}) (?P<u>dias?|semanas?)", p):
        n = numero(m["n"])
        if n is None or n.denominator != 1 or n > 40000:
            return None
        return ("Fue" if m["v"] == "hace" else "Es") + f" {_larga(hoy + timedelta(days=int(n) * (7 if m['u'][0] == 's' else 1) * (-1 if m['v'] == 'hace' else 1)))}."
    if m := re.fullmatch(r"(?:es |fue |sera )?(?:el |el ano )?(\d{4}) (?:es |fue |sera )?(?:un ano )?bisiesto|(?:es |fue |sera )(?:(?:un ano )?bisiesto (?:el ano |el )?)(\d{4})", p):
        a = int(m[1] or m[2])
        return f"{'Sí' if a % 4 == 0 and (a % 100 or a % 400 == 0) else 'No'}, {a} {'es' if a % 4 == 0 and (a % 100 or a % 400 == 0) else 'no es'} bisiesto." if a else None
    return None


# ---------------------------------------------------------------- promedios, cambios, horas, edades, figuras y divisores
_UN = r"(?: ?(?P<u>mm|cm|km|m|metros?|centimetros?|kilometros?))?"
_CORTAS = {"metro": "m", "metros": "m", "centimetro": "cm", "centimetros": "cm", "kilometro": "km", "kilometros": "km"}
_RELOJ = r"(\d{1,2})(?:[:.](\d{2}))?(?: ?(?:hs?|horas))?(?: de la (manana|tarde|noche|madrugada))?"
_LISTA = rf"({_NUM}(?:(?:,\s|\s?;\s?|,?\sy\s|\s){_NUM})*)"
_ROMANOS = ((1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"), (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"))


def _los_numeros(t):
    """«7, 8 y 10» → [7, 8, 10]. None si no queda claro: «7,8 y 10» pueden ser dos números o tres."""
    l = re.split(r"\s*;\s*|,?\s+y\s+|,\s+|\s+", t.strip())
    if len(l) == 1 and t.count(",") > 1:
        l = t.split(",")
    con_coma = [x for x in l if "," in x]
    if len(con_coma) == 1 and con_coma[0] != l[-1] and not re.search(r",\s", t) and re.fullmatch(r"\d{1,2},\d{1,2}", con_coma[0]):
        return None
    n = [numero(x) for x in l]
    return n if len(n) > 1 and None not in n else None


def _justo(n):
    """Hasta cuatro decimales si es exacto; si no, dos, con el medio para arriba."""
    return escrito(n) if _igual(n) == "=" else "≈ " + escrito(Fraction(int(abs(n) * 100 + Fraction(1, 2)), 100) * (1 if n >= 0 else -1), 2)


def _y_lista(l):
    return ", ".join(l[:-1]) + " y " + l[-1] if len(l) > 1 else l[0]


def _duracion(minutos):
    h, m = divmod(int(minutos), 60)
    l = ([f"{h} hora{'' if h == 1 else 's'}"] if h else []) + ([f"{m} minuto{'' if m == 1 else 's'}"] if m or not h else [])
    return " y ".join(l)


def _factores(n):
    l, d = [], 2
    while d * d <= n:
        while n % d == 0:
            l.append(d)
            n //= d
        d += 1 if d == 2 else 2
    return l + [n] * (n > 1)


def _romano(n):
    t = ""
    for v, r in _ROMANOS:
        t, n = t + r * (n // v), n % v
    return t


def _hora_de(m, i):
    """(minutos del día, ¿dijo de la mañana o de la tarde?)"""
    h, mi, parte = int(m[i]), int(m[i + 1] or 0), m[i + 2]
    if h > 24 or mi > 59 or h == 24 and mi:
        return None
    if parte in ("tarde", "noche") and h < 12:
        h += 12
    elif h == 12 and parte in ("noche", "madrugada"):
        h = 0
    return h % 24 * 60 + mi, bool(parte)


_DEPTOS = {"Artigas": "Artigas", "Canelones": "Canelones", "Cerro Largo": "Melo", "Colonia": "Colonia del Sacramento", "Durazno": "Durazno", "Flores": "Trinidad", "Florida": "Florida", "Lavalleja": "Minas",
           "Maldonado": "Maldonado", "Montevideo": "Montevideo", "Paysandú": "Paysandú", "Río Negro": "Fray Bentos", "Rivera": "Rivera", "Rocha": "Rocha", "Salto": "Salto", "San José": "San José de Mayo", "Soriano": "Mercedes", "Tacuarembó": "Tacuarembó", "Treinta y Tres": "Treinta y Tres"}


_DE_URUGUAY = (
    (r"(?:cerro|montana|monte|punto|pico|lugar|sierra) mas alt[oa]|cerro mas grande", "El punto más alto de Uruguay es el cerro Catedral, de unos 514 metros, en Maldonado. Durante mucho tiempo se creyó que era el cerro de las Ánimas."),
    (r"departamento mas grande", "El departamento más grande de Uruguay es Tacuarembó, con unos 15.400 km²."),
    (r"departamento mas (?:chico|pequeno)", "El departamento más chico de Uruguay es Montevideo, con unos 530 km². También es el que tiene más gente."))


_LUGARES = {"montevideo": (-34.90, -56.19), "artigas": (-30.40, -56.47), "canelones": (-34.52, -56.28), "melo": (-32.37, -54.17), "colonia": (-34.46, -57.84), "durazno": (-33.38, -56.52), "trinidad": (-33.52, -56.90),
            "florida": (-34.10, -56.21), "minas": (-34.38, -55.24), "maldonado": (-34.91, -54.96), "punta del este": (-34.96, -54.95), "paysandu": (-32.32, -58.08), "fray bentos": (-33.13, -58.30), "rivera": (-30.90, -55.55),
            "rocha": (-34.48, -54.33), "salto": (-31.38, -57.96), "san jose": (-34.34, -56.71), "mercedes": (-33.25, -58.03), "tacuarembo": (-31.72, -55.98), "treinta y tres": (-33.23, -54.38), "las piedras": (-34.73, -56.22)}
_SOL = re.compile(rf"(?:y )?(?:a que hora|cuando) (?:(?P<sale>amanece|sale el sol|aclara)|(?P<cae>anochece|atardece|oscurece|se (?:pone|esconde|va) el sol|cae el sol))(?: (?P<d>hoy|manana|pasado manana))?(?: en (?P<l>{'|'.join(_LUGARES)}))?(?: (?P<d2>hoy|manana|pasado manana))?")


def _sol(p, hoy, uruguay):
    """Amanecer y atardecer, calculados (fórmula de la NOAA, hora de Uruguay): la IA los inventaba."""
    m = _SOL.fullmatch(p.strip(" ?¿!."))
    if not m or not (m["l"] or uruguay):
        return None
    d = m["d"] or m["d2"] or "hoy"
    f, lugar = hoy + timedelta(days={"hoy": 0, "manana": 1}.get(d, 2)), m["l"] or "montevideo"
    lat, lon = _LUGARES[lugar]
    g = 2 * math.pi / 365 * (f.timetuple().tm_yday - 1)
    ecu = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g) - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    dec = 0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g) + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g)
    la = math.radians(lat)
    arco = math.degrees(math.acos(math.cos(math.radians(90.833)) / (math.cos(la) * math.cos(dec)) - math.tan(la) * math.tan(dec)))
    hora = lambda x: f"{round(x) // 60}:{round(x) % 60:02d}"
    sale, cae = (hora(720 - 4 * (lon + s * arco) - ecu - 180) for s in (1, -1))
    nombre = {"paysandu": "Paysandú", "tacuarembo": "Tacuarembó", "san jose": "San José", "treinta y tres": "Treinta y Tres", "punta del este": "Punta del Este"}.get(lugar, lugar.title())
    cuando = {"hoy": "Hoy", "manana": "Mañana"}.get(d, "Pasado mañana")
    return f"{cuando} en {nombre} el sol sale cerca de las {sale} y se pone cerca de las {cae}."


def _de_uruguay(p):
    """La IA inventaba cerros."""
    q = p.strip(" ?¿!.")
    m = re.fullmatch(r"(?:(?:cual|que) es |como se llama |decime )?(?:el |la )?(?P<q>[a-z ]+?) (?:de|del|en|que hay en) (?:el |la )?uruguay", q)
    return next((t for r, t in _DE_URUGUAY if m and re.fullmatch(r, m["q"])), None)


_DE_ACA = {
    "bo": "«Bo» es como «che»: sirve para llamar a alguien o para mostrar sorpresa. «Bo, ¿venís?», «¡bo, qué frío!». Es bien uruguayo y de confianza: con alguien que no conocés, mejor no.",
    "ta": "«Ta» es «está bien», «de acuerdo» o «listo». Viene de «está». «¿Nos vemos a las 5?» «Ta».",
    "guri": "Un gurí es un niño o un chiquilín. En plural, gurises. La palabra viene del guaraní.",
    "gurises": "Los gurises son los niños o los chiquilines. Uno solo es un gurí. La palabra viene del guaraní.",
    "botija": "Un botija es un niño o un chiquilín. Se usa sobre todo en Montevideo.",
    "championes": "Los championes son los zapatos deportivos: lo que en otros lados llaman zapatillas o tenis.",
    "chiva": "En Uruguay, una chiva es una bicicleta.",
    "pila": "«Pila» es mucho: «había pila de gente» quiere decir que había mucha."}
_QUE_ES_ACA = re.compile(rf"(?:que (?:significa|quiere decir)|que es(?: eso de)?) (?:la palabra |decir )?[«\"']?(?P<w>{'|'.join(_DE_ACA)})[»\"']?(?P<u> (?:en|para) (?:el )?(?:uruguay|uruguayo|los uruguayos|montevideo))?")


def _palabra_de_aca(p, pais):
    m = _QUE_ES_ACA.fullmatch(p.strip(" ?¿!."))
    return _DE_ACA[m["w"]] if m and (m["u"] or pais == "Uruguay" and (m["w"] not in ("pila", "chiva") or "es " not in p[:8])) else None


def _deptos(p):
    """Los 19 departamentos y sus capitales: la IA se salteaba alguno."""
    q = re.sub(r"\b(?:de|del|en) (?:el |la )?(?:uruguay|republica oriental del uruguay)\b", "uruguay", p).strip(" ?¿!.")
    if re.fullmatch(r"(?:cuant[oa]s|cuales son (?:todos )?los|(?:decime |nombra(?:me)? |dame |lista de )?(?:todos )?los|que) (?:19 )?departamentos(?: (?:tiene|hay|son))?(?: uruguay)", q):
        return f"Uruguay tiene {len(_DEPTOS)} departamentos: " + ", ".join(list(_DEPTOS)[:-1]) + f" y {list(_DEPTOS)[-1]}."
    if re.fullmatch(r"(?:cuales son |decime |dame )?(?:todos )?(?:los )?departamentos(?: uruguay)? (?:y|con) (?:sus|las) capitales(?: uruguay)?|(?:cuales son |decime |dame )?(?:las )?capitales (?:de (?:todos )?los|departamentales)(?: departamentos)? uruguay", q):
        return "Los 19 departamentos y su capital:\n\n" + "\n".join(f"- {d}: {c}" for d, c in _DEPTOS.items())
    if m := re.fullmatch(r"(?:cual es |que ciudad es |decime )?(?:la )?capital (?:del departamento )?de (?:departamento )?([a-z ]+?)(?: uruguay)?", q):
        d = next((d for d in _DEPTOS if llano(d) == m[1]), "")
        return f"La capital de {d} es {_DEPTOS[d]}." if d and (d not in ("Florida", "Colonia", "San José", "Flores", "Montevideo") or "departamento" in p or p.endswith("uruguay")) else None
    return None


def _otras(p, hoy, texto):
    q = re.sub(rf"^{_PIDE}", "", p)
    q = re.sub(r"^(?:cuanto (?:es|son|da|dan|seria)|cual (?:es|seria)|saca(?:me|r)?|halla(?:r)?|quiero saber) ", "", q)
    # promedios
    if m := re.fullmatch(rf"(?:el |la )?(?:promedio|media) (?:de|entre)(?: las notas| estos numeros| los numeros)?:? {_LISTA}", q):
        l = _los_numeros(m[1])
        if not l:
            return None
        s = sum(l)
        return f"El promedio es {_justo(s / len(l))}. Suman {escrito(s)} y son {len(l)}."
    if m := re.fullmatch(rf"(?:cuanto|que(?: nota)?) (?:necesito|tengo que|me tengo que|debo|preciso) (?:sacar(?:me)?|sacarme)(?: en (?:el|la) (?:proxim[oa]|ultim[oa])(?: escrito| prueba| examen)?)? para (?:promediar|tener (?:de |un )?promedio(?: de)?|llegar a(?: un)?(?: promedio de)?) ({_NUM}),? si (?:tengo|saque|me saque|mis notas son) (?:un )?{_LISTA}", q):
        l = _los_numeros(m[2]) or ([numero(m[2])] if re.fullmatch(_NUM, m[2]) and "," not in m[2] else None)
        if not l:
            return None
        r = numero(m[1]) * (len(l) + 1) - sum(l)
        return f"Necesitás {_justo(r)} en la próxima." if r > 0 else "Ya llegás, saques lo que saques en la próxima."
    if m := re.fullmatch(rf"suma(?:r|me)? {_LISTA}", q):
        l = _los_numeros(m[1])
        return f"Suman {escrito(sum(l))}." if l else None
    # cuánto cambió, en porcentaje
    cambio = r"(?:aumento|subio|bajo|cambio|vario|crecio|disminuyo)"
    m = re.fullmatch(rf"(?:(?:en )?(?:cuanto|que (?:porcentaje|por ?ciento)) (?:por ?ciento )?{cambio}|(?:porcentaje|por ?ciento) de (?:aumento|suba|baja|cambio)),? (?:si (?:paso|subio|bajo) )?de \$?({_W}) a \$?({_W})", q) or \
        re.fullmatch(rf"(?:si )?(?:paso |subio |bajo |aumento )?de \$?({_W}) a \$?({_W}),? (?:cuanto|que (?:porcentaje|por ?ciento)) (?:por ?ciento )?(?:{cambio}|es|hay)(?: de (?:aumento|suba|baja))?", q)
    if m:
        a, b = numero(m[1]), numero(m[2])
        if not a or b is None:
            return None
        return "No cambió." if a == b else f"{'Subió' if b > a else 'Bajó'} {escrito(abs(b - a))}: un {_justo(abs(b - a) * 100 / a)}%."
    if m := re.fullmatch(rf"({_NUM}) (?:de|sobre) ({_NUM}),? (?:que|cuanto) (?:porcentaje|por ?ciento) (?:es|son|seria)|que (?:porcentaje|por ?ciento) (?:de|del) (?P<b>{_NUM}) (?:es|son|representan?) (?P<a>{_NUM})", q):
        a, b = numero(m["a"] or m[1]), numero(m["b"] or m[2])
        return f"{escrito(a)} es el {_justo(a / b * 100)}% de {escrito(b)}." if b else None
    desc = rf"(?P<d>{_NUM}) ?(?:%|por ?ciento)(?: de)? (?:descuento|rebaja|off)"
    if m := re.fullmatch(rf"si (?:algo|un[ao]?(?: [a-z]+){{1,3}}|el [a-z]+|la [a-z]+) (?:sale|cuesta|vale) \$?(?P<n>{_W})(?: pesos)?,? y (?:tiene|me hacen|le hacen|hay|esta con) (?:un |el )?{desc},? (?:a )?cuanto (?:queda|me queda|sale|me sale|pago|cuesta|es|termina saliendo)", q) or \
            re.fullmatch(rf"(?:a )?(?:cuanto|en cuanto) (?:queda|sale|pago|cuesta) (?:algo|un[ao]?(?: [a-z]+){{1,3}}) (?:de|que (?:sale|cuesta|vale)) \$?(?P<n>{_W})(?: pesos)? con (?:un |el )?{desc}", q):
        n, d = numero(m["n"]), numero(m["d"])
        return f"Queda en {_centavos(n * (100 - d) / 100)}. Te ahorrás {_centavos(n * d / 100)}." if n and 0 < d <= 100 else None
    if m := re.fullmatch(rf"(?:cuanto (?:pago|sale|es|son)(?: en total)?(?: si son)? )?({_W}) (?:cuotas|pagos|entregas) de \$?({_W})(?: pesos)?(?:,? cuanto (?:es|son|sale|pago|da)(?: en total| en todo)?)?", q):
        k, n = numero(m[1]), numero(m[2])
        return f"{escrito(k)} de {escrito(n)} son {_centavos(k * n)} en total." if k and n and k.denominator == 1 and k > 1 else None
    if m := re.fullmatch(rf"({_NUM}) ?/ ?({_NUM}) (?:de|del) \$?({_W})", q):
        a, b, n = numero(m[1]), numero(m[2]), numero(m[3])
        return f"{escrito(a)}/{escrito(b)} de {escrito(n)} {'es' if _igual(a * n / b) == '=' else '≈'} {escrito(a * n / b)}." if b else None
    if m := re.fullmatch(rf"(?:dividi(?:r|me)?|divide) \$?({_W}) (?:entre|por|en) ({_W})|multiplica(?:r|me)? ({_W}) por ({_W})", q):
        return _cuentas(f"{m[1]} entre {m[2]}" if m[1] else f"{m[3]} por {m[4]}", "=")
    # horas y edades
    m = re.fullmatch(rf"(?:trabaje |trabajo |si (?:trabajo|trabaje|entro|entre) )?(?:de|desde|entre|a) (?:las? )?{_RELOJ} (?:a|hasta|y(?: salgo a| salgo)?) (?:las? )?{_RELOJ},? cuant[oa]s? (?:horas )?(?:son|hay|trabaje|trabajo|es|hice|hago|pasan|seria)", q) or \
        re.fullmatch(rf"cuantas horas (?:son|hay|pasan|van) (?:de|desde|entre) (?:las? )?{_RELOJ} (?:a|hasta|y) (?:las? )?{_RELOJ}", q)
    if m:
        a, b = _hora_de(m, 1), _hora_de(m, 4)
        if not a or not b or a[0] == b[0]:
            return None
        (x, dicho_x), (y, dicho_y) = a, b
        if y < x <= 12 * 60 and not dicho_x and not dicho_y and y:
            y += 12 * 60   # «de 9 a 5» es hasta las 17
        return f"{_duracion((y - x) % 1440)[:1].upper()}{_duracion((y - x) % 1440)[1:]}, de {x // 60}:{x % 60:02d} a {y // 60}:{y % 60:02d}{' del otro día' if y < x else ''}."
    if m := re.fullmatch(rf"si (?:salgo|empiezo|empieza|sale|arranco|arranca|entro) a las? {_RELOJ},? y (?:tardo|tarda|dura|demora|demoro|el viaje dura|son) (?:({_NUM}) horas?)?(?: y (media)| y (?:(\d{{1,2}})(?: ?min(?:utos)?)?))?(?:(\d{{1,3}}) ?min(?:utos)?)?,? a que hora (?:llego|llega|termino|termina|salgo|sale)", q):
        a = _hora_de(m, 1)
        n = (numero(m[4]) if m[4] else 0) * 60 + (30 if m[5] else int(m[6] or 0)) + int(m[7] or 0)
        if not a or not 0 < n < 1440 * 7 or m[7] and m[4]:
            return None
        t = a[0] + int(n)
        return f"A las {t % 1440 // 60}:{t % 60:02d}" + ("" if t < 1440 else " del día siguiente" if t < 2880 else f", {t // 1440} días después") + "."
    if m := re.fullmatch(rf"({_NUM}) horas? y (?:(\d{{1,2}}) min(?:utos)?|(media)) (?:a|en|son en|cuantos? son en|cuantos) (?:minutos|min)(?: son)?", q):
        return f"Son {escrito(numero(m[1]) * 60 + (30 if m[3] else int(m[2])))} minutos."
    if m := re.fullmatch(rf"(?:si )?naci (?:el )?{_FECHA},? (?:cuantos anos tengo|que edad tengo)|(?:cuantos anos|que edad) (?:tengo|tiene) (?:si naci|si nacio|alguien que nacio|una persona que nacio) (?:el )?{re.sub('<([dmyf])>', r'<\1_>', _FECHA)}", q):
        g = {k: m[k] or m[k + "_"] for k in "dmyf"}
        f = _la_fecha(g, hoy) if g["y"] and g["d"] else None
        if not f or f > hoy or hoy.year - f.year > 125:
            return None
        n = hoy.year - f.year - ((hoy.month, hoy.day) < (f.month, f.day))
        return f"{n} año{'' if n == 1 else 's'}." + (" ¡Y es hoy el cumpleaños!" if n and (hoy.month, hoy.day) == (f.month, f.day) else "")
    if m := re.fullmatch(r"(?:si )?(?:naci|nacio) en (?:el )?((?:19|20)\d\d),? (?:cuantos anos|que edad) (?:tengo|tiene)|(?:cuantos anos|que edad) (?:tengo|tiene) (?:si naci|si nacio|alguien que nacio|una persona que nacio) en (?:el )?((?:19|20)\d\d)", q):
        n = hoy.year - int(m[1] or m[2])
        return f"{n} si ya cumplió este año, o {n - 1} si todavía no." if n > 0 else None
    if m := re.fullmatch(rf"cuant[oa]s (dias|semanas) (?:hay|pasan|van|son) (?:entre|desde|del|de) (?:el )?(?:dia )?{_FECHA} (?:y|hasta|a|al) (?:el )?(?:dia )?{re.sub('<([dmyf])>', r'<\1_>', _FECHA)}", q):
        a = _la_fecha(m, hoy)
        b = a and _la_fecha({k: m[k + "_"] for k in "dmyf"}, a)
        if not b or b == a:
            return None
        n = abs((b - a).days)
        return f"{escrito(n)} día{'' if n == 1 else 's'}" + (f" ({n // 7} semana{'' if n // 7 == 1 else 's'}" + (f" y {n % 7} día{'' if n % 7 == 1 else 's'}" if n % 7 else "") + ")" if n >= 7 else "") + f", del {_larga(a)} al {_larga(b)}."
    # figuras
    u = lambda m, dos="": f" {_CORTAS.get(m['u'], m['u'])}{dos}" if m["u"] else ""
    if m := re.fullmatch(rf"(?:el )?(area|superficie|perimetro|circunferencia|largo) (?:de |del )?(?:un |el )?circulo (?:de |con |que tiene )(?:un )?(radio|diametro) (?:de )?({_NUM}){_UN}", q):
        r = numero(m[3]) / (2 if m[2] == "diametro" else 1)
        v, area = Fraction(3.141592653589793), m[1] in ("area", "superficie")
        return f"{'El área' if area else 'El perímetro'} es ≈ {escrito(v * r * r if area else 2 * v * r, 2)}{u(m, '²' if area else '')}." if r else None
    if m := re.fullmatch(rf"(?:el )?(area|superficie|perimetro) (?:de |del )?(?:un |el )?(?:(?:rectangulo|terreno|cuarto|patio) de (?P<a>{_NUM})(?: ?(?:mm|cm|km|m|metros))? (?:por|x) (?P<b>{_NUM})|cuadrado (?:de|con)(?: un)?(?: lado(?: de)?)? ?(?P<c>{_NUM})){_UN}(?: de lado)?", q):
        a, b = numero(m["a"] or m["c"]), numero(m["b"] or m["c"])
        return (f"El perímetro es {escrito(2 * (a + b))}{u(m)}." if m[1] == "perimetro" else f"El área es {escrito(a * b)}{u(m, '²')}.") if a and b else None
    if m := re.fullmatch(rf"(?:el )?area (?:de |del )?(?:un |el )?triangulo (?:de|con) base (?:de )?({_NUM})(?: ?(?:mm|cm|km|m|metros))?,? (?:y |por )?(?:altura|alto) (?:de )?({_NUM}){_UN}", q):
        return f"El área es {escrito(numero(m[1]) * numero(m[2]) / 2)}{u(m, '²')}."
    # divisores, raíces y otras formas de escribir un número
    if m := re.fullmatch(rf"(?:el )?(mcd|m\.c\.d\.?|maximo comun divisor|mcm|m\.c\.m\.?|minimo comun multiplo) (?:de|entre) {_LISTA}", q):
        l = _los_numeros(m[2])
        if not l or any(x.denominator != 1 or not 0 < x < 10 ** 9 for x in l):
            return None
        l, mcd = [int(x) for x in l], m[1].startswith(("mcd", "m.c.d", "maximo"))
        return f"El {'máximo común divisor' if mcd else 'mínimo común múltiplo'} de {_y_lista([escrito(Fraction(x)) for x in l])} es {escrito(Fraction((gcd if mcd else lcm)(*l)))}."
    if m := re.fullmatch(rf"(?:es )?(?:el )?({_NUM}) (?:es )?(?:un )?(?:numero )?primo|es (?:un )?(?:numero )?primo (?:el )?({_NUM})", q):
        n = numero(m[1] or m[2])
        if n.denominator != 1 or not 1 <= n < 10 ** 10:
            return None
        l = _factores(int(n))
        return f"Sí, {escrito(n)} es primo." if len(l) == 1 else "No, el 1 no es primo." if n == 1 else f"No, {escrito(n)} no es primo: se divide entre {escrito(Fraction(l[0]))}."
    if m := re.fullmatch(rf"(?:(?:descompone(?:me|r)?|factoriza(?:me|r)?) (?:el )?({_NUM})(?: en (?:factores(?: primos)?|numeros primos|primos))?|(?:los )?factores primos (?:de|del) ({_NUM}))", q):
        n = numero(m[1] or m[2])
        if n.denominator != 1 or not 2 <= n < 10 ** 10:
            return None
        l = _factores(int(n))
        return f"{escrito(n)} = " + " × ".join(f"{x}" + ("".join("⁰¹²³⁴⁵⁶⁷⁸⁹"[int(c)] for c in str(l.count(x))) if l.count(x) > 1 else "") for x in sorted(set(l))) + (" (es primo)." if len(l) == 1 else ".")
    if m := re.fullmatch(rf"(?:la )?raiz cubica de ({_NUM})", q):
        n = numero(m[1])
        r = round(float(n) ** (1 / 3))
        return f"La raíz cúbica de {escrito(n)} es {escrito(Fraction(r))}." if r ** 3 == n else f"La raíz cúbica de {escrito(n)} es ≈ {escrito(Fraction(float(n) ** (1 / 3)))}."
    if m := re.fullmatch(r"(?:el )?factorial (?:de|del) (\d{1,2})", q):
        return f"El factorial de {int(m[1])} es {escrito(Fraction(factorial(int(m[1]))))}." if int(m[1]) <= 20 else None
    if m := re.fullmatch(r"(?:(?:pasa(?:me|r)?|escribi(?:me|r)?|converti(?:me|r)?|como (?:es|se escribe)) )?(?:el )?(?:numero )?(\d{1,4}) (?:a|en) (?:numeros? )?(romanos?|binario)", q):
        n = int(m[1])
        return f"{n} en binario es {n:b}." if m[2] == "binario" else f"{n} en números romanos es {_romano(n)}." if 0 < n < 4000 else None
    if m := re.fullmatch(r"(?:(?:pasa(?:me|r)?|converti(?:me|r)?|que numero es|cuanto vale) )?(?:el )?(?:numero )?(?:([01]{2,32}) (?:de binario )?(?:a|en) decimal|(?:romano )?([mdclxvi]{1,15}) (?:a|en) (?:numeros?(?: comun(?:es)?| normal(?:es)?| decimal(?:es)?)?|romanos?|decimal))", q):
        if m[1]:
            return f"{m[1]} en binario es {escrito(Fraction(int(m[1], 2)))}."
        n, t = 0, m[2].upper()
        if t not in texto and "romano" not in q:   # «di en números» no es el 501
            return None
        for v, r in _ROMANOS:
            while t.startswith(r):
                n, t = n + v, t[len(r):]
        return f"{m[2].upper()} es {n}." if not t and _romano(n) == m[2].upper() else None
    return None


# ---------------------------------------------------------------- sorteos
def _sorteos(p, texto, azar):
    if re.fullmatch(rf"{_PIDE}(?:tira(?:me|r)?|lanza(?:me|r)?|revolea|hace|juga) (?:una |la )?(?:moneda|cara o cruz)|cara o (?:cruz|numero)", p):
        return f"Salió {azar.choice(('cara', 'cruz'))}."
    if m := re.fullmatch(rf"{_PIDE}(?:tira(?:me|r)?|lanza(?:me|r)?) (?P<n>un|el|una|dos|tres|cuatro|cinco|seis|[1-9]|10)? ?(?:dados?)(?: de (?P<c>\d{{1,3}})(?: caras)?)?", p):
        n, c = 1 if m["n"] in (None, "el") else int(numero(m["n"])), int(m["c"] or 6)
        if c < 2:
            return None
        l = [azar.randint(1, c) for _ in range(n)]
        return f"Salió {l[0]}." if n == 1 else f"Salieron {', '.join(map(str, l[:-1]))} y {l[-1]}. Suman {sum(l)}."
    if m := re.fullmatch(rf"{_PIDE}(?:deci(?:me)?|dame|elegi(?:me)?|sortea(?:me)?|tira(?:me)?|pensa)? ?(?:un )?numero (?:al azar )?(?:del|entre(?: el)?|de) ({_NUM}) (?:al|y(?: el)?|a) ({_NUM})(?: al azar)?", p):
        a, b = numero(m[1]), numero(m[2])
        return f"Salió el {escrito(azar.randint(int(a), int(b)))}." if a.denominator == b.denominator == 1 and a < b else None
    if m := re.fullmatch(r"\W*(?:timai[, ]+)?sorte(?:a|á|ame|ar)\s+(?:uno\s+|una\s+|a alguien\s+)?(?:entre|de estos)\s*:?\s*(.{3,1500}?)\W*", texto.strip(), re.I | re.S):
        l = [x.strip(" .") for x in re.split(r"\s*[,;\n]\s*|\s+(?:y|o)\s+", m[1]) if x.strip(" .")]
        return f"Salió: {azar.choice(l)}. (Entre {len(l)}.)" if len(l) > 1 else None
    return None


_CADA = r"(?:(?:por|al|a la|cada|todos los|todas las) (?P<per>mes(?:es)?|semanas?|dias?|quincenas?)|(?P<per2>mensual(?:es)?|semanal(?:es)?|diari[oa]s|quincenal(?:es)?))"
_PER = {"mes": ("mes", "meses"), "men": ("mes", "meses"), "sem": ("semana", "semanas"), "dia": ("día", "días"), "qui": ("quincena", "quincenas")}


def _ahorro(p):
    """«Quiero ahorrar para un celular de 12.000, me dan 1.500 por mes» y «cuánto ahorro por mes para juntar 12.000 en 6 meses». None si hay un número que no se entiende."""
    if not re.search(r"\b(?:ahorr\w*|junt(?:o|ar|e|ando)|llegar? a|guard(?:o|ar|ando))\b", p) or re.search(r"\b(?:interes(?:es)?|%|plazo fijo|gast\w+|alquiler)\b", p):
        return None
    r, tengo = p, Fraction(0)
    if m := re.search(rf"\b(?:ya )?(?:tengo|junte|ahorre)(?: ya)?(?: (?:ahorrad[oa]s?|juntad[oa]s?|guardad[oa]s?))? {_PLATA}(?: (?:ahorrad[oa]s?|juntad[oa]s?|guardad[oa]s?|ya))?(?! ?{_CADA})", r):
        tengo, r = numero(m[1]), r[:m.start()] + " " + r[m.end():]
    if m := re.search(rf"{_PLATA} {_CADA}", r):
        cada, resto = numero(m[1]), r[:m.start()] + " " + r[m.end():]
        per = _PER[(m["per"] or m["per2"])[:3]]
        l = re.findall(rf"(?<![\w.,]){_NUM}(?: ?mil(?:lon(?:es)?)?\b)?", resto)
        if len(l) != 1 or not cada or tengo is None or not (meta := numero(l[0].strip())):
            return None
        falta = meta - tengo
        if falta <= 0:
            return f"Ya llegás: tenés ${_centavos(tengo)} y son ${_centavos(meta)}."
        n = -(-falta // cada)
        if n > 5000:
            return None
        t = f"Guardando ${_centavos(cada)} por {per[0]}, " + (f"y con los ${_centavos(tengo)} que ya tenés, " if tengo else "") + f"llegás a ${_centavos(meta)} en {escrito(n)} {per[n != 1]}"
        t += f" y te sobran ${_centavos(s)}." if (s := cada * n + tengo - meta) else "."
        if n > 1:
            mitad = -(-falta // (cada / 2))
            t += f" Si guardás la mitad, son {escrito(mitad)}."
        return t
    if m := re.search(rf"\ben ({_W}) (?P<per>mes(?:es)?|semanas?|dias?|quincenas?|anos?)\b", r):
        n, resto = numero(m[1]), r[:m.start()] + " " + r[m.end():]
        l = re.findall(rf"(?<![\w.,]){_NUM}(?: ?mil(?:lon(?:es)?)?\b)?", resto)
        if len(l) != 1 or not re.search(r"\bcuanto\b", p) or not n or n.denominator != 1 or tengo is None or not (meta := numero(l[0].strip())) or meta <= tengo:
            return None
        if m["per"][:3] == "ano":
            n, per = n * 12, ("mes", "meses")
        else:
            per = _PER[m["per"][:3]]
        falta = (meta - tengo) / n
        return f"Tenés que guardar ${_centavos(Fraction(-(-falta * 100 // 1), 100))} por {per[0]} durante {escrito(n)} {per[n != 1]}" + (f", además de los ${_centavos(tengo)} que ya tenés." if tengo else ".")
    return None


def _me_dura(p):
    """«Tengo 9000 y gasto 350 por día, ¿cuánto me dura?»: la IA restaba un solo día."""
    if not re.search(r"\bgast(?:o|ar|ando|amos)\b", p) or not re.search(r"\b(?:me (?:dura|duran|alcanza|alcanzan|queda)|para cuant[oa]s|cuant[oa]s (?:dias|semanas|meses))\b", p):
        return None
    c = re.search(rf"\bgast(?:o|ar|ando|amos) {_PLATA} {_CADA}", p)
    t = re.search(rf"\b(?:tengo|tenemos|quedan|me dieron|cobre|con) {_PLATA}(?! ?{_CADA})", p)
    if not c or not t or len(re.findall(rf"(?<![\w.,]){_NUM}", p)) != 2 or not (cada := numero(c[1])) or not (hay := numero(t[1])):
        return None
    per = _PER[(c["per"] or c["per2"])[:3]]
    n, queda = divmod(hay, cada)
    if not 0 < n <= 5000:
        return f"No llega a {'una' if per[0][:3] in ('sem', 'qui') else 'un'} {per[0]}: gastás ${_centavos(cada)} y tenés ${_centavos(hay)}." if not n else None
    return f"Con ${_centavos(hay)}, gastando ${_centavos(cada)} por {per[0]}, te alcanza para {escrito(Fraction(n))} {per[n != 1]}" + (f" y te quedan ${_centavos(queda)}." if queda else " justo.")


_TRUCO = ("El truco uruguayo se juega de a 2, 4 o 6, con baraja española de 40 cartas (sin 8, 9 ni comodines). Tres cartas para cada uno y se da vuelta una: la muestra.\n\n"
          "**Qué carta gana, de mayor a menor**\n"
          "1. Las piezas, que son del palo de la muestra: 2, 4, 5, 11 y 10. Si la muestra es una de esas, el 12 de ese palo ocupa su lugar.\n"
          "2. Las matas: 1 de espada, 1 de basto, 7 de espada y 7 de oro.\n"
          "3. Las demás: 3, 2, 1 (copa y oro), 12, 11, 10, 7 (copa y basto), 6, 5 y 4.\n\n"
          "**La mano:** se juega una carta por vez y gana quien se lleva dos de las tres vueltas. Sin cantar nada vale 1 punto.\n\n"
          "**Los cantos**\n"
          "- Truco, 2 puntos. Retruco, 3. Vale cuatro, 4. Si el otro no quiere, te llevás lo que valía antes.\n"
          "- Envido, 2 puntos, en la primera vuelta: gana el que suma más. Dos cartas del mismo palo son 20 más sus números; 10, 11 y 12 valen 0. Con una pieza se suma lo que vale (2: 30, 4: 29, 5: 28, 11 y 10: 27) más tu otra carta más alta.\n"
          "- Flor, 3 puntos: tres cartas del mismo palo, dos piezas, o una pieza y dos del mismo palo.\n\n"
          "Se juega a 30 o a 40 puntos, según lo que arreglen antes. Algunas reglas cambian de una casa a otra.")
_PIDE_TRUCO = re.compile(r"(?:(?:como|explicame como|ensename como|decime como) (?:se juega|jugar|juego)|(?:las |cuales son las |explicame las )?reglas|(?:ensename|explicame)(?: a jugar)?|quiero aprender a jugar|como son las reglas) ?(?:al?|del?|el)? ?truco(?: uruguayo| con muestra)?(?: (?:en|de) uruguay)?")


_CARNE = re.compile(rf"\b(?:cuant[ao]s? (?:kilos? de )?(?:carne|asado)|cuantos kilos)\b.*?\b(?:para|somos) ({_W})(?: (?:personas?|adultos?)\b|\W*$)|"
                    rf"\b(?:asado|parrillada) para ({_W}) (?:personas?|adultos?)\b.*\bcuant[ao]s? (?:kilos? de )?(?:carne|asado|compro|kilos?)\b")


def _asado(p):
    '''«Un asado para 10 personas, ¿cuánta carne compro?»: medio kilo con hueso por adulto, la cuenta de siempre.'''
    if not re.search(r"\b(?:asado|parrilla|parrillada)\b", p) or not (m := _CARNE.search(p + " ")):
        return None
    n = numero(m[1] or m[2])
    c = re.search(rf"\b({_W}) (?:niños|ninos|chicos|gurises|nenes)\b", p)
    chicos = numero(c[1]) if c and c[1] != (m[1] or m[2]) else 0
    if not n or n.denominator != 1 or n > 500 or chicos is None:
        return None
    kilos = (n + Fraction(chicos) / 2) / 2
    return (f"Unos {escrito(kilos, 2)} kilos de carne con hueso: medio kilo por adulto" + (" y un cuarto por chico" if chicos else "") + f". Si es todo pulpa, alcanza con {escrito(kilos * 4 / 5, 2)}. "
            f"Los chorizos van aparte, uno por persona: {escrito(n + chicos)}. Si comen mucho o no hay picada, sumale un kilo.")


def _aguinaldo(p):
    """La IA lo explicaba mal (dividía entre 2): es plata de la persona, va con la cuenta de la ley."""
    if re.fullmatch(r"(?:me (?:explicas|decis) )?(?:como|de que manera) (?:se )?(?:calcul[oa]|calculan|sac[oa]|hace|hago|saco) (?:la cuenta (?:de|del) )?(?:el |mi |un )?(?:medio )?aguinaldo(?: en uruguay)?|que es (?:el |un )?(?:medio )?aguinaldo(?: en uruguay)?", p.strip(" ¿?.!")):
        return ("En Uruguay es la doceava parte de lo que cobraste: sumás todo lo del semestre, antes de los descuentos, y lo dividís entre 12.\n\nEl de junio cuenta de diciembre a mayo. El de diciembre, de junio a noviembre.\n\n"
                "Ejemplo: con $ 40.000 por mes son $ 240.000 en seis meses. Dividido 12, te tocan $ 20.000. En la mano es un poco menos, por los descuentos.\n\nSi me decís cuánto cobrás por mes, te hago la cuenta.")
    if re.fullmatch(r"(?:me (?:explicas|decis) )?(?:como|de que manera) (?:se )?(?:calcul[oa]|calculan|sac[oa]|hace|hago|paga) (?:el |mi |un )?salario vacacional(?: en uruguay)?|que es (?:el )?salario vacacional(?: en uruguay)?|cuanto (?:es|me (?:toca|corresponde) de) (?:el )?salario vacacional(?: en uruguay)?", p.strip(" ¿?.!")):
        return ("En Uruguay es plata aparte, para disfrutar la licencia: lo que te queda en la mano por un día de trabajo, por los días de licencia que te tomás. Se paga antes de salir.\n\n"
                "Si cobrás por mes, un día es tu sueldo líquido dividido 30. Ejemplo: con $ 36.000 en la mano, un día son $ 1.200. Por 20 días de licencia, $ 24.000.\n\nEs lo mínimo de la ley 16.101. Tu convenio puede mejorarlo.")
    if re.fullmatch(r"(?:cuant[oa]s? )(?:dias )?(?:de )?(?:licencia|vacaciones)?(?: ?(?:me )?(?:corresponden?|tocan?|tengo|hay|dan|son))(?: (?:de|por|en) (?:licencia|vacaciones|ley))*(?: (?:al|por|en el) ano| anual(?:es)?)?(?: en uruguay)?", x := p.strip(" ¿?.!")) and re.search(r"\blicencia\b", x):
        return ("En Uruguay, si trabajás para una empresa privada, son 20 días por año como mínimo, pagos. Los feriados no se cuentan.\n\nCon más de 5 años en la misma empresa se suma un día por cada 4 años de antigüedad. Si trabajaste menos de un año, te toca la parte de ese tiempo.\n\n"
                "Es lo de la ley 12.590. Tu convenio puede darte más.")
    x = re.sub(r" en uruguay$", "", p.strip(" ¿?.!"))
    if re.fullmatch(r"(?:me (?:explicas|decis) )?(?:cuanto|como) (?:se (?:paga|pagan|calcula|calculan|cobra|cobran)|es|vale|valen|son|me (?:pagan|tienen que pagar)|calculo) (?:la |las |mis )?horas? extras?(?: (?:en|los|un) (?:feriados?|domingos?))?", x):
        return ("En Uruguay la hora extra se paga el doble: tu hora común más un 100 %. Si es un feriado o tu día de descanso en que no se trabaja, el recargo es del 150 %: dos horas y media.\n\nEjemplo: si tu hora vale $ 200, la extra son $ 400, y en feriado o descanso, $ 500.\n\n"
                "Como máximo son 8 por semana, y tenés que estar de acuerdo. Hay excepciones, y tu convenio puede pagarlas mejor. Es lo de la ley 15.996, para la actividad privada.")
    if re.fullmatch(r"(?:me (?:explicas|decis) )?(?:como (?:se )?(?:calcul[oa]|calculan|saco|hace|hago|paga|pagan|es|funciona) (?:la cuenta (?:de|del) )?(?:el |la |mi |un |una )?(?:indemnizacion(?: por)? )?despido|cuanto (?:es|me (?:toca|corresponde|pagan|tienen que pagar)|se paga) (?:de |por |por el |el )?(?:indemnizacion(?: por)? )?(?:despido|si me (?:echan|despiden))|(?:me (?:echaron|despidieron),? )?(?:cuanto|que) me (?:corresponde|toca|tienen que pagar)(?: (?:si|cuando) me (?:echan|despiden|echaron|despidieron))|me (?:echaron|despidieron)(?: del trabajo)?,? (?:cuanto|que) me (?:corresponde|toca|tienen que pagar)|que es (?:la )?indemnizacion por despido)", x):
        return ("En Uruguay, si cobrás por mes: un mes de sueldo por cada año trabajado, y la parte de año cuenta como uno entero. El tope es de 6 meses.\n\nEjemplo: con 2 años y 3 meses y $ 40.000 por mes, son 3 meses: $ 120.000. A eso se le suma una parte del aguinaldo y de la licencia, así que da algo más.\n\n"
                "Aparte te tienen que pagar lo que ya ganaste: los días trabajados, el aguinaldo, la licencia que no tomaste y el salario vacacional.\n\nSi cobrás por día, depende de cuántos días trabajaste en el año. Si te echan por notoria mala conducta, no se paga la indemnización. "
                "Hay casos con reglas propias, como embarazo o enfermedad: antes de firmar algo, consultá gratis en el Ministerio de Trabajo.")
    if re.fullmatch(r"(?:me (?:explicas|decis) )?(?:como (?:pido|se pide|saco|tramito|hago para (?:pedir|cobrar)|funciona|es|cobro) (?:el |al )?|cuanto (?:es|se cobra|me pagan|cobro|dura|tiempo (?:es|dura))(?: (?:de|por|en|con))? (?:el )?|que es (?:el )?|me corresponde (?:el )?|cuantos meses (?:es|son|dura|me dan)(?: de)? (?:el )?)(?:seguro de (?:paro|desempleo)|seguro por desempleo|subsidio por desempleo)", x):
        return ("En Uruguay lo paga el BPS si te despiden, te suspenden o te bajan las jornadas. Si renunciás, no corresponde.\n\nSe pide dentro de los 30 días, desde los servicios en línea del BPS. Si te pasás, perdés los meses que ya corrieron.\n\n"
                "Si cobrás por mes y te despidieron: hace falta haber trabajado 6 meses en el último año. Dura hasta 6 meses y baja de a poco: 66 % de tu sueldo promedio el primer mes, 57, 50, 45, 42 y 40 % el sexto. Si tenés familia a cargo puede sumarse un 20 %, y hay un tope.\n\n"
                "Si cobrás por día se cuenta en jornales: hacen falta 150. Con más de 50 años puede durar más. Lo que te toca a vos te lo dice el BPS.")


# Sin el tema, la IA elegía uno cualquiera y llenaba de fechas inventadas.
_DIA = r"(?: (?:para )?(?:el |la |este |esta )?(?:lunes|martes|miercoles|jueves|viernes|sabado|domingo|manana|pasado manana|semana que viene|proxima semana|hoy))?"
PIDIO_TEMA = "Dale, lo preparamos. ¿Qué tema entra"
_SIN_TEMA = re.compile(r"(?:hola |che |ayuda |ayudame )?(?:" + _DIA.replace("(?: ", "(?:", 1).removesuffix("?") + r" )?(?:tengo|tenemos|hay) (?:un |una )?(?:escrito|prueba|examen|parcial|oral)" + _DIA +
                       r"(?: de (?P<materia>historia|biologia|matematicas?|fisica|quimica|geografia|literatura|ingles|filosofia|ciencias|lengua|espanol|idioma espanol|ciencias sociales|ciencias naturales))?" + _DIA)


def contestar(texto, ahora=None, azar=None, pais="", dichos=()):
    """La respuesta, o None si es para la IA. `pais`: los feriados son los de Uruguay. `dichos`: lo que Timai ya contestó en la charla."""
    texto = str(texto or "").strip()
    if not texto or len(texto) > 1600:
        return None
    p = re.sub(r"^timai[, ]+", "", llano(texto))
    if r := _sorteos(p, texto, azar or random.SystemRandom()):
        return r
    if r := chistes.contestar(p, azar or random.SystemRandom(), dichos):
        return r
    if r := repartir.contestar(p, texto):
        return r
    if len(p) > 140 or "\n" in texto:
        return None
    if m := _SIN_TEMA.fullmatch(p.strip(" .!?¿¡")):
        materia = " de " + {"biologia": "biología", "matematica": "matemática", "matematicas": "matemáticas", "fisica": "física", "quimica": "química", "geografia": "geografía", "ingles": "inglés", "filosofia": "filosofía", "espanol": "español", "idioma espanol": "idioma español"}.get(m["materia"], m["materia"]) if m["materia"] else ""
        return f"{PIDIO_TEMA}{materia}? Decime el tema, o pegá tus apuntes, y elegí: te lo explico cortito o te tomo preguntas."
    if r := cocina.contestar(p):
        return r
    if "dia de la madre" in p and pais != "Uruguay":   # en cada país es otro día
        return None
    hoy = (ahora or datetime.now()).date()
    try:
        return feriados.contestar(p, hoy, pais == "Uruguay") or _fechas(p, hoy) or _deptos(p) or _de_uruguay(p) or _sol(p, hoy, pais == "Uruguay") or (_aguinaldo(p) if pais == "Uruguay" else None) or _asado(p) or _ahorro(p) or _me_dura(p) or _palabra_de_aca(p, pais) or (_TRUCO if _PIDE_TRUCO.fullmatch(p.strip(" ?¿!.")) and (pais == "Uruguay" or "urugua" in p or "muestra" in p) else None) or _plata(p.replace("¿", "")) or _medidas(p) or _otras(p, hoy, texto) or _cuentas(p, texto)
    except (ZeroDivisionError, OverflowError, ValueError):
        return None
