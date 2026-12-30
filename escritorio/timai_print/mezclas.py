"""Dos cosas dichas en una frase: «gasté 1000 en harina pero me devolvieron 200», «vendí 3 tortas, 2 a 800 y una a 900». Sin IA.

entender() devuelve un pedido (dict), la misma frase dicha de una forma que el resto ya entiende (str), o None."""

import re

from . import negocio as N

_K = rf"(?:\d{{1,3}}|{'|'.join(N.CANT)})"
_V, _W = N._N.format("v"), N._N.format("w")
_C = r"(?P<c>[^\d$,]{2,40}?)"
_CUANDO = r"(?P<dia>(?:hoy|ayer|anteayer),? )?"
_GASTE = r"(?:gaste|gastamos|compre|compramos|pague|pagamos)"
_VENDI = r"(?:le |les )?vend(?:i|imos) "
_Y = r"(?:,? (?:y|pero|aunque) |, )"
_PCT = re.compile(r",? con (?:un )?(?:(?P<d>\d{1,2}) ?%(?: de)?(?: descuento| rebaja| off)?|descuento del (?P<e>\d{1,2}) ?%)$")
_DESPUES = re.compile(rf"(?P<a>{_CUANDO}{_GASTE} .+?){_Y}(?:me|nos) (?:devolvieron|devolvio|descontaron|desconto|rebajaron|rebajo|hicieron|hizo)(?: un descuento de)? {_V}(?: pesos)?(?: de (?:descuento|rebaja|vuelta))?")
_ANTES = re.compile(rf"{_CUANDO}(?:me|nos) (?:hicieron|hizo|dieron) (?:un )?(?:{_W}(?: pesos)?|\d{{1,2}} ?%) de (?:descuento|rebaja) en (?P<q>[^\d$,]{{2,40}}?){_Y}(?:pague|gaste|quedo en|me quedo en|me salio) {_V}(?: pesos)?")
_COBRE = re.compile(rf"{_CUANDO}le (?:cobre|cobramos) {_V}(?: pesos)? (?:de|del|por(?: el| la)?) (?P<q>[^\d$,]{{2,40}}?) (?:a|al) {_C}")
_VUELTO = re.compile(rf"(?P<a>{_C} (?:me |nos )?(?:pago|dio) (?:con )?){_V}(?: pesos)?{_Y}(?:le )?(?:di|dimos|devolvi|devolvimos) {_W}(?: pesos)?(?: de vuelto| de cambio)")
_PRECIOS = re.compile(rf"(?P<a>{_CUANDO}{_VENDI}(?:(?:a|al) [^\d$,]{{2,40}}? )?)(?P<n>{_K}) (?P<q>[^\d$,]{{2,40}}?)(?P<fin> (?:a|al) [^\d$,]{{2,40}})?(?:,|:) (?P<k>{_K}) a {_V}(?:,? y |, )(?:las? |los? )?(?P<j>{_K}|otr[oa]) a {_W}(?: pesos)?")
_UNIDADES = re.compile(rf"(?P<a>{_CUANDO}{_VENDI}.+?)(?P<sep>,? (?:y |pero )?(?:me |nos )?(?:pago|pagaron)) (?:solo |nada mas que )?(?P<k>{_K})")
_ME_DEBE = re.compile(rf"(?P<dia>(?:hoy|ayer|anteayer),? )?vend(?:i|imos) (?P<x>.+?){_Y}me (?:debe|quedo debiendo) {_V}(?: pesos)? {_C}")
_PAGO_LO_VIEJO = r"(?:me |nos )?(?:pago|cancelo) (?:todo )?(?:lo que (?:me |nos )?debia(?: de antes)?|la deuda|toda la deuda|la cuenta vieja|lo de antes|lo anterior|lo atrasado)"


def _lista(neg, *frases):
    """Varias frases en un solo pedido. None si alguna no quedó clara."""
    l = []
    for f in frases:
        r = N.entender(f, neg)
        if not r or r["que"] not in ("movimiento", "varios"):
            return None
        l += r["lista"] if r["que"] == "varios" else [r]
    return {"que": "varios", "lista": l} if len(l) > 1 else l[0]


def _varios(q, n):
    """«corte» → «cortes» cuando son más de uno y estaba en singular."""
    a, *resto = q.split(" ")
    if n == 1 or re.search(r"s$", a, re.I):
        return q
    a = a[:-2] + "ones" if a.endswith("ón") else a[:-2] + "ines" if a.endswith("ín") else a[:-1] + "ces" if a.endswith("z") else a + ("s" if a[-1].lower() in "aeiouéá" else "es")
    return " ".join([a, *resto])


def _suelto(q, n):
    """«tortas» → «torta» cuando es una sola."""
    if n != 1:
        return q
    a, *resto = q.split(" ")
    for fin, uno in (("ines", "ín"), ("ones", "ón"), ("anes", "án")):
        if a.endswith(fin):
            return " ".join([a[:-4] + uno, *resto])
    return " ".join([re.sub(r"(?<=[lrdnLRDN])es$|(?<=[aeiouéáóAEIOU])s$", "", a), *resto])


def _otra(frase, neg):
    """La frase cambiada puede tener otra vuelta."""
    return N.entender(frase, neg) or frase


def _gasto(neg, frase, cambia):
    r = N.entender(frase, neg)
    l = r["lista"] if r and r["que"] == "varios" else [r] if r and r["que"] == "movimiento" else []
    if not l or any(x["tipo"] != "gasto" for x in l):
        return None
    return cambia(l)


def entender(p, o, neg, pregunta):
    if pregunta:
        return None
    de = lambda m, g: o[m.start(g):m.end(g)] if m[g] else ""
    S = neg.plata
    # ---- compras
    if re.match(rf"(?:(?:hoy|ayer|anteayer),? )?{_GASTE} ", p):
        if m := re.search(r"(?:,| y|, y) (?:lo |la |los |las )?(?:pague|pagamos)(?: todo)?(?= (?:con|por|en) (?:tarjeta|debito|credito|transferencia|efectivo|mercado ?pago)$)", p):
            return (o[:m.start()] + o[m.end():]) if re.search(r"\d", p[:m.start()]) else None
        if m := _PCT.search(p):
            menos = int(m["d"] or m["e"])
            def baja(l):
                l = [{**x, "monto": round(x["monto"] * (100 - menos) / 100), "unitario": 0} for x in l]
                return {"que": "varios", "lista": l} if len(l) > 1 else l[0]
            return _gasto(neg, o[:m.start()], baja) if 0 < menos < 100 else None
        if m := _DESPUES.fullmatch(p):
            v = round(N._valor(m) * 100)
            def resta(l):
                if len(l) > 1:   # no se sabe de cuál
                    return {"que": "falta", "texto": f"¿De qué te devolvieron {S(v)}? Anotá cada compra con lo que pagaste al final."}
                if v >= l[0]["monto"]:
                    return {"que": "falta", "texto": f"Te devolvieron {S(v)} y gastaste {S(l[0]['monto'])}. Fijate y escribilo de nuevo."}
                return {**l[0], "monto": l[0]["monto"] - v, "unitario": 0}
            return _gasto(neg, de(m, "a"), resta)
    if m := _ANTES.fullmatch(p):
        return f"{de(m, 'dia')}gasté {N.corto(N._valor(m))} en {re.sub(r'^(?:la|el|los|las) ', '', de(m, 'q'))}"
    # ---- lo que paga un cliente
    if (m := _COBRE.fullmatch(p)) and not re.search(r"deb|deuda|cuenta|fiad|sena|antes|cuota|adelanto|pedido", m["q"]):
        r = N.entender(f"{de(m, 'dia')}vendí {de(m, 'q')} por {N.corto(N._valor(m))}", neg)
        return {**r, "contacto": N._nombre(de(m, "c"))} if r and r["que"] == "movimiento" else None
    if m := _VUELTO.fullmatch(p):
        queda = N._valor(m) - N._valor(m, "w")
        return f"{de(m, 'c')} me pagó {N.corto(queda)}" if queda > 0 else {"que": "falta", "texto": "El vuelto es más que lo que pagó. Fijate y escribilo de nuevo."}
    if m := re.fullmatch(rf"{_CUANDO}le (?:cobre|cobramos) {_V}(?: pesos)? (?:de|por) (?:lo que (?:me |nos )?debia|la deuda|la cuenta) (?:a|al) {_C}", p):
        return f"{de(m, 'dia')}{de(m, 'c')} me pagó {N.corto(N._valor(m))}"
    if m := re.fullmatch(rf"(?P<a>{_CUANDO}{_VENDI}.+?){_Y}(?:me |nos )(?:dio|dieron) {_V}(?: pesos)?", p):   # le dio de más: hay que darle vuelto
        r = N.entender(de(m, "a"), neg)
        l = r["lista"] if r and r["que"] == "varios" else [r] if r and r["que"] == "movimiento" else []
        total = sum(x["monto"] for x in l)
        if l and all(x["tipo"] == "venta" and not x.get("fiado") for x in l) and total < N._valor(m) * 100 <= max(total * 5, 200000):
            return _otra(f"{de(m, 'a')}, me pagó con {N.corto(N._valor(m))}", neg)
    if m := re.fullmatch(rf"{_C} (?:{_PAGO_LO_VIEJO}|(?:me |nos )?pago todo){_Y}(?:le vendi|se llevo|le di) (?:otr[oa] (?P<una>[^\d$,]{{2,40}})|(?P<x>.+))", p):
        c = neg.contacto(de(m, "c"))
        return _lista(neg, f"{c['nombre']} me pagó todo", f"le vendí a {c['nombre']} {'1 ' + de(m, 'una') if m['una'] else de(m, 'x')}") if c and c["me_debe"] > 0 else None
    if m := re.fullmatch(rf"(?P<a>{_CUANDO}{_VENDI}.+?){_Y}{_PAGO_LO_VIEJO}", p):
        r = N.entender(de(m, "a"), neg)
        c = r and r["que"] in ("movimiento", "varios") and neg.contacto((r["lista"][0] if r["que"] == "varios" else r).get("contacto") or "")
        return _lista(neg, f"{c['nombre']} me pagó todo", de(m, "a")) if c and c["me_debe"] > 0 else None
    if m := re.fullmatch(rf"(?P<a>{_CUANDO}{_VENDI}.+?){_Y}(?:ya )?(?:me |nos )?(?:l[oa]s? )?(?:pago|pagaron) (?:todo|al contado|en el momento|en el acto)", p):
        return de(m, "a")
    # ---- ventas
    if m := _PRECIOS.fullmatch(p):
        n, k, j = (N.CANT.get(m[g]) or (1 if m[g].startswith("otr") else int(m[g])) for g in ("n", "k", "j"))
        if k + j != n:
            return {"que": "falta", "texto": f"Dijiste {n}, pero {k} y {j} son {k + j}. Fijate y escribilo de nuevo."}
        q, fin = de(m, "q"), de(m, "fin")
        return f"{de(m, 'a')}{k} {_suelto(q, k)} a {N.corto(N._valor(m))} y {j} {_suelto(q, j)} a {N.corto(N._valor(m, 'w'))}{fin}"
    if m := re.fullmatch(rf"(?P<a>{_CUANDO}vend(?:i|imos) {_K} (?P<q>[^\d$,]{{2,30}}?) (?:a|al) [^\d$,]{{2,30}}? a \$?\d[\d.]*) y (?P<n>{_K}) (?P<r>(?:a|al) [^\d$,]{{2,30}}? a \$?\d[\d.]*)", p):   # «2 tortas a Ana a 800 y una a Bruno a 850»
        return f"{de(m, 'a')} y {de(m, 'n')} {_suelto(de(m, 'q'), N.CANT.get(m['n']) or int(m['n']))} {de(m, 'r')}"
    if (m := _ME_DEBE.fullmatch(p)) and re.search(rf"^{_K} ", m["x"]):
        return _otra(f"{de(m, 'dia')}le vendí a {de(m, 'c')} {de(m, 'x')}, me debe {N.corto(N._valor(m))}", neg)
    if m := _UNIDADES.fullmatch(p):   # «le vendí 3 tortas a Ana, pagó 2»: son dos tortas, no dos pesos
        r, k = N.entender(de(m, "a"), neg), N.CANT.get(m["k"]) or int(m["k"])
        if r and r["que"] == "movimiento" and r["tipo"] == "venta" and (r.get("cantidad") or 0) > k > 0 and k < 20 < r["monto"] / 100:
            return f"{de(m, 'a')}, pagó {N.corto(round(r['monto'] * k / r['cantidad']) / 100)}"
    if (m := re.search(r"\bde (\d{2,3}) ?x ?(\d{2,3})(?= )", p)) and re.match(_VENDI + "|" + _GASTE, p):   # «3 cuadros de 20x30» es una medida, no una promo
        return f"{o[:m.start()]}de {m[1]}×{m[2]}{o[m.end():]}"
    if m := re.fullmatch(rf"{_CUANDO}(?:me|nos) (?:pagaron|pago) (?P<x>{_K} [^\d$,]{{2,40}}?) a {_V}(?P<r> cada un[oa]| c/u)?", p):
        return f"{de(m, 'dia')}vendí {de(m, 'x')} a {de(m, 'v')}{de(m, 'r')}"
    if m := re.fullmatch(rf"{_CUANDO}(?:en (?P<d>[^\d$,]{{2,30}}?) )?(?:hice|hicimos|entro|entraron) {_V}(?P<m1> en efectivo| por transferencia| con tarjeta)(?:,? y |, ){_W}(?P<m2> en efectivo| por transferencia| con tarjeta)", p):
        return _lista(neg, f"{de(m, 'dia')}vendí {N.corto(N._valor(m))}{de(m, 'm1')}", f"{de(m, 'dia')}vendí {N.corto(N._valor(m, 'w'))}{de(m, 'm2')}")
    if m := re.fullmatch(rf"{_CUANDO}(?:entro|entraron|hice|vendi) {_V}(?: pesos)?{_Y}(?:salio|salieron) {_W}(?: pesos)?", p):
        return _lista(neg, f"{de(m, 'dia')}vendí {N.corto(N._valor(m))}", f"{de(m, 'dia')}gasté {N.corto(N._valor(m, 'w'))}")
    return None
