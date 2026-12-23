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

import re

PAGINA = re.compile(r"```(html|svg)[^\n]*\n(.*?)(?:\n```|\Z)", re.S | re.I)
CAMBIOS = re.compile(r"```cambios[^\n]*\n(.*?)(?:\n```|\Z)", re.S | re.I)
_PARCHE = re.compile(r"<{4,}[ \t]*\n(.*?)\n?={4,}[ \t]*\n(.*?)\n?>{4,}", re.S)


def ultima(texto):
    """(lengua, código) de la última página de un mensaje, o None."""
    m = list(PAGINA.finditer(texto or ""))
    return (m[-1].group(1).lower(), m[-1].group(2)) if m else None


def nombre(codigo):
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


def _reemplazar(codigo, viejo, nuevo):
    if not viejo.strip():
        return None
    if viejo in codigo:
        return codigo.replace(viejo, nuevo, 1)
    # mismo texto con otra sangría o espacios al final
    renglones, busca = codigo.split("\n"), [r.strip() for r in viejo.strip("\n").split("\n")]
    for i in range(len(renglones) - len(busca) + 1):
        if [r.strip() for r in renglones[i:i + len(busca)]] == busca:
            return "\n".join(renglones[:i] + [nuevo] + renglones[i + len(busca):])
    junto = re.sub(r"\\?\s+", r"\\s+", re.escape(" ".join(viejo.split())))
    m = re.search(junto, codigo)
    return codigo[:m.start()] + nuevo + codigo[m.end():] if m else None


def aplicar(texto, pagina):
    """Cambia los bloques ```cambios del texto por la página completa. Devuelve (texto, aplicados, fallidos)."""
    lengua, codigo = pagina
    bien, mal, bloques = 0, 0, CAMBIOS.findall(texto)
    for bloque in bloques:
        for viejo, nuevo in _PARCHE.findall(bloque):
            r = _reemplazar(codigo, viejo, nuevo)
            if r is None:
                mal += 1
            else:
                codigo, bien = r, bien + 1
    if not bien:
        return texto, 0, mal
    resto = re.sub(r"\n{3,}", "\n\n", CAMBIOS.sub("", texto)).strip()
    return f"{resto or 'Listo, lo cambié.'}\n\n```{lengua}\n{codigo}\n```", bien, mal
