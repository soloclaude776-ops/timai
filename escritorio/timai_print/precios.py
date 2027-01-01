"""Lo primero que hace alguien nuevo: decir qué vende y a cuánto, como le salga. Sin IA.

«La torta sale 900», «vendo tortas a 900 y alfajores a 60», «mis precios: corte 450, tinta 1200», «cobro 800 la hora».
Se mira solo cuando el resto no entendió la frase, así que no le cambia nada a lo que ya andaba.
También está acá la venta tocando los productos y el precio que faltaba en «vendí 2 tortas»."""

import re
import time

from . import medidas, promos
from . import negocio as N

_V = N._N.format("v")
_UNI = r"(?:kilos?|kgs?|litros?|lts?|metros?|mts?)"
_POR = {"k": "kg", "l": "l", "m": "m"}
_LISTA = re.compile(r"(?:(?:estos son |anota |anotá |te paso |pone |cargá |carga )?(?:mis |los |la lista de )?(?:precios?|productos|servicios)(?: son)?(?: de (?:hoy|venta))?|lista(?: de precios)?)\s*[:\n]\s*", re.I)
_VENDO = re.compile(r"(?:(?:yo|nosotros|aca|en mi negocio) )?(?:vendo|vendemos|hago|hacemos|ofrezco|ofrecemos|cobro|cobramos)\s+", re.I)
_SALE = r"(?:(?:ahora )?(?:sale|salen|vale|valen|cuesta|cuestan|esta a|estan a|esta|estan|va a|van a|lo vendo a|la vendo a|los vendo a|las vendo a|la cobro|lo cobro|las cobro|los cobro))"
_CADA = rf"(?: ?(?:c/u|cada (?:un[oa]|{_UNI})|la unidad|por unidad|(?:el|la|por|x|/) ?(?P<pu>{_UNI})))?"
_ITEM = re.compile(rf"(?:[-•*·]\s*)?(?:(?:el|la|los|las|un|una|cada|por) )?(?:(?P<u>{_UNI}) de )?(?P<que>[^\d$:=]{{2,60}}?)\s*(?P<nexo>(?<=\s)(?:{_SALE}|a|por)(?=[\s$])|:|=|-|–|\.{{2,}}|)\s*{_V}{_CADA}\.?")
_AL_REVES = re.compile(rf"{_V} (?:(?:por|x) )?(?:el |la |los |las |cada |por |un |una )(?P<que>[^\d$:=]{{2,60}})")   # «cobro 450 el corte»
# Esto se paga, no se vende: queda como anotación, igual que antes.
_NO = re.compile(r"\b(?:alquiler|luz|agua|ute|ose|antel|internet|telefono|nafta|gasoil|supergas|bps|dgi|contador|contadora|sueldos?|patente|seguro|impuestos?|boleto|pasaje|dolar|peaje|multa|cuota|deuda|total|cuenta|factura|pedidos?|encargos?|turnos?|hoy|ayer|manana|lunes|martes|miercoles|jueves|viernes|sabado|domingo|mes|ano|yo|vos|me|nos|te|le|les|se|no|que|si|pero|porque|creo|reunion|cumpleanos|calle|tel|cel|celular|numero|casa|apto)\b")
_MONTO = re.compile(rf"(?:(?:son|fue(?:ron)?|sale|salen|es|a|por|eran|serian) )?{_V}(?P<modo> ?(?:c/u|cada (?:un[oa]|cosa)|la unidad|(?:en|por el) total|todo|por todo|en todo|tod[oa]s))?")
_DOCENA = re.compile(rf"(?:(?:el|la|los|las) )?(?!docena)(?P<q>[^\d$:=]{{2,50}}?) (?P<s>{_SALE})?:? ?(?P<v>\$? ?\d[\d.,]*) (?:la|por|x|cada) docena")
_CON_UNIDAD = re.compile(rf"(?:^|, ?)(?!(?:compr|gast|pagu|vend|le |me |hoy|ayer|\d))[^\d$:=,]{{2,40}} \$?\d[\d.,]* (?:(?:el|por|x|cada) {_UNI}|(?:la|por) docena)\b")
_IGUAL = {"medias", "lentes", "anteojos", "cejas", "pestanas", "frenos", "papas", "calzas", "mechas", "reflejos", "luces", "unas", "gas", "ojotas", "botas", "championes", "zapatos", "sandalias"}


def singular(nombre):
    """«tortas de chocolate» → «torta de chocolate». Lo que se vende de a par queda igual."""
    w = nombre.split()
    if w and N.llano(w[0]) not in _IGUAL and len(w[0]) > 4:
        w[0] = re.sub(r"(?i)(?<=[aeiouáéíóú][lrnd])es$|(?<=ch)es$|(?<=[aeiouáéíóú])s$", "", w[0])
        if (m := re.search(r"([aeiou])n$", w[0])) and w[0] != nombre.split()[0] and len(re.findall(r"[aeiouáéíóú]+", w[0])) > 1:   # «budines» → «budín»
            w[0] = w[0][:-2] + dict(zip("aeiou", "áéíóú"))[m[1]] + "n"
    return " ".join(w)


def _uno(o, neg, suelto):
    """Un renglón: {nombre, precio en centésimos, unidad}, o None. `suelto`: vale «torta 900», sin verbo."""
    o = re.sub(r"\s+", " ", o).strip(" .,;!¡")
    p = N.llano(o)
    if len(p) == len(o) and (m := _DOCENA.fullmatch(p)):   # «huevos 180 la docena»
        x = _uno(f"docena de {o[m.start('q'):m.end('q')]} {m['s'] or ''} {o[m.start('v'):m.end('v')]}", neg, suelto)
        return x
    if len(p) != len(o) or not re.search(r"\d", p) or re.search(r"\d:\d\d|\d ?(?:hs|horas?|cm|%)\b|\d[-/]\d", p):
        return None
    m = _ITEM.fullmatch(p)
    if not m and suelto:
        m = _AL_REVES.fullmatch(p)
    if not m or not suelto and not re.fullmatch(_SALE, m["nexo"] or ""):
        return None
    que = N._limpiar(o[m.start("que"):m.end("que")]).strip(" -–.")
    g = m.groupdict()
    q = N.llano(que)
    if len(q) < 2 or len(que.split()) > 6 or _NO.search(q) or N._valor(m) < 5 or neg.insumo(que) or re.search(r" para [A-ZÁÉÍÓÚÑ]", " " + que) or neg.contacto(que) or any(re.search(r"\b" + re.escape(N.llano(c["nombre"])) + r"\b", q) for c in neg.contactos()):
        return None
    if q in ("hora", "la hora"):
        que = "Hora de trabajo"
    u = N.llano(g.get("u") or g.get("pu") or "")[:1]
    return {"nombre": (n := singular(que))[:1].upper() + n[1:], "precio": round(N._valor(m) * 100), "unidad": _POR.get(u)}


def leer(texto, neg):
    """Los productos con su precio que dice la frase. [] si no es una lista de precios."""
    o = re.sub(r"[ \t]+", " ", str(texto or "")).strip()
    if len(o) > 3000 or "?" in o or "¿" in o or len(N.llano(o)) != len(o):
        return []
    if m := _LISTA.match(N.llano(o)):
        o, suelto = o[m.end():], True
    elif m := _VENDO.match(N.llano(o)):
        if re.match(rf"(?:vendo|vendemos) (?:el|la|mis?|nuestr[oa]s?|un|una|est[ea]) (?!{_UNI}|docena|porcion|unidad)", N.llano(o)):   # «vendo el auto a 5000»: no es lo del negocio
            return []
        o, suelto = o[m.end():], True
    else:
        suelto = bool(_CON_UNIDAD.search(N.llano(o))) and not re.search(r"\b(?:compr\w+|gast\w+|pagu\w+|vend\w+|para|a mi|me|le|trajo|trajeron)\b", N.llano(o))   # «tomate 80 el kilo»: eso es un precio
    partes = [x for x in re.split(r"\n|;|,(?!\d)|\s+y\s+(?=[^\d\n]{2,60}?\d)", o) if x.strip()]
    l = [_uno(x, neg, suelto or i > 0) for i, x in enumerate(partes)]   # «la torta sale 900 y el alfajor 60»
    return l if l and all(l) and len(l) <= 80 else []


def falta(texto):
    """«Me deben 500»: no se guarda como anotación, se pregunta quién."""
    if m := re.fullmatch(rf"(?:me|nos) deben? {_V}", N.llano(texto).strip(" .")):
        return {"texto": f"¿Quién? Decime el nombre: «Ana me debe {N.corto(N._valor(m))}».", "falta": True}
    return None


def _poner(neg, l):
    nuevos, cambiados = [], []
    for x in l:
        ya = next((p for p in neg.productos() if neg._raiz(p["nombre"]) == neg._raiz(x["nombre"])), None)
        neg.guardar_producto(ya and ya["id"], ya["nombre"] if ya else x["nombre"], N.corto(x["precio"] / 100), *((ya["stock"], ya["minimo"]) if ya else ()), unidad=x["unidad"])
        (cambiados if ya else nuevos).append(x)
    return nuevos, cambiados


def anotar(neg, l):
    antes = bool(neg.productos())
    nuevos, cambiados = _poner(neg, l)
    dicho = lambda x: f"{x['nombre']}, {neg.plata(x['precio'])}" + (f" el {medidas.NOMBRES[x['unidad']][0]}" if x["unidad"] else "")
    t = f"Listo, ya sé el precio: {dicho(l[0])}." if len(l) == 1 else f"Listo, guardé {len(l)} precios:\n" + "\n".join("• " + dicho(x) for x in l)
    if not antes:
        n = l[0]["nombre"].lower()
        t += ("\n" if len(l) > 1 else " ") + f"Cuando vendas, tocalo en la pantalla o escribí «vendí {'1 kilo de ' + n if l[0]['unidad'] == 'kg' else '2 litros de ' + n if l[0]['unidad'] == 'l' else '2 metros de ' + n if l[0]['unidad'] == 'm' else '2 ' + n}»."
    return {"texto": t}


# ---- «vendí 2 tortas» y todavía no sabe cuánto sale
def preguntar(neg, frase, r):
    """Si a una venta solo le falta el precio, lo pide y se queda esperando el número."""
    if not (r and r.get("falta") and str(r.get("texto", "")).startswith("¿Por cuánta plata? Decime, por ejemplo: «vendí")):
        return r
    m = re.fullmatch(rf"(?:hoy )?(?:le )?vend(?:i|imos) (?P<n>\d{{1,3}}|{'|'.join(N.CANT)}) (?P<que>[^\d$,]{{2,60}}?)(?P<a> (?:a|al) [^\d$,]{{2,40}})?(?P<f>,? fiad[oa]s?)?", N.llano(frase).strip(" ."))
    if not m or re.search(r"\b(?:para|con|en|por|y|que|me|le|pero|no)\b", m["que"]):
        return r
    que = frase.strip(" .")[m.start("que"):m.end("que")]
    neg.sin_precio = {"n": N.CANT.get(m["n"]) or int(m["n"]), "que": que, "frase": frase, "sola": not m["a"] and not m["f"], "cuando": time.time()}
    n = neg.sin_precio["n"]
    return {**r, "texto": f"¿A cuánto {'cada uno' if n > 1 else 'lo vendés'}? Escribí solo el número y me lo acuerdo para la próxima.", "pide": "Por ejemplo: 450"}


def contestar(neg, texto):
    """El número que faltaba. Guarda el precio y anota la venta."""
    x, neg.sin_precio = getattr(neg, "sin_precio", None), None
    m = x and time.time() - x["cuando"] < 600 and _MONTO.fullmatch(N.llano(texto).strip(" .!"))
    if not m or N._valor(m) <= 0:
        return None
    v, todo = round(N._valor(m) * 100), bool(re.search(r"tot|tod", m["modo"] or ""))
    cada = v / x["n"] if todo else v
    if cada != int(cada) or neg.producto(x["que"])[0]:
        return neg.hacer(N.entender(f"vendí {x['n']} {x['que']} {'por' if todo else 'a'} {N.corto(v / 100)}", neg)) if x["sola"] else None
    _poner(neg, [{"nombre": (s := singular(x["que"]))[:1].upper() + s[1:], "precio": int(cada), "unidad": None}])
    r = neg.hacer(N.entender(x["frase"], neg))
    return {**r, "texto": r["texto"] + " Ya me acuerdo del precio."}


# ---- vender tocando
def vender(neg, lista=(), medio="", contacto="", fiado=False):
    """Lo que se tocó en el mostrador: [{id, n}]. Una cuenta por producto, con su promo y su stock."""
    ps, ids, total, renglones = {p["id"]: p for p in neg.productos()}, [], 0, []
    contacto = str(contacto or "").strip()[:60]
    if fiado and not contacto:
        raise N.ErrorNegocio("¿A quién se lo fiás? Falta el nombre.")
    pedido = []
    for x in lista:
        p, n = ps.get(int(x["id"])), round(float(x["n"]), 3)
        if not p or not p["precio"]:
            raise N.ErrorNegocio("Uno de los productos ya no está o no tiene precio. Fijate en Productos.")
        if not 0 < n <= 9999:
            raise N.ErrorNegocio("Revisá las cantidades.")
        pedido.append((p, n, promos.vale(p, n) if promos.usa(p, n) else round(p["precio"] * n)))
    if not pedido:
        raise N.ErrorNegocio("Tocá primero lo que vendiste.")
    with neg.a._lock:
        for p, n, v in pedido:
            ids.append(neg.anotar("venta", v, p["nombre"], n, contacto, fiado, "", p["id"], n, medio))
            total += v
            renglones.append(f"{N.corto(n)} × {p['nombre']}")
    quedan = {p["id"]: p for p in neg.productos()}
    bajo = [q for p, _, _ in pedido if (q := quedan.get(p["id"])) and q["stock"] is not None and q["stock"] <= (q["minimo"] or 0)]
    t = f"{contacto} te queda debiendo {neg.plata(total)}" if fiado else f"Cobraste {neg.plata(total)}" + (f" {N.MEDIOS[medio]}" if medio in N.MEDIOS else "")
    return {"texto": f"{t}: {', '.join(renglones)}." + (" Ojo, queda poco: " + ", ".join(q["nombre"].lower() for q in bajo[:3]) + "." if bajo else ""), "ids": ids, "total": total}


def cargar(neg, lista=()):
    """El arranque: los productos que la persona completó, de una sola vez."""
    l = []
    for x in list(lista)[:80]:
        if (nombre := N._limpiar(str(x.get("nombre") or ""))[:80]) and str(x.get("precio") or "").strip():
            l.append({"nombre": nombre[:1].upper() + nombre[1:], "precio": N.a_centesimos(x["precio"]), "unidad": x.get("unidad") if x.get("unidad") in medidas.NOMBRES else None})
    if not l:
        raise N.ErrorNegocio("Poné al menos un precio, o saltá este paso.")
    _poner(neg, l)
    return {"cuantos": len(l)}
