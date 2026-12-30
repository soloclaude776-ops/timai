"""Otras formas de decir lo de todos los días: «Carla ya retiró la torta», «entregué todo», «ayer vendí 2 tortas y hoy 3», «Ana y Bruno me pagaron», «¿me conviene bajar la torta a 700?». Sin IA.

entender() devuelve un pedido (dict), la misma frase dicha de una forma que el resto ya entiende (str), o None."""

import re
from datetime import date, timedelta

from . import mezclas as M, negocio as N, pedidos

_K, _V, _C, _Y = M._K, M._V, M._C, M._Y
_Q = r"[^\d$,]{2,40}?"
_COLA = r"(?P<z>,? (?:y |pero )?(?:ya )?(?:me |nos )?(?:l[oa]s? )?(?:pago|debe|queda debiendo)(?: todo)?)?"
_COSA = rf"(?:(?:la|el|los|las|sus?) |(?P<k>{_K}) )(?P<q>{_Q})"
_RETIRO = (re.compile(rf"{_C} (?:ya |hoy )*(?:se llevo|retiro|levanto|busco|(?:vino|paso) (?:a buscar|a retirar|a levantar|por)) {_COSA}{_COLA}"),
           re.compile(rf"(?:ya |hoy )*(?:le )?(?:entregue|entregamos|lleve|llevamos|di|dimos) {_COSA} (?:a|al) {_C}{_COLA}"))
_TODO = re.compile(r"(?:ya |hoy )*(?:entregue|entregamos) (?:todo|todos|todas|todos los (?:pedidos|encargos)|los pedidos)(?: (?:los |las )?de hoy| hoy)?")
_QUE_ENTREGO = re.compile(r"(?:que|a quien(?:es)?|cuales|que pedidos)(?: (?:le|les))? (?:entrego|entregamos|tengo (?:que|para) entregar|hay (?:que|para) entregar|toca entregar)(?: (?P<d>[^$]{2,30}))?")
_DOS_DIAS = (re.compile(rf"(?P<v>vend(?:i|imos)) (?P<n>{_K}) (?P<q>{_Q}) (?P<d>hoy|ayer|anteayer) y (?P<k>{_K}) (?P<e>hoy|ayer|anteayer)"),
             re.compile(rf"(?P<d>hoy|ayer|anteayer) (?P<v>vend(?:i|imos)) (?P<n>{_K}) (?P<q>{_Q}),? y (?P<e>hoy|ayer|anteayer) (?P<k>{_K})"))
_PAGARON = re.compile(rf"(?P<l>{_Q}(?:, {_Q})*) y (?P<u>{_Q}) (?:ya )?(?:me |nos )(?:pagaron|cancelaron)(?: (?:todo|la deuda|lo que (?:me )?debian))?")
_ME_PAGA = re.compile(rf"{_C} (?:me |nos )(?:paga|pagaria|va a pagar) (?P<d>(?:a |el )?(?:fin|fines) de(?:l)? mes|(?:el |a principios? (?:del|de) )(?:mes que viene|proximo mes)|(?:en )?(?:la )?(?:semana que viene|proxima semana)|en (?P<n>\d{{1,2}}|una|dos|tres) (?P<u>dias?|semanas?))")
_AHORA_VALE = re.compile(rf"ahora (?P<a>(?:la|el|los|las) {_Q}) (?P<b>vale|valen|sale|salen|cuesta|cuestan|esta a|estan a) (?P<c>\$?\d[\d.,]*)(?: pesos)?")
_NUEVO = re.compile(rf"(?:tengo|sumo|sume|hay|agrego|agregue|voy a vender|ahora vendo|ahora tambien vendo) (?:un |una )?(?:producto|servicio|cosa) nuev[oa],? (?:que es |llamad[oa] )?(?P<q>{_Q}),? (?:a|por|que (?:vale|sale)) (?P<c>\$?\d[\d.,]*)(?: pesos)?")
_CONVIENE = re.compile(rf"(?:y )?(?:me conviene |conviene |esta bien |y si |que pasa si )(?:bajar|subir|poner|vender|cobrar|dejar|vendo|bajo|subo|pongo|cobro|dejo) (?P<q>(?:la |el |los |las )?{_Q}) a (?P<c>\$?\d[\d.,]*)(?: pesos)?")
_MES = re.compile(rf"(?:como (?:me |nos )?(?:fue|cerre|cerramos|termine|terminamos)|que tal (?:me |nos )?(?:fue|vendi)) {N._PERIODO}")
_CUAL_MAS = re.compile(rf"(?:que |cual )?(?:vend(?:i|imos)|se vendio|sali[oo]|se vende|sale|salio) mas,? (?P<a>{_Q}) o (?P<b>{_Q})(?: {N._PERIODO})?|vend(?:i|imos) mas (?P<c>{_Q}) o (?P<e>{_Q})(?: {N._PERIODO.replace('?P<per>', '?P<per2>')})?")


def _dia_de(m, hoy):
    d = m["d"]
    if "fin" in d.split(" del")[0] and "mes" in d and "viene" not in d:
        return (hoy.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    if "mes" in d:
        return (hoy.replace(day=28) + timedelta(days=4)).replace(day=1)
    if m["n"]:
        n = N.CANT.get(m["n"]) or int(m["n"])
        return hoy + timedelta(days=n * (7 if m["u"].startswith("sem") else 1))
    return hoy + timedelta(days=7 - hoy.weekday())


def entender(p, o, neg, pregunta, hoy=None):
    hoy = hoy or date.today()
    de = lambda m, g: o[m.start(g):m.end(g)] if m[g] else ""
    # ---- preguntas
    if m := _QUE_ENTREGO.fullmatch(p):
        return f"qué tengo que entregar{' ' + de(m, 'd') if m['d'] else ''}" if not p.startswith("que tengo que entregar") else None
    if re.fullmatch(r"(?:que|quien|cuanto) (?:me |nos )?(?:falta|faltan|queda) (?:por )?cobrar", p):
        return "quién me debe"
    if re.fullmatch(r"(?:voy|vamos|vengo) (?:bien|mal|mejor|peor)(?: (?:este|el) mes)?", p):
        return {"que": "comparar", "con": "mes"}
    if m := _MES.fullmatch(p):
        return {"que": "resumen", "periodo": N._periodo_dicho(m["per"])}
    if (m := _CONVIENE.fullmatch(p)) and neg.producto(re.sub(r"(?i)^(?:la|el|los|las) ", "", de(m, "q")))[0]:
        return f"si vendo {de(m, 'q')} a {de(m, 'c')} cuánto me queda"
    if m := _CUAL_MAS.fullmatch(p):
        a, b, per = (("a", "b", "per") if m["a"] else ("c", "e", "per2"))
        return _mas(neg, de(m, a), de(m, b), N._periodo_dicho(m[per]) if m[per] else "ano")
    if pregunta:
        return None
    # ---- lo que ya se entregó
    for r in _RETIRO:
        if (m := r.fullmatch(p)) and (l := pedidos.abiertos(neg, de(m, "c"))):
            if (duda := _no_es_eso(neg, l, de(m, "q"), N.CANT.get(m["k"]) or int(m["k"]) if m["k"] else 0)) is not None:
                return duda or None
            return M._otra(f"entregué el pedido de {de(m, 'c')}{de(m, 'z')}", neg)
    if _TODO.fullmatch(p):
        l = [x for x in pedidos.abiertos(neg) if x["para"] and x["para"] <= hoy.isoformat()]
        if not l:
            return {"que": "dice", "texto": "No tenés pedidos para hoy sin entregar."}
        quien = [q for x in l if (q := pedidos._de_quien(x))]
        if len(l) == 1 and quien:
            return M._otra(f"entregué el pedido de {quien[0]}", neg)
        return {"que": "falta", "texto": f"Hay {len(l)} pedidos hasta hoy. Decime cuáles entregaste y si te los pagaron:", "opciones": [{"texto": f"El de {q}", "frase": f"entregué el pedido de {q}"} for q in quien[:5]]}
    # ---- dos días en una frase
    if m := next((x for r in _DOS_DIAS if (x := r.fullmatch(p))), None):
        q = de(m, "q")
        n, k = (N.CANT.get(m[g]) or int(m[g]) for g in ("n", "k"))
        return M._lista(neg, f"{m['d']} vendí {n} {M._suelto(q, n)}", f"{m['e']} vendí {k} {M._suelto(q, k)}") if m["d"] != m["e"] else None
    # ---- cobros
    if m := _PAGARON.fullmatch(p):
        cs = [neg.contacto(x.strip()) for x in [*de(m, "l").split(","), de(m, "u")]]
        if all(cs) and len({c["id"] for c in cs}) == len(cs):
            deben = [c for c in cs if c["me_debe"] > 0]
            if len(deben) == len(cs):
                return M._lista(neg, *(f"{c['nombre']} me pagó todo" for c in cs))
            no = next(c for c in cs if c["me_debe"] <= 0)
            return {"que": "falta", "texto": f"{no['nombre']} no te debe nada. Decime qué compró, por ejemplo: «le vendí una torta a {no['nombre']}»."}
    if (m := _ME_PAGA.fullmatch(p)) and neg.contacto(de(m, "c")):
        d = _dia_de(m, hoy)
        return f"{de(m, 'c')} me paga el {d.day} de {N._MESES[d.month - 1]}"
    # ---- precios
    if m := _AHORA_VALE.fullmatch(p):
        return f"{de(m, 'a')} ahora {de(m, 'b')} {de(m, 'c')}"
    if m := _NUEVO.fullmatch(p):
        return f"agregá un producto: {de(m, 'q')} {de(m, 'c')}"
    return None


def _no_es_eso(neg, l, cosa, n):
    """None si «cosa» es justo lo que había pedido. {} si no se nombró un producto. Si no coincide o es una parte, lo que hay que preguntar: no se tacha de más."""
    partes = [x for x in re.split(r"(?i),| y (?:(?:la|el|los|las|sus?|un|una|\d+) )?", cosa) if x.strip()]
    busca = [set(neg._raiz(x).split()) for x in partes]
    for x in l:
        r = N._renglones(x["texto"])[0]
        cubre = [any(b and b <= set(neg._raiz(z[1]).split()) for b in busca) for z in r]
        if all(cubre) and (not n or len(r) > 1 or int(r[0][0]) == n):
            return None
    if not any(neg.producto(x)[0] for x in partes):
        return {}
    quien = pedidos._de_quien(l[0])
    dice = "; ".join(" + ".join(f"{z[0]} × {z[1]}" for z in N._renglones(x["texto"])[0]) for x in l[:4])
    return {"que": "falta", "texto": f"El pedido de {quien} es: {dice}. No lo taché. ¿Lo entregaste completo?", "opciones": [{"texto": "Sí, completo", "frase": f"entregué el pedido de {quien}"}]}


def _mas(neg, a, b, periodo):
    """«¿vendí más tortas o budines?»: unidades y plata de cada uno."""
    pa, pb = (neg.producto(re.sub(r"(?i)^(?:la|el|los|las) ", "", x))[0] for x in (a, b))
    if not pa or not pb or pa["id"] == pb["id"]:
        return None
    d, h, titulo = neg.periodo(periodo)
    v = {p["id"]: neg.a._uno(f"SELECT COALESCE(SUM({N.NETO}),0) AS v, COALESCE(SUM(unidades),0) AS n FROM neg_movimientos WHERE producto_id=? AND tipo IN ('venta','devolucion') AND fecha>=? AND fecha<=?", p["id"], d.isoformat(), h.isoformat()) for p in (pa, pb)}
    x, y = v[pa["id"]], v[pb["id"]]
    if not x["n"] and not y["n"]:
        return {"que": "dice", "texto": f"{titulo} no hay ventas anotadas de ninguno de los dos."}
    linea = lambda p, z: f"• {p['nombre']}: {N.corto(z['n'])}, {neg.plata(z['v'])}"
    gana = "Salieron igual." if x["n"] == y["n"] else f"Vendiste más {(pa if x['n'] > y['n'] else pb)['nombre']}."
    plata = "" if x["n"] == y["n"] or (x["n"] > y["n"]) == (x["v"] >= y["v"]) else f" Pero más plata te dejó entrar {(pa if x['v'] > y['v'] else pb)['nombre']}."
    return {"que": "dice", "texto": f"{titulo}:\n{linea(pa, x)}\n{linea(pb, y)}\n{gana}{plata}"}
