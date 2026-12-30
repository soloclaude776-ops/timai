"""Lo que Timai se acuerda: cómo es cada cliente («Ana es alérgica al maní»), qué se vendió un día y cuánto queda si vendés tantas. Todo en la PC, sin IA."""

import re

from . import negocio as N

_DATO = (r"(?:es (?:muy )?(?:alergic[oa]|celiac[oa]|diabetic[oa]|intolerante|vegan[oa]|vegetarian[oa]|hipertens[oa])\b.*"
         r"|(?:siempre |no |ya no |nunca )*(?:le |les )?(?:prefieren?|gustan?|encantan?|(?:cae|caen|hace|hacen) (?:muy )?mal)\b.+"
         r"|(?:no|nunca) (?:comen?|toman?|puede (?:comer|tomar)|pueden (?:comer|tomar))\b.+"
         r"|siempre (?:pide|piden|lleva|llevan|compra|quiere)\b.+|(?:calza|usa talle|es talle)\b.+|vive en (?!pareja|concubinato).{3,80})")
_CUIDADO = re.compile(r"alergi|celiac|diabet|intoleran|vegan|vegetarian|hipertens|no come|no toma|no puede|nunca come|(?:cae|caen|hace|hacen) (?:muy )?mal")
_GUSTO = re.compile(_CUIDADO.pattern + r"|prefiere|gusta|encanta|siempre (?:pide|lleva|compra|quiere)|calza|talle")


def _frases(nota):
    return [x.strip() for x in re.split(r"(?<=[.;])\s+|\n", nota or "") if x.strip()]


def _nombrados(neg, texto):
    """Los clientes que nombra. «Ana López» es Ana López, no también Ana."""
    dicho, l = N.llano(texto), []
    for c in sorted(neg.contactos(), key=lambda c: -len(c["nombre"])):
        nuevo = re.sub(rf"(?<!\w){re.escape(N.llano(c['nombre']))}(?!\w)", "|", dicho)
        if nuevo != dicho:
            dicho = nuevo
            l.append(c)
    return l


def recordatorio(neg, texto, todo):
    """Lo que hay que tener en cuenta con quien nombra el pedido."""
    for c in _nombrados(neg, texto):
        if c.get("nota"):
            l = [x.rstrip(".;") for x in _frases(c["nota"]) if (_GUSTO if todo else _CUIDADO).search(N.llano(x))]
            if l:
                return f" Acordate de {c['nombre']}: " + "; ".join(x[:1].lower() + x[1:] for x in l[:4]) + "."
    return ""


def aprender(neg, id, dato):
    c = next(c for c in neg.contactos() if c["id"] == id)
    dato = dato[:1].upper() + dato[1:].rstrip(". ") + "."
    ya = _frases(c["nota"])
    if N.llano(dato) in [N.llano(x) for x in ya]:
        return f"Ya lo tenía anotado en la ficha de {c['nombre']}."
    nota = " ".join([*(x if x[-1] in ".;" else x + "." for x in ya), dato])
    if len(nota) > 500:
        raise N.ErrorNegocio(f"La ficha de {c['nombre']} ya está llena. Hacele lugar en Clientes.")
    neg.guardar_contacto(c["id"], c["nombre"], c["telefono"] or "", nota)
    return f"Lo guardé en la ficha de {c['nombre']}: {dato[:1].lower() + dato[1:]}" + (" Te lo recuerdo cuando anotes un pedido suyo." if _GUSTO.search(N.llano(dato)) else "")


def _ficha(neg, c):
    S = neg.plata
    l = _frases(c["nota"])
    if c["me_debe"]:
        l.append(f"Te debe {S(c['me_debe'])}." if c["me_debe"] > 0 else f"Tiene {S(-c['me_debe'])} a favor.")
    if c["le_debo"] > 0:
        l.append(f"Le debés {S(c['le_debo'])}.")
    ventas = [m for m in neg.movimientos(contacto=c["id"]) if m["tipo"] == "venta"]
    if ventas:
        u = ventas[0]
        l.append(f"Lo último que te compró, el {int(u['fecha'][8:])}/{int(u['fecha'][5:7])}: {' '.join(x for x in (N.corto(u['cantidad']) if u['cantidad'] else '', u['que']) if x) + ', ' if u['que'] else ''}{S(u['monto'])}.")
    return l + _notas(neg, c["nombre"], c["id"])


def _notas(neg, nombre, id=None):
    una = lambda t: re.sub(r":?\n• ", ", ", t.split("\nTotal")[0]).replace("\n", ", ")[:140].replace(",", ":", 1 if "\n" in t else 0)
    nombra = lambda t: any(c["id"] == id for c in _nombrados(neg, t)) if id else re.search(rf"(?<!\w){re.escape(N.llano(nombre))}(?!\w)", N.llano(t))
    return [una(n["texto"]) + (" (hecho)" if n["hecha"] else "") for n in neg.notas() if nombra(n["texto"])][:6]


def entender(p, o, neg, pregunta):
    dice = lambda t: {"que": "dice", "texto": t}
    de = lambda m, g: o[m.start(g):m.end(g)]
    S = neg.plata
    if m := re.fullmatch(r"(?:que (?:se|sabes|sabemos|anote|anotamos|tengo anotado|hay anotado|tengo) (?:de|del|sobre)|que (?:le |les )?(?:gusta|gustan) a(?:l)?|que prefiere|(?:mostrame |ver |abri )?(?:la )?ficha de|(?:contame|decime) (?:de|sobre)) (?:la |el )?(?P<c>[^\d$,]{2,40})", p):
        quien = de(m, "c")
        if c := neg.contacto(quien):
            l = _ficha(neg, c)
            return dice(f"{c['nombre']}:\n" + "\n".join("• " + x for x in l) if l else f"De {c['nombre']} todavía no anotaste nada. Decime, por ejemplo: «{c['nombre']} prefiere sin azúcar».")
        if l := _notas(neg, quien):
            return dice(f"Esto anotaste de «{quien}»:\n" + "\n".join("• " + x for x in l))
        return None if p.startswith(("contame", "decime", "que sabes")) else dice(f"No encontré nada anotado de «{quien}».")
    if m := re.fullmatch(rf"(?:decime |mostrame )?que (?:cosas )?(?P<t>vendi|vendimos|gaste|gastamos|compre|compramos)(?: {N._PERIODO})?", p):
        d, h, titulo = neg.periodo(N._periodo_dicho(m["per"], "hoy"))
        tipo = "venta" if m["t"][0] == "v" else "gasto"
        l = [x for x in neg.movimientos(d.isoformat(), h.isoformat()) if x["tipo"] == tipo]
        if not l:
            return dice(f"{titulo} no hay {'ventas anotadas' if tipo == 'venta' else 'gastos anotados'}.")
        junto = {}
        for x in l:
            k = neg._raiz(x["que"] or "") or "-"
            a = junto.setdefault(k, [x["que"] or "Sin detalle", 0, 0, False])
            if (x["cantidad"] or 0) > 1:   # «3 tortas», no «3 torta»
                a[0], a[3] = x["que"], True
            a[1] += x["cantidad"] or 0
            a[2] += x["monto"]
        filas = sorted(junto.values(), key=lambda a: -a[2])
        return dice(f"{titulo} {'vendiste' if tipo == 'venta' else 'gastaste'} {S(sum(x['monto'] for x in l))}:\n" + "\n".join(f"• {N.corto(n) + (' ' if varios or n <= 1 else ' × ') if n else ''}{q if n else q[:1].upper() + q[1:]}: {S(v)}" for q, n, v, varios in filas[:12]) + (f"\nY {len(filas) - 12} cosas más." if len(filas) > 12 else ""))
    if m := re.fullmatch(rf"cuanto (?:gano|ganaria|ganamos|me queda|me quedaria|me quedan|me deja|me dejan|saco|sacaria|hago) (?:si|por|con) (?:vendo |vendemos |vender )?(?P<n>\d{{1,5}}|{'|'.join(N.CANT)}) (?P<q>[^\d$,]{{2,50}}?)(?: a {N._N.format('v')}(?: cada un[oa]| c/u)?)?", p):
        prod, por = neg.producto(de(m, "q"))
        if prod:
            n = (float(N.CANT.get(m["n"]) or m["n"])) * por
            precio = round(N._valor(m) * 100) if m["v"] else prod["precio"]
            if not precio:
                return {"que": "falta", "texto": f"Me falta el precio de «{prod['nombre']}». Decime, por ejemplo: «{prod['nombre'].lower()} a 500»."}
            entra, gasta = round(n * precio), round(n * (prod["costo"] or 0))
            cosa = f"{N.corto(n)} de «{prod['nombre']}» a {S(precio)}"
            if not gasta:
                return dice(f"Vendiendo {cosa} entran {S(entra)}. Para decirte cuánto te queda, decime cuánto te cuesta: «{prod['nombre'].lower()} me cuesta 200».")
            return dice(f"Vendiendo {cosa} entran {S(entra)}, te cuesta {S(gasta)} y " + (f"te quedan {S(entra - gasta)}." if entra >= gasta else f"perdés {S(gasta - entra)}."))
    if m := re.fullmatch(rf"quien(?:es)? (?:me |nos )?(?:compro|compraron) mas(?: {N._PERIODO})?", p):
        d, h, titulo = neg.periodo(N._periodo_dicho(m["per"], "mes"))
        suma = {}
        for x in neg.movimientos(d.isoformat(), h.isoformat()):
            if x["contacto"] and x["tipo"] in ("venta", "devolucion"):
                suma[x["contacto"]] = suma.get(x["contacto"], 0) + (x["monto"] if x["tipo"] == "venta" else -x["monto"])
        l = sorted(((v, k) for k, v in suma.items() if v > 0), reverse=True)[:5]
        return dice(f"{titulo}, los que más te compraron:\n" + "\n".join(f"• {k}: {S(v)}" for v, k in l) if l else f"{titulo} no hay ventas con nombre. Anotalas así: «le vendí 2 tortas a Ana».")
    if not pregunta and (m := re.fullmatch(rf"(?:(?:anota|acordate|recorda|guarda)(?:me)?(?: de)?(?: que)? )?(?:a (?:la |el )?|al )?(?P<c>[^\d$,]{{2,40}}?) (?P<r>{_DATO})", p)) and (c := neg.contacto(de(m, "c"))) and not N.para_cuando(o):
        return {"que": "aprender", "contacto": c["id"], "dato": de(m, "r")}
    return None


def de_otra_forma(p, o, neg):
    """Frases comunes que ya se entienden dichas de otra manera."""
    if re.fullmatch(r"(?:deshacer|deshace|deshacelo|volve atras|(?:deshacer|deshace|cancela|cancelar|anula|anular|saca|borra|borrar) (?:eso|esto|lo ultimo|lo anterior|lo que (?:anote|puse)(?: recien)?))", p):
        return "borrá lo último"
    if m := re.fullmatch(r"(?:hace(?:me|r)?|hice|arma(?:me|r)?|prepara(?:me|r)?|pasame|quiero|necesito) (?:un |el )?presupuesto (?:de|por|con) (?P<q>.+) para (?P<c>[^\d$,:]{2,40})", p):
        if not N.para_cuando("para " + m["c"]):
            return f"haceme un presupuesto para {o[m.start('c'):m.end('c')]}: {o[m.start('q'):m.end('q')]}"
    if m := re.fullmatch(r"(?:hice|quiero|necesito) (?:un |el )?presupuesto para (?P<c>[^\d$,:]{2,40}?)(?:(?: de| por| con|:) (?P<q>.+))?", p):
        if not N.para_cuando("para " + m["c"]):
            return f"haceme un presupuesto para {o[m.start('c'):m.end('c')]}" + (f": {o[m.start('q'):m.end('q')]}" if m["q"] else "")
    if m := re.fullmatch(rf"(?:le |les )(?:di|dimos) (?P<v>\$?\d[\d.,]*(?: ?mil| lucas?)?)(?: pesos)? a (?P<c>[^\d$,]{{2,40}}?),? (?:y )?(?:(?:me|nos) l[oa]s? (?:paga|devuelve|da|va a (?:pagar|devolver))|es prestad[oa]|prestad[oa]s?)(?: (?P<d>{N._DIA_PAGO}))?", p):
        return f"le presté {m['v']} a {o[m.start('c'):m.end('c')]}" + (f", me paga {o[m.start('d'):m.end('d')]}" if m["d"] else "")
    return None
