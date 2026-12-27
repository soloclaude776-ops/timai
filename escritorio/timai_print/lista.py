"""La lista de compras. Vive en Anotaciones, como una nota más («Lista de compras» y un renglón por cosa), así se ve, se edita y va en la copia. Sin IA."""

import re

from . import negocio as N

TITULO = "Lista de compras"
_LISTA = r"(?:la |mi )?lista(?: de (?:las )?compras| del super(?:mercado)?| de(?:l)? mandados?)?"
_SUMAR = re.compile(rf"(?:agrega|agregar|agregame|suma|sumar|sumame|pone|poner|poneme|anota|anotar|anotame|mete) (?P<x>.+?) (?:a|en) {_LISTA}|(?:tengo que|tenemos que|hay que|me falta|nos falta|falta|necesito|necesitamos|preciso|debo) comprar (?P<y>.+)")
_VER = re.compile(rf"(?:que|cuales cosas) (?:es lo que )?(?:tengo que|tenemos que|hay que|me falta|nos falta|falta|necesito|debo) comprar|(?:mostrame |ver |decime |pasame |cual es |como (?:esta|viene) |que hay en |que tengo en )?{_LISTA}|(?:haceme|armame|hace|arma) (?:una|la) lista de (?:las )?compras")
_SACAR = re.compile(rf"(?:tacha|tachar|tachame|saca|sacar|sacame|borra|borrar|quita|quitar) (?P<x>.+?) de {_LISTA}|ya compr(?:e|amos) (?P<y>.+)")
_TODO = re.compile(rf"(?:borra|borrar|vacia|vaciar|limpia|limpiar|tacha|termine|ya termine|ya compre|compre) (?:toda )?{_LISTA}|ya compr(?:e|amos) (?:todo|todas las cosas|todo lo (?:de la lista|que faltaba))|compr(?:e|amos) todo lo de la lista")
_CUANTO = re.compile(rf"^(?:(?:\d+(?:[.,]\d+)?|{'|'.join(N.CANT)}|media|medio) )?(?:(?:kg|kilos?|gramos?|gr|g|litros?|l|metros?|docenas?|paquetes?|bolsas?|cajas?|latas?|botellas?|potes?|rollos?) de )?(?:el |la |los |las |un |una |unos |unas |mas )?")

_CON_DIA = re.compile(rf"\b(?:porque|cuando|antes|a las? \d+|hoy|manana|{'|'.join(N._DIAS)}|(?:el|para el) \d+|(?:la|esta) semana|(?:el|este) mes|fin de (?:semana|mes|ano))\b")


def _nota(neg):
    return next((n for n in neg.notas() if not n["hecha"] and n["texto"].split("\n")[0].strip() == TITULO), None)


def _cosas(n):
    return [r[2:].strip() for r in n["texto"].split("\n")[1:] if r.startswith("• ") and r[2:].strip()] if n else []


def _clave(neg, x):
    """«2 kilos de harina», «la harina» y «harina» son lo mismo."""
    return neg._raiz(_CUANTO.sub("", N.llano(x), count=1))


def _partir(x):
    l = [N._limpiar(re.sub(r"(?i)^(?:también|tambien) ", "", t)) for t in re.split(r"\s*(?:(?<!\d),|,(?!\d))\s*(?:y\s+)?|\s+(?:y|e)\s+", x)]
    return [re.sub(r"(?i)^(?:el|la|los|las) ", "", t)[:80] for t in l if t]


def _guardar(neg, n, cosas):
    texto = TITULO + "\n" + "\n".join("• " + c for c in cosas)
    return neg.guardar_nota(texto, id=n["id"], para=n["para"] or "", hora=n["hora"] or "") if n else neg.guardar_nota(texto, para="", hora="")


def entender(p, o, neg, pregunta):
    sola = bool(re.search(r"\blista$", p)) and not _nota(neg)   # «la lista» a secas también puede ser la de precios
    if _VER.fullmatch(p) and not sola:
        return {"que": "lista", "hace": "ver"}
    if pregunta:
        return None
    if _TODO.fullmatch(p) and not sola:
        return {"que": "lista", "hace": "todo"} if _nota(neg) else {"que": "lista", "hace": "ver"}
    if m := _SACAR.fullmatch(p):
        g = "x" if m["x"] else "y"
        cosas = _partir(o[m.start(g):m.end(g)])
        hay = {_clave(neg, c) for c in _cosas(_nota(neg))}
        if m["x"] and not p.endswith("lista") or any(_clave(neg, c) in hay for c in cosas) and m["x"] or m["y"] and not re.search(r"\$|\d{3}|\bpor \d", m["y"]) and any(_clave(neg, c) in hay for c in cosas):
            return {"que": "lista", "hace": "sacar", "cosas": cosas}
        return None
    if m := _SUMAR.fullmatch(p):
        g = "x" if m["x"] else "y"
        x = o[m.start(g):m.end(g)]
        if len(x) > 160 or re.search(r"\$|\bpesos\b|\b(?:a|por) \d", x) or m["y"] and (_CON_DIA.search(m["y"]) or N.para_cuando("para " + x) or N.para_cuando(x)):
            return None   # con día u hora es un recordatorio: queda como anotación
        return {"que": "lista", "hace": "sumar", "cosas": _partir(x)}
    return None


def hacer(neg, d):
    n, hace = _nota(neg), d["hace"]
    cosas = _cosas(n)
    if hace == "ver":
        poco = [p for p in neg.productos() if p["stock"] is not None and p["stock"] <= (p["minimo"] or 0)]
        hay = {_clave(neg, c) for c in cosas}
        t = TITULO + ":\n" + "\n".join("• " + c for c in cosas) if cosas else ""
        t += ("\n\n" if t and poco else "") + ("Te queda poco de:\n" + "\n".join(f"• {p['nombre']}: quedan {N.corto(p['stock'])}" for p in poco) if poco else "")
        faltan = [p["nombre"] for p in poco if _clave(neg, p["nombre"]) not in hay and not re.search(r",| [ye] ", p["nombre"])]
        op = [{"texto": "Sumarlos a la lista", "frase": "agregá " + ", ".join(faltan[:8]) + " a la lista de compras"}] if faltan else []
        return {"texto": t or "Tu lista de compras está vacía. Decime, por ejemplo: «tengo que comprar harina y huevos».", **({"opciones": op} if op else {})}
    if hace == "todo":
        neg.guardar_nota(id=n["id"], hecha=1)
        return {"texto": "Listo, taché toda la lista de compras. Si falta anotar la plata, escribí, por ejemplo: «gasté 800 en el súper»."}
    if hace == "sumar":
        nuevas = {_clave(neg, c): c for c in d["cosas"]}
        quedan = [nuevas.pop(k) if (k := _clave(neg, c)) in nuevas and re.match(r"\d", nuevas[k]) else c for c in cosas]   # ahora dijo cuánto: vale lo último
        ya = {_clave(neg, c) for c in quedan}
        quedan += [c for k, c in nuevas.items() if k not in ya]
        id = _guardar(neg, n, quedan)
        return {"texto": "Tu lista de compras:\n" + "\n".join("• " + c for c in quedan), **({} if n else {"nota": id})}
    fuera = {_clave(neg, c) for c in d["cosas"]}
    saque = [c for c in cosas if _clave(neg, c) in fuera]
    if not saque:
        return {"texto": f"No encontré «{', '.join(d['cosas'])}» en tu lista de compras.", "falta": True}
    return {"texto": f"Taché {', '.join(saque)}. " + _tachar(neg, n, cosas, saque)}


def _tachar(neg, n, cosas, saque):
    quedan = [c for c in cosas if c not in saque]
    if quedan:
        _guardar(neg, n, quedan)
        return f"Te {'falta' if len(quedan) == 1 else 'faltan'}: {', '.join(quedan)}."
    neg.guardar_nota(id=n["id"], hecha=1)
    return "Ya no te falta comprar nada."


def comprado(neg, detalle):
    """Anotó el gasto de algo que estaba en la lista: se tacha solo. Devuelve qué decir."""
    n = _nota(neg) if detalle else None
    if not n:
        return ""
    cosas, dicho = _cosas(n), {_clave(neg, c) for c in _partir(detalle)}
    saque = [c for c in cosas if _clave(neg, c) in dicho]
    return f" Taché {', '.join(saque)} de la lista de compras. {_tachar(neg, n, cosas, saque)}" if saque else ""
