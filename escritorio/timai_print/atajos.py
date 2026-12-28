"""Maneras cortas de decir lo de todos los días: «cargué nafta 1000», «corté el pelo a Ana, 400», «Bruno me pagó la deuda», «1500 luz». Sin IA."""

import json
import re
from datetime import date

from . import negocio as N
from . import oficios, planes

_V = N._N.format("v")
_C = r"(?P<c>[^\d$,]{2,40}?)"
_DIA = r"(?P<dia>(?:hoy|ayer|anteayer),? )?"
_K = rf"(?:\d{{1,4}}|{'|'.join(N.CANT)})"
# Lo que es gasto aunque nadie diga «gasté».
_GASTO = (r"(?:luz|agua|gas|garrafa|nafta|gasoil|combustible|internet|wifi|telefono|celular|alquiler|peajes?|estacionamiento|sueldos?|jornal|contador|impuestos?|dgi|bps|iva|monotributo|ute|ose|antel|"
          r"seguro|patente|omnibus|taxi|uber|supermercado|super|feria|ferreteria|farmacia)")   # sin flete ni limpieza: para algunos es lo que venden
_SOLO = _GASTO.replace("alquiler|", "")   # el que alquila algo lo cobra
_VINO = r"(?:gasista|plomero|plomera|sanitario|electricista|pintor|pintora|tecnico|tecnica|mecanico|mecanica|jardinero|jardinera|albanil|cerrajero|cerrajera|carpintero|carpintera|limpiadora|contador|contadora|cadete|flete)"


def entender(p, o, neg, pregunta):
    """La misma frase como el resto ya la entiende (str), un pedido (dict) o None."""
    de = lambda m, g: o[m.start(g):m.end(g)]
    dia = lambda m: (m["dia"].strip(" ,") + " ") if m["dia"] else ""
    falta = lambda t: {"que": "falta", "texto": t}
    v = lambda m, g="v": N.corto(N._valor(m, g))
    # ---- preguntas
    if re.fullmatch(r"cuanto (?:tengo que|voy a|me falta|falta|tengo para) cobrar(?: esta semana| este mes)?|cuanta plata me deben", p):
        return "quién me debe"
    if m := re.fullmatch(rf"cuanta (?:plata|guita) (?:hice|hicimos|junte|entro|vendi)(?: (?P<per>{N._PERIODO.replace('?P<per>', '?:')}))?", p):
        return f"cuánto vendí {m['per'] or 'hoy'}"
    if m := re.fullmatch(rf"cuanto (?:llevo |he )?(?:pague|pagado|pagamos|puse) (?:de|en|por) (?:la |el |los |las )?(?P<q>[^\d$,]{{2,40}}?)(?: (?P<per>{N._PERIODO.replace('?P<per>', '?:')}))?", p):
        return f"cuánto gasté en {de(m, 'q')}" + (f" {de(m, 'per')}" if m["per"] else "")
    if m := re.fullmatch(rf"cuanto le cobro (?:a|al) [^\d$,]{{2,40}}? por (?P<q>{_K} .+)", p):
        return f"cuánto es {de(m, 'q')}"
    if m := re.fullmatch(rf"(?:compara(?:me|r)?|que fue mejor,?) (?P<a>{'|'.join(N._MESES)}|septiembre) (?:con|contra|y|o) (?P<b>{'|'.join(N._MESES)}|septiembre)", p):
        l = []
        for g in ("a", "b"):
            d, h, titulo = neg.periodo(N._periodo_dicho(m[g]))
            l.append((titulo, neg.totales(d.isoformat(), h.isoformat())))
        S = neg.plata
        t = "\n".join(f"• {n}: vendiste {S(x['ventas'])}, gastaste {S(x['gastos'])}" + (f" y te quedaron {S(x['queda'])}." if x["queda"] >= 0 else f" y perdiste {S(-x['queda'])}.") for n, x in l)
        a, b = l[0][1]["queda"], l[1][1]["queda"]
        return {"que": "dice", "texto": t + ("\nNo hay nada anotado en esos meses." if not (l[0][1]["cuantos"] or l[1][1]["cuantos"]) else "" if a == b else f"\nTe fue mejor {(l[0] if a > b else l[1])[0].lower()}, por {S(abs(a - b))}.")}
    if (m := re.fullmatch(r"(?:cuant[oa]s? |para cuant[oa]s? )(?P<q>[^\d$,]{2,50}?) (?:puedo hacer|podemos hacer|podria hacer|hago|hacemos|me salen|me sale|salen|sale|me da|me dan|me alcanza|alcanza|me rinde|rinde)(?: (?:con|si tengo|si uso))? (?P<x>.+)", p) or re.fullmatch(r"(?:con|si tengo|tengo) (?P<x>.+?),? (?:cuant[oa]s? |para cuant[oa]s? )(?P<q>[^\d$,]{2,50}?) (?:puedo hacer|podemos hacer|hago|hacemos|me salen|salen|me alcanza|alcanza)", p)):
        return _alcanza(de(m, "q"), de(m, "x"), neg)
    if pregunta:
        return None
    # ---- vino a trabajar alguien, o se nombra el gasto solo
    if m := re.fullmatch(rf"{_DIA}vino (?:el |la |un |una )(?P<q>{_VINO})(?:,| y| y me cobro| y le pague| y cobro)? ?{_V}(?: pesos)?", p):
        return f"{dia(m)}gasté {v(m)} en {de(m, 'q')}"
    if m := (re.fullmatch(rf"{_DIA}(?:cargue|cargamos|puse|eche) (?P<q>nafta|gasoil|combustible|gas)(?: por|,)? {_V}(?: pesos)?", p) or re.fullmatch(rf"{_DIA}(?:cargue|cargamos|puse|eche) {_V}(?: pesos)? (?:de|en) (?P<q>nafta|gasoil|combustible|gas)", p)):
        return f"{dia(m)}gasté {v(m)} en {de(m, 'q')}"
    if re.fullmatch(rf"{N._N.format('v')} {_SOLO}(?:(?:,| y|, y) {N._N.format('w')} {_SOLO})*", p) or re.fullmatch(rf"(?:\$?\d[\d.,]*(?: ?mil| lucas?)?(?: pesos)? {_SOLO}(?:, y | y |, )?){{2,6}}", p):
        partes = list(re.finditer(rf"{_V} (?P<q>{_SOLO})(?=,| |$)", p))
        if partes and all(N._valor(x) >= 10 and not neg.producto(de(x, "q"))[0] for x in partes):   # «2 garrafas» es una cantidad
            return ", ".join(f"gasté {v(x)} en {de(x, 'q')}" for x in partes)
    if m := re.fullmatch(rf"(?P<q>{_SOLO}),?:? {_V}(?: pesos)?", p):
        return f"gasté {v(m)} en {de(m, 'q')}" if N._valor(m) >= 10 and not neg.producto(de(m, "q"))[0] else None
    if (m := re.fullmatch(rf"(?:ya |hoy )*(?:pague|pagamos) (?P<q>(?:la |el |los )?{_GASTO})(?: hoy)?", p)) and not neg.fijo(re.sub(r"^(?:la|el|los) ", "", de(m, "q"))):
        return falta(f"¿Cuánto pagaste? Escribilo así: «pagué {de(m, 'q')} 1500».")
    # ---- trabajos
    if m := re.fullmatch(rf"{_DIA}(?:le |les )?(?P<hice>{'|'.join(oficios._HACER)}) (?P<q>[^\d$,]{{2,60}}? (?:a|al|para) [^\d$,]{{2,40}}?), {_V}(?: pesos)?", p):
        return f"{dia(m)}{'le ' if ' a ' in m['q'] or ' al ' in m['q'] else ''}{de(m, 'hice')} {de(m, 'q')} por {v(m)}"
    if m := re.fullmatch(rf"{_DIA}(?:le )?(?P<hice>cambie|arregle|repare|revise|pinte|lave|limpie|instale) (?:el |la |los |las )?(?P<q>[^\d$,]{{2,40}}?) (?:a|al|a la) (?P<x>auto|moto|bici|bicicleta|camioneta|camion|celular|computadora|casa|heladera|lavarropas)(?: de {_C})?,?(?: por| a)? {_V}(?: pesos)?", p):
        nombre, x = oficios._HACER[m["hice"]], m["x"]
        return f"{dia(m)}{'le vendí a ' + N._nombre(de(m, 'c')) + ' ' if m['c'] else 'vendí '}1 {nombre} de {de(m, 'q')} por {v(m)}" if x else None
    if m := re.fullmatch(rf"{_DIA}(?:le |les )(?P<hice>{'|'.join(oficios._HACER)}) (?:el |la |los |las )?(?P<q>[^\d$,]{{2,60}}?) (?:a|al) {_C},? (?:y |pero )?(?:me |nos )?(?:debe|quedo debiendo) {_V}(?: pesos)?", p):
        nombre = oficios._HACER[m["hice"]]
        return f"{dia(m)}{N._nombre(de(m, 'c'))} me debe {v(m)} por {nombre + ' de ' if nombre else ''}{de(m, 'q')}"
    if m := re.fullmatch(rf"{_DIA}(?:atendi|atendimos) (?:a )?(?P<n>{_K}) (?:clientes?|personas?|pacientes?|clientas?|mascotas?|perros?)(?: a| por)? {_V}(?P<cu> cada un[oa]| c/u)?", p):
        return f"{dia(m)}vendí {m['n']} atenciones a {v(m)} cada una" if m["cu"] or " a " in p[m.end("n"):m.start("v")] else f"{dia(m)}vendí {m['n']} atenciones por {v(m)}"
    # ---- lo que deben
    if m := re.fullmatch(rf"{_DIA}{_C} (?:me |nos )?(?:pago|cancelo|saldo) (?:toda )?(?:la|su) (?:deuda|cuenta)(?: entera| completa)?", p):
        if c := neg.contacto(de(m, "c")):
            return f"{dia(m)}{c['nombre']} me pagó todo"
    if m := re.fullmatch(rf"{_DIA}{_C} (?:me |nos )?pago la mitad(?: de (?:la deuda|lo que (?:me )?debe|la cuenta))?", p):
        if c := neg.contacto(de(m, "c")):
            return f"{dia(m)}{c['nombre']} me pagó {N.corto(round(c['me_debe'] / 2) / 100)}" if c["me_debe"] > 0 else falta(f"{c['nombre']} no te debe nada.")
    if re.fullmatch(r"(?:ya )?(?:me|nos) pagaron (?:todos|todas las deudas|todo lo que me debian)|ya cobre todo|ya no me debe nadie", p):
        l = [c["nombre"] for c in neg.contactos() if c["me_debe"] > 0]
        return falta("No te debe nadie." if not l else f"Todavía figura que te {'debe' if len(l) == 1 else 'deben'}: " + ", ".join(l[:12]) + (f" y {len(l) - 12} más" if len(l) > 12 else "") + f". Anotalos de a uno, así no me equivoco: «{l[0]} me pagó todo».")
    if (m := re.fullmatch(rf"{_C} (?:me |nos )?debe (?P<q>(?:{_K}) [^\d$,]{{2,40}})", p)) and neg.producto(de(m, "q").split(" ", 1)[1])[0]:
        return f"le vendí a {N._nombre(de(m, 'c'))} {de(m, 'q')} fiado"
    if (m := re.fullmatch(rf"{_C} (?P<q>(?:{_K}) [^\d$,]{{2,40}}?),? fiad[oa]s?", p)) and neg.contacto(de(m, "c")) and neg.producto(de(m, "q").split(" ", 1)[1])[0]:
        return f"le vendí a {neg.contacto(de(m, 'c'))['nombre']} {de(m, 'q')} fiado"
    # ---- lo que hay
    if m := re.fullmatch(rf"(?:hice|hicimos|prepare|preparamos|hornee|horneamos|cocine|saque del horno) (?P<n>{_K}) (?P<q>[^\d$,]{{2,40}}?) (?:nuev[oa]s|mas|frescos|frescas)|(?:suma(?:le|me)?|agrega(?:le|me)?) (?P<n2>{_K}) (?P<q2>[^\d$,]{{2,40}}?) (?:al|en el) stock", p):
        g = "" if m["n"] else "2"
        if neg.producto(de(m, "q" + g))[0]:
            return f"hice {m['n' + g]} {de(m, 'q' + g)}"
    # ---- un día que no se sabe cuál fue: preguntar, no adivinar
    if (re.search(r"\b(?:vendi|vendimos|gaste|gastamos|compre|cobre)\b", p) and (m := re.search(r"(?:^|,? )(?:la semana pasada|el mes pasado|entre (?:ayer y hoy|semana)|estos dias|los otros dias|el otro dia|hace unos dias)(?:,? |$)", p)) and not re.match(r"(?:que|cuant|como|cual|quien)", p)):
        resto = (o[:m.start()] + " " + o[m.end():]).strip(" ,")
        return falta(f"¿Qué día fue? Escribilo con el día, así cada cosa queda donde va: «el lunes {resto[:1].lower() + resto[1:]}».")
    return None


def _alcanza(q, x, neg):
    """«¿Cuántas tortas puedo hacer con 2 kg de harina y 6 huevos?», con lo que lleva cada una."""
    prod, por = neg.producto(q)
    if not prod or por != 1:
        return None
    if not prod["receta"]:
        return {"que": "que_lleva", "producto": prod["id"], "cuantas": 1.0, "dicho": False}
    r, xs, tengo = json.loads(prod["receta"]), {i["id"]: i for i in neg.insumos()}, {}
    for parte in re.split(r"\s*,\s*|\s+y\s+", x):
        m = re.fullmatch(rf"(?P<n>\d+(?:[.,]\d+)?|{'|'.join(N.CANT)}|medi[oa]) (?P<q>\S.*)", N.llano(parte))
        c = m and N.comprado(0.5 if m["n"].startswith("medi") else float(N.CANT.get(m["n"]) or N.numero(m["n"])), parte[m.start("q"):], neg)
        if not c:
            return None if not tengo else {"que": "falta", "texto": f"No entendí «{parte}». Escribilo así: «2 kg de harina y 6 huevos»."}
        tengo[c[0]["id"]] = tengo.get(c[0]["id"], 0) + c[1]
    lleva = {i: (c * N.UNIDADES[u][1] / r["salen"], u) for i, c, u in r["partes"]}
    nombre, usa = prod["nombre"], {i: t for i, t in tengo.items() if i in lleva}
    if not usa:
        return {"que": "dice", "texto": f"«{nombre}» no lleva {' ni '.join(xs[i]['nombre'].lower() for i in tengo)}, según lo que cargaste en «Qué lleva»."}
    salen, corta = min((t / lleva[i][0], i) for i, t in usa.items())
    n = int(salen + 1e-6)
    med = lambda i, veces: f"{xs[i]['nombre'].lower()}: {N._medida(lleva[i][0] * veces / N.UNIDADES[lleva[i][1]][1], lleva[i][1])}"
    cada = lambda i: f"{N._medida(lleva[i][0] / N.UNIDADES[lleva[i][1]][1], lleva[i][1])} de {xs[i]['nombre'].lower()}"
    if n < 1:
        return {"que": "dice", "texto": f"No te alcanza ni para {planes._una(q, 1)}: lleva {cada(corta)}."}
    t = f"Te alcanza para {n} {q}: cada {planes._una(q, 1)} lleva {cada(corta)}." + (f" Lo que primero se termina: {xs[corta]['nombre'].lower()}." if len(usa) > 1 else "")
    if faltan := [i for i in lleva if i not in tengo]:
        t += "\nPara eso también necesitás:\n" + "\n".join("• " + med(i, n) for i in faltan)
    if prod["precio"]:
        t += f"\nSi las vendés todas, entran {neg.plata(round(prod['precio'] * n))}."
    return {"que": "dice", "texto": t}
