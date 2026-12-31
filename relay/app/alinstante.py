"""Lo que tiene una sola respuesta exacta se contesta al instante, sin IA y sin gastar un mensaje: cuentas, porcentajes, IVA, cuotas, medidas, fechas y
sorteos. Lo usan la PC y el celular (herramientas/compartir.py lo copia al servidor).

`contestar()` solo mira frases enteras: «explicame cuánto es 15 x 12 paso a paso» sigue siendo para la IA.
"""

import ast
import random
import re
import unicodedata
from datetime import date, datetime, timedelta
from fractions import Fraction
from math import isqrt

DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")
FIESTAS = {"navidad": (25, 12), "nochebuena": (24, 12), "nochevieja": (31, 12), "ano nuevo": (1, 1), "fin de ano": (31, 12), "reyes": (6, 1), "san valentin": (14, 2), "halloween": (31, 10), "noche de la nostalgia": (24, 8), "dia del trabajador": (1, 5)}
PALABRAS = {"un": 1, "una": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12,
            "trece": 13, "catorce": 14, "quince": 15, "veinte": 20, "treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60, "setenta": 70, "ochenta": 80, "noventa": 90,
            "cien": 100, "mil": 1000, "medio": Fraction(1, 2), "media": Fraction(1, 2)}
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
    return f"{escrito(n)} {a[1] if n == 1 else a[2]} {_igual(r, d)} {escrito(r, d)} {b[1] if r == 1 else b[2]}." + (" Tomo una taza de 250 ml." if "taza" in a[1] + b[1] else " Tomo cuadras de 100 metros." if "cuadra" in a[1] + b[1] else "")


# ---------------------------------------------------------------- fechas
_MES = "|".join([llano(x) for x in MESES] + ["setiembre"])
_FECHA = rf"(?:(?P<d>\d{{1,2}}|1ro|primero) de (?P<m>{_MES})(?: (?:de |del )?(?P<y>\d{{4}}))?|(?P<f>{'|'.join(FIESTAS)}))"


def _la_fecha(m, hoy, adelante=True):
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
    if m := re.fullmatch(rf"{_PIDE}(?:en |a )?que dia (?:de la semana )?(?P<v>cae|caera|cayo|es|fue|sera|va a ser|era) (?:el |la )?(?:dia (?:de |del )?)?{_FECHA}", p):
        f = _la_fecha(m, hoy, m["v"] not in ("cayo", "fue", "era"))
        return f"{'Es hoy' if f == hoy else 'Fue' if f < hoy else 'Cae'}{',' if f == hoy else ''} {_larga(f)}." if f else None
    if m := re.fullmatch(rf"{_PIDE}que (?:dia|fecha) (?:es|sera|va a ser|cae|fue|era) (?P<v>en|dentro de|hace) (?P<n>{_W}) (?P<u>dias?|semanas?)", p):
        n = numero(m["n"])
        if n is None or n.denominator != 1 or n > 40000:
            return None
        return ("Fue" if m["v"] == "hace" else "Es") + f" {_larga(hoy + timedelta(days=int(n) * (7 if m['u'][0] == 's' else 1) * (-1 if m['v'] == 'hace' else 1)))}."
    if m := re.fullmatch(r"(?:es |fue |sera )?(?:el |el ano )?(\d{4}) (?:es |fue |sera )?(?:un ano )?bisiesto|(?:es |fue |sera )(?:el ano |el )?(\d{4}) (?:un ano )?bisiesto", p):
        a = int(m[1] or m[2])
        return f"{'Sí' if a % 4 == 0 and (a % 100 or a % 400 == 0) else 'No'}, {a} {'es' if a % 4 == 0 and (a % 100 or a % 400 == 0) else 'no es'} bisiesto." if a else None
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


def contestar(texto, ahora=None, azar=None):
    """La respuesta, o None si es para la IA."""
    texto = str(texto or "").strip()
    if not texto or len(texto) > 1600:
        return None
    p = re.sub(r"^timai[, ]+", "", llano(texto))
    if r := _sorteos(p, texto, azar or random.SystemRandom()):
        return r
    if len(p) > 140 or "\n" in texto:
        return None
    hoy = (ahora or datetime.now()).date()
    try:
        return _fechas(p, hoy) or _plata(p.replace("¿", "")) or _medidas(p) or _cuentas(p, texto)
    except (ZeroDivisionError, OverflowError, ValueError):
        return None
