"""Lo que vuelve y lo que se repite: «Ana me devolvió la torta», «me devolvieron 500 de la harina», «vendí otra torta», «hice 10 tortas y vendí 3». Sin IA.

entender() devuelve un pedido (dict), la misma frase dicha de una forma que el resto ya entiende (str), o None."""

import re
from datetime import date, timedelta

from . import mezclas as M, negocio as N

_K, _V, _C, _Y, _CUANDO = M._K, M._V, M._C, M._Y, M._CUANDO
_Q = r"[^\d$,]{2,40}?"
_CON_PLATA = rf"(?:(?:{_Y}|,? )(?:le |les )?(?:devolvi|di|devolvimos|dimos) (?:toda )?(?:la|su) plata)?"
_LA_TRAJO = re.compile(rf"(?:{_C} )?(?:me |nos )?(?:devolvio|devolvieron|trajo de vuelta) (?:la|el) (?P<q>{_Q}){_CON_PLATA}")
_UNA_Y_PLATA = re.compile(rf"(?P<a>(?:{_C} )?(?:me |nos )?(?:devolvio|devolvieron) {_K} {_Q})(?:{_Y}|,? )(?:le |les )?(?:devolvi|di|devolvimos|dimos) (?:toda )?(?:la|su) plata")
_DE_LA_COMPRA = (re.compile(rf"{_CUANDO}(?:me |nos )(?:devolvieron|devolvio|reintegraron|reembolsaron) (?:los |las )?{_V}(?: pesos)? (?:de|del|por|por el|por la) (?:la |el |los |las )?(?P<q>{_Q})"),
                 re.compile(rf"{_CUANDO}(?:devolvi|devolvimos) (?:la |el |los |las |un |una )?(?P<q>{_Q}){_Y}(?:me |nos )(?:dieron|devolvieron|reintegraron|reembolsaron) (?:los |las )?{_V}(?: pesos)?"))
_NINGUNA = re.compile(rf"(?:ya )?no (?:me |nos )?(?:queda|quedan|quedo|quedaron|hay|tengo)(?: mas)? (?:ningun[oa]?|nada de|mas) (?P<q>{_Q})")
_OTRA = re.compile(rf"(?P<a>{_CUANDO}(?:(?:le |les )?vend(?:i|imos)|{_C} (?:me |nos |se )?(?:llevo|compro)) )otr(?P<k>[oa]) (?P<q>[^$]{{2,60}})")
_HICE = re.compile(rf"(?P<c>{_CUANDO})(?P<a>(?:hice|hicimos|prepare|preparamos|cocine|cocinamos) (?P<n>{_K}) (?P<q>{_Q}))(?:{_Y}|, )(?P<v>vend(?:i|imos)) (?P<m>{_K}|tod[oa]s|la mitad)(?P<f>(?: (?:a|por) \$?\d[\d.,]*(?: pesos)?)?)")


_COBRO = (re.compile(rf"(?:(?:hola,? )?{_C} (?:me |nos )?(?:quiere|pide|pidio|encargo|necesita) )?(?P<n>{_K}) (?P<q>{_Q}),? ¿?(?:cuanto|a cuanto) (?:le |les )?(?:es|son|sale|salen|cobro|pido|seria|serian|tengo que cobrar(?:le)?)"),)
_COSTO = re.compile(rf"cuanto (?:me |nos )?(?:cuesta|cuestan|sale|salen|gasto en|gasto para) (?:hacer |preparar |producir )?(?P<n>{_K}) (?P<q>{_Q})")


def _compra(neg, q, hasta):
    """El último gasto de dos meses que nombra eso y alcanza para lo devuelto."""
    busca = set(neg._raiz(q).split())
    l = [m for m in neg.movimientos((date.today() - timedelta(days=60)).isoformat(), date.today().isoformat(), limite=1_000_000)
         if m["tipo"] == "gasto" and not m["fiado"] and m["monto"] >= hasta and busca and busca <= set(neg._raiz(m["que"] or "").split())]
    return max(l, key=lambda m: (m["fecha"], m["id"])) if l else None


def entender(p, o, neg, pregunta):
    de = lambda m, g: o[m.start(g):m.end(g)] if m[g] else ""
    # ---- «Ana quiere 20 tortas, ¿cuánto le cobro?» y «¿cuánto me sale hacer 5 tortas?»
    if (m := next((x for r in _COBRO if (x := r.fullmatch(p))), None)) and neg.producto(de(m, "q"))[0]:
        return f"¿cuánto son {de(m, 'n')} {de(m, 'q')}?"
    if (m := _COSTO.fullmatch(p)) and (n := N.CANT.get(m["n"]) or int(m["n"])) > 1:
        x, por = neg.producto(de(m, "q"))
        if x and x["costo"]:
            c, v, t = x["costo"] * por * n, (x["precio"] or 0) * por * n, f"{n} {de(m, 'q')}"
            return {"que": "dice", "texto": f"Hacer {t} te cuesta {neg.plata(c)}." + (f" A {neg.plata(x['precio'] * por)} por unidad son {neg.plata(v)}: te quedan {neg.plata(v - c)}." if v > c else f" Ojo: al precio de hoy se venden a {neg.plata(v)}." if v else "")}
    if pregunta:
        return None
    # ---- lo que traen de vuelta
    def vuelve(frase, con_plata):
        r = N.entender(frase, neg)
        if con_plata and r and r.get("tipo") == "devolucion":   # se la devolvió en la mano: no baja lo que debía de antes
            r["en_mano"] = True
        return r
    if m := _UNA_Y_PLATA.fullmatch(p):
        return vuelve(de(m, "a"), True)
    if (m := _LA_TRAJO.fullmatch(p)) and neg.producto(de(m, "q"))[0] and (not m["c"] or neg.contacto(de(m, "c"))):
        return vuelve(f"{de(m, 'c')} devolvió una {de(m, 'q')}" if m["c"] else f"me devolvieron una {de(m, 'q')}", re.search(r"\bplata$", p))
    if m := next((x for r in _DE_LA_COMPRA if (x := r.fullmatch(p))), None):
        q, v = de(m, "q"), round(N._valor(m) * 100)
        g = _compra(neg, q, v)
        if not g:
            return {"que": "falta", "texto": f"No encontré una compra de {q.lower()} de {neg.plata(v)} o más. Si no la habías anotado, no hace falta que anotes nada."} if not neg.producto(q)[0] else None
        return {"que": "compra_devuelta", "gasto": g["id"], "monto": v}
    # ---- lo que se terminó, y una más
    if (m := _NINGUNA.fullmatch(p)) and neg.producto(de(m, "q"))[0]:
        return f"me quedé sin {de(m, 'q')}"
    if m := _OTRA.fullmatch(p):
        return f"{de(m, 'a')}un{'a' if m['k'] == 'a' else ''} {de(m, 'q')}"
    # ---- lo que se hizo y lo que ya se vendió
    if (m := _HICE.fullmatch(p)) and neg.producto(de(m, "q"))[0]:
        q, n = de(m, "q"), N.CANT.get(m["n"]) or int(m["n"])
        k = n if m["m"].startswith("tod") else n / 2 if m["m"] == "la mitad" else N.CANT.get(m["m"]) or int(m["m"])
        a, b = N.entender(f"{de(m, 'c')}{de(m, 'a')}", neg), N.entender(f"{de(m, 'c')}{de(m, 'v')} {N.corto(k)} {q}{de(m, 'f')}", neg)
        if a and b and a["que"] == "poner_stock" and b["que"] == "movimiento":
            return {"que": "hice_y_vendi", "hice": a, "vendi": b}
    return None


def hacer(neg, pedido):
    """Lo que devolvieron de una compra se le resta a ese gasto; si fue todo, el gasto se borra."""
    g = neg.a._uno("SELECT * FROM neg_movimientos WHERE id=?", pedido["gasto"])
    if not g:
        raise N.ErrorNegocio("Esa compra ya no está.")
    cual = f"la compra de {(g['que'] or '').lower()} del {int(g['fecha'][8:])}/{int(g['fecha'][5:7])}"
    queda = g["monto"] - pedido["monto"]
    if queda <= 0:
        neg.borrar(g["id"])
        return {"texto": f"Listo: saqué {cual}, porque te devolvieron los {neg.plata(g['monto'])}."}
    neg.a._hacer("UPDATE neg_movimientos SET monto=? WHERE id=?", queda, g["id"])
    neg._cambio()
    return {"texto": f"Listo: {cual} queda en {neg.plata(queda)}. Antes decía {neg.plata(g['monto'])}."}
