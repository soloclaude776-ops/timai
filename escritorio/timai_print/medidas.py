"""Lo que se vende por kilo, por litro, por metro o por docena: «250 gramos de queso a 480 el kilo» son $120, no $120.000.

Acomoda la frase antes de leerla: deja la cantidad en números y el total ya sacado. Lo demás del programa no se entera.
"""

import re

from . import negocio as N

NOMBRES = {"kg": ("kilo", "kilos"), "l": ("litro", "litros"), "m": ("metro", "metros")}
_CLASES = {"kg": (r"kilos?|kgs?|k", 1), "g": (r"gramos?|grs?|g", 0.001), "l": (r"litros?|lts?|l", 1), "ml": (r"mililitros?|ml|cc", 0.001), "m": (r"metros?|mts?|m", 1), "cm": (r"centimetros?|cm", 0.01), "docena": (r"docenas?", 1)}
_DE = {"g": "kg", "ml": "l", "cm": "m"}
_U = "|".join(p for p, _ in _CLASES.values())
_CUARTO = r"(?:un |tres |1 |3 )?cuartos?(?: de)?"
_CUANTO = rf"{_CUARTO}|\d+(?:[.,]\d+)?|{'|'.join(N.CANT)}|medi[oa]"
_MEDIDA = rf"(?<![\w.,])(?:(?P<n>{_CUANTO}) )?(?P<u>{_U})\b(?P<y> y (?:medi[oa]|cuarto|tres cuartos)\b)?"
_CADA = rf"(?:,? (?:a|por|x|en))? {N._N.format('v')} ?(?:(?:el|la|los|las|cada|por|x|c/) ?|/ ?)(?P<cien>100 )?(?P<parte>medi[oa] |{_CUARTO} )?(?P<pu>{_U})\b"
_CON_PRECIO = re.compile(rf"{_MEDIDA} de (?P<que>[^\d$,;]+?){_CADA}")
_CUARTO_SOLO = re.compile(rf"(?<![\w.,])(?P<n>{_CUARTO}) (?P<que>(?!(?:{_U})\b)[^\d$,;]+?){_CADA}")
_SUELTAS = re.compile(rf"(?<![\w.,])(?P<n>\d+|{'|'.join(N.CANT)}) (?P<que>(?!(?:{_U})\b)[^\d$,;]+?){_CADA}")
_SIN_PRECIO = re.compile(rf"{_MEDIDA}(?= de [^\W\d])")
_ENVASE = re.compile(rf"(?P<n>{_CUANTO}) (?P<que>[^\d$,;]+?)(?: (?:a|por))? {N._N.format('v')} (?:el |la |cada |por )(?P<e>bolsa|caja|cajon|paquete|horma|pack|atado|frasco|botella|lata|rollo|balde)s?\b")
_EMPIEZA = re.compile(rf"(?:{_CUANTO}|kilo|litro|metro)\b")


def clase(palabra):
    """«gramos» → ("kg", 0.001): de qué es y cuánto vale."""
    c = next(c for c, (p, _) in _CLASES.items() if re.fullmatch(p, palabra))
    return _DE.get(c, c), _CLASES[c][1]


def de_que(texto):
    """«gramos de queso» → ("kg", 0.001, "queso"), o None."""
    m = re.match(rf"(?P<u>{_U}) de (?P<que>.+)", texto)
    return (*clase(m["u"]), m["que"]) if m and clase(m["u"])[0] in NOMBRES else None


def por_cual(prod):
    return f" el {NOMBRES[prod['unidad']][0]}" if prod["unidad"] in NOMBRES else ""


def _numero(t, fina=True):
    """Lo que se dice de cuántos: «medio», «tres cuartos», «1,250» kilos (que no son mil)."""
    t = (t or "1").strip()
    if t in N.CANT:
        return float(N.CANT[t])
    if t.startswith("medi"):
        return 0.5
    if "cuarto" in t:
        return 0.75 if t[0] in "t3" else 0.25
    return float(t.replace(",", ".")) if fina and t.count(".") + t.count(",") == 1 else N.numero(t)


def _cuantas(m, factor):
    return _numero(m["n"], factor == 1) + {None: 0, "m": 0.5, "c": 0.25, "t": 0.75}[m["y"][3] if m["y"] else None]


def _dicha(n, u):
    """1.5, "kg" → «1,5 kilos». Lo que no entra con dos decimales va en gramos."""
    if u in ("kg", "l", "m") and round(n, 2) != round(n, 3):
        return f"{round(n * 1000)} {'gramos' if u == 'kg' else 'ml'}" if u != "m" else f"{N.corto(round(n * 100, 1))} cm"
    return f"{N.corto(round(n, 2))} {NOMBRES[u][n != 1]}"


def _precio(m):
    """Lo que vale uno entero de lo que dice el precio («a 60 los 100 gramos» son 600 el kilo), y de qué."""
    c, factor = clase(m["pu"])
    return N._valor(m) / ((100 if m["cien"] else 1) * (_numero(m["parte"]) if m["parte"] else 1) * factor), c


def _plata(v):
    return f"{v:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def acomodar(o, neg):
    """La frase lista para leer, o lo que hay que preguntar."""
    p = N.llano(o)
    v = N._VERBO.search(p)
    if not v and _EMPIEZA.match(p) and _CON_PRECIO.match(p):
        o = "vendí " + o
    elif not v:
        return o

    def cambiar(patron, hacer):
        nonlocal o
        for m in reversed(list(patron.finditer(N.llano(o)))):
            if (t := hacer(m)) is not None:
                o = o[:m.start()] + t + o[m.end():]
    que = lambda m: o[m.start("que"):m.end("que")]

    def con_precio(m):
        if not m["n"] and not m["y"]:
            return None
        (c, factor), (vale, de) = clase(m["u"]), _precio(m)
        if c != de or vale <= 0:
            return None
        n = _cuantas(m, factor) * factor
        entero = factor == 1 and n == int(n) and not m["cien"] and not m["parte"]
        if entero:
            return f"{N.corto(n)} {o[m.start('u'):m.end('u')]} de {que(m)} a {_plata(vale)}{' cada uno' if n > 1 else ''}" if c in ("l", "m") else None
        como = o[m.start():m.end("u")] if c == "docena" or (factor != 1 and not m["y"]) else _dicha(n, c)
        return f"{como} de {que(m)} por {_plata(vale * n)}"

    def cuarto(m):
        vale, de = _precio(m)
        return f"{_dicha(_numero(m['n']), de)} de {que(m)} por {_plata(vale * _numero(m['n']))}" if de in NOMBRES else None

    def por_docena(m):
        vale, de = _precio(m)
        return f"{m['n']} {que(m)} por {_plata(vale * _numero(m['n']) / 12)}" if de == "docena" else None

    def sola(m):
        c, factor = clase(m["u"])
        if c not in NOMBRES or not (m["y"] or (m["n"] and (re.match(r"medi|.*cuarto", m["n"]) or (factor == 1 and re.search(r"[.,]\d{3}$", m["n"]))))):
            return None
        return _dicha(_cuantas(m, factor) * factor, c)
    cambiar(_CON_PRECIO, con_precio)
    cambiar(_CUARTO_SOLO, cuarto)
    if (m := _SUELTAS.search(N.llano(o))) and clase(m["pu"])[0] in NOMBRES and _numero(m["n"]) > 1:
        u = NOMBRES[clase(m["pu"])[0]]
        return {"que": "falta", "texto": f"¿Cuántos {u[1]} fueron en total? Decime, por ejemplo: «{'vendí' if N._VERBO.search(N.llano(o))['venta'] else 'compré'} 2,5 {u[1]} de {que(m)} a {_plata(N._valor(m))} el {u[0]}»."}
    cambiar(_SUELTAS, por_docena)
    if m := _ENVASE.search(N.llano(o)):
        if not re.match(rf"{m['e'][:4]}\w*\b", m["que"]):
            unos = "Cuántas" if m["e"][-1] == "a" else "Cuántos"
            return {"que": "falta", "texto": f"¿{unos} {m['e']}{'es' if m['e'][-1] in 'nr' else 's'} fueron? Decime, por ejemplo: «{N._VERBO.search(N.llano(o))['venta'] and 'vendí' or 'compré'} 2 {m['e']}{'es' if m['e'][-1] in 'nr' else 's'} a {_plata(N._valor(m))} cada un{'a' if m['e'][-1] == 'a' else 'o'}»."}
        o = o[:m.end("v")] + " cada uno" + o[m.end():]
    cambiar(_SIN_PRECIO, sola)
    return o


_SE_VENDE = re.compile(r"(?:el |la |los |las )?(?P<que>[^\d$,:]{2,60}?) (?:lo |la |los |las )?(?:se venden?|vendo|vendemos) por (?P<u>kilo|litro|metro|unidad)(?:: (?P<sigue>.+))?|vend(?:o|emos) (?:el |la |los |las )?(?P<que2>[^\d$,:]{2,60}?) por (?P<u2>kilo|litro|metro|unidad)")


def entender(p, o, neg):
    """«El queso lo vendo por kilo»."""
    m = _SE_VENDE.fullmatch(p)
    prod = m and neg.producto(m["que"] or m["que2"])[0]
    if not prod:
        return None
    return {"que": "unidad", "producto": prod["id"], "unidad": {"kilo": "kg", "litro": "l", "metro": "m", "unidad": ""}[m["u"] or m["u2"]], "sigue": o[m.start("sigue"):m.end("sigue")] if m["sigue"] else ""}


def preguntar(q, frase, neg):
    """«Vendí 2 kilos de queso» y Queso tiene un precio que no dice de qué es: se pregunta una vez y queda."""
    x = de_que(N.llano(q))
    prod = x and neg.producto(x[2])[0]
    if not prod or not prod["precio"] or prod["unidad"]:
        return None
    u = NOMBRES[x[0]][0]
    return {"que": "falta", "texto": f"¿Los {neg.plata(prod['precio'])} de «{prod['nombre']}» son por {u}? Si no, decime por cuánta plata fue.", "opciones": [{"texto": f"Sí, por {u}", "frase": f"{prod['nombre']} se vende por {u}: {frase}"}]}


def guardar(neg, pedido):
    neg.a._hacer("UPDATE neg_productos SET unidad=? WHERE id=?", pedido["unidad"], pedido["producto"])
    neg._cambio()
    prod = next(p for p in neg.productos() if p["id"] == pedido["producto"])
    if pedido["sigue"] and (r := N.entender(pedido["sigue"], neg)) and r["que"] != "unidad":
        return neg.hacer(r)
    como = f"por {NOMBRES[pedido['unidad']][0]}" if pedido["unidad"] else "por unidad"
    return {"texto": f"Listo: «{prod['nombre']}» se vende {como}{', a ' + neg.plata(prod['precio']) if prod['precio'] else ''}."}
