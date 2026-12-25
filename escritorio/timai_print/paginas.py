"""Páginas que Timai hace en el chat: encontrarlas en el texto y cambiarles un pedazo sin escribirlas de nuevo.

La IA gratis acepta pedidos cortos, así que para cambiar una página ya hecha devuelve solo lo que cambia:

    ```cambios
    <<<<
    texto que está ahora
    ====
    texto nuevo
    >>>>
    ```

`aplicar()` lo pone en la última versión y la respuesta se guarda con la página entera.
"""

import difflib
import re

PAGINA = re.compile(r"```(html|svg)[^\n]*\n(.*?)(?:\n```|\Z)", re.S | re.I)
CAMBIOS = re.compile(r"```cambios[^\n]*\n(.*?)(?:\n```|\Z)", re.S | re.I)
_PARCHE = re.compile(r"<{4,}[ \t]*\n(.*?)\n?={4,}[ \t]*\n(.*?)\n?>{4,}", re.S)


def ultima(texto):
    """(lengua, código) de la última página de un mensaje, o None."""
    m = list(PAGINA.finditer(texto or ""))
    return (m[-1].group(1).lower(), m[-1].group(2)) if m else None


def con_marco(texto):
    """A veces la IA manda los pedazos <<<< ==== >>>> sin abrir el bloque ```cambios (o en uno sin nombre): se lo pone."""
    if CAMBIOS.search(texto) or not _PARCHE.search(texto):
        return texto
    todos = list(_PARCHE.finditer(texto))
    antes, medio, despues = texto[:todos[0].start()], texto[todos[0].start():todos[-1].end()], texto[todos[-1].end():]
    antes, despues = re.sub(r"```[^\n`]*\n\s*\Z", "", antes), re.sub(r"\A\s*\n```", "", despues)
    return f"{antes.rstrip()}\n\n```cambios\n{medio}\n```\n{despues.lstrip()}".strip()


def nombre(codigo):
    codigo = codigo[:5000]
    m = re.search(r"<title[^>]*>(.*?)</title>", codigo, re.S | re.I) or re.search(r"<h1[^>]*>(.*?)</h1>", codigo, re.S | re.I)
    return " ".join(re.sub(r"<[^>]+>", "", m.group(1)).split())[:60] if m else "Página"


def resumir(texto):
    """El mensaje sin el código, para no gastar en repetir versiones viejas."""
    return PAGINA.sub(lambda m: f"[Acá hice la página «{nombre(m.group(2))}»]", texto)


def recortar(codigo, tope):
    """Si la página no entra, deja el principio y el final."""
    if len(codigo) <= tope:
        return codigo
    ini = int(tope * 0.6)
    return codigo[:ini] + "\n<!-- (acá falta una parte del medio: no la cambies) -->\n" + codigo[-(tope - ini):]


# ---------------------------------------------------------------- cambiar un pedazo: igual en el chat y en Código
class NoUbicado(Exception):
    """`pista`: lo que hay que mostrarle a la IA para que lo intente una vez más (pocas letras)."""

    def __init__(self, motivo, pista=""):
        super().__init__(motivo)
        self.pista = pista


def _renglon(codigo, i):
    return codigo.count("\n", 0, i) + 1


def ubicar(codigo, viejo):
    """(ini, fin) del único lugar donde está `viejo`. Tolera sangría, espacios y algún carácter mal copiado, nunca dos lugares."""
    v = viejo.strip("\n")
    if not v.strip():
        raise NoUbicado("vacío")
    n = codigo.count(v)
    if n == 1:
        i = codigo.index(v)
        return i, i + len(v)
    if n > 1:
        lugares = [m.start() for m in re.finditer(re.escape(v), codigo)][:4]
        raise NoUbicado(f"está {n} veces", "\n---\n".join(codigo[max(0, i - 160):i + len(v) + 80] for i in lugares))
    flojo = [m.span() for m in re.finditer(r"\s+".join(map(re.escape, v.split())), codigo)][:2]
    if len(flojo) == 1:
        return flojo[0]
    if flojo:
        raise NoUbicado("está varias veces", "\n---\n".join(codigo[max(0, a - 160):b + 80] for a, b in flojo))
    # se copió con algún error: el tramo más parecido, si es muy parecido y no hay otro
    lineas, k = codigo.split("\n"), v.count("\n") + 1
    inicio = [0]
    for r in lineas:
        inicio.append(inicio[-1] + len(r) + 1)
    corto = " ".join(v.split())
    parecidos = sorted(((difflib.SequenceMatcher(None, corto, " ".join(" ".join(lineas[i:i + k]).split()), autojunk=False).ratio(), i)
                        for i in range(len(lineas) - k + 1)), reverse=True)[:3]
    if not parecidos:
        raise NoUbicado("no está")
    (r, i), otro = parecidos[0], next((x for x, j in parecidos[1:] if abs(j - parecidos[0][1]) >= k), 0)
    if r >= 0.93 and otro < 0.85:
        return inicio[i], inicio[i + k] - 1
    raise NoUbicado("no está", "\n".join(lineas[max(0, i - 3):i + k + 3])[:900])


def cambiar(codigo, viejo, nuevo):
    a, b = ubicar(codigo, viejo)
    nuevo = nuevo.strip("\n")
    falta = re.match(r"[ \t]*", codigo[codigo.rfind("\n", 0, a) + 1:a + 200]).group(0)   # la sangría del lugar, si el pedazo nuevo vino sin ella
    if "\n" in nuevo and falta and not any(r.startswith(falta) for r in nuevo.split("\n")[1:] if r.strip()):
        nuevo = nuevo.replace("\n", "\n" + falta)
    return codigo[:a] + nuevo + codigo[b:]


# ---------------------------------------------------------------- mandar solo lo que hace falta
_BLOQUE = re.compile(r"<style\b[^>]*>(.*?)</style\s*>|<script\b[^>]*>(.*?)</script\s*>", re.S | re.I)


def _por_llaves(t, base, tope=1500):
    """Corta CSS o JS por reglas, funciones y sentencias; si una es muy larga (todo adentro de una función), corta un nivel más adentro."""
    hondo, cortes = 0, []   # (dónde, qué tan adentro) de cada renglón
    for m in re.finditer(r"/\*.*?\*/|//[^\n]*|\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`|[{}()\[\]]|\n", t, re.S):
        c = m.group(0)
        if c in "{([":
            hondo += 1
        elif c in "})]":
            hondo = max(0, hondo - 1)
        elif c == "\n":
            cortes.append((m.start(), hondo))

    def partir(a, b, nivel):
        piezas, ini = [], a
        for i, h in cortes + [(len(t), 0)]:
            if a < i <= b and (h <= nivel or i == b) and t[ini:i].strip():
                piezas += partir(ini, i, nivel + 1) if i - ini > tope and nivel < 4 else [(base + ini, base + i)]
                ini = min(i + 1, b)
        return piezas or ([(base + a, base + b)] if t[a:b].strip() else [])
    return partir(0, len(t), 0)


def _por_html(t, base, tope=700):
    piezas, ini = [], 0
    for m in re.finditer(r"\n", t):
        if m.start() - ini >= tope or (m.start() - ini > 200 and re.match(r"\s{0,6}<(section|header|footer|main|nav|article|div|form|canvas)\b", t[m.end():m.end() + 40])):
            piezas.append((base + ini, base + m.start()))
            ini = m.end()
    if t[ini:].strip():
        piezas.append((base + ini, base + len(t)))
    return piezas


def pedazos(codigo):
    r, ult = [], 0
    for m in _BLOQUE.finditer(codigo):
        r += [(a, b, "html") for a, b in _por_html(codigo[ult:m.start()], ult)]
        g = 1 if m.group(1) is not None else 2
        r += [(a, b, "css" if g == 1 else "js") for a, b in _por_llaves(m.group(g), m.start(g))]
        ult = m.end()
    return r + [(a, b, "html") for a, b in _por_html(codigo[ult:], ult)]


VACIAS = set("para pero como esta este esto todo toda mas más que con una uno los las del por sin hace haceme pone poné cambia cambiá agrega agregá quiero pagina página parte mismo sea".split())
PISTAS = {"css": r"color|fondo|grande|chic|letra|tama|margen|espacio|redond|sombra|centr|ancho|alto|anima|lind|oscur|clar|estilo",
          "js": r"anda|funcion|error|clic|click|toc|apret|sonid|nivel|punt|veloc|rapid|lent|suma|cuent|tiempo|guard|jueg",
          "html": r"text|t[íi]tulo|dec[ií]|frase|agreg|bot[óo]n|secci|men[úu]|foto|lista"}


def palabras(t):
    return {p for p in re.findall(r"[a-záéíóúñü_-][\wáéíóúñü-]{2,}", t.lower())} - VACIAS


def a_medida(codigo, pedido, senalado="", renglon=0, tope=3600):
    """Si la página entra, va entera. Si no: un índice y los pedazos que tienen que ver con el pedido. Devuelve (texto, cuántos pedazos fueron)."""
    if len(codigo) <= tope:
        return codigo, 0
    ps, quiere = pedazos(codigo), palabras(pedido)
    marcas = set(re.findall(r"(?:id|class)=[\"']([^\"']+)", senalado))
    marcas = {x for m in marcas for x in m.split()}
    puntos = []
    for n, (a, b, tipo) in enumerate(ps):
        t = codigo[a:b]
        p = 3 * len(quiere & palabras(t)) + 6 * sum(bool(re.search(rf"[.#\"' ]{re.escape(m)}\b", t)) for m in marcas)
        p += 2 * bool(re.search(PISTAS[tipo], pedido, re.I)) + (4 if tipo == "css" and re.search(r":root|^\s*(body|html|\*)\b", t) else 0)
        if senalado and senalado[:60].strip() and " ".join(senalado.split())[:60] in " ".join(t.split()):
            p += 20
        if renglon and _renglon(codigo, a) - 2 <= renglon <= _renglon(codigo, b) + 2:
            p += 30
        puntos.append((p / (1 + (b - a) / 1500), n))
    indice = "\n".join(f"{n}. {t} {' '.join(codigo[a:b].split())[:46]}" for n, (a, b, t) in enumerate(ps))[:tope // 3]
    libre, van = tope - len(indice), set()
    for p, n in sorted(puntos, key=lambda x: (-x[0], x[1])):
        largo = ps[n][1] - ps[n][0]
        if p > 0 and largo <= libre:
            van.add(n)
            libre -= largo + 12
    return "Índice de la página:\n" + indice + "\n\nPedazos completos:\n" + "\n".join(f"[{n}]\n{codigo[ps[n][0]:ps[n][1]]}" for n in sorted(van)), len(van)


def coser(a, b, tope=400):
    """Une lo que se cortó con lo que sigue, sacando lo que la IA repitió al retomar."""
    for n in range(min(tope, len(a), len(b)), 11, -1):
        if a.endswith(b[:n]):
            return a + b[n:]
    return a + b


def aplicar(texto, pagina, pistas=None):
    """Cambia los bloques ```cambios del texto por la página completa. Devuelve (texto, aplicados, fallidos). En `pistas` (una lista)
    va dejando qué no encontró y cómo es esa parte de verdad, para que la IA lo intente una vez más."""
    lengua, codigo = pagina
    bien, mal, bloques = 0, 0, CAMBIOS.findall(texto)
    for bloque in bloques:
        for viejo, nuevo in _PARCHE.findall(bloque):
            if re.search(r"^\s*(?:<{4,}|={4,}|>{4,})\s*$", viejo + "\n" + nuevo, re.M):   # mezcló dos pedazos: las marcas quedarían escritas en la página
                mal += 1
                continue
            try:
                codigo, bien = cambiar(codigo, viejo, nuevo), bien + 1
            except NoUbicado as e:
                mal += 1
                if pistas is not None:
                    pistas.append((viejo[:1500], nuevo[:3000], e.pista[:1500]))
    if not bien:
        return texto, 0, mal
    resto = re.sub(r"\n{3,}", "\n\n", CAMBIOS.sub("", texto)).strip()
    return f"{resto or 'Listo, lo cambié.'}\n\n```{lengua}\n{codigo}\n```", bien, mal
