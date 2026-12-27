"""Pagos repartidos: «500 en efectivo y 390 por transferencia», «me pagó la mitad». Es una sola cuenta, con la plata separada según cómo entró. Sin IA."""

import re

from . import negocio as N

_CON = r"(?:(?:en|con|por|x|mediante|al|de) )?(?:una |la )?(?P<como>efectivo|contado|transferencia|mercado ?pago|tarjeta(?: de (?:debito|credito))?|debito|credito)(?=$|[\s,;.])"
_CUANTO = rf"(?:(?P<resto>(?:y )?(?:el resto|lo demas|lo que falta(?:ba)?|la otra(?: mitad| parte)?|el otro|las otras|los otros))|(?P<mitad>(?:la )?mitad)|{N._N.format('v')}|(?P<k>{'|'.join(N.CANT)}))"
_PARTE = [re.compile(rf"{_CUANTO},? (?:fue |fueron |me (?:lo |los |la |las )?(?:pago |dio )?)?{_CON}"), re.compile(rf"{_CON}:? {_CUANTO}(?=$|[\s,;.])")]
_UNE = re.compile(r"\s+(?=(?:la )?(?:otra )?mitad)|\s*(?:[,;+]\s*(?:y\s+|e\s+)?|(?:y|e|mas)\s+)(?:(?:me |nos |le )*(?:pago|dio|pague|di|fueron|mando|puso|cobre) )?")
_PAGO = re.compile(r"(?:^|[\s,;]+)(?:(?:y|pero|que) )?(?:(?:me|nos|le|les|ya|lo|la|los|las) )*(?:pago|pagaron|pague|pagamos|dio|dieron|cobre|abono|abonaron|pagando|fueron|son|puso|di)\s*[:,]?$")
_HAY = re.compile(r"\b(?:vend(?:i|imos)|gast(?:e|amos)|compr(?:e|amos)|venta)\b|\d")
_DEBE = r"(?:(?:me |nos )?(?:l[oa]s? )?(?:debe|queda debiendo|quedo debiendo|falta|paga|pagan))"
_FALTA = rf"(?:la otra mitad|el resto|lo demas|lo que falta|la mitad|mitad)"
# «…, me pagó la mitad (y el resto el viernes)» y «…, me pagó 1000 y me debe 780»
_MITAD = re.compile(rf"(?:\s*[,;]\s*(?:y |pero )?|\s+(?:y|pero) )(?:me |nos |ya )*(?:pago|paga|dio|da|dejo|deja|entrego|adelanto) (?:la )?mitad(?: ahora| hoy)?(?: {N._COMO})?"
                    rf"(?:\s*,?\s*(?:y |pero )?(?:{_DEBE} {_FALTA}|{_FALTA}(?: {_DEBE})?|{_DEBE})(?: (?P<dia>{N._DIA_PAGO}|despues|luego))?)?$")
_Y_DEBE = re.compile(rf"(?P<a>.+(?:pago|dio|dejo|entrego|adelanto) \$?\d[\d.,]*(?: ?mil| lucas?)?(?: {N._COMO})?)\s*,?\s*(?:y |pero )(?:me |nos )?(?:debe|queda debiendo|quedo debiendo) {N._N.format('v')}")
_COMO2 = N._COMO.replace("<ef>", "<ef2>").replace("<co>", "<co2>").replace("<medio>", "<medio2>")
_K = rf"\d{{1,3}}|{'|'.join(N.CANT)}"
# «cobré 500 de Ana en efectivo y 300 de Bruno por transferencia»: son dos personas
_DOS = re.compile(rf"(?:le |les |ya )*(?:cobre|recibi|cobramos) (?P<x>{N._N.format('v')} (?:de|a) (?P<c>[^\d$,]{{2,40}}?)(?P<e> {N._COMO})?)(?:,| y) (?P<y>{N._N.format('w')} (?:de|a) (?P<d>[^\d$,]{{2,40}}?)(?P<f> {_COMO2})?)")
# «vendí 2 tortas en efectivo y una con tarjeta»
_COSAS = re.compile(rf"(?P<a>.*\bvend(?:i|imos) )(?P<n>{_K}) (?P<q>[^\d$,]{{3,40}}?) (?P<e>{N._COMO}),?(?: y)? (?P<k>{_K}|otra|otro)(?: mas)? (?P<f>{_COMO2})")
# «gasté 500 en efectivo y 300 con tarjeta en harina»: el en qué va adelante
_ATRAS = re.compile(rf"(?P<a>(?:gaste|gastamos|pague|pagamos) )(?P<b>.*{_CON.replace('?P<como>', '?:')}) (?P<q>(?:en|de|por) [^\d$]{{3,60}})")


def _partes(p):
    """Dónde empieza el reparto y sus pedazos, si la frase termina con dos o más."""
    for ini in (m.start() for m in re.finditer(r"(?<!\S)\S", p)):
        i, l = ini, []
        while m := next((x for r in _PARTE if (x := r.match(p, i))), None):
            l.append(m)
            i = m.end()
            if i == len(p) and len(l) > 1:
                return ini, l
            if not (u := _UNE.match(p, i)):
                break
            i = u.end()
    return None


def _movimientos(r):
    """Las cuentas de una frase, si son todas de la misma clase, de una persona sola y ya pagas."""
    l = r["lista"] if r and r["que"] == "varios" else [r] if r and r["que"] == "movimiento" else []
    if not l or any(x.get("que") != "movimiento" or x.get("fiado") or x.get("cobrar") or x.get("cuotas") for x in l):
        return []
    return l if len({x["tipo"] for x in l}) == 1 and l[0]["tipo"] in ("venta", "cobro", "gasto", "pago") and len({x.get("contacto") or "" for x in l}) == 1 else []


def _falta(texto, **mas):
    return {"que": "falta", "texto": texto, **mas}


def _a_medias(ventas, pago, medio="", cobrar=""):
    """Se llevó todo y pagó una parte: la venta queda fiada y el pago entra aparte."""
    quien = ventas[0].get("contacto")
    if not quien:
        return _falta("¿A nombre de quién dejo lo que falta? Decime, por ejemplo: «le vendí a Ana 2 tortas, me pagó la mitad».")
    cobro = {"que": "movimiento", "tipo": "cobro", "monto": pago, "contacto": quien, "detalle": "", **({"medio": medio} if medio else {}), **({"cobrar": cobrar} if cobrar else {}), **({"fecha": ventas[0]["fecha"]} if ventas[0].get("fecha") else {})}
    return {"que": "varios", "lista": [{**{k: v for k, v in x.items() if k != "medio"}, "fiado": 1} for x in ventas] + [cobro]}


def entender(p, o, neg, hoy):
    if re.search(r"\bsen(?:a|as|o)\b|\bcuotas?\b|^cuant", p):
        return None
    if m := re.fullmatch(r"(?P<a>.+ pago (?:la )?mitad) de (?:lo que (?:me |nos )?(?:debe|debia)|la deuda|la cuenta)", p):
        return N.entender(o[:m.end("a")], neg, hoy)
    if m := _DOS.fullmatch(p):
        l = []
        for c, v, e in (("c", "v", "e"), ("d", "w", "f")):
            r = N.entender(f"{N._nombre(o[m.start(c):m.end(c)])} me pagó {N.corto(N._valor(m, v))}{o[m.start(e):m.end(e)] if m[e] else ''}", neg, hoy)
            if not (r and r["que"] == "movimiento" and r.get("contacto")):
                return N.DE_A_UNA
            l.append(r)
        return {"que": "varios", "lista": l}
    if m := _COSAS.fullmatch(p):
        a, b = (int(m[g]) if m[g].isdigit() else N.CANT.get(m[g], 1) for g in "nk")
        o = f"{o[:m.end('a')]}{a + b} {o[m.start('q'):m.end('q')]}{'s' if a == 1 and m['q'][-1] in 'aeiou' and ' ' not in m['q'] else ''}, {a} {m['e']} y {b} {m['f']}"
        p = N.llano(o)
    elif (m := _ATRAS.fullmatch(p)) and not re.fullmatch(_CON, m["q"]):
        o = f"{o[:m.end('a')]}{o[m.start('q'):m.end('q')]}, {o[m.start('b'):m.end('b')]}"
        p = N.llano(o)
    if m := _MITAD.search(p):
        l = _movimientos(r := N.entender(o[:m.start()], neg, hoy))
        if l and l[0]["tipo"] == "venta":
            dia = m["dia"] and m["dia"] not in ("despues", "luego") and N._dia_promesa(m["dia"], hoy) or ""
            return _a_medias(l, round(sum(x["monto"] for x in l) / 2), N._cual_medio(m) if m["ef"] or m["co"] or m["medio"] else "", dia)
        return r if r and r["que"] == "falta" else None
    if m := _Y_DEBE.fullmatch(p):
        r = N.entender(o[:m.end("a")], neg, hoy)
        if r and r["que"] == "varios" and r["lista"][-1]["tipo"] == "cobro":
            debe = sum(x["monto"] for x in r["lista"][:-1]) - r["lista"][-1]["monto"]
            return r if debe == round(N._valor(m) * 100) else _falta(f"No me dan los números: si pagó {neg.plata(r['lista'][-1]['monto'])}, te debe {neg.plata(debe)}. Decímelo de nuevo.")
        return None
    if not (x := _partes(p)):
        return None
    ini, partes = x
    dicho = [{"como": N._cual_medio({"ef": m["como"] == "efectivo", "co": m["como"] == "contado", "medio": m["como"]}), "resto": bool(m["resto"]), "mitad": bool(m["mitad"]),
              "v": N._valor(m) if m["v"] else float(N.CANT[m["k"]]) if m["k"] else 0, "palabra": bool(m["k"])} for m in partes]
    if sum(d["resto"] for d in dicho) > 1:
        return None
    plata = all(d["v"] and not d["palabra"] for d in dicho)
    suma = round(sum(d["v"] for d in dicho) * 100)
    base, cola = o[:ini].strip(" ,;:."), o[ini:]
    if not base:
        return None
    if (m := _PAGO.search(N.llano(base))) and _HAY.search(N.llano(base)[:m.start()]):   # «le vendí una torta, pagó …»
        base = base[:m.start()].strip(" ,;:.")
    solo = bool(_HAY.search(N.llano(base))) and not re.fullmatch(r"(?:le |les )?(?:vend\w+|gast\w+|compr\w+)", N.llano(base))
    con = [f"{base} {N.corto(suma / 100)}", f"{base} por {N.corto(suma / 100)}"] if plata else [] if solo else [f"{base} todo"]
    r = l = None
    for t in ([base, *con[::-1]] if solo else [*con, base]):
        r = r if r and r["que"] == "falta" and r.get("opciones") else N.entender(t, neg, hoy)
        if l := _movimientos(r):
            break
    if not l:
        if r and r["que"] == "falta":
            return {**r, **({"opciones": [{**q, "frase": f"{q['frase']}, {cola}"} if q.get("frase") else q for q in r["opciones"]]} if r.get("opciones") else {})}
        return None
    total, n = sum(x["monto"] for x in l), l[0].get("cantidad") or 0
    fijos = sum(d["v"] for d in dicho)
    por_cosa = len(l) == 1 and n > 1 and not any(d["mitad"] for d in dicho) and (fijos == n or any(d["resto"] for d in dicho) and fijos < n and fijos * 100 < total / 20)   # «3 tortas, 2 en efectivo y una por transferencia»
    if any(d["palabra"] for d in dicho) and not por_cosa:
        return _falta("No me dan los números. Decime cuánta plata fue de cada forma: «500 en efectivo y 390 por transferencia».")
    montos = [0 if d["resto"] else round(total / 2) if d["mitad"] else round(total * d["v"] / n) if por_cosa else round(d["v"] * 100) for d in dicho]
    if any(d["resto"] for d in dicho):
        montos[next(i for i, d in enumerate(dicho) if d["resto"])] = total - sum(montos)
    elif por_cosa or all(d["mitad"] for d in dicho) and len(dicho) == 2:
        montos[-1] = total - sum(montos[:-1])
    if min(montos) <= 0 or sum(montos) > total or sum(montos) < total and l[0]["tipo"] != "venta":
        return _falta(f"No me dan los números: en total son {neg.plata(total)}" + (f" y lo que me dijiste suma {neg.plata(sum(montos))}" if min(montos) > 0 else "") + ". Decímelo de nuevo.")
    if sum(montos) < total:
        if not l[0].get("contacto"):
            return _falta(f"La venta es de {neg.plata(total)} y pagó {neg.plata(sum(montos))}. Decime quién te debe el resto, por ejemplo: «le vendí a Ana una torta, pagó 500 en efectivo y 200 por transferencia».")
        r = _a_medias(l, sum(montos))
    juntos = {}
    for d, v in zip(dicho, montos):
        juntos[d["como"]] = juntos.get(d["como"], 0) + v
    return {"que": "repartido", "base": r, "partes": list(juntos.items())}


def hacer(neg, d):
    """Anota la cuenta entera y después la separa en un renglón por cada forma de pago. Los renglones comparten `creado`: así se borran juntos."""
    with neg.a._lock:
        r = neg.hacer(d["base"])
        ids = r.get("ids") or ([r["id"]] if r.get("id") else [])
        if not ids:
            return r
        filas = [m for i in sorted(ids) if (m := neg.a._uno("SELECT * FROM neg_movimientos WHERE id=?", i)) and not m["fiado"]]
        quedan, nuevos = [list(x) for x in d["partes"]], []
        for m in filas:
            falta, primero = m["monto"], True
            while falta > 0 and quedan:
                v = min(falta, quedan[0][1])
                if primero:
                    neg.a._hacer("UPDATE neg_movimientos SET monto=?, medio=? WHERE id=?", v, quedan[0][0], m["id"])
                else:
                    nuevos.append(neg.a._hacer("INSERT INTO neg_movimientos(tipo, monto, que, cantidad, unidades, contacto_id, producto_id, fiado, fecha, creado, medio) VALUES(?,?,?,NULL,0,?,?,0,?,?,?)",
                                               m["tipo"], v, m["que"], m["contacto_id"], m["producto_id"], m["fecha"], m["creado"], quedan[0][0]))
                falta, primero = falta - v, False
                quedan[0][1] -= v
                if not quedan[0][1]:
                    quedan.pop(0)
        neg._cambio()
    l = [f"{neg.plata(v)} {N.MEDIOS[k]}" for k, v in d["partes"]]
    r = {k: v for k, v in r.items() if k != "id"}
    return {**r, "texto": r["texto"] + ("\n" if "\n" in r["texto"] else " ") + ("Fueron " + ", ".join(l[:-1]) + " y " + l[-1] if len(l) > 1 else "Fue " + l[0]) + ".", "ids": nuevos[::-1] + list(ids)}


def juntos(neg, m):
    """Los otros renglones del mismo pago."""
    return neg.a._leer("SELECT * FROM neg_movimientos WHERE creado=? AND id<>? AND tipo=? AND fecha=? AND fiado=0 AND COALESCE(contacto_id,0)=COALESCE(?,0)", m["creado"], m["id"], m["tipo"], m["fecha"], m["contacto_id"]) if m["creado"] else []
