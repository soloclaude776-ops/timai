"""Formas de decir las cosas que tienen vuelta: «vendí la última torta», «no, eran 3 tortas», «borrá la venta de Ana». Sin IA.

entender() devuelve un pedido (dict), la misma frase dicha de una forma que el resto ya entiende (str), o None."""

import re
from datetime import date, timedelta

from . import lista
from . import negocio as N
from . import quitar, existencias, preguntas, anual, atajos, avisale, conversa, repetir, sigue, dinero, enredos, entregas, fechas, mensual, mezclas, ofertas, pedidos, rodeos, sabe, servicios, ventas, vueltas

_K = rf"(?:\d{{1,4}}|{'|'.join(N.CANT)})"
_ART = r"(?:el |la |los |las |mis |un |una )?"
_C = r"(?P<c>[^\d$,]{2,40}?)"
_V = N._N.format("v")
_DIA = rf"(?P<dia>{N._DIA_PAGO})"
_PERDON = r"(?:(?:no|no no|uy|ay|ah|perdon|me equivoque|me confundi|en realidad),? )"
_MAS_VENDI = re.compile(rf"(?:que|cual(?:es)?)(?: productos?)? (?:fue(?:ron)? |es |son )?(?:lo que |el que |los que |el producto que |los productos que )?(?:mas (?:vendi|vendimos|vendo|se vendio|se vende|salio)|(?:vendi|vendimos|vendo|se vendio|se vende|salio) mas) {N._PERIODO}")
_ENTREGA = re.compile(rf"(?:le |les )(?:mande|mandamos|lleve|llevamos|entregue|entregamos|deje|dejamos|di|dimos) (?P<x>{_K} [^\d$,]{{2,50}}?) (?:a|al) {_C}(?:,| y| pero|, y|, pero) (?:(?:me|nos) (?:l[oa]s? )?(?:pagan?|va a pagar|abonan?) {_DIA}|todavia no (?:me |nos )?(?:l[oa]s? )?pag[oa]|no (?:me |nos )?(?:l[oa]s? )?pago(?: todavia)?|(?:me |nos )?(?:l[oa]s? )?(?:debe|queda debiendo|paga despues|paga luego))")
_ATRASO = re.compile(r"(?:quien(?:es)?|cuales|que clientes)(?: son los que)? (?:me |nos )?(?:deben?|estan? debiendo)(?: plata)? (?:desde )?hace (?:mas de )?(?P<n>\d{1,3}|un|una|dos|tres|cuatro|cinco|seis) (?P<u>dias?|semanas?|mes(?:es)?)|(?:quien(?:es)?|cuales|que clientes) (?:me |nos )?(?:deben?) (?:desde )?hace (?:mucho|rato|tiempo|mas tiempo|mas)(?: tiempo)?")


def _dice(t, **mas):
    return {"que": "dice", "texto": t, **mas}


def _falta(t, **mas):
    return {"que": "falta", "texto": t, **mas}


def _n(t):
    return N.CANT.get(t) or int(t)


def entender(p, o, neg, hoy, pregunta, vuelta=0):
    if vuelta < 3 and (r := rodeos.entender(p, o, neg, pregunta)):
        return r if isinstance(r, dict) else entender(N.llano(r), r, neg, hoy, pregunta, vuelta + 1) or r
    if otra := preguntas.periodos(p, o, hoy):
        return entender(N.llano(otra), otra, neg, hoy, pregunta) or otra
    de = lambda m, g: o[m.start(g):m.end(g)]
    if r := pedidos.entender(p, o, neg, pregunta) or lista.entender(p, o, neg, pregunta):
        return r
    if r := preguntas.entender(p, o, neg, pregunta, hoy):
        return r if isinstance(r, dict) else entender(N.llano(r), r, neg, hoy, pregunta) or r
    if r := quitar.entender(p, o, neg, pregunta, hoy) or existencias.devuelto(p, o) or (existencias.entender(p, o, neg, pregunta) if "stock" in p else None):
        return r
    if r := sabe.de_otra_forma(p, o, neg) or atajos.entender(p, o, neg, pregunta) or ofertas.entender(p, o, neg, pregunta) or dinero.entender(p, o, neg, pregunta) or fechas.entender(p, o, neg, pregunta) or anual.entender(p, o, neg, pregunta) or enredos.entender(p, o, neg, pregunta) or vueltas.entender(p, o, neg, pregunta) or entregas.entender(p, o, neg, pregunta) or mensual.entender(p, o, neg, pregunta) or servicios.entender(p, o, neg, pregunta) or conversa.entender(p, o, neg, pregunta) or repetir.entender(p, o, neg, pregunta) or sigue.entender(p, o, neg, pregunta) or avisale.entender(p, o, neg, pregunta) or mezclas.entender(p, o, neg, pregunta) or ventas.entender(p, o, neg, pregunta):
        return r
    if r := existencias.entender(p, o, neg, pregunta):
        return r
    # ---- preguntas
    if m := _MAS_VENDI.fullmatch(p):
        return {"que": "mas_vendido", "periodo": N._periodo_dicho(m["per"])}
    if m := re.fullmatch(r"(?:compara|comparame|comparar|como (?:viene|vengo|venimos)) (?:(?P<s>esta semana)|(?:el |este )?mes)(?: con| contra| comparad[oa] con| respecto (?:de|a))? (?:el |la |del |al )?(?:mes |semana )?(?:anterior|pasad[oa]|de antes)", p):
        return {"que": "comparar", "con": "semana" if m["s"] else "mes"}
    if m := re.fullmatch(rf"(?:cuando|que dia)(?: fue)?(?: la)?(?: ultima vez que)? (?:me |nos )?(?:pago|dio plata) {_C}(?: por ultima vez| la ultima vez)?", p):
        c = neg.contacto(de(m, "c"))
        return {"que": "ultimo_pago", "contacto": c["id"]} if c else N._no_esta(de(m, "c"))
    if m := re.fullmatch(rf"cuanto (?:me |nos )?falta(?:ria)? (?:para|vender para) (?:vender|llegar a(?: vender)?|hacer) {_V}(?: pesos)?(?: (?:este|en el|en este|el) mes)?", p):
        return {"que": "falta_para", "monto": round(N._valor(m) * 100)}
    if m := re.fullmatch(rf"cuanto (?:llevo|he|llevamos) ganad[oa] (?P<x>{N._PERIODO})", p):
        return "cuánto gané " + de(m, "x")
    if m := _ATRASO.fullmatch(p):
        n = {"un": 1, "una": 1}.get(m["n"]) or (_n(m["n"]) if m["n"] else 30)
        return {"que": "atrasados", "dias": n * (1 if not m["u"] else 7 if m["u"].startswith("sem") else 30 if m["u"].startswith("mes") else 1)}
    if (m := re.fullmatch(r"cuant[oa]s? (?P<q>[^\d$,]{2,50}?) (?:tengo que|tendria que|debo|necesito|hay que) vender para (?:pagar|cubrir) (?:el |la |los |las )(?P<f>[^\d$,]{2,40})", p)) and (f := neg.fijo(m["f"])):
        return f"cuántas {de(m, 'q')} tengo que vender para ganar {N.corto(f['monto'] / 100)}"
    if re.fullmatch(r"cuant[oa]s? clientes tengo", p):
        n = len(neg.contactos())
        return _dice(f"Tenés {n} {'persona anotada' if n == 1 else 'personas anotadas'} en Clientes." if n else "Todavía no anotaste clientes. Se suman solos cuando escribís, por ejemplo: «le vendí a Ana 2 tortas por 900».")
    if re.fullmatch(r"(?:cuant[oa]|que) (?:stock|mercaderia) (?:me queda|tengo|hay)|cuant[oa] (?:plata |dinero )?(?:tengo|hay) en (?:mercaderia|stock|productos)|cuanto vale (?:mi|la|el) (?:mercaderia|stock)|(?:mi |el )?stock|que me queda", p):
        return _mercaderia(neg)
    if m := re.fullmatch(rf"(?:estoy|estare|tengo) libre (?P<d>hoy|manana|pasado manana|(?:el |este )(?:{'|'.join(N._DIAS)}))(?: (?:a las|a la|de|por la) .{{1,20}})?", p):
        return "qué tengo " + de(m, "d")
    if pregunta:
        return None
    # ---- correcciones
    if re.fullmatch(rf"{_PERDON}?(?:eso|esa|ese|esto) no (?:iba|va)", p):
        return "borrá lo último"
    if re.fullmatch(rf"{_PERDON}?(?:eso|esa|ese|esto) (?:no (?:era|fue|es)(?: asi)?|esta mal|estuvo mal)", p):
        return _falta("¿Qué estuvo mal? Decime cómo era: «eran 600», «eran 3 tortas» o «fue Ana». Si no tenía que ir, la borro.", opciones=[{"texto": "Borrá lo último", "frase": "borrá lo último"}])
    if m := re.fullmatch(rf"{_PERDON}*(?:eran|era|fueron|son) (?P<n>{_K}) (?P<q>[^\d$,]{{3,50}})", p):
        u = neg.a._uno("SELECT * FROM neg_movimientos ORDER BY id DESC LIMIT 1")
        if u and u["cantidad"] and not re.match(r"pesos|mil\b|lucas?\b", m["q"]) and _lo_mismo(neg, u, m["q"]):
            return {"que": "eran", "n": _n(m["n"]), "detalle": de(m, "q")}
    if m := re.fullmatch(rf"(?P<no>{_PERDON}+)?(?:fue|era|fue a|era de|era para|fue para|se l[oa]s? vendi a|fue de) {_C}", p):
        c = neg.contacto(de(m, "c"))
        if c and (m["no"] or not re.match(r"(?:un|una|el|la|los|las) ", m["c"])):
            return {"que": "fue_de", "contacto": c["nombre"]}
    if m := re.fullmatch(r"(?:borra|borrar|borrame|saca|sacame|elimina|eliminar|anula|anular) (?:la |el )(?:ultim[oa] )?(?P<t>venta|cobro|pago|gasto|compra|cuenta)(?: que (?:le |me )?hi(?:ce|zo))? (?:de|a|del) " + _C, p):
        c = neg.contacto(de(m, "c"))
        tipos = {"venta": ("venta",), "cobro": ("cobro",), "pago": ("cobro", "pago"), "gasto": ("gasto",), "compra": ("venta", "gasto"), "cuenta": N.TIPOS}[m["t"]]
        x = next((x for x in sorted(neg.movimientos(contacto=c["id"] if c else None), key=lambda x: -x["id"]) if (x["tipo"] in tipos and (c or _lo_mismo(neg, x, re.sub(r"^(?:el|la|los|las) ", "", m["c"]))))), None)
        if c and not x:
            return _falta(f"No encontré ninguna de {c['nombre']}.")
        if not x and m["t"] in ("venta", "gasto", "compra") and re.match("borr|elim|anul", p):
            return _falta(f"No encontré {'ninguna' if m['t'] != 'gasto' else 'ningún'} {m['t']} de «{de(m, 'c')}». Fijate en Caja con qué nombre quedó.")
        if x:
            f = date.fromisoformat(x["fecha"])
            return _falta(f"¿Borro {N._LA.get(x['tipo'], 'el ' + x['tipo'])} de {neg.plata(x['monto'])}{' («' + x['que'] + '»)' if x['que'] else ''} {"de " + c["nombre"] + ", " if c else ""}del {f.day}/{f.month}?", opciones=[{"texto": "Sí, borrala" if x["tipo"] in N._LA else "Sí, borralo", "frase": f"borrá la cuenta número {x['id']}"}])
    if m := re.fullmatch(r"borra la cuenta numero (?P<n>\d{1,9})", p):
        return {"que": "borrar_una", "id": int(m["n"])}
    if re.fullmatch(r"(?:borra|borrar|elimina|eliminar|saca) (?:todo|todas las cuentas|(?:todo )?lo de (?:hoy|ayer|esta semana|este mes))", p):
        return _falta("Todo junto no lo borro, por si acaso. En Caja, tocá los tres puntitos de cada cuenta que esté mal. Si fue la última, escribí «borrá lo último».")
    if re.fullmatch(r"(?:hoy )?(?:no (?:vendi|vendimos|hice|entro)|no se vendio) nada(?: hoy)?", p):
        v = neg.totales(hoy.isoformat(), hoy.isoformat())["ventas"]
        return _dice(f"Hoy tenés ventas anotadas por {neg.plata(v)}. Si alguna está mal, tocá los tres puntitos en Caja." if v > 0 else "Está bien, hoy queda en cero. No hace falta anotar nada.")
    # ---- cuentas dichas de otra forma
    if m := re.fullmatch(r"(?P<a>.*\b(?:cobre|cobramos|vendi|vendimos)\b.*\d.*?),? (?:con (?:el )?envio(?: incluido)?|envio incluido)", p):
        return de(m, "a")
    if m := re.fullmatch(rf"(?P<a>(?:le |les )?vend(?:i|imos) .+?),? (?:y|mas|con|,) (?:los )?{_V}(?: pesos)? (?:de|del|por el|por) envio", p):
        return f"{de(m, 'a')} con envío {N.corto(N._valor(m))}"
    if m := re.fullmatch(rf"(?P<a>(?:le |les )?vend(?:i|imos) .+?),? (?:y|pero|,) ?(?:me )?(?:cobraron|descontaron|sacaron|quedaron con) {_V}(?: pesos)? (?:de|por|para) (?:la )?comision(?P<x> de [^\d$,]{{2,30}})?", p):
        donde = re.search(r" (?:por|en) (mercado libre|mercadolibre|facebook|marketplace|instagram|pedidos ?ya|rappi)\b", m["a"])
        a = de(m, "a")
        r = N.entender(a[:donde.start()] + a[donde.end():] if donde else a, neg, hoy)
        if r and r["que"] == "movimiento" and r["tipo"] == "venta":
            return {"que": "varios", "lista": [r, {"que": "movimiento", "tipo": "gasto", "monto": round(N._valor(m) * 100), "detalle": "comisión" + (" de " + a[donde.start(1):donde.end(1)] if donde else de(m, "x") if m["x"] else ""), **({"fecha": r["fecha"]} if r.get("fecha") else {})}]}
    if m := re.fullmatch(rf"(?:me |nos )?(?:dieron|dejaron|dio|dejo)(?: una)? (?:{_V}(?: pesos)? de propina|propina de {N._N.format('w')}(?: pesos)?)|propinas?:? (?:de )?{N._N.format('z')}(?: pesos)?", p):
        return f"vendí propina por {N.corto(N._valor(m, 'v' if m['v'] else 'w' if m['w'] else 'z'))}"
    if (m := re.fullmatch(rf"(?:me (?:lleve|comi|tome|quede con)|nos (?:llevamos|comimos)|use|usamos|consumi) (?P<x>{_K} [^\d$,]{{2,50}}?)(?: (?:para (?:mi|casa|nosotros|la casa|la familia|el negocio|probar)|en casa))?", p)) and _es(neg, m["x"]):
        return "regalé " + de(m, "x")
    if m := re.fullmatch(rf"{_C} (?:ya )?(?:paso a (?:buscar|retirar|levantar)|retiro|vino a buscar|vino por|se llevo|busco|levanto) (?:el |la |los |las |su |sus )(?P<x>[^\d$,]{{2,50}})", p):
        c = de(m, "c")
        if any(not n["hecha"] and re.match(r"(?:pedido|encargo)\b", N.llano(n["texto"])) and re.search(rf"\b{re.escape(m['c'])}\b", N.llano(n["texto"])) for n in neg.notas()):
            return "entregué lo de " + c
    if m := re.fullmatch(rf"{_C} (?:trabajo|hizo|me trabajo) (?P<h>\d{{1,2}}(?:[.,]5)?) horas? a {_V}(?: pesos)?(?: (?:la hora|por hora|cada una))?", p):
        total, c = round(N.numero(m["h"]) * N._valor(m) * 100), de(m, "c")
        return _falta(f"Son {neg.plata(total)}. ¿Ya le pagaste a {c}?", opciones=[{"texto": "Sí, le pagué", "frase": f"le pagué {N.corto(total / 100)} a {c} por {m['h']} horas"}, {"texto": "Todavía no", "frase": f"le debo {N.corto(total / 100)} a {c} por {m['h']} horas"}])
    if m := re.fullmatch(rf"(?:hice|hicimos|fui a hacer) (?:las |unas |la )?compras?(?: (?:por|y gaste|y fueron|de))?,? {_V}(?: pesos)?|(?:las )?compras (?:me |nos )?(?:fueron|salieron|costaron) {N._N.format('w')}(?: pesos)?", p):
        return f"gasté {N.corto(N._valor(m) if m['v'] else N._valor(m, 'w'))} en compras"
    if (m := _ENTREGA.fullmatch(p)) and _es(neg, m["x"]):
        return f"le vendí a {de(m, 'c')} {de(m, 'x')} fiado" + (f", me paga {de(m, 'dia')}" if m["dia"] else "")
    if (m := re.fullmatch(rf"vend(?:i|imos) (?:ya )?(?:tod[oa]s? )(?:el |la |los |las |mis )(?P<q>[^\d$,]{{2,50}}?)(?P<f>(?: que (?:tenia|quedaban?|habia))?)(?P<z> (?:en efectivo|con tarjeta|por transferencia))?", p)) and (l := neg.producto(m["q"]))[0] and l[1] == 1:
        s = l[0]["stock"]
        return f"vendí {N.corto(s)} {de(m, 'q')}{m['z'] or ''}" if s and s > 0 else _falta(f"No sé cuántas tenías de «{l[0]['nombre']}». Decime el número, por ejemplo: «vendí 5 {l[0]['nombre'].lower()}».")
    if (m := re.fullmatch(rf"(?P<a>(?:le )?vend(?:i|imos) (?:a [^\d$,]{{2,30}}? )?)(?:la ultima|el ultimo|(?:las|los) ultim[oa]s (?P<n>{_K})) (?P<q>[^\d$,]{{2,60}}?(?: (?:a|por) \$?\d[\d.,]*)?)", p)):
        return f"{de(m, 'a')}{_n(m['n']) if m['n'] else 1} {de(m, 'q')}"
    if m := re.fullmatch(rf"(?P<a>.*\bvend(?:i|imos) .+?)(?:,| y|, y) (?:ya )?(?:solo )?(?:me |nos )(?:quedan?|quedaron|quedo) (?:solo )?(?P<n>{_K}|ningun[oa]?|nada)", p):
        r = N.entender(o[:m.end("a")], neg, hoy)
        if r and r["que"] == "movimiento" and r.get("producto"):
            return {"que": "vendio_y_queda", "base": r, "producto": r["producto"], "stock": 0 if m["n"][0] == "n" and m["n"] != "nueve" else _n(m["n"])}
        return r if r and r["que"] == "falta" else None
    if (m := re.fullmatch(rf"(?:me|nos) (?:robaron|sacaron|afanaron|chorearon) (?P<x>{_K} [^\d$,]{{2,50}})", p)) and _es(neg, m["x"]):
        return "se me rompieron " + de(m, "x")
    if (m := re.fullmatch(rf"(?:le |les )?(?:subi|baje|subimos|bajamos|cambie|puse) el precio (?:a|de) (?P<q>[^\d$,]{{2,50}}?) (?:a|en) {_V}(?: pesos)?", p)) and _es(neg, m["q"]):
        return f"{de(m, 'q')} sale {N.corto(N._valor(m))}"
    if m := re.fullmatch(rf"(?:ahora |tambien |empece a )*(?:vendo|vendemos|vender|ofrezco|ofrecemos) (?:tambien |ahora )?{_ART}(?P<q>[^\d$,]{{3,50}}?) (?:a|por) {_V}(?: pesos)?(?: cada un[oa]| c/u| la unidad)?", p):
        prod, por = neg.producto(m["q"])
        if prod and por == 1:
            return {"que": "poner_precio", "producto": prod["id"], "precio": round(N._valor(m) * 100)}
        if not prod and not neg.parecidos(m["q"]) and not re.search(r"\b(?:docenas?|kilos?|litros?|metros?|todo|auto|moto|casa|celular)\b", m["q"]):
            return {"que": "producto_nuevo", "nombre": N._limpiar(de(m, "q")), "precio": round(N._valor(m) * 100)}
    if m := (re.fullmatch(r"(?P<q>[^\d$,]{2,60}?) (?:ya )?no (?:l[oa]s? )(?:hago|vendo|hacemos|vendemos|voy a (?:hacer|vender)) mas", p) or re.fullmatch(r"(?:ya )?no (?:hago|vendo|hacemos|vendemos) mas (?P<q>[^\d$,]{2,60})", p) or re.fullmatch(r"deje de (?:hacer|vender) (?P<q>[^\d$,]{2,60})", p)):
        prod, por = neg.producto(re.sub(r"^(?:el|la|los|las) ", "", m["q"]))
        if prod and por == 1:
            return {"que": "sacar_producto", "producto": prod["id"]}
    if (m := re.fullmatch(rf"(?:me |nos )compraron (?P<x>{_K} [^\d$,]{{2,60}}?)(?P<z> para {N._DIA_PAGO.replace('(?:para )?', '')})?(?P<r> .*)?", p)) and _es(neg, m["x"]) and not m["r"]:
        return f"me encargaron {de(m, 'x')}{de(m, 'z')}" if m["z"] else f"vendí {de(m, 'x')}"
    if m := (re.fullmatch(rf"{_C} (?:me |nos )?(?:tiene|tendria) que (?:pagar|dar)(?:me|nos)? {_V}(?: pesos)?(?: {_DIA})?", p) or re.fullmatch(rf"(?:tengo que|hay que) cobrarle {_V}(?: pesos)? (?:a|al) {_C}(?: {_DIA})?", p)):
        c, v = neg.contacto(de(m, "c")), round(N._valor(m) * 100)
        cuando = f", me paga {de(m, 'dia')}" if m["dia"] else ""
        if not c or c["me_debe"] <= 0:
            return f"{de(m, 'c')} me debe {N.corto(v / 100)}{cuando}" if c or de(m, "c")[0].isupper() else None
        if c["me_debe"] == v:
            return f"me paga {de(m, 'dia')} {c['nombre']}" if m["dia"] else _dice(f"Ya lo tengo: {c['nombre']} te debe {neg.plata(v)}.")
        return _falta(f"Tengo anotado que {c['nombre']} te debe {neg.plata(c['me_debe'])}. ¿Estos {neg.plata(v)} son parte de eso o es otra deuda?", opciones=[{"texto": "Es parte de eso", "frase": f"me paga {de(m, 'dia')} {c['nombre']}" if m["dia"] else f"¿cuánto me debe {c['nombre']}?"}, {"texto": "Es otra deuda", "frase": f"{c['nombre']} me debe {N.corto(v / 100)} más"}])
    if re.fullmatch(r"(?:mandale|mandales|mandar|manda|escribile|escribiles|avisale|avisales|recordale|recordales|recorda)(?:le|les)? ?(?:un |el )?(?:mensaje |recordatorio |aviso |whatsapp )?(?:a )?(?:todos |todas )?(?:a )?(?:los|las) que (?:me |nos )?deben", p):
        return {"que": "a_quien_recordar"}
    return None



def _mercaderia(neg):
    l = [p for p in neg.productos() if p["stock"] is not None and p["stock"] > 0]
    if not l:
        return _dice("No sé cuánto tenés. Decime, por ejemplo: «quedan 12 tortas», y desde ahí lo llevo solo.")
    S, venta, costo, sin = neg.plata, sum(p["stock"] * p["precio"] for p in l), sum(p["stock"] * p["costo"] for p in l), sum(not p["costo"] for p in l)
    t = "Te queda:\n" + "\n".join(f"• {p['nombre']}: {N.corto(p['stock'])}" for p in l[:15]) + (f"\nY {len(l) - 15} más." if len(l) > 15 else "")
    return _dice(t + (f"\nVendiendo todo entran {S(round(venta))}." if venta else "") + (f" Te costó {S(round(costo))}{', sin contar ' + str(sin) + ' que no tienen costo' if sin else ''}." if costo else ""))


def _es(neg, x):
    """¿Es algo de Productos? Con o sin la cantidad adelante."""
    x = re.sub(rf"^(?:{_K}|el|la|los|las) ", "", x)
    return bool(neg.producto(x)[0])


def _lo_mismo(neg, u, q):
    prod = neg.producto(q)[0]
    return bool(prod and prod["id"] == u["producto_id"]) or neg._raiz(N._limpiar(q)) == neg._raiz(u["que"] or "")


def _desde(neg, c):
    """Desde qué día debe: lo que pagó cubre primero lo más viejo."""
    l = sorted(neg.movimientos(contacto=c["id"]), key=lambda x: (x["fecha"], x["id"]))
    paga = sum(x["monto"] for x in l if x["tipo"] == "cobro" or x["tipo"] == "devolucion" and x["fiado"])
    for x in l:
        if x["fiado"] and x["tipo"] in ("venta", "retiro"):
            paga -= x["monto"]
            if paga < 0:
                return date.fromisoformat(x["fecha"])
    return None


def _ultima(neg):
    """La última cuenta, si se puede corregir: (cuenta, None) o (None, qué contestar)."""
    u = neg.a._uno("SELECT * FROM neg_movimientos ORDER BY id DESC LIMIT 1")
    if not u:
        return None, {"texto": "Todavía no hay cuentas para corregir.", "falta": True}
    otro = neg.a._uno("SELECT creado FROM neg_movimientos WHERE id<? ORDER BY id DESC LIMIT 1", u["id"])
    if otro and (u["creado"] or 0) - (otro["creado"] or 0) < 0.5 or neg.a._uno("SELECT id FROM neg_cuotas WHERE movimiento_id=?", u["id"]):
        return None, {"texto": "Lo último fueron varias cuentas juntas. Escribí «borrá lo último» o tocá los tres puntitos de la que está mal.", "falta": True}
    return u, None


def hacer(neg, d):
    S, que = neg.plata, d["que"]
    if que == "lista":
        return lista.hacer(neg, d)
    if que == "ultimo_pago":
        c = next(c for c in neg.contactos() if c["id"] == d["contacto"])
        x = next((x for x in neg.movimientos(contacto=c["id"]) if x["tipo"] == "cobro"), None)
        debe = f" Te debe {S(c['me_debe'])}." if c["me_debe"] > 0 else ""
        if not x:
            return {"texto": f"No tengo anotado ningún pago de {c['nombre']}.{debe}"}
        dias = (date.today() - date.fromisoformat(x["fecha"])).days
        return {"texto": f"El último pago de {c['nombre']} fue {N.dia_dicho(x['fecha'])}{f', hace {dias} días' if dias > 1 else ''}: {S(x['monto'])}.{debe}"}
    if que == "falta_para":
        hoy = date.today()
        v = neg.totales(hoy.replace(day=1).isoformat(), hoy.isoformat())["ventas"]
        quedan = ((hoy.replace(day=1) + timedelta(days=32)).replace(day=1) - hoy).days
        if v >= d["monto"]:
            return {"texto": f"Ya llegaste: este mes vendiste {S(v)}."}
        falta = d["monto"] - v
        return {"texto": f"Este mes vendiste {S(v)}, te faltan {S(falta)}. " + (f"Son {S(-(-falta // quedan // 100) * 100)} por día hasta fin de mes." if quedan > 1 else "Hoy es el último día del mes.")}
    if que == "atrasados":
        l = [(f, c) for c in neg.contactos() if c["me_debe"] > 0 and (f := _desde(neg, c)) and (date.today() - f).days >= d["dias"]]
        if not l:
            return {"texto": f"Nadie te debe desde hace {'más de un mes' if d['dias'] == 30 else str(d['dias']) + ' días'}."}
        l.sort(key=lambda x: x[0])
        return {"texto": "Te deben desde hace rato:\n" + "\n".join(f"• {c['nombre']}: {S(c['me_debe'])}, hace {(date.today() - f).days} días" for f, c in l[:15])}
    if que == "a_quien_recordar":
        l = sorted((c for c in neg.contactos() if c["me_debe"] > 0), key=lambda c: -c["me_debe"])
        return {"texto": "Los mensajes los mandás vos, así nadie recibe nada sin que lo mires. En Clientes, tocá «Recordarle» y te lo dejo escrito:\n" + "\n".join(f"• {c['nombre']}: {S(c['me_debe'])}" for c in l[:15]) if l else "No te debe nadie."}
    if que == "borrar_una":
        x = neg.a._uno("SELECT * FROM neg_movimientos WHERE id=?", d["id"])
        if not x:
            return {"texto": "Esa cuenta ya no está.", "falta": True}
        neg.borrar(x["id"])
        return {"texto": f"Borré {N._LA.get(x['tipo'], 'el ' + x['tipo'])} de {S(x['monto'])}{' («' + x['que'] + '»)' if x['que'] else ''}."}
    if que == "vendio_y_queda":
        r = neg.hacer(d["base"])
        neg.a._hacer("UPDATE neg_productos SET stock=? WHERE id=?", d["stock"], d["producto"])
        neg._cambio()
        return {**r, "texto": re.sub(r" Ojo: (?:te quedan|vendiste más)[^.]*\.", "", r["texto"]) + f" Te quedan {N.corto(d['stock'])}."}
    with neg.a._lock:
        u, mal = _ultima(neg)
        if mal:
            return mal
        if que == "eran":
            n, antes = d["n"], u["cantidad"]
            prod = next((p for p in neg.productos() if p["id"] == u["producto_id"]), None)
            por = u["unidades"] / antes if u["unidades"] else 0
            de_lista = prod and por and prod["precio"] and u["monto"] == round(N.promos.vale(prod, u["unidades"]))
            monto = round(N.promos.vale(prod, n * por)) if de_lista else round(u["monto"] / antes * n)
            if not 0 < monto <= N.TOPE:
                raise N.ErrorNegocio("El monto tiene que ser mayor que cero.")
            neg.a._hacer("UPDATE neg_movimientos SET cantidad=?, unidades=?, monto=?, que=? WHERE id=?", n, n * por, monto, N._limpiar(d["detalle"])[:120], u["id"])
            neg._mover_stock(u["producto_id"], u["unidades"] - n * por if u["unidades"] else 0)
            neg._cambio()
            return {"texto": f"Corregido: {n} {N._limpiar(d['detalle'])}, {S(monto)}. Antes decía {N.corto(antes)} por {S(u['monto'])}."}
        # fue_de: la cuenta era de otra persona
        antes = next((c["nombre"] for c in neg.contactos() if c["id"] == u["contacto_id"]), "")
        quien = neg._persona(d["contacto"])
        if quien == u["contacto_id"]:
            return {"texto": f"Ya está a nombre de {antes}."}
        neg.a._hacer("UPDATE neg_movimientos SET contacto_id=? WHERE id=?", quien, u["id"])
        neg._cambio()
        c = next(c for c in neg.contactos() if c["id"] == quien)
        return {"texto": f"Corregido: {N._LA.get(u['tipo'], 'el ' + u['tipo'])} de {S(u['monto'])} es de {c['nombre']}{f', no de {antes}' if antes else ''}." + (f" {c['nombre']} te debe {S(c['me_debe'])}." if c["me_debe"] > 0 else "")}


QUE = ("ultimo_pago", "falta_para", "atrasados", "a_quien_recordar", "borrar_una", "vendio_y_queda", "eran", "fue_de", "lista")
