"""«Ana puso 1200, Juan 800 y Pedro nada, ¿cómo quedamos?»: cuánto le toca a cada uno y quién le paga a quién, con la menor cantidad de pagos posible. Sin IA. Lo usan la PC y el celular."""

import re

_PIDE = re.compile(r"\b(?:como quedamos|quien (?:le )?(?:debe|paga|tiene que)|cuanto (?:le toca|pone|debe|paga|toca)|cuanto (?:es |seria )?(?:para |por )?cada uno|divid\w+|repart\w+|hace(?:me)? (?:las )?cuentas|saca(?:me)? (?:las )?cuentas|a mano|ajustar cuentas)\b")
_PLATA = r"\$? ?(?P<v>\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?|\d+(?:[.,]\d{1,2})?)(?P<mil> ?mil)?(?: pesos)?(?: (?:en|de|para|por) [^,;:\d]{2,40}?)?"
_VERBO = r"(?:puso|pago|gasto|aporto|compro|puse|pague|gaste|aporte|compre)"
_RENGLON = re.compile(rf"(?P<n>[a-zñ]+(?: (?!{_VERBO}\b|no\b)[a-zñ]+)?) (?:(?P<no>no {_VERBO}(?: nada)?|(?:{_VERBO} )?(?:nada|cero))|(?:{_VERBO} )?{_PLATA})")
_NO_NOMBRE = {"cuenta", "total", "somos", "eramos", "fuimos", "gastamos", "salio", "entre", "cada", "uno", "otro", "la", "el", "los", "las", "un", "una", "que", "asado", "cena", "hoy", "ayer", "me", "te", "se", "producto", "iva", "vendi"}


def pagos(puso):
    """{nombre: centavos que puso} → (lo que le toca a cada uno, [(quién paga, a quién, centavos)]). Los centavos que sobran al dividir los absorben los que más pusieron."""
    total, n = sum(puso.values()), len(puso)
    cada, resto = divmod(total, n)
    orden = sorted(puso, key=lambda k: -puso[k])
    saldo = {k: puso[k] - cada - (1 if i < resto else 0) for i, k in enumerate(orden)}
    hechos = []
    while True:
        debe, cobra = min(saldo, key=saldo.get), max(saldo, key=saldo.get)
        if saldo[debe] >= 0 or saldo[cobra] <= 0:
            return total / n, hechos
        justo = next((k for k in saldo if saldo[k] == -saldo[debe]), cobra)   # si a alguien se le debe exactamente eso, se salda de una
        v = min(-saldo[debe], saldo[justo])
        saldo[debe] += v
        saldo[justo] -= v
        hechos.append((debe, justo, v))


def _pesos(c):
    c = round(c)
    t = f"${c // 100:,}".replace(",", ".")
    return t + (f",{c % 100:02d}" if c % 100 else "")


_NUM = {w: i for i, w in enumerate("cero un dos tres cuatro cinco seis siete ocho nueve diez once doce".split())} | {"uno": 1, "una": 1}
_K = rf"(?:\d{{1,2}}|{'|'.join(_NUM)})"
_M = r"\$? ?(?P<{0}>\d{{1,3}}(?:\.\d{{3}})+(?:,\d{{1,2}})?|\d+(?:[.,]\d{{1,2}})?)(?P<{0}m> ?mil\b)?(?! ?(?:personas|amigos|%|por ciento))"
_COSA = r"(?:alcohol|bebidas?|vinos?|cervezas?|birras?|fernet|tragos?|carne|asado|postres?|helados?|tortas?|picada|pizzas?|entradas?|cafes?)"
_SIN_ESO = re.compile(rf"\b(?P<k>{_K}|(?!que\b|y\b|pero\b|ya\b|se\b|eso\b)[a-zñ]{{3,}}|yo) (?:personas? |amig[oa]s? )?(?:de (?:ellos|nosotros) )?(?:no|ni) (?:tom\w+|beb\w+|com\w+|pid\w+|prob\w+|quis\w+)(?: (?:nada de )?(?:el |la |los |las )?(?P<que>{_COSA}))?\b")
_ESO = re.compile(rf"\b(?:el|la|los|las|de|del|en) (?P<que>{_COSA})(?: (?:aparte|fue|fueron|eran?|salio|salieron|costo|costaron|sale|son|gastamos|hubo))?(?: de)? {_M.format('v')}|{_M.format('w')}(?: pesos)? (?:era[n]? |fue(?:ron)? |son )?(?:de |del |en |por )(?:el |la |los |las )?(?P<que2>{_COSA})")
_ENTRE = re.compile(rf"\b(?:somos|eramos|fuimos|entre)(?: los| las)? (?P<n>{_K})\b")


def _monto(t, mil):
    return round(float(t.replace(".", "").replace(",", ".") if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?", t) else t.replace(",", ".")) * 100) * (1000 if mil else 1)


def _con_excepcion(p):
    """«3840 entre 6, uno no tomó alcohol y el alcohol salió 900»: lo de todos se divide entre todos y lo otro solo entre quienes lo consumieron. De memoria la IA daba un saldo negativo."""
    n, no, eso = _ENTRE.search(p), _SIN_ESO.search(p), _ESO.search(p)
    if not (n and no and eso):
        return None
    if no["k"] not in _NUM and not no["k"].isdigit() and (no["k"] in _NO_NOMBRE or no["k"] in {"nadie", "casi", "quien", "gente"} or not re.search(r"(?:no|ni) (?:tom[oe]|beb(?:io|i)|com(?:io|i)|pid(?:io|i)|pedi|prob[oe]|quis[oe])\b", no[0])):   # «los chicos no comieron» no se sabe cuántos son
        return None
    k = lambda t: int(t) if t.isdigit() else _NUM.get(t, 1)   # un nombre es una persona
    n, fuera = k(n["n"]), k(no["k"])
    que = eso["que"] or eso["que2"]
    parte = _monto(eso["v"] or eso["w"], eso["vm"] or eso["wm"])
    resto = _ENTRE.sub(" ; ", p[:eso.start()] + " ; " + p[eso.end():], count=1)
    resto = _SIN_ESO.sub(" ; ", resto, count=1)
    montos = [_monto(m["v"], m["vm"]) for m in re.finditer(_M.format("v"), resto)]
    if len(montos) != 1 or not 0 < fuera < n or not parte:   # falta un dato o sobra plata: no se adivina
        return None
    aparte = bool(re.search(r"\b(?:aparte|ademas|sin contar|no incluye|mas el|mas la)\b", p))
    total = montos[0] + (parte if aparte else 0)
    if parte >= total or no["que"] and no["que"].rstrip("s") != que.rstrip("s") and {no["que"], que} & {"carne", "asado", "postre", "postres", "helado", "torta", "picada", "pizza", "pizzas"}:
        return None
    de_todos = total - parte
    base, extra = de_todos / n, parte / (n - fuera)
    come = not re.search(r"alcohol|bebida|vino|cerveza|birra|fernet|trago|cafe", que)
    return (f"{('Quien no comió' if come else 'Quien no tomó') if fuera == 1 else ('Quienes no comieron' if come else 'Quienes no tomaron')}: **{_pesos(base)}**{'' if fuera == 1 else ' cada uno'}. {'El otro' if n - fuera == 1 else f'Los otros {n - fuera}'}: **{_pesos(base + extra)}**{'' if n - fuera == 1 else ' cada uno'}.\n\n"
            f"- Lo de todos: {_pesos(total)} − {_pesos(parte)} = {_pesos(de_todos)}, entre {n}: {_pesos(base)}\n- Lo otro ({que}): {_pesos(parte)} entre {n - fuera}: {_pesos(extra)}"
            + ("" if aparte else f"\n\nConté que los {_pesos(parte)} ya están adentro de los {_pesos(total)}."))


def contestar(p, original=""):
    """`p` viene en minúsculas y sin tildes. None si no es un reparto entre personas."""
    if len(p) <= 300 and (r := _con_excepcion(p)):
        return r
    if len(p) > 600 or not _PIDE.search(p) or not re.search(r"\d", p):
        return None
    escritos = {}
    for w in re.findall(r"[^\W\d_]+", original):
        escritos.setdefault("".join(_plano(c) for c in w.lower()), w)
    sin = re.sub(r"[¿?¡!()\"«»]", " ", p)
    puso, cuantos = {}, 0
    if m := re.search(r"\b(?:somos|eramos|fuimos|entre) (?:los |las )?(\d{1,2})\b", sin):
        cuantos = int(m[1])
        sin = sin[:m.start()] + "," + sin[m.end():]
    for parte in re.split(r"\s*(?:,(?!\d)|;|:|\n|\.(?= |$)|\by\b|\be\b(?= [a-z]+ (?:puso|no|nada|\d)))\s*", sin):
        parte = re.sub(r"^(?:que |si |a |entonces |pero )+", "", parte.strip())
        m = _RENGLON.fullmatch(parte)
        if not m:
            if parte and re.search(r"\d", parte):   # hay plata que no se entendió: no se inventa la cuenta
                return None
            continue
        n = m["n"]
        if set(n.split()) & _NO_NOMBRE or re.search(r"\b(?:no|nada)\b", n):
            return None
        v = 0
        if not m["no"]:
            v = round(float(m["v"].replace(".", "").replace(",", ".") if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?", m["v"]) else m["v"].replace(",", ".")) * 100) * (1000 if m["mil"] else 1)
        nombre = "Vos" if n == "yo" else " ".join((w := escritos.get(x, x))[:1].upper() + w[1:] for x in n.split())
        puso[nombre] = puso.get(nombre, 0) + v
    if len(puso) < 2 or not sum(puso.values()) or sum(puso.values()) > 10 ** 13 or cuantos and cuantos < len(puso):
        return None
    faltan = max(0, cuantos - len(puso))
    if faltan > 40:
        return None
    for i in range(faltan):
        puso["El que falta" if faltan == 1 else f"Persona {len(puso) + 1}"] = 0
    cada, l = pagos(puso)
    t = f"Son {_pesos(sum(puso.values()))} entre {len(puso)}: {_pesos(cada)} cada uno."
    if not l:
        return t + " Ya están a mano."
    return t + "\n\n" + "\n".join(f"- {'Vos le pagás' if a == 'Vos' else a + ' te paga' if b == 'Vos' else a + ' le paga'} {_pesos(v)}{'' if b == 'Vos' else ' a ' + b}" for a, b, v in l)


def _plano(c):
    return {"á": "a", "é": "e", "í": "i", "ó": "o", "ú": "u", "ü": "u"}.get(c, c)
