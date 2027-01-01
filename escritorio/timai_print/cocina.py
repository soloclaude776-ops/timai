"""Lo de la casa que la IA contestaba mal de memoria: cuánto dura la comida en la heladera y la lista de compras de la semana. Sin IA. Lo usan la PC y el celular.

Los días salen de la tabla de FoodSafety.gov (gobierno de Estados Unidos); la IA llegó a decir que el pollo crudo aguanta cinco.
"""

import re

# (cómo lo nombran, cómo se contesta, crudo en heladera, cocido en heladera). El primero que aparece, gana.
_DURA = (
    (r"carne picada|picada de carne|hamburguesas?|chorizos? crudos?|chorizos?", "La carne picada, las hamburguesas y los chorizos frescos", "1 o 2 días", "3 o 4 días"),
    (r"pollo|gallina|pavo|pechugas?|muslos?|suprema?s?", "El pollo", "1 o 2 días", "3 o 4 días"),
    (r"pescado|merluza|mariscos?|camarones", "El pescado", "1 o 2 días", "3 o 4 días"),
    (r"(?:la )?carne|asado|bifes?|churrascos?|cerdo|cordero|vacio|milanesas?", "La carne en trozo (bifes, asado, cerdo)", "3 a 5 días", "3 o 4 días"),
    (r"huevos? duros?", "Los huevos duros", "", "1 semana"),
    (r"huevos?", "Los huevos con cáscara", "3 a 5 semanas", ""),
    (r"sobras?|comida (?:hecha|cocida|cocinada|preparada|de ayer)|comida|guiso|guisos?|sopas?|tucos?|estofado|pizzas?|arroz (?:cocido|hecho)|arroz|fideos|pasta|tartas?|lentejas", "La comida ya hecha", "", "3 o 4 días"),
)
_TIEMPO = r"(?:cuant[oa]s? (?:tiempo |dias? )?(?:dura|duran|aguanta|aguantan|puedo (?:tener|guardar|dejar)|se puede (?:guardar|tener|dejar)|se conserva|se conservan|es bueno|esta buen[oa])|hasta cuando (?:dura|sirve|puedo comer|se puede comer|esta buen[oa])|cuantos dias)"


def _heladera(p):
    if not re.search(_TIEMPO, p) or not re.search(r"\b(?:heladera|refrigerador|nevera)\b", p) or re.search(r"\b(?:freezer|congelad\w+|congelador|vacio (?:al|envasad)|envasad\w+|descongel\w+|sin abrir|abiert[oa])\b", p):
        return None
    for patron, quien, crudo, cocido in _DURA:
        if m := re.search(rf"\b(?:{patron})\b", p):
            break
    else:
        return None
    hecho = re.search(r"\b(?:cocid[oa]s?|cocinad[oa]s?|hech[oa]s?|asad[oa]s?|al horno|frit[oa]s?|sobr[oa]s?)\b", p)
    plural = quien.startswith(("Los ", "La carne picada"))
    dura = "duran" if plural else "dura"
    if crudo and cocido and not hecho:
        t = f"{quien}, en crudo: **{crudo}** en la heladera. Ya cocinado: {cocido}."
    elif crudo and not (hecho and cocido):
        t = f"{quien} {dura} **{crudo}** en la heladera."
    else:
        t = f"{quien}{', ya cocinado' if crudo else ''}{',' if crudo else ''} {dura} **{cocido}** en la heladera."
    return t + ("" if "huevo" in quien.lower() else " Si no lo vas a usar antes, al freezer el primer día.") + "\n\nVale con la heladera a 4 grados o menos, tapado, y guardado antes de las dos horas de estar afuera. Si tiene mal olor o dudás, tiralo: que huela bien no asegura que esté bueno."


def _recongelar(p):
    """La IA decía que la carne podía pasar «1 o 2 días a temperatura ambiente»."""
    if not re.search(r"\b(?:(?:volver|vuelvo|volves|vuelve) a (?:congelar|poner en el freezer|meter (?:en el|al) freezer)|recongel\w+|congelar (?:de nuevo|otra vez|de vuelta|dos veces))", p) or not re.search(r"\b(?:carnes?|pollo|pescado|picada|milanesas?|comida|pan|algo|hamburguesas?|descongel\w+)\b", p):
        return None
    return ("Depende de cómo se descongeló:\n\n- **En la heladera:** sí, podés volver a congelarla sin cocinar. Pierde un poco de jugo, nada más.\n- **En agua fría o en el microondas:** cocinala primero y después congelala ya hecha.\n"
            "- **Afuera, más de dos horas:** no. Tirala, aunque huela bien. Si hace más de 32 grados, el límite es una hora.")


# Por persona y por semana: (lugar, cosa, cantidad, medida, en singular si es 1). Comida común de acá.
_LISTA = (
    ("Verdura y fruta", (("papa", .75, "kg"), ("cebolla", .25, "kg"), ("zanahoria", .25, "kg"), ("tomate", .5, "kg"), ("zapallo o boniato", .5, "kg"), ("zapallitos", 1.5, ""), ("morrones", .5, ""), ("lechuga", .25, "planta"), ("bananas", 3, ""), ("manzanas u otra fruta de estación", 4, ""))),
    ("Carnicería", (("carne picada", .25, "kg"), ("carne para guiso o churrascos", .25, "kg"), ("pollo", .5, "kg"))),
    ("Almacén", (("arroz", .25, "kg"), ("fideos", .25, "kg"), ("lentejas o porotos", .125, "kg"), ("harina", .25, "kg"), ("pulpa de tomate", .5, "caja"), ("atún", .5, "lata"), ("huevos", 6, ""), ("aceite", .25, "litro"), ("pan", 1, "kg"))),
    ("Heladera", (("leche", 2, "litro"), ("queso", .15, "kg"), ("manteca", .05, "kg"), ("yogur", .5, "litro"))),
)
_PIDE_LISTA = re.compile(r"\b(?:lista (?:de|para|del) (?:las? |el |los |hacer )?(?:compras?|super\w*|mandados?|surtido)|que (?:compro|comprar|tengo que comprar) (?:en el super\w* )?para (?:la|una|toda la) semana)\b")
_NO_LISTA = re.compile(r"\b(?:vegetarian\w+|vegan\w+|celiac\w+|sin (?:gluten|sal|carne|azucar|harina)|diabet\w+|barat\w+|econom\w+|plata|pesos|con \$|menos de|cumple\w*|fiesta|asado|navidad|dieta|bebe|perro|gato|borra\w*|agrega\w*|anota\w*|suma\w*|saca\w*|mostra\w*|mi lista|la lista|pdf|excel|planilla|tabla|mes|quincena|que tenga|con (?!\d)|sin )\b")
_NUM = {w: i for i, w in enumerate("cero una dos tres cuatro cinco seis siete ocho nueve diez".split())} | {"uno": 1, "un": 1, "mi": 1, "mi sol": 1}


def _cantidad(x, medida):
    if medida == "kg":
        if x < .95:
            g = max(100, round(x * 1000 / 50) * 50)
            return {500: "½ kg", 250: "¼ kg", 750: "¾ kg"}.get(g, f"{g} g")
        x = round(x * 2) / 2
    else:
        x = max(1, int(x + .999))
    n = int(x)
    t = (f"{n}" if n else "") + ("½" if x != n else "")
    return t if not medida else f"{t} {medida}" + ("s" if medida != "kg" and x > 1 else "")


def _compras(p):
    if len(p) > 110 or not _PIDE_LISTA.search(p):
        return None
    quita = re.sub(r"\blista\b", "", p, count=1)
    if _NO_LISTA.search(quita) or len(re.findall(r"\d+", p)) > 1:
        return None
    m = re.search(r"\b(?:para|somos|de) (?:una familia de )?(\d{1,2}|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez)(?: personas?| adultos?)?\b(?! (?:semanas?|dias?))", p)
    n = (int(m[1]) if m[1].isdigit() else _NUM[m[1]]) if m else 0
    if m and not 0 < n <= 12 or re.search(r"\b\d+ (?:dias|semanas)|\b(?:dos|tres|cuatro) (?:dias|semanas)\b", p):
        return None
    k = n or 2
    t = [f"Lista para {k} persona{'s' if k > 1 else ''}, una semana:"]
    for lugar, cosas in _LISTA:
        t.append(f"**{lugar}**\n" + "\n".join(f"- [ ] {c[:1].upper() + c[1:]}: {_cantidad(x * k, med)}" for c, x, med in cosas))
    t.append("**Si falta en casa**\n- [ ] Yerba, azúcar, sal\n- [ ] Papel higiénico, detergente, jabón")
    t.append("Son cantidades de una casa común; tachá lo que ya tengas." + ("" if n else " La hice para dos: decime cuántos son y la ajusto.") + " ¿Hay algo que no coman?")
    return "\n\n".join(t)


def contestar(p):
    """`p` viene en minúsculas y sin tildes. None si no es de esto."""
    return _heladera(p) or _recongelar(p) or _compras(p) if len(p) <= 140 else None
