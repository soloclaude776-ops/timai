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


def contestar(p, original=""):
    """`p` viene en minúsculas y sin tildes. None si no es un reparto entre personas con nombre."""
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
