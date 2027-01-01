"""Los pedidos ya guardados, cambiados con una frase: «sumale un budín al pedido de Ana», «pasalo para el domingo», «entregué el pedido de Bruno y me pagó». Sin IA."""

import json
import re

from . import negocio as N
from . import promos, senas

_DIA = rf"(?:{'|'.join(N._DIAS)}|(?:pasado )?manana|hoy|\d{{1,2}}(?: de (?:{'|'.join(N._MESES)}|septiembre))?|\d{{1,2}}/\d{{1,2}})"
_C = r"(?:la |el )?(?P<c>[^\d$,:;]{2,40}?)"
_DEL = rf"(?:,? (?:del dia|del|de) (?P<cual>{_DIA}))?"   # «el pedido de Ana del sábado», si tiene más de uno
_PED = r"(?:el |su |al |del |un )?(?:pedido|encargo)"
_X = r"(?P<x>\S.*?)"
_SUMA = r"(?:agrega|agregar|agregame|agregale|suma|sumar|sumame|sumale|pone|ponele|poner|anotale|anade|anadile)"
_SACA = r"(?:saca|sacar|sacame|sacale|quita|quitar|quitale|borrale|resta|restale)"
_CAMBIA = r"(?:cambia|cambiar|cambiame|cambiale|modifica|modificar|pasa|pasar|pasame|move|mover|movi|corre|correr|corri|cambie|pase)"
_HORA = r"(?P<h> (?:a|tipo|desde) las? .{1,20})?"
_FORMAS = [(k, re.compile(x)) for k, x in (
    ("suma", rf"{_SUMA} {_X} (?:al|en el) (?:pedido|encargo) de {_C}{_DEL}"),
    ("suma", rf"al (?:pedido|encargo) de {_C}{_DEL},? {_SUMA} {_X}"),
    ("suma", rf"{_C} (?:me |nos )?(?:agrega|agrego|suma|sumo|quiere agregar|quiere sumar|pidio agregar|pide agregar) {_X}(?: (?:al|a su) (?:pedido|encargo))?"),
    ("suma", rf"{_C} (?:tambien (?:me |nos )?(?:quiere|pide|pidio)|(?:me |nos )?(?:quiere|pide|pidio) tambien) {_X}(?: (?:al|en el|en su) pedido)?"),
    ("saca", rf"{_SACA} {_X} (?:al|del|de el) (?:pedido|encargo) de {_C}{_DEL}"),
    ("saca", rf"al (?:pedido|encargo) de {_C}{_DEL},? {_SACA} {_X}"),
    ("saca", rf"{_C} (?:saca|saco|quiere sacar|ya no quiere|no quiere) {_X} (?:del|de su) (?:pedido|encargo)"),
    ("cambia", rf"{_CAMBIA} (?:el )?(?:pedido|encargo) (?:de|a) {_C}{_DEL} (?:a|al|por|para) {_X}"),
    ("cambia", rf"{_C} (?:me |nos )?(?:quiere (?:cambiar|pasar|modificar)|cambio|cambia|paso|pasa|modifico) {_PED} (?:a|al|por|para) {_X}"),
    ("cambia", rf"(?:el )?(?:pedido|encargo) de {_C}{_DEL} (?:ahora |al final )?(?:es|son|va|queda|quedo|paso|pasa|se paso|cambio)(?: a ser)?(?: de| a| para| en)? {_X}"),
    ("cambia", rf"(?:al final |ahora |mejor ){_C} (?:quiere|pide|lleva|son) {_X}"),
    ("cambia", rf"{_C} (?:al final|ahora|mejor) (?:quiere|pide|lleva|son) {_X}"))]
_PAGA = (rf"(?:,? (?:y )?(?:ya )?(?:me |nos )?(?:l[oa]s? )?(?P<pago>pago|pagaron|cobre|abono)(?: todo)?(?:{N._COMO.replace('(?:en', ' (?:en', 1)})?"
         r"|,? (?:y |pero )?(?P<debe>fiado|(?:me |nos )?(?:l[oa] )?(?:debe|queda debiendo|quedo debiendo)|no (?:me |nos )?(?:l[oa] )?pago(?: todavia)?|todavia no (?:me |nos )?(?:l[oa] )?pago|(?:me )?l[oa] paga despues))?")
_LISTO = [re.compile(x) for x in (
    rf"(?:ya |hoy )*(?:le )?(?:entregue|entregamos|lleve|llevamos|mande|mandamos|di|dimos) el (?:pedido|encargo) (?:de|a|al) {_C}{_DEL}{_PAGA}",
    rf"{_C} (?:ya |hoy )*(?:se llevo|retiro|levanto|busco|(?:vino|paso) (?:a buscar|a retirar|a levantar|por)) {_PED}{_PAGA}",
    rf"(?P<pago>cobre)(?P<ef>)(?P<co>)(?P<medio>)(?P<debe>) el (?:pedido|encargo) (?:de|a|al) {_C}{_DEL}",
    rf"{_C} (?:me |nos )?(?P<pago>pago)(?P<ef>)(?P<co>)(?P<medio>)(?P<debe>) {_PED}",
    rf"{_C} (?:me |nos )?(?P<debe>debe)(?P<pago>)(?P<ef>)(?P<co>)(?P<medio>) {_PED}")]
_NO_VA = [re.compile(x) for x in (rf"{_C} (?:me |nos )?(?:cancelo|cancela|quiere cancelar|ya no quiere|no quiere mas|suspendio) {_PED}", rf"(?:cancela|cancelar|cancelame|cancele|anula|anular|borra|borrar|suspende) el (?:pedido|encargo) de {_C}{_DEL}")]
_VER = [re.compile(x) for x in (
    rf"(?:que|cuanto) (?:me |nos )?(?:pidio|encargo|habia pedido|pide) {_C}", rf"(?:(?:ver|mostrame|decime|como (?:es|era|quedo)|que (?:tiene|lleva|habia en)) )?el (?:pedido|encargo) de {_C}{_DEL}",
    rf"(?:cuando|para cuando|que dia|a que hora) (?:es |entrego |tengo que entregar |viene a buscar |retira |le entrego |va )(?:lo |el pedido |el encargo )(?:de |a ){_C}", rf"(?:cuando|que dia) (?:retira|viene a buscar|se lleva|pasa a buscar) (?:el |su )(?:pedido|encargo) {_C}",
    rf"cuanto (?:(?:me |nos )?falta cobrar(?:le)? (?:a|de|del pedido de)|(?:le |me )?falta pagar(?:me)? (?:a )?|(?:es|sale|son) el pedido de) ?{_C}")]
_ABIERTOS = r"(?:los |mis )?(?:pedidos|encargos)(?: que (?:tengo|hay|me faltan))?"
_CUANTAS = re.compile(r"cuant[oa]s? (?P<q>[^\d$,]{2,50}?) (?:tengo (?:pedid|encargad)[oa]s?|me (?:pidieron|encargaron)|hay (?:pedid|encargad)[oa]s?|tengo que (?:entregar|hacer|preparar)(?: para los pedidos)?)")
_HACER = re.compile(rf"(?:que|cuanto) (?:tengo que|hay que|debo) (?:hacer|preparar|hornear|cocinar|producir|armar|entregar) (?:para|de|con) {_ABIERTOS}|que (?:hago|preparo|cocino) para {_ABIERTOS}|(?:que|cuanto) (?:tengo|hay) pedido|total de {_ABIERTOS}|que me (?:pidieron|encargaron)")
_PLATA = re.compile(rf"(?:cuanto|cuanta plata) (?:voy a|tengo que|tengo para|tengo por|hay para|me falta|falta|puedo) ?(?:cobrar|entrar|juntar)? (?:por|con|de|en) {_ABIERTOS}|cuanto (?:son|suman|valen) {_ABIERTOS}|(?:cuanto|cuanta plata) (?:tengo|hay) en (?:pedidos|encargos)")
_COMPRAR = re.compile(rf"(?:que|cuanto) (?:compro|tengo que comprar|hay que comprar|necesito(?: comprar)?|materiales (?:compro|necesito)|ingredientes (?:compro|necesito)|me hace falta) para {_ABIERTOS}(?: de la semana)?")
_CON_PLATA = re.compile(rf"(?P<a>(?:(?:anot\w+ )?(?:el |un )?pedido de |){_C}(?: ?: ?| (?:me |nos )?(?:quiere|pidio|encargo) )(?P<x>.+?)),? (?:y )?(?:me |ya )?(?:dejo|deja|adelanto|dio|da|entrega) {N._N.format('v')}(?: pesos)?(?P<d>,? (?:para|el) [^$]+)?")
_A_ESA_HORA = re.compile(rf"(?:{_C} (?:lo |la |los |las )?(?:pasa|viene|va a (?:pasar|venir))(?: a (?:buscar|retirar|levantar)(?:lo|la|los|las)?)?|(?:el )?(?:pedido|encargo) de (?P<c2>[^\d$,:;]{{2,40}}?) (?:ahora )?(?:es|va|queda|pasa))(?: (?:para )?(?:el )?(?P<d>{_DIA}))? (?:a|para|tipo) (?P<h>las? \d{{1,2}}(?:[:.]\d{{2}}| y media| y cuarto)?(?: de la (?:manana|tarde|noche))?)(?: hs| horas)?")
_TACHADO = "Cancelado."


def _falta(t, **mas):
    return {"que": "falta", "texto": t, **mas}


def _de_quien(n):
    m = re.match(r"Pedido de ([^\n]+)\n• ", n["texto"])
    return m[1].strip() if m else ""


def _en_renglones(neg, n):
    """El que se escribió suelto («pedido de Carla: torta para el viernes»), con renglones y precios si se entiende entero."""
    if "\n" in n["texto"] or not re.match(r"(?i)pedido de ", n["texto"]):
        return n
    try:
        texto, dudas = neg._ordenar(n["texto"])
    except N.ErrorNegocio:
        return n
    return {**n, "texto": texto} if not dudas and "\n• " in texto else n


def abiertos(neg, dicho="", hechos=False):
    """Los pedidos con renglones que no se vendieron ni cancelaron. Con nombre, los de esa persona: «Ana» también es «Ana López» si no hay otra."""
    l = [n for n in map(lambda n: _en_renglones(neg, n), neg.notas()) if bool(n["hecha"]) == hechos and re.match(r"Pedido[^\n]*\n• ", n["texto"]) and N.VENDIDO not in n["texto"] and _TACHADO not in n["texto"] and N._renglones(n["texto"])]
    if not dicho:
        return l
    d = N.llano(dicho).strip()
    justo = [n for n in l if N.llano(_de_quien(n)) == d]
    if justo or neg.a._uno("SELECT 1 AS x FROM neg_contactos WHERE limpio(nombre)=?", d):
        return justo
    otros = [n for n in l if N.llano(_de_quien(n)).startswith(d + " ")]
    return otros if len({N.llano(_de_quien(n)) for n in otros}) == 1 else []


def _pendientes(neg, dicho):
    """Los pedidos de esa persona, también los que quedaron como una nota suelta."""
    d = re.escape(N.llano(dicho).strip())
    r = re.compile(rf"(?:pedido|encargo) (?:de|para) {d}\b|{d} (?:me |nos )?(?:encargo|pidio)\b")
    return [n for n in neg.notas() if not n["hecha"] and r.match(N.llano(n["texto"]))]


def _dia(t):
    return N.para_cuando("para " + (t if re.match(r"(?:pasado )?manana|hoy|\d+/", t) else "el " + t))


def _uno(neg, m, o, frase, hechos=False):
    """(el pedido, None) o (None, lo que hay que preguntar). (None, None) si esa persona no tiene."""
    g = m.groupdict()
    l = abiertos(neg, o[m.start("c"):m.end("c")], hechos)
    if g.get("cual"):
        l = [n for n in l if n["para"] == _dia(g["cual"])]
    if len(l) > 1:
        quien, dias = _de_quien(l[0]), [n["para"] for n in l]
        if all(dias) and len(set(dias)) == len(dias) and not g.get("cual") and "de " in frase:
            corta = lambda f: f"{int(f[8:])}/{int(f[5:7])}"
            return None, _falta(f"{quien} tiene {len(l)} pedidos. ¿Cuál?", opciones=[{"texto": f"El de{'l' if N.dia_dicho(d)[:3] == 'el ' else ''} {N.dia_dicho(d).removeprefix('el ')}", "frase": frase.format(f" del {corta(d)}")} for d in dias[:4]])
        return None, _falta(f"{quien} tiene {len(l)} pedidos. Cambialo en Anotaciones, así no toco el que no es.")
    return (l[0] if l else None), None


def _cosas(neg, x):
    """Lo que nombra: ([(cantidad o 0 si son todas, nombre)], lo que no está en Productos)."""
    x = re.sub(r"(?i)^(?:solo |solamente |de |que |mas )+", "", x.strip(" ,.;:"))
    if m := re.fullmatch(r"(?:el|la|los|las|todos los|todas las) (?P<q>[^\d$,]{2,50})", N.llano(x)):
        p, por = neg.del_pedido(m["q"])
        return ([(0, p["nombre"])], []) if p and por == 1 else ([], [x[m.start("q"):]])
    lista, dudas = N.cosas_pedidas(re.sub(r"(?i)(?<=\d) mas(?= )|(?<=\w) m[aá]s(?= )", "", x), neg)
    return [(n, q) for n, q, _ in lista], dudas


def _vale(neg, n, q, antes=None):
    """Lo que salen n: con el precio que ya tenía el pedido si se había arreglado otro."""
    p, por = neg.del_pedido(q)
    lista = lambda k: round(promos.vale(p, k * por)) if p and p["precio"] else 0
    if antes and antes[1] and (not p or antes[1] != lista(antes[0])):
        return round(antes[1] / antes[0] * n)
    return lista(n)


def entender(p, o, neg, pregunta):
    de = lambda m, g: o[m.start(g):m.end(g)]
    ver = _ver(p, o, neg, de)
    if ver or pregunta:
        return ver
    if m := _CON_PLATA.fullmatch(p):   # «pedido de Bruno: 1 torta para el viernes, deja 300»
        lista, dudas = N.cosas_pedidas(de(m, "x"), neg)
        if lista and not dudas and (p.startswith(("pedido", "el pedido", "un pedido", "anot")) or senas._es_nombre(neg, de(m, "c"))):
            return f"{N._nombre(de(m, 'c'))} dejó {N.corto(N._valor(m))} de seña por {de(m, 'x').strip(' ,')}{' ' + de(m, 'd').strip(' ,') if m['d'] else ''}"
    for forma in _LISTO:
        if m := forma.fullmatch(p):
            cobra = bool(m["pago"] or m["debe"])
            frase = "entregué el pedido de " + N._nombre(de(m, "c")) + "{}" + (" y me pagó" if m["pago"] else " y me lo debe" if m["debe"] else "")
            n, duda = _uno(neg, m, o, frase)
            if not n and not duda and cobra and (l := abiertos(neg, de(m, "c"), True)):   # lo tachó recién y ahora dice cómo quedó la plata
                n = max(l, key=lambda x: x["id"])
            if duda or not n:
                return duda
            medio = N._cual_medio(m) if m["pago"] and (m["ef"] or m["co"] or m["medio"]) else ""
            return {"que": "pedido", "hace": "entregado", "nota": n["id"], "cobra": cobra, "fiado": int(bool(m["debe"])), "medio": medio}
    for forma in _NO_VA:
        if m := forma.fullmatch(p):
            n, duda = _uno(neg, m, o, "cancelá el pedido de " + N._nombre(de(m, "c")) + "{}")
            return duda or (n and {"que": "pedido", "hace": "cancelar", "nota": n["id"]})
    if m := _A_ESA_HORA.fullmatch(p):   # «Laura pasa a buscar a las 21»: es la hora de su pedido, no otra cosa para hoy
        quien = de(m, "c" if m["c"] else "c2")
        l = _pendientes(neg, quien)
        if len(l) == 1 and (hora := N.una_hora("a " + m["h"])):
            return {"que": "pedido", "hace": "dia", "nota": l[0]["id"], "para": (N.para_cuando("pedido para " + m["d"]) if m["d"] else "") or l[0]["para"], "hora": hora, "quien": N._nombre(quien)}
    for hace, forma in _FORMAS:
        if not (m := forma.fullmatch(p)):
            continue
        x, quien = de(m, "x"), N._nombre(de(m, "c"))
        lista, dudas = _cosas(neg, x)
        n, duda = _uno(neg, m, o, {"suma": f"sumale {x} al pedido de {quien}{{}}", "saca": f"sacale {x} al pedido de {quien}{{}}", "cambia": f"cambiá el pedido de {quien}{{}} a {x}"}[hace] if "{" not in x else "")
        if duda and (lista or hace == "cambia" and N.para_cuando("pedido para " + x)):
            return duda
        if not n:
            continue
        dia = N.para_cuando("pedido para " + x) or N.para_cuando("pedido para el " + x)
        if hace == "cambia" and not lista and dia:
            return {"que": "pedido", "hace": "dia", "nota": n["id"], "para": dia, "hora": N.una_hora(x)}
        if not lista and not dudas:
            continue
        if dudas or not lista:
            return _falta(f"No tengo «{re.sub(r'^1 ', '', dudas[0])}» en Productos, así que no cambié el pedido de {_de_quien(n)}. Cargalo con el precio y escribilo de nuevo." if dudas else "¿Qué le cambio?")
        if hace != "saca" and any(not k for k, _ in lista):
            lista = [(k or 1, q) for k, q in lista]
        return {"que": "pedido", "hace": hace, "nota": n["id"], "lista": lista, "para": dia if hace == "cambia" and re.search(r"\b(?:para|el)\b", N.llano(x)) else "", "dicho": o}
    return None


def _ver(p, o, neg, de):
    if m := _CUANTAS.fullmatch(p):
        prod, por = neg.producto(de(m, "q"))
        return {"que": "pedido", "hace": "cuantas", "producto": prod["id"]} if prod and por == 1 else None
    for hace, forma in (("preparar", _HACER), ("plata", _PLATA), ("comprar", _COMPRAR)):
        if forma.fullmatch(p):
            return {"que": "pedido", "hace": hace}
    for forma in _VER:
        if m := forma.fullmatch(p):
            n = abiertos(neg, de(m, "c"))
            if m.groupdict().get("cual"):
                n = [x for x in n if x["para"] == _dia(m["cual"])]
            c = neg.contacto(de(m, "c"))
            if n and not ("falta" in p and c and c["me_debe"] > 0):
                return {"que": "pedido", "hace": "ver", "notas": [x["id"] for x in n]}
            if c and n and c["me_debe"] > 0:
                sena = sum(senas.de_la_nota(neg, x["texto"])[1] for x in n)
                va, antes = sum(senas._total(x["texto"]) for x in n) - sena, c["me_debe"] + sena
                return {"que": "dice", "texto": f"Por lo que tiene pedido, a {c['nombre']} le falta pagar {neg.plata(va)}. Además te debe {neg.plata(antes)} de antes. En total, {neg.plata(va + antes)}."}
            if c and "falta" in p:
                return {"que": "saldo", "contacto": c["id"]}
            return {"que": "dice", "texto": f"{c['nombre']} no tiene pedidos sin entregar."} if c else None
    return None


def _juntar(neg, notas):
    """{nombre: unidades} de todos esos pedidos. «2 × docenas de Alfajores» son 24 alfajores."""
    r = {}
    for n in notas:
        for k, q, _ in N._renglones(n["texto"])[0]:
            p, por = neg.del_pedido(q)
            r[p["nombre"] if p else q] = r.get(p["nombre"] if p else q, 0) + k * (por if p else 1)
    return r


def _resumen(neg, n):
    S, lista = neg.plata, N._renglones(n["texto"])[0]
    suma, sena, sin = sum(v or 0 for _, _, v in lista), senas.de_la_nota(neg, n["texto"])[1], any(not v for _, _, v in lista)
    t = ", ".join(f"{k} × {q}" for k, q, _ in lista) + "."
    if suma:
        t += f" Son {S(suma)}{' sin contar lo que no tiene precio' if sin else ''}."
    if sena:
        t += f" Dejó {S(sena)} de seña" + (f", falta cobrar {S(suma - sena)}." if suma > sena else ". Ya está todo pago." if suma == sena else f": es {S(sena - suma)} más que el total." if suma else ".")
    return t + (f" Es para {N.dia_dicho(n['para'])}{' a las ' + n['hora'] if n['hora'] else ''}." if n["para"] else " No tiene día puesto.")


def hacer(neg, d):
    S, hace = neg.plata, d["hace"]
    if hace in ("cuantas", "preparar", "plata", "comprar"):
        return {"texto": _de_todos(neg, d, hace)} if hace != "comprar" else _comprar(neg)
    todas = {n["id"]: _en_renglones(neg, n) for n in neg.notas()}
    if hace == "ver":
        l = [todas[i] for i in d["notas"] if i in todas]
        return {"texto": f"Pedido de {_de_quien(l[0])}: {_resumen(neg, l[0])}" if len(l) == 1 else f"{_de_quien(l[0])} tiene {len(l)} pedidos:\n" + "\n".join("• " + _resumen(neg, n) for n in l)}
    if not (n := todas.get(d["nota"])):
        return _falta("Ese pedido ya no está.")
    quien = _de_quien(n) or d.get("quien", "")
    if hace == "entregado":
        sin = next((q for _, q, v in N._renglones(n["texto"])[0] if not v), None)
        if d["cobra"] and sin:
            return _falta(f"Falta el precio de «{sin}» en el pedido de {quien}. Ponelo en Anotaciones y escribilo de nuevo.")
        if d["cobra"]:
            r = neg.vender_pedido(n["id"], quien, d["fiado"], d["medio"])
            return {**r, "texto": r["texto"] if "Anotado: vendiste" in r["texto"] else f"Listo, el pedido de {quien} está entregado. {r['texto']}"}
        neg.guardar_nota(id=n["id"], hecha=True)
        return {"texto": f"Listo, taché el pedido de {quien}: {_resumen(neg, n).split(' Es para')[0].split(' No tiene día')[0]} ¿Te lo pagó?", "opciones": [{"texto": "Sí, ya pagó", "frase": f"cobré el pedido de {quien}"}, {"texto": "Me lo debe", "frase": f"{quien} me debe el pedido"}]}
    if hace == "cancelar":
        sena = senas.de_la_nota(neg, n["texto"])[1]
        neg.guardar_nota(f"{n['texto'][:1980]}\n{_TACHADO}", n["id"], para=n["para"], hora=n["hora"])
        neg.guardar_nota(id=n["id"], hecha=True)
        return {"texto": f"Listo, cancelé el pedido de {quien}." + (f" Había dejado {S(sena)} de seña. ¿Qué hacés con esa plata?" if sena else ""), **({"opciones": [{"texto": "Se la devolví", "frase": f"le devolví la seña a {quien}"}, {"texto": "Me la quedo", "frase": f"me quedé con la seña de {quien}"}]} if sena else {})}
    if hace == "dia":
        hora = d["hora"] or n["hora"]
        neg.guardar_nota(n["texto"], n["id"], para=d["para"], hora=hora)
        return {"texto": f"Listo, pasé el pedido de {quien} para {N.dia_dicho(d['para'])}{' a las ' + hora if hora else ''}." if d["para"] else f"Listo, el pedido de {quien} queda para las {hora}."}
    viejos = N._renglones(n["texto"])[0]
    era = {N.llano(q): (k, v) for k, q, v in viejos}
    if hace == "cambia":
        nuevos = [(k, q) for k, q in d["lista"]]
    else:
        nuevos = [(k, q) for k, q, _ in viejos]
        for k, q in d["lista"]:
            i = next((i for i, (_, y) in enumerate(nuevos) if N.llano(y) == N.llano(q)), None)
            if hace == "suma":
                nuevos = [*nuevos, (k, q)] if i is None else [(a + k, y) if j == i else (a, y) for j, (a, y) in enumerate(nuevos)]
            elif i is None:
                return _falta(f"El pedido de {quien} no tiene «{q}». Tiene {', '.join(f'{a} × {y}' for a, y in nuevos)}.")
            else:
                if k > nuevos[i][0]:
                    return _falta(f"El pedido de {quien} tiene {nuevos[i][0]} de «{q}», no {k}. No cambié nada.")
                nuevos = [(a - k if k else 0, y) if j == i else (a, y) for j, (a, y) in enumerate(nuevos)]
        nuevos = [x for x in nuevos if x[0]]
    if not nuevos:
        return _falta(f"El pedido de {quien} se queda sin nada. ¿Lo cancelo?", opciones=[{"texto": "Sí, cancelalo", "frase": f"cancelá el pedido de {quien}"}])
    if any(k > 999 for k, _ in nuevos):
        return _falta("Es una cantidad muy grande para un pedido. Fijate el número.")
    filas = [(k, q, _vale(neg, k, q, era.get(N.llano(q)))) for k, q in nuevos]
    suma, sena = sum(v for _, _, v in filas), senas.de_la_nota(neg, n["texto"])[1]
    resto = [x for x in n["texto"].split("\n")[1:] if x and not x.startswith(("• ", "Total", "Seña: "))]
    dicho = re.sub(r"\s+", " ", d["dicho"]).replace("•", "-")[:200]
    texto = "\n".join([f"Pedido de {quien}", *(f"• {k} × {q}" + (f": {S(v)}" if v else "") for k, q, v in filas), *([f"Total: {S(suma)}"] if suma else []), *resto, f"Cambio: {dicho}"])
    neg.guardar_nota(senas.con_sena(neg, texto, sena), n["id"], para=d["para"] or n["para"], hora=n["hora"])
    n = next(x for x in neg.notas() if x["id"] == n["id"])
    return {"texto": f"Listo, cambié el pedido de {quien}: {_resumen(neg, n)}" + (f"\nAntes era: {', '.join(f'{k} × {q}' for k, q, _ in viejos)}." if hace == "cambia" else "")}


def _de_todos(neg, d, hace):
    S, l = neg.plata, abiertos(neg)
    if not l:
        return "No tenés pedidos sin entregar. Para guardar uno, escribí: «pedido de Ana: 2 tortas para el sábado»."
    if hace == "cuantas":
        p = next(p for p in neg.productos() if p["id"] == d["producto"])
        n = _juntar(neg, l).get(p["nombre"], 0)
        quienes = [f"{_de_quien(x) or 'sin nombre'}{', ' + N.dia_dicho(x['para']) if x['para'] else ''}" for x in l if p["nombre"] in _juntar(neg, [x])]
        t = f"De «{p['nombre']}» tenés {N.corto(n)} para entregar: {'; '.join(quienes[:8])}." if n else f"No hay ningún pedido de «{p['nombre']}» sin entregar."
        return t + (f" Te quedan {N.corto(p['stock'])}: {'alcanza' if p['stock'] >= n else f'faltan {N.corto(n - p["stock"])}'}." if n and p["stock"] is not None else "")
    if hace == "preparar":
        cuando = sorted({x["para"] for x in l if x["para"]})
        return f"Para {'el pedido' if len(l) == 1 else f'los {len(l)} pedidos'} que tenés sin entregar:\n" + "\n".join(f"• {N.corto(k)} × {q}" for q, k in sorted(_juntar(neg, l).items(), key=lambda x: -x[1])) + (f"\nEl primero es para {N.dia_dicho(cuando[0])}." if cuando else "")
    total = sum(senas._total(x["texto"]) or sum(v or 0 for _, _, v in N._renglones(x["texto"])[0]) for x in l)
    sena = sum(senas.de_la_nota(neg, x["texto"])[1] for x in l)
    sin = sum(any(not v for _, _, v in N._renglones(x["texto"])[0]) for x in l)
    return f"Tenés {len(l)} {'pedido' if len(l) == 1 else 'pedidos'} sin entregar por {S(total)}." + (f" Ya te dejaron {S(sena)} de seña, falta cobrar {S(max(0, total - sena))}." if sena else "") + (f" En {sin} falta algún precio." if sin else "")


def _comprar(neg):
    """Los materiales de todos los pedidos juntos, según «Qué lleva»."""
    l = abiertos(neg)
    if not l:
        return {"texto": _de_todos(neg, {}, "plata")}
    xs, junto, sin = {i["id"]: i for i in neg.insumos()}, {}, []
    for q, k in _juntar(neg, l).items():
        p = neg.del_pedido(q)[0]
        r = json.loads(p["receta"]) if p and p["receta"] else None
        if not r or not r["partes"]:
            sin.append(q)
            continue
        for i, c, u in r["partes"]:
            clase, f = N.UNIDADES[u]
            junto[i] = junto.get(i, 0) + c * f * k / r["salen"]
    if not junto:
        return _falta(f"Todavía no sé qué lleva {' ni '.join(f'«{x}»' for x in sin[:4])}. Cargalo en Productos, en los puntitos, «Qué lleva».")
    chica = {"peso": "g", "liquido": "ml", "largo": "cm", "unidad": "u"}
    medida = lambda i: N._medida(junto[i], chica[N.UNIDADES[xs[i]["unidad"]][0]])
    cuesta = round(sum(neg._parte(xs[i], c, chica[N.UNIDADES[xs[i]["unidad"]][0]]) for i, c in junto.items()))
    t = f"Para {'el pedido' if len(l) == 1 else f'los {len(l)} pedidos'} sin entregar necesitás:\n" + "\n".join(f"• {xs[i]['nombre']}: {medida(i)}" for i in junto) + (f"\nSon {neg.plata(cuesta)} de materiales." if cuesta else "")
    if sin:
        t += f"\nNo cuento {', '.join(f'«{x}»' for x in sin[:4])}: falta cargar qué lleva."
    return {"texto": t, "opciones": [{"texto": "Sumar a mi lista de compras", "frase": "agregá " + ", ".join(f"{medida(i)} de {xs[i]['nombre']}" if N.UNIDADES[xs[i]["unidad"]][0] != "unidad" else f"{medida(i)} {xs[i]['nombre']}" for i in junto) + " a la lista de compras"}]}
